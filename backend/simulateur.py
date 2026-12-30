"""Simule des paniers : envoie les mêmes requêtes HTTP que l'ESP32.

    python simulateur.py --scenario normal|pluie|panne [--vitesse 2]

Quand « Panier vidé » est déclaré dans l'app, le panier simulé se vide réellement.
"""
import argparse
import json
import random
import time
import uuid
from pathlib import Path

import httpx

CLES = Path(__file__).parent / "data" / "cles_simulateur.json"
DEPART = [92, 87, 82, 74, 66, 62, 54, 41, 38, 24, 71, 35, 18, 58, 46, 12]


class Panier:
    def __init__(self, code, cle, remplissage):
        self.code, self.cle, self.remplissage = code, cle, remplissage
        self.rythme = random.uniform(0.15, 0.6)  # % gagné à chaque envoi
        self.pluie = 0.0
        self.attente = []  # mesures gardées pendant une coupure réseau
        self.panne = None  # None | "silence" | "boue"

    def avancer(self, scenario, vitesse):
        facteur = vitesse * (2.5 if scenario == "pluie" else 1)
        self.remplissage = min(100, self.remplissage + self.rythme * facteur)
        if scenario == "pluie":
            self.pluie = min(35, self.pluie + random.uniform(0.5, 1.5) * vitesse)
        # Un panier plein freine l'écoulement : l'eau monte avec les déchets.
        eau = 5 + self.remplissage * 0.2 + self.pluie + random.uniform(-1, 1)
        mesure = {"remplissage": round(self.remplissage, 1), "eau": round(eau, 1)}
        if self.panne == "boue":
            mesure = {"remplissage": -20, "eau": 999}
        if self.panne != "silence":
            self.attente.append((time.time(), mesure | {"mesure_id": uuid.uuid4().hex}))
            del self.attente[:-500]

    def envoyer(self, client):
        while self.attente:
            prise_le, mesure = self.attente[0]
            r = client.post("/api/mesures", headers={"X-Cle-Capteur": self.cle},
                            json=mesure | {"age_s": max(0, time.time() - prise_le)})
            if r.status_code == 401:
                self.attente.clear()  # panier retiré ou clé renouvelée
                return
            r.raise_for_status()
            self.attente.pop(0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--scenario", choices=["normal", "pluie", "panne"], default="normal")
    p.add_argument("--vitesse", type=float, default=1, help="accélère le remplissage")
    p.add_argument("--intervalle", type=float, default=10, help="secondes entre deux envois")
    a = p.parse_args()

    cles = json.loads(CLES.read_text())
    paniers = [Panier(code, cle, DEPART[i % len(DEPART)])
               for i, (code, cle) in enumerate(cles.items())]
    if a.scenario == "panne":
        paniers[6].panne = paniers[7].panne = "silence"
        paniers[8].panne = "boue"

    print(f"Simulation « {a.scenario} » : {len(paniers)} paniers vers {a.url}", flush=True)
    coupure, premier = False, True
    with httpx.Client(base_url=a.url, timeout=5) as client:
        for _ in range(60):  # le serveur peut encore être en train de démarrer
            try:
                client.get("/api/points")
                break
            except httpx.HTTPError:
                time.sleep(0.5)
        while True:
            debut = time.time()
            try:
                etats = {x["code"]: x for x in client.get("/api/points").raise_for_status().json()["points"]}
                if premier:  # reprend les niveaux déjà enregistrés
                    for x in paniers:
                        connu = etats.get(x.code, {}).get("remplissage")
                        x.remplissage = connu if connu is not None else x.remplissage
                    premier = False
                for x in paniers:
                    vidange = etats.get(x.code, {}).get("vidange")
                    if vidange and vidange["statut"] == "en_attente":
                        x.remplissage = random.uniform(2, 8)
            except httpx.HTTPError:
                pass  # même coupure que l'envoi ci-dessous
            for x in paniers:
                x.avancer(a.scenario, a.vitesse)
            try:
                for x in paniers:
                    x.envoyer(client)
                if coupure:
                    print("Connexion rétablie, mesures en attente envoyées.", flush=True)
                coupure = False
            except httpx.HTTPError as e:
                if not coupure:
                    print(f"Serveur injoignable ({type(e).__name__}), mesures gardées.", flush=True)
                coupure = True
            time.sleep(max(0, a.intervalle - (time.time() - debut)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
