"""API de SmartDrain, qui sert aussi le frontend compilé."""
import hashlib
import hmac
import logging
import os
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload, sessionmaker

from . import surveillance as sv
from . import tournee as tr
from .modeles import Alerte, Connexion, Depot, Mesure, Point, Tournee, Vidange, creer_moteur

RACINE = Path(__file__).resolve().parents[2]
DONNEES = RACINE / "backend" / "data"
DEPOT_PROVISOIRE = (12.3686, -1.5235)  # centre-ville, tant que le dépôt n'est pas placé
journal = logging.getLogger("uvicorn.error")


def hacher(cle: str) -> str:
    return hashlib.sha256(cle.encode()).hexdigest()


def nouvelle_cle() -> str:
    return "sd_" + secrets.token_urlsafe(24)


def lire_mot_de_passe(variable: str, nom_fichier: str) -> str:
    """Variable d'environnement, sinon un mot de passe aléatoire gardé dans data/."""
    if mdp := os.environ.get(variable):
        return mdp
    fichier = DONNEES / nom_fichier
    if not fichier.exists():
        DONNEES.mkdir(parents=True, exist_ok=True)
        fichier.touch(mode=0o600)
        fichier.write_text(secrets.token_urlsafe(9) + "\n")
    return fichier.read_text().strip()


class Texte(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)


class PointEntree(Texte):
    nom: str = Field(min_length=1, max_length=80)
    emplacement: str = Field("", max_length=120)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    seuil_dechets: float = Field(80, ge=20, le=95)
    seuil_eau: float = Field(40, ge=5, le=300)
    intervalle_s: int = Field(600, ge=5, le=86400)


class DepotEntree(Texte):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class MesureEntree(BaseModel):
    # Valeurs volontairement non bornées ici : une mesure aberrante est
    # enregistrée comme invalide, ce qui aide à repérer un capteur encrassé.
    remplissage: float | None = None
    eau: float | None = None
    mesure_id: str | None = Field(None, min_length=1, max_length=64)
    age_s: float = Field(0, ge=0, le=7 * 86400, allow_inf_nan=False)


class VidangeEntree(BaseModel):
    # Temps écoulé depuis la vidange, si le téléphone était hors ligne.
    age_s: float = Field(0, ge=0, le=7 * 86400, allow_inf_nan=False)
    action_id: str | None = Field(None, min_length=1, max_length=64)


class ConnexionEntree(BaseModel):
    mot_de_passe: str = Field(max_length=200)


def creer_app(url_base: str | None = None, mot_de_passe: str | None = None,
              mot_de_passe_agent: str | None = None,
              dist: Path = RACINE / "frontend" / "dist", surveiller=True,
              reseau: tr.Reseau | None = None) -> FastAPI:
    if url_base is None:
        DONNEES.mkdir(parents=True, exist_ok=True)
        url_base = os.environ.get("SMARTDRAIN_DB", f"sqlite:///{DONNEES / 'smartdrain.db'}")
    mots_de_passe = {
        "gestionnaire": mot_de_passe
        or lire_mot_de_passe("SMARTDRAIN_MOT_DE_PASSE", "mot_de_passe.txt"),
        "agent": mot_de_passe_agent
        or lire_mot_de_passe("SMARTDRAIN_MOT_DE_PASSE_AGENT", "mot_de_passe_agent.txt"),
    }
    ouvrir_session = sessionmaker(creer_moteur(url_base), expire_on_commit=False)
    demarrage = time.time()
    # Un seul traitement d'écriture à la fois : une mesure et la surveillance
    # ne peuvent pas ouvrir deux fois la même alerte.
    verrou = threading.Lock()
    arret = threading.Event()
    verrou_rues = threading.Lock()

    def rues() -> tr.Reseau:
        nonlocal reseau
        with verrou_rues:
            if reseau is None:
                reseau = tr.Reseau.charger()
            return reseau

    def boucle_silences():
        while not arret.wait(2):
            try:
                with verrou, ouvrir_session.begin() as s:
                    sv.verifier_silences(s, time.time(), demarrage)
            except Exception:
                journal.exception("Échec de la vérification des capteurs muets")

    @asynccontextmanager
    async def cycle_de_vie(_):
        fil = threading.Thread(target=boucle_silences, daemon=True)
        if surveiller:
            fil.start()
            threading.Thread(target=rues, daemon=True).start()  # évite d'attendre à la 1re tournée
        yield
        arret.set()

    app = FastAPI(title="SmartDrain", lifespan=cycle_de_vie)
    app.state.ouvrir_session = ouvrir_session

    def lecture():
        with ouvrir_session() as s:
            yield s

    def role(jeton: str | None = Cookie(None, alias="smartdrain")) -> str | None:
        if not jeton:
            return None
        with ouvrir_session() as s:
            c = s.get(Connexion, hacher(jeton))
            return c.role if c and c.expire_le > time.time() else None

    def equipe(r: str | None = Depends(role)):
        """Agent ou gestionnaire."""
        if not r:
            raise HTTPException(401, "Connectez-vous pour effectuer cette action.")

    def gestionnaire(r: str | None = Depends(role)):
        equipe(r)
        if r != "gestionnaire":
            raise HTTPException(403, "Action réservée au gestionnaire.")

    def trouver(s: Session, point_id: int) -> Point:
        point = s.get(Point, point_id)
        if not point or not point.actif:
            raise HTTPException(404, "Panier introuvable.")
        return point

    def decrire(s: Session, p: Point, now: float) -> dict:
        derniere = next(iter(sv.dernieres_mesures(s, p, 1)), None)
        ouvertes = sv.alertes_ouvertes(s, p)
        vidange = sv.derniere_vidange(s, p)
        return {
            "id": p.id, "code": p.code, "nom": p.nom, "emplacement": p.emplacement,
            "lat": p.lat, "lon": p.lon, "seuil_dechets": p.seuil_dechets,
            "seuil_eau": p.seuil_eau, "intervalle_s": p.intervalle_s,
            "etat": sv.etat(p, derniere, ouvertes, now),
            "remplissage": derniere.remplissage if derniere else None,
            "eau": derniere.eau if derniere else None,
            "mesure_le": derniere.mesure_le if derniere else None,
            "muet": derniere is None or sv.est_muet(p, derniere, now),
            "dernier_contact_le": p.dernier_contact_le,
            "alertes": sorted(ouvertes),
            "vidange": vidange and {"statut": vidange.statut, "declaree_le": vidange.declaree_le},
        }

    # --- Capteurs -----------------------------------------------------------
    @app.post("/api/mesures")
    def recevoir(m: MesureEntree, x_cle_capteur: str = Header()):
        now = time.time()
        with verrou, ouvrir_session.begin() as s:
            point = s.scalar(select(Point).where(
                Point.cle_hash == hacher(x_cle_capteur), Point.actif.is_(True)))
            if not point:
                raise HTTPException(401, "Clé de capteur inconnue.")
            # Le capteur suit la fréquence réglée dans l'app grâce à cette réponse.
            reponse = {"ok": True, "doublon": False, "intervalle_s": point.intervalle_s}
            point.dernier_contact_le = now
            if m.mesure_id and s.scalar(select(Mesure.id).where(
                    Mesure.point_id == point.id, Mesure.mesure_id == m.mesure_id)):
                return reponse | {"doublon": True}
            valide = sv.mesure_valide(m.remplissage, m.eau)
            s.add(Mesure(point_id=point.id, mesure_id=m.mesure_id, valide=valide,
                         remplissage=m.remplissage, eau=m.eau,
                         mesure_le=now - m.age_s, recu_le=now))
            if valide:
                sv.evaluer_mesures(s, point, now)
            return reponse | {"valide": valide}

    # --- Consultation -------------------------------------------------------
    @app.get("/api/points")
    def lister_points(s: Session = Depends(lecture)):
        now = time.time()
        points = s.scalars(select(Point).where(Point.actif.is_(True)).order_by(Point.nom))
        return {"maintenant": now, "points": [decrire(s, p, now) for p in points]}

    @app.get("/api/alertes")
    def lister_alertes(statut: str = Query("ouvertes", pattern="^(ouvertes|resolues)$"),
                       s: Session = Depends(lecture)):
        ouverte = Alerte.resolue_le.is_(None)
        requete = select(Alerte).options(joinedload(Alerte.point))
        if statut == "ouvertes":
            requete = requete.where(ouverte).order_by(Alerte.ouverte_le.desc())
        else:
            requete = requete.where(~ouverte).order_by(Alerte.resolue_le.desc()).limit(100)
        total = s.scalar(select(func.count()).select_from(Alerte).where(ouverte))
        resolues = s.scalar(select(func.count()).select_from(Alerte).where(~ouverte))
        return {
            "maintenant": time.time(), "nb_ouvertes": total, "nb_resolues": resolues,
            "alertes": [{
                "id": a.id, "type": a.type, "ouverte_le": a.ouverte_le,
                "resolue_le": a.resolue_le, "motif": a.motif,
                "point_id": a.point_id, "code": a.point.code, "nom": a.point.nom,
            } for a in s.scalars(requete)],
        }

    # --- Actions du gestionnaire --------------------------------------------
    @app.post("/api/connexion")
    def se_connecter(c: ConnexionEntree, requete: Request, reponse: Response):
        r = next((r for r, mdp in mots_de_passe.items()
                  if hmac.compare_digest(c.mot_de_passe.encode(), mdp.encode())), None)
        if not r:
            time.sleep(0.5)  # ralentit les essais répétés
            raise HTTPException(401, "Mot de passe incorrect.")
        jeton = secrets.token_urlsafe(32)
        # L'agent reste connecté 30 jours : il peut être sans réseau au mauvais moment.
        duree = 30 * 86400 if r == "agent" else 12 * 3600
        now = time.time()
        with verrou, ouvrir_session.begin() as s:
            s.execute(delete(Connexion).where(Connexion.expire_le <= now))
            s.add(Connexion(jeton_hash=hacher(jeton), role=r, expire_le=now + duree))
        reponse.set_cookie("smartdrain", jeton, httponly=True, samesite="strict",
                           secure=requete.url.scheme == "https", max_age=duree)
        return {"connecte": True, "role": r}

    @app.get("/api/connexion")
    def suis_je_connecte(r: str | None = Depends(role)):
        return {"connecte": r is not None, "role": r}

    @app.delete("/api/connexion")
    def se_deconnecter(reponse: Response, jeton: str | None = Cookie(None, alias="smartdrain")):
        if jeton:
            with verrou, ouvrir_session.begin() as s:
                s.execute(delete(Connexion).where(Connexion.jeton_hash == hacher(jeton)))
        reponse.delete_cookie("smartdrain")
        return {"connecte": False}

    @app.post("/api/points", status_code=201, dependencies=[Depends(gestionnaire)])
    def ajouter(p: PointEntree):
        now, cle = time.time(), nouvelle_cle()
        with verrou, ouvrir_session.begin() as s:
            numero = (s.scalar(select(func.max(Point.id))) or 0) + 1
            point = Point(**p.model_dump(), code=f"OUA-{numero:03d}",
                          cle_hash=hacher(cle), cree_le=now)
            s.add(point)
            s.flush()
            # La clé n'est montrée qu'ici : la base n'en garde que l'empreinte.
            return {"point": decrire(s, point, now), "cle": cle}

    @app.put("/api/points/{point_id}", dependencies=[Depends(gestionnaire)])
    def modifier(point_id: int, p: PointEntree):
        now = time.time()
        with verrou, ouvrir_session.begin() as s:
            point = trouver(s, point_id)
            for champ, valeur in p.model_dump().items():
                setattr(point, champ, valeur)
            sv.evaluer_mesures(s, point, now, avec_marge=False)
            return decrire(s, point, now)

    @app.delete("/api/points/{point_id}", status_code=204, dependencies=[Depends(gestionnaire)])
    def retirer(point_id: int):
        with verrou, ouvrir_session.begin() as s:
            point = trouver(s, point_id)
            point.actif = False  # l'historique est conservé
            for alerte in sv.alertes_ouvertes(s, point).values():
                alerte.resolue_le, alerte.motif = time.time(), "Panier retiré"

    @app.post("/api/points/{point_id}/cle", dependencies=[Depends(gestionnaire)])
    def renouveler_cle(point_id: int):
        cle = nouvelle_cle()
        with verrou, ouvrir_session.begin() as s:
            trouver(s, point_id).cle_hash = hacher(cle)
        return {"cle": cle}

    @app.post("/api/points/{point_id}/vidange", dependencies=[Depends(equipe)])
    def declarer_vidange(point_id: int, v: VidangeEntree):
        now = time.time()
        with verrou, ouvrir_session.begin() as s:
            point = trouver(s, point_id)
            derniere = sv.derniere_vidange(s, point)
            deja = v.action_id and s.scalar(select(Vidange.id).where(
                Vidange.point_id == point.id, Vidange.action_id == v.action_id))
            declaree_le = now - v.age_s
            depassee = derniere and (derniere.statut == "en_attente"
                                     or derniere.declaree_le >= declaree_le)
            if not deja and not depassee:
                avant = s.scalars(
                    select(Mesure).where(Mesure.point_id == point.id, Mesure.valide.is_(True),
                                         Mesure.mesure_le <= declaree_le)
                    .order_by(Mesure.mesure_le.desc(), Mesure.id.desc()).limit(1)).first()
                s.add(Vidange(point_id=point.id, action_id=v.action_id, declaree_le=declaree_le,
                              remplissage_avant=avant and avant.remplissage,
                              eau_avant=avant and avant.eau))
                if v.age_s:  # le capteur a pu mesurer entre-temps
                    sv.evaluer_mesures(s, point, now)
                s.flush()
            return decrire(s, point, now)

    # --- Tournée ------------------------------------------------------------
    def lire_depot(s: Session) -> dict:
        d = s.get(Depot, 1)
        lat, lon = (d.lat, d.lon) if d else DEPOT_PROVISOIRE
        return {"lat": lat, "lon": lon, "defini": d is not None}

    def tournee_active(s: Session) -> Tournee | None:
        return s.scalar(select(Tournee).where(Tournee.terminee_le.is_(None)))

    def points_decrits(s: Session, now: float) -> dict[int, dict]:
        actifs = s.scalars(select(Point).where(Point.actif.is_(True)))
        return {p.id: decrire(s, p, now) for p in actifs}

    def proposer(points: dict[int, dict], depot: dict) -> dict:
        """Prépare le plan. Un panier déjà déclaré vidé n'est pas proposé."""
        a_visiter = sorted(
            (p for p in points.values()
             if not (p["vidange"] and p["vidange"]["statut"] == "en_attente")),
            key=lambda p: -(p["remplissage"] or 0))
        urgents = [p for p in a_visiter if p["etat"] == "vider"]
        # Seulement les paniers bien remplis : une eau haute ne se règle pas en vidant.
        autres = [p for p in a_visiter if p["etat"] == "surveiller"
                  and p["remplissage"] >= p["seuil_dechets"] - 20]
        plan = tr.planifier(rues(), (depot["lat"], depot["lon"]),
                            *([(p["id"], (p["lat"], p["lon"])) for p in g] for g in (urgents, autres)))
        return plan | {"depot": depot}

    def presenter(plan: dict, points: dict[int, dict], active: Tournee | None, now: float) -> dict:
        arrets = []
        for ordre, (point_id, troncon) in enumerate(plan["arrets"], 1):
            p = points.get(point_id)
            v = p and p["vidange"]
            statut = "a_faire"
            if p is None:
                statut = "retire"
            elif active and v and v["declaree_le"] >= active.demarree_le:
                statut = "a_refaire" if v["statut"] == "infirmee" else "fait"
            arrets.append({"ordre": ordre, "point_id": point_id, "troncon_m": troncon,
                           "statut": statut, "point": p})
        prevus = {i for i, _ in plan["arrets"]}
        return {
            **{k: v for k, v in plan.items() if k != "arrets"},
            "maintenant": now, "arrets": arrets,
            "demarree_le": active.demarree_le if active else None,
            "hors_tournee": sum(p["etat"] == "vider" and i not in prevus for i, p in points.items())
            if active else 0,
        }

    @app.get("/api/tournee")
    def voir_tournee(s: Session = Depends(lecture)):
        now = time.time()
        active, points = tournee_active(s), points_decrits(s, now)
        return presenter(active.plan if active else proposer(points, lire_depot(s)), points, active, now)

    @app.post("/api/tournee", status_code=201, dependencies=[Depends(gestionnaire)])
    def demarrer_tournee():
        # Premier calcul hors verrou : les trajets sont ensuite en mémoire, et les
        # capteurs ne sont pas bloqués pendant ce temps.
        now = time.time()
        with ouvrir_session() as s:
            proposer(points_decrits(s, now), lire_depot(s))
        with verrou, ouvrir_session.begin() as s:
            if tournee_active(s):
                raise HTTPException(409, "Une tournée est déjà en cours.")
            points = points_decrits(s, now)
            plan = proposer(points, lire_depot(s))
            if not plan["arrets"]:
                raise HTTPException(409, "Aucun panier à vider pour le moment.")
            active = Tournee(demarree_le=now, plan=plan)
            s.add(active)
            return presenter(plan, points, active, now)

    @app.delete("/api/tournee", status_code=204, dependencies=[Depends(gestionnaire)])
    def terminer_tournee():
        with verrou, ouvrir_session.begin() as s:
            if active := tournee_active(s):
                active.terminee_le = time.time()

    @app.put("/api/depot", dependencies=[Depends(gestionnaire)])
    def placer_depot(d: DepotEntree):
        with verrou, ouvrir_session.begin() as s:
            s.merge(Depot(id=1, lat=d.lat, lon=d.lon))
            s.flush()
            return lire_depot(s)

    # --- Frontend -----------------------------------------------------------
    @app.get("/{chemin:path}", include_in_schema=False)
    def frontend(chemin: str):
        if chemin == "api" or chemin.startswith("api/"):
            raise HTTPException(404, "Adresse inconnue.")
        base = dist.resolve()
        fichier = (base / chemin).resolve()
        if fichier.is_file() and fichier.is_relative_to(base):
            return FileResponse(fichier)
        if not (base / "index.html").is_file():
            raise HTTPException(503, "Frontend non compilé : lancez « npm run build » dans frontend/.")
        return FileResponse(base / "index.html", headers={"Cache-Control": "no-cache"})

    return app
