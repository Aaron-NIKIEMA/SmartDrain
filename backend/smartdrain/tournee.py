"""Calcul de la tournée de vidange. Aucune dépendance au web ni à la base.

1. Dijkstra donne les distances par les rues entre le dépôt et les paniers.
2. « Plus proche voisin » construit un premier ordre.
3. 2-opt l'améliore en inversant des portions du trajet.
Les paniers à vider passent toujours avant les paniers à surveiller.
"""
import gzip
import heapq
import json
import math
import threading
from pathlib import Path

RUES = Path(__file__).resolve().parents[1] / "donnees" / "rues.json.gz"
ECART_MAX_M = 500      # au-delà, le point est trop loin d'une rue connue
DETOUR_MAX_M = 1500    # détour accepté pour ajouter un panier « à surveiller »


def distance_directe(a, b) -> float:
    """Distance à vol d'oiseau en mètres (haversine)."""
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


class Reseau:
    """Graphe orienté des rues : les sens uniques sont respectés."""

    def __init__(self, noeuds, arcs):
        self.noeuds = [tuple(n) for n in noeuds]
        self.voisins = [[] for _ in self.noeuds]
        for a, b in arcs:
            self.voisins[a].append((b, distance_directe(self.noeuds[a], self.noeuds[b])))
        self._proches, self._trajets = {}, {}
        self._verrou = threading.Lock()

    @classmethod
    def charger(cls, fichier=RUES):
        if not Path(fichier).exists():
            return cls([], [])  # sans les rues, on calcule à vol d'oiseau
        with gzip.open(fichier, "rt") as f:
            d = json.load(f)
        return cls(d["noeuds"], d["arcs"])

    def noeud_proche(self, position):
        """Le carrefour ou point de rue le plus proche, ou None s'il est trop loin."""
        if position not in self._proches:
            lat, lon = position
            k = math.cos(math.radians(lat))
            i = min(range(len(self.noeuds)), default=None, key=lambda i: (
                (self.noeuds[i][0] - lat) ** 2 + ((self.noeuds[i][1] - lon) * k) ** 2))
            if i is not None and distance_directe(position, self.noeuds[i]) > ECART_MAX_M:
                i = None
            self._proches[position] = i
        return self._proches[position]

    def dijkstra(self, depart: int, arrivees) -> dict:
        """Plus courts chemins de `depart` vers chaque arrivée : {noeud: (mètres, chemin)}."""
        restantes = set(arrivees)
        distance, precedent, fixes = {depart: 0.0}, {}, set()
        file = [(0.0, depart)]
        while file and restantes:
            d, n = heapq.heappop(file)
            if n in fixes:
                continue
            fixes.add(n)
            restantes.discard(n)
            for v, longueur in self.voisins[n]:
                if d + longueur < distance.get(v, math.inf):
                    distance[v] = d + longueur
                    precedent[v] = n
                    heapq.heappush(file, (d + longueur, v))
        resultat = {}
        for a in arrivees:
            if a in fixes:
                chemin = [a]
                while chemin[-1] != depart:
                    chemin.append(precedent[chemin[-1]])
                resultat[a] = (distance[a], chemin[::-1])
        return resultat

    def matrice(self, positions):
        """distances[i][j] en mètres et traces[i][j] en liste de positions."""
        with self._verrou:
            if len(self._trajets) > 20000 or len(self._proches) > 5000:
                self._trajets.clear()
                self._proches.clear()
            noeuds = [self.noeud_proche(p) for p in positions]
            utiles = {n for n in noeuds if n is not None}
            for depart in utiles:
                manquants = [n for n in utiles if (depart, n) not in self._trajets]
                if manquants:
                    trouves = self.dijkstra(depart, manquants)
                    for n in manquants:
                        self._trajets[depart, n] = trouves.get(n)
            distances, traces, direct = [], [], False
            for i, a in enumerate(positions):
                ligne, ligne_t = [], []
                for j, b in enumerate(positions):
                    trajet = self._trajets.get((noeuds[i], noeuds[j]))
                    if i == j:
                        ligne.append(0.0)
                        ligne_t.append([a])
                    elif trajet:
                        metres, chemin = trajet
                        acces = distance_directe(a, self.noeuds[noeuds[i]]) + distance_directe(b, self.noeuds[noeuds[j]])
                        ligne.append(metres + acces)
                        ligne_t.append([a, *(self.noeuds[n] for n in chemin), b])
                    else:
                        direct = True
                        ligne.append(distance_directe(a, b))
                        ligne_t.append([a, b])
                distances.append(ligne)
                traces.append(ligne_t)
        return distances, traces, direct


def longueur(ordre, d) -> float:
    """Longueur du circuit dépôt (indice 0) -> arrêts -> dépôt."""
    circuit = [0, *ordre, 0]
    return sum(d[a][b] for a, b in zip(circuit, circuit[1:]))


def plus_proche_voisin(groupes, d) -> list[int]:
    ordre, ici = [], 0
    for groupe in groupes:
        reste = list(groupe)
        while reste:
            ici = min(reste, key=lambda j: d[ici][j])
            reste.remove(ici)
            ordre.append(ici)
    return ordre


def deux_opt(ordre, frontiere, d) -> list[int]:
    """Inverse des portions tant que le circuit raccourcit.

    `frontiere` sépare paniers urgents et non urgents : aucune inversion ne la
    franchit. Le circuit entier est remesuré, car avec les sens uniques l'aller
    et le retour n'ont pas la même longueur.
    """
    ordre, meilleure = list(ordre), longueur(ordre, d)
    ameliore = True
    while ameliore:
        ameliore = False
        for debut, fin in ((0, frontiere), (frontiere, len(ordre))):
            for i in range(debut, fin - 1):
                for j in range(i + 2, fin + 1):
                    essai = ordre[:i] + ordre[i:j][::-1] + ordre[j:]
                    if (l := longueur(essai, d)) < meilleure - 1e-6:
                        ordre, meilleure, ameliore = essai, l, True
    return ordre


def optimiser(urgents, autres, d) -> list[int]:
    """`urgents` et `autres` sont donnés du plus rempli au moins rempli."""
    departs = (plus_proche_voisin((urgents, autres), d), [*urgents, *autres])
    return min((deux_opt(o, len(urgents), d) for o in departs), key=lambda o: longueur(o, d))


def planifier(reseau: Reseau, depot, urgents, autres) -> dict:
    """urgents / autres : listes de (identifiant, (lat, lon)), du plus au moins rempli.

    La référence est le même ensemble d'arrêts, visité dans l'ordre de la liste
    d'urgence : c'est ce que ferait une équipe sans optimisation.
    """
    points = [*urgents, *autres]
    d, traces, direct = reseau.matrice([depot, *(p for _, p in points)])
    u = list(range(1, len(urgents) + 1))
    retenus = []
    if u:
        ordre = optimiser(u, retenus, d)
        candidats = set(range(len(u) + 1, len(points) + 1))
        while candidats:
            # Ajoute le panier à surveiller qui rallonge le moins, si le détour reste court.
            base = longueur(ordre, d)
            essais = [(longueur(ordre[:k] + [c] + ordre[k:], d) - base, c, k)
                      for c in candidats for k in range(len(u), len(ordre) + 1)]
            detour, c, k = min(essais)
            if detour > DETOUR_MAX_M:
                break
            ordre.insert(k, c)
            candidats.remove(c)
            retenus.append(c)
        ordre = optimiser(u, sorted(retenus), d)
    else:
        ordre = []
    circuit = [0, *ordre, 0] if ordre else [0]
    trace = [list(p) for a, b in zip(circuit, circuit[1:]) for p in traces[a][b]]
    return {
        "arrets": [(points[i - 1][0], round(d[a][i])) for a, i in zip(circuit, ordre)],
        "retour_m": round(d[ordre[-1]][0]) if ordre else 0,
        "distance_m": round(longueur(ordre, d)) if ordre else 0,
        "reference_m": round(longueur([*u, *sorted(retenus)], d)) if ordre else 0,
        "trace": trace,
        "a_vol_d_oiseau": direct,
    }
