"""Télécharge les rues de Ouagadougou depuis OpenStreetMap et en fait un graphe.

À relancer seulement pour mettre les rues à jour ou changer de zone :
    python outils/telecharger_rues.py
Données © les contributeurs d'OpenStreetMap, licence ODbL.
"""
import gzip
import json
from pathlib import Path

import httpx

ZONE = (12.31, -1.60, 12.43, -1.44)  # sud, ouest, nord, est
SORTIE = Path(__file__).resolve().parents[1] / "donnees" / "rues.json.gz"
SERVEURS = ["https://overpass-api.de/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"]
TYPES = ("motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|"
         "service|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link")
REQUETE = f"""[out:json][timeout:90];
way["highway"~"^({TYPES})$"]["access"!~"^(private|no)$"]{ZONE};
out body; >; out skel qt;"""


def telecharger():
    for url in SERVEURS:
        try:
            r = httpx.post(url, data={"data": REQUETE}, timeout=100,
                           headers={"User-Agent": "smartdrain-prototype/0.1"})
            r.raise_for_status()
            return r.json()["elements"]
        except (httpx.HTTPError, ValueError) as e:
            print(f"{url} : {type(e).__name__} {e}")
    raise SystemExit("Aucun serveur Overpass disponible, réessayez plus tard.")


def composante_principale(arcs, n):
    """Garde les nœuds d'où l'on peut aller partout et revenir (sens uniques compris)."""
    sortants, entrants = [[] for _ in range(n)], [[] for _ in range(n)]
    for a, b in arcs:
        sortants[a].append(b)
        entrants[b].append(a)

    def atteints(depart, voisins):
        vus, pile = {depart}, [depart]
        while pile:
            for v in voisins[pile.pop()]:
                if v not in vus:
                    vus.add(v)
                    pile.append(v)
        return vus

    # Un nœud très connecté a toutes les chances d'être dans la grande composante.
    essais = sorted(range(n), key=lambda i: -len(sortants[i]))[:5]
    return max((atteints(d, sortants) & atteints(d, entrants) for d in essais), key=len)


def main():
    elements = telecharger()
    coords = {e["id"]: (e["lat"], e["lon"]) for e in elements if e["type"] == "node"}
    index, arcs = {}, set()
    for voie in (e for e in elements if e["type"] == "way"):
        t = voie.get("tags", {})
        sens = t.get("oneway", "yes" if t.get("junction") == "roundabout" else "no")
        ids = [index.setdefault(i, len(index)) for i in voie["nodes"] if i in coords]
        for a, b in zip(ids, ids[1:]):
            if a != b:
                if sens != "-1":
                    arcs.add((a, b))
                if sens not in ("yes", "true", "1"):
                    arcs.add((b, a))
    garde = composante_principale(arcs, len(index))
    nouveau, noeuds = {}, []
    for osm, i in index.items():
        if i in garde:
            nouveau[i] = len(noeuds)
            noeuds.append([round(c, 6) for c in coords[osm]])
    arcs = sorted((nouveau[a], nouveau[b]) for a, b in arcs if a in garde and b in garde)
    SORTIE.parent.mkdir(exist_ok=True)
    with gzip.open(SORTIE, "wt") as f:
        json.dump({"source": "© contributeurs OpenStreetMap (ODbL)", "noeuds": noeuds,
                   "arcs": arcs}, f, separators=(",", ":"))
    print(f"{len(noeuds)} nœuds sur {len(index)}, {len(arcs)} arcs, "
          f"{SORTIE.stat().st_size / 1e6:.1f} Mo -> {SORTIE}")


if __name__ == "__main__":
    main()
