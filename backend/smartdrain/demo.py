"""Crée les paniers de démonstration et les clés du simulateur.

Les positions sont approximatives : elles servent à la démo, pas à une étude de terrain.
"""
import json
import os
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .app import DONNEES, hacher, nouvelle_cle
from .modeles import Point, creer_moteur

CLES = DONNEES / "cles_simulateur.json"
INTERVALLE_S = 10

PANIERS = [
    ("Av. Kwamé N'Krumah — Nord", "Secteur 4 · Regard nord", 12.3672, -1.5190, 80, 40),
    ("Rood-Wooko — Entrée Est", "Grand Marché · Caniveau est", 12.3702, -1.5247, 80, 35),
    ("Canal Mogho Naaba — Pont", "Exutoire pont", 12.3610, -1.5312, 80, 40),
    ("Av. Charles de Gaulle — Zogona", "Zogona · Carrefour", 12.3745, -1.5020, 80, 35),
    ("Bd Thomas Sankara — Paspanga", "Paspanga · Voie nord", 12.3795, -1.5165, 75, 35),
    ("Rue de la Cathédrale — Sud", "Angle sud", 12.3645, -1.5262, 80, 40),
    ("Av. de l'Indépendance — Ouest", "Tronçon ouest", 12.3690, -1.5170, 80, 40),
    ("Secteur 5 — Carrefour Est", "Carrefour est", 12.3585, -1.5235, 85, 45),
    ("Koulouba — Place de la Nation", "Koulouba · Esplanade", 12.3665, -1.5140, 80, 40),
    ("Secteur 1 — Rue du Commerce", "Galerie marchande", 12.3718, -1.5290, 80, 40),
    ("Gounghin — Marché", "Gounghin · Entrée marché", 12.3650, -1.5450, 80, 40),
    ("Dapoya — Rue principale", "Dapoya · Caniveau sud", 12.3790, -1.5275, 80, 35),
    ("Larlé — Carrefour", "Larlé · Angle nord", 12.3780, -1.5400, 80, 40),
    ("Bilbalogho — École", "Bilbalogho · Devant l'école", 12.3625, -1.5345, 75, 35),
    ("Samandin — Gare", "Samandin · Sortie gare", 12.3560, -1.5320, 80, 40),
    ("Zone du Bois — Entrée", "Zone du Bois · Voie est", 12.3760, -1.4960, 80, 45),
]


def main():
    DONNEES.mkdir(parents=True, exist_ok=True)
    url = os.environ.get("SMARTDRAIN_DB", f"sqlite:///{DONNEES / 'demo.db'}")
    with Session(creer_moteur(url)) as s, s.begin():
        if s.scalar(select(func.count()).select_from(Point)):
            if not CLES.exists():
                raise SystemExit(f"La base contient déjà des paniers, mais {CLES} est absent.")
            return
        cles = {}
        for i, (nom, lieu, lat, lon, dechets, eau) in enumerate(PANIERS, 1):
            code, cle = f"OUA-{i:03d}", nouvelle_cle()
            cles[code] = cle
            s.add(Point(code=code, nom=nom, emplacement=lieu, lat=lat, lon=lon,
                        seuil_dechets=dechets, seuil_eau=eau, intervalle_s=INTERVALLE_S,
                        cle_hash=hacher(cle), cree_le=time.time()))
        CLES.touch(mode=0o600)
        CLES.write_text(json.dumps(cles, indent=2))
    print(f"{len(PANIERS)} paniers de démonstration créés.")


if __name__ == "__main__":
    main()
