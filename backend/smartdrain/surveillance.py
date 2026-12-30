"""Règles d'alerte de SmartDrain. Aucune dépendance au web : tout est testable seul."""
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from .modeles import Alerte, Mesure, Point, Vidange

ENVOIS_MANQUES = 3        # au-delà, le capteur est déclaré muet
MESURES_CONCORDANTES = 2  # une mesure isolée ne suffit pas à ouvrir une alerte
MARGE_DECHETS = 10        # points de % sous le seuil avant de refermer
MARGE_EAU = 0.9           # fraction du seuil d'eau sous laquelle on referme
EAU_MAX_CM = 500


def mesure_valide(remplissage, eau) -> bool:
    """Écarte les valeurs absentes ou physiquement impossibles."""
    return (
        remplissage is not None and eau is not None
        and math.isfinite(remplissage) and math.isfinite(eau)
        and 0 <= remplissage <= 100 and 0 <= eau <= EAU_MAX_CM
    )


def dernieres_mesures(s: Session, point: Point, n=MESURES_CONCORDANTES) -> list[Mesure]:
    """Les n dernières mesures valides, triées par date de mesure (pas de réception)."""
    return list(s.scalars(
        select(Mesure).where(Mesure.point_id == point.id, Mesure.valide.is_(True))
        .order_by(Mesure.mesure_le.desc(), Mesure.id.desc()).limit(n)
    ))


def alertes_ouvertes(s: Session, point: Point) -> dict[str, Alerte]:
    return {a.type: a for a in s.scalars(
        select(Alerte).where(Alerte.point_id == point.id, Alerte.resolue_le.is_(None))
    )}


def derniere_vidange(s: Session, point: Point) -> Vidange | None:
    return s.scalars(
        select(Vidange).where(Vidange.point_id == point.id)
        .order_by(Vidange.declaree_le.desc(), Vidange.id.desc()).limit(1)
    ).first()


def _ouvrir(s, point, ouvertes, type_, now):
    if type_ not in ouvertes:
        ouvertes[type_] = Alerte(point_id=point.id, type=type_, ouverte_le=now)
        s.add(ouvertes[type_])


def _resoudre(ouvertes, type_, now, motif):
    alerte = ouvertes.pop(type_, None)
    if alerte:
        alerte.resolue_le, alerte.motif = now, motif


def panier_vide(point: Point, vidange: Vidange, m: Mesure) -> bool:
    """La mesure montre-t-elle que le panier a réellement été vidé ?"""
    if m.remplissage >= point.seuil_dechets - MARGE_DECHETS:
        return False
    avant = vidange.remplissage_avant
    return avant is None or m.remplissage <= max(20, avant / 2)


def _vu_vide(s: Session, point: Point, vidange: Vidange) -> bool:
    """Une mesure prise après la vidange l'a-t-elle montrée ?

    On regarde toutes les mesures, pas seulement la dernière : une vidange faite
    hors ligne peut être envoyée des heures plus tard.
    """
    return any(panier_vide(point, vidange, m) for m in s.scalars(
        select(Mesure).where(Mesure.point_id == point.id, Mesure.valide.is_(True),
                             Mesure.mesure_le > vidange.declaree_le)))


def evaluer_mesures(s: Session, point: Point, now: float, avec_marge=True) -> None:
    """À appeler après chaque mesure, ou après un changement de seuil."""
    s.flush()
    mesures = dernieres_mesures(s, point)
    if not mesures:
        return
    ouvertes = alertes_ouvertes(s, point)

    vidange = derniere_vidange(s, point)
    if vidange and vidange.statut == "en_attente":
        apres = [m for m in mesures if m.mesure_le > vidange.declaree_le]
        if _vu_vide(s, point, vidange):
            vidange.statut, vidange.verifiee_le = "confirmee", now
            if panier_vide(point, vidange, mesures[0]):  # et pas déjà rempli de nouveau
                _resoudre(ouvertes, "panier", now, "Vidange confirmée par la mesure")
        elif len(apres) == MESURES_CONCORDANTES and not any(
            panier_vide(point, vidange, m) for m in apres
        ):
            # Déclaré vidé, mais toujours plein : l'alerte reste ouverte.
            vidange.statut, vidange.verifiee_le = "infirmee", now

    if len(mesures) == MESURES_CONCORDANTES:
        bas = point.seuil_dechets - (MARGE_DECHETS if avec_marge else 0)
        if all(m.remplissage >= point.seuil_dechets for m in mesures):
            _ouvrir(s, point, ouvertes, "panier", now)
        elif all(m.remplissage < bas for m in mesures):
            _resoudre(ouvertes, "panier", now, "Baisse du niveau constatée")

        bas = point.seuil_eau * (MARGE_EAU if avec_marge else 1)
        if all(m.eau >= point.seuil_eau for m in mesures):
            _ouvrir(s, point, ouvertes, "eau", now)
        elif all(m.eau < bas for m in mesures):
            _resoudre(ouvertes, "eau", now, "Retour sous le seuil")

    if not est_muet(point, mesures[0], now):
        _resoudre(ouvertes, "muet", now, "Le capteur répond de nouveau")
    s.flush()


def est_muet(point: Point, derniere: Mesure | None, now: float) -> bool:
    """Seule une mesure valide compte : un capteur couvert de boue est aussi « muet »."""
    reference = derniere.mesure_le if derniere else point.cree_le
    return now - reference > ENVOIS_MANQUES * point.intervalle_s


def verifier_silences(s: Session, now: float, demarrage: float) -> None:
    """Ouvre les alertes « capteur muet ». Appelé régulièrement en arrière-plan.

    Après un redémarrage du serveur, on laisse aux capteurs le temps de renvoyer
    une mesure, sinon tous seraient déclarés muets d'un coup.
    """
    for point in s.scalars(select(Point).where(Point.actif.is_(True))):
        if now - demarrage <= ENVOIS_MANQUES * point.intervalle_s:
            continue
        derniere = next(iter(dernieres_mesures(s, point, 1)), None)
        if est_muet(point, derniere, now):
            _ouvrir(s, point, alertes_ouvertes(s, point), "muet", now)
    s.flush()


def etat(point: Point, derniere: Mesure | None, ouvertes, now: float) -> str:
    """normal | surveiller | vider | muet.

    « À vider » l'emporte sur « muet » : un panier plein dont le capteur se tait
    reste un panier plein.
    """
    if "panier" in ouvertes:
        return "vider"
    if derniere is None or est_muet(point, derniere, now):
        return "muet"
    if ("eau" in ouvertes or derniere.remplissage >= point.seuil_dechets - 20
            or derniere.eau >= point.seuil_eau * 0.75):
        return "surveiller"
    return "normal"
