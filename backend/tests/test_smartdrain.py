import pytest
from fastapi.testclient import TestClient

from smartdrain import app as module_app
from smartdrain import surveillance as sv
from smartdrain.tournee import Reseau

MDP, MDP_AGENT = "secret-de-test", "secret-agent"
PANIER = {"nom": "Test", "lat": 12.37, "lon": -1.52, "intervalle_s": 60}


class Banc:
    """Pilote l'API avec une horloge contrôlée."""

    def __init__(self, tmp_path, monkeypatch):
        self.t = 1_000_000.0
        monkeypatch.setattr(module_app.time, "time", lambda: self.t)
        monkeypatch.setattr(module_app.time, "sleep", lambda _: None)
        (tmp_path / "dist").mkdir()
        (tmp_path / "dist" / "index.html").write_text("accueil")
        (tmp_path / "secret.txt").write_text("secret")
        self.demarrage = self.t
        self.app = module_app.creer_app(f"sqlite:///{tmp_path}/t.db", MDP, MDP_AGENT, tmp_path / "dist",
                                        False, Reseau([], []))
        self.c = TestClient(self.app)
        self.c.post("/api/connexion", json={"mot_de_passe": MDP}).raise_for_status()
        r = self.c.post("/api/points", json=PANIER)
        assert r.status_code == 201
        self.id, self.cle = r.json()["point"]["id"], r.json()["cle"]

    def mesurer(self, remplissage, eau=10, avance=60, **extra):
        self.t += avance
        r = self.c.post("/api/mesures", headers={"X-Cle-Capteur": self.cle},
                        json={"remplissage": remplissage, "eau": eau, **extra})
        assert r.status_code == 200, r.text
        return r.json()

    def silences(self):
        with self.app.state.ouvrir_session.begin() as s:
            sv.verifier_silences(s, self.t, self.demarrage)

    def vider(self, **extra):
        self.t += 1
        return self.c.post(f"/api/points/{self.id}/vidange", json=extra).json()

    @property
    def point(self):
        return self.c.get("/api/points").json()["points"][0]

    def alertes(self, statut="ouvertes"):
        return self.c.get("/api/alertes", params={"statut": statut}).json()["alertes"]


@pytest.fixture
def b(tmp_path, monkeypatch):
    return Banc(tmp_path, monkeypatch)


def test_alerte_apres_deux_mesures_et_sans_repetition(b):
    b.mesurer(90)
    assert b.alertes() == [] and b.point["etat"] == "surveiller"
    for _ in range(5):
        b.mesurer(90)
    assert [a["type"] for a in b.alertes()] == ["panier"]
    assert b.point["etat"] == "vider"


def test_pic_isole_ignore(b):
    for v in (40, 95, 41, 96, 42):
        b.mesurer(v)
    assert b.alertes() == []


def test_oscillation_autour_du_seuil_garde_une_seule_alerte(b):
    for v in (81, 81, 79, 79, 81, 81, 75, 75):
        b.mesurer(v)
    assert len(b.alertes()) == 1 and b.alertes("resolues") == []


def test_vidange_confirmee_par_la_mesure(b):
    b.mesurer(90); b.mesurer(90)
    assert b.vider()["vidange"]["statut"] == "en_attente"
    assert len(b.alertes()) == 1, "la déclaration seule ne ferme pas l'alerte"
    b.mesurer(5)
    assert b.alertes() == [] and b.point["etat"] == "normal"
    assert b.point["vidange"]["statut"] == "confirmee"


def test_fausse_vidange_laisse_l_alerte_ouverte(b):
    b.mesurer(90); b.mesurer(90); b.vider()
    b.mesurer(90); b.mesurer(91)
    assert b.point["vidange"]["statut"] == "infirmee"
    assert len(b.alertes()) == 1 and b.point["etat"] == "vider"


def test_mesure_anterieure_a_la_vidange_ne_confirme_rien(b):
    b.mesurer(90); b.mesurer(90); b.vider()
    b.mesurer(5, avance=10, age_s=500)
    assert b.point["vidange"]["statut"] == "en_attente" and len(b.alertes()) == 1


def test_vidange_oubliee_dans_l_app(b):
    b.mesurer(90); b.mesurer(90); b.mesurer(5); b.mesurer(6)
    assert b.alertes() == []
    assert b.alertes("resolues")[0]["motif"] == "Baisse du niveau constatée"


def test_double_declaration(b):
    b.mesurer(90); b.mesurer(90)
    premier = b.vider(action_id="a")
    assert b.vider(action_id="a") == premier
    b.mesurer(5)
    b.vider(action_id="a")  # renvoi tardif après une coupure réseau
    assert b.point["vidange"]["statut"] == "confirmee"


def test_niveau_d_eau(b):
    b.mesurer(10, 45); b.mesurer(10, 45)
    assert [a["type"] for a in b.alertes()] == ["eau"] and b.point["etat"] == "surveiller"
    b.mesurer(10, 38); b.mesurer(10, 38)
    assert len(b.alertes()) == 1
    b.mesurer(10, 20); b.mesurer(10, 20)
    assert b.alertes() == []


def test_capteur_muet_puis_retour(b):
    b.mesurer(30)
    b.t += 180; b.silences()
    assert b.alertes() == []
    b.t += 1; b.silences(); b.silences()
    assert [a["type"] for a in b.alertes()] == ["muet"] and b.point["etat"] == "muet"
    b.mesurer(30)
    assert b.alertes() == [] and b.point["etat"] == "normal"


def test_capteur_encrasse_devient_muet(b):
    b.mesurer(30)
    for valeurs in ((-5, 10), (150, 10), (None, 10), (30, 9999)):
        assert b.mesurer(*valeurs)["valide"] is False
    b.silences()
    assert [a["type"] for a in b.alertes()] == ["muet"]
    assert b.point["remplissage"] == 30


def test_nan_traite_comme_invalide(b):
    r = b.c.post("/api/mesures", content='{"remplissage": NaN, "eau": 3}',
                 headers={"X-Cle-Capteur": b.cle, "Content-Type": "application/json"})
    assert r.status_code == 200 and r.json()["valide"] is False
    assert b.c.get("/api/points").status_code == 200


def test_jamais_de_mesure(b):
    b.t += 181; b.silences()
    assert [a["type"] for a in b.alertes()] == ["muet"]


def test_panier_plein_puis_capteur_muet_reste_a_vider(b):
    b.mesurer(90); b.mesurer(90)
    b.t += 1000; b.silences()
    assert {a["type"] for a in b.alertes()} == {"panier", "muet"}
    assert b.point["etat"] == "vider" and b.point["muet"]


def test_redemarrage_ne_declenche_pas_tout(b):
    b.mesurer(30)
    b.t += 5000
    b.demarrage = b.t
    b.silences()
    assert b.alertes() == []


def test_doublons_et_mesures_en_retard(b):
    b.mesurer(90, mesure_id="x")
    assert b.mesurer(90, mesure_id="x")["doublon"] is True
    assert b.alertes() == [], "un renvoi ne compte pas comme deuxième mesure"
    b.mesurer(30, mesure_id="y")
    b.mesurer(95, mesure_id="z", age_s=1000)  # ancienne mesure envoyée après coupure
    assert b.point["remplissage"] == 30


def test_changement_de_seuil(b):
    b.mesurer(70); b.mesurer(70)
    b.c.put(f"/api/points/{b.id}", json=PANIER | {"seuil_dechets": 60}).raise_for_status()
    assert len(b.alertes()) == 1
    b.c.put(f"/api/points/{b.id}", json=PANIER | {"seuil_dechets": 75}).raise_for_status()
    assert b.alertes() == []


def test_cles(b):
    def essai(cle):
        return b.c.post("/api/mesures", headers={"X-Cle-Capteur": cle},
                        json={"remplissage": 1, "eau": 1}).status_code
    assert essai("fausse") == 401
    nouvelle = b.c.post(f"/api/points/{b.id}/cle").json()["cle"]
    assert essai(b.cle) == 401 and essai(nouvelle) == 200
    assert b.c.delete(f"/api/points/{b.id}").status_code == 204
    assert essai(nouvelle) == 401


def test_retrait_ferme_les_alertes(b):
    b.mesurer(90); b.mesurer(90)
    b.c.delete(f"/api/points/{b.id}")
    assert b.alertes() == [] and b.alertes("resolues")[0]["motif"] == "Panier retiré"


def test_gestion_protegee(b):
    anonyme = TestClient(b.app)
    assert anonyme.post("/api/connexion", json={"mot_de_passe": "é"}).status_code == 401
    url = f"/api/points/{b.id}"
    codes = [anonyme.post("/api/points", json=PANIER), anonyme.put(url, json=PANIER),
             anonyme.delete(url), anonyme.post(url + "/cle"), anonyme.post(url + "/vidange", json={})]
    assert [r.status_code for r in codes] == [401] * 5
    assert anonyme.get("/api/points").status_code == 200
    assert "cle" not in str(anonyme.get("/api/points").json())
    b.c.delete("/api/connexion")
    assert b.c.delete(url).status_code == 401


def test_vidange_envoyee_en_retard(b):
    """Vidé hors ligne : le capteur a déjà mesuré la baisse quand l'action arrive."""
    b.mesurer(90); b.mesurer(90)
    b.mesurer(5, avance=600)
    assert len(b.alertes()) == 1
    b.vider(action_id="tard", age_s=300)
    v = b.point["vidange"]
    assert v["statut"] == "confirmee" and v["declaree_le"] == b.t - 300
    assert b.alertes() == []


def test_vidange_en_retard_panier_deja_rempli_de_nouveau(b):
    b.mesurer(90); b.mesurer(90); b.mesurer(5); b.mesurer(50); b.mesurer(85); b.mesurer(86)
    b.vider(age_s=200)  # juste avant la mesure à 5 %
    assert b.point["vidange"]["statut"] == "confirmee"
    assert len(b.alertes()) == 1 and b.point["etat"] == "vider"


def test_vidange_plus_ancienne_que_la_derniere_ignoree(b):
    b.mesurer(90); b.mesurer(90); b.vider(action_id="a"); b.mesurer(5)
    avant = b.point["vidange"]
    b.vider(action_id="b", age_s=500)
    assert b.point["vidange"] == avant


def test_profil_agent(b):
    b.mesurer(90); b.mesurer(90)
    agent = TestClient(b.app)
    assert agent.post("/api/connexion", json={"mot_de_passe": MDP_AGENT}).json()["role"] == "agent"
    assert agent.get("/api/connexion").json() == {"connecte": True, "role": "agent"}
    assert agent.post(f"/api/points/{b.id}/vidange", json={}).status_code == 200
    refus = [agent.post("/api/tournee"), agent.delete("/api/tournee"), agent.post("/api/points", json=PANIER),
             agent.delete(f"/api/points/{b.id}"), agent.put("/api/depot", json={"lat": 1, "lon": 1})]
    assert [r.status_code for r in refus] == [403] * 5
    b.t += 31 * 86400
    assert agent.get("/api/connexion").json()["connecte"] is False


def test_session_conservee_apres_redemarrage(b, tmp_path):
    relance = module_app.creer_app(f"sqlite:///{tmp_path}/t.db", MDP, MDP_AGENT, tmp_path / "dist",
                                   False, Reseau([], []))
    c = TestClient(relance, cookies=b.c.cookies)
    assert c.get("/api/connexion").json()["role"] == "gestionnaire"


def test_saisie_invalide(b):
    for faux in ({"nom": "  "}, {"lat": 200}, {"seuil_dechets": 150}):
        assert b.c.post("/api/points", json=PANIER | faux).status_code == 422


def test_frontend_et_chemins(b):
    assert b.c.get("/alertes").text == "accueil"
    assert b.c.get("/api/inconnu").status_code == 404
    assert "secret" not in b.c.get("/%2e%2e/secret.txt").text
