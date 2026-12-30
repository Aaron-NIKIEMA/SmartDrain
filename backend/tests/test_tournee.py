import itertools
import random

import pytest

from smartdrain import tournee as tr
from test_smartdrain import PANIER, b  # noqa: F401  (b est une fixture)


def carre(sens_unique=False):
    """0-1-2-3 en carré ; 0->3 direct est interdit si sens unique."""
    n = [(12.0, -1.0), (12.0, -0.999), (12.001, -0.999), (12.001, -1.0)]
    arcs = [(0, 1), (1, 0), (1, 2), (2, 1), (2, 3), (3, 2), (3, 0)]
    return tr.Reseau(n, arcs + ([] if sens_unique else [(0, 3)]))


def test_dijkstra_et_sens_unique():
    assert carre().dijkstra(0, [3])[3][1] == [0, 3]
    r = carre(sens_unique=True)
    assert r.dijkstra(0, [3])[3][1] == [0, 1, 2, 3]
    assert r.dijkstra(3, [0])[0][1] == [3, 0]


def test_dijkstra_contre_floyd_warshall():
    h = random.Random(1)
    n = 25
    arcs = {(a, c) for a in range(n) for c in h.sample(range(n), 3) if a != c}
    r = tr.Reseau([(12 + h.random() / 50, -1.5 + h.random() / 50) for _ in range(n)], arcs)
    inf = float("inf")
    d = [[0 if i == j else inf for j in range(n)] for i in range(n)]
    for a in range(n):
        for c, l in r.voisins[a]:
            d[a][c] = l
    for k, i, j in itertools.product(range(n), repeat=3):
        d[i][j] = min(d[i][j], d[i][k] + d[k][j])
    for i in range(n):
        trouves = r.dijkstra(i, range(n))
        assert all(trouves[j][0] == pytest.approx(d[i][j]) if j in trouves else d[i][j] == inf
                   for j in range(n))


def matrice(h, n):
    p = [(h.random(), h.random()) for _ in range(n)]
    # Légère asymétrie, comme avec des sens uniques.
    return [[0 if i == j else (abs(a[0] - c[0]) + abs(a[1] - c[1])) * h.uniform(1, 1.2)
             for j, c in enumerate(p)] for i, a in enumerate(p)]


def test_ordre_proche_de_l_optimum():
    h, ecarts = random.Random(2), []
    for _ in range(40):
        d = matrice(h, 8)
        u, a = [1, 2, 3, 4], [5, 6, 7]
        ordre = tr.optimiser(u, a, d)
        assert sorted(ordre[:4]) == u and sorted(ordre[4:]) == a, "les urgents passent d'abord"
        assert tr.longueur(ordre, d) <= tr.longueur(u + a, d) + 1e-9
        optimum = min(tr.longueur(x + y, d) for x in itertools.permutations(u)
                      for y in itertools.permutations(a))
        ecarts.append(tr.longueur(ordre, d) / optimum - 1)
    print(f"écart moyen {sum(ecarts) / 40:.1%}, max {max(ecarts):.1%}")
    assert sum(ecarts) / 40 < 0.03


def test_plan_vide_un_seul_et_hors_zone():
    vide = tr.planifier(carre(), (12.0, -1.0), [], [("s", (12.001, -1.0))])
    assert vide["arrets"] == [] and vide["distance_m"] == 0
    seul = tr.planifier(carre(), (12.0, -1.0), [("u", (12.001, -1.0))], [])
    assert [i for i, _ in seul["arrets"]] == ["u"] and not seul["a_vol_d_oiseau"]
    loin = tr.planifier(carre(), (12.0, -1.0), [("u", (12.1, -1.0))], [])
    assert loin["a_vol_d_oiseau"] and loin["distance_m"] == pytest.approx(22239, abs=5)


def test_detour_limite():
    d0, urgent = (12.0, -1.0), [("u", (12.01, -1.0))]
    r = tr.Reseau([], [])
    plan = tr.planifier(r, d0, urgent, [("route", (12.005, -1.0)), ("loin", (12.0, -1.05))])
    assert [i for i, _ in plan["arrets"]] == ["u", "route"]


def test_somme_des_troncons():
    r = tr.Reseau([], [])
    pts = [(i, (12 + i / 300, -1 - (i % 3) / 200)) for i in range(5)]
    p = tr.planifier(r, (12, -1), pts[:3], pts[3:])
    assert sum(t for _, t in p["arrets"]) + p["retour_m"] == pytest.approx(p["distance_m"], abs=5)
    assert p["trace"][0] == p["trace"][-1] == [12, -1]


# --- À travers l'API ---------------------------------------------------------
def test_cycle_de_tournee(b):  # noqa: F811
    def voir():
        return b.c.get("/api/tournee").json()
    assert voir()["arrets"] == [] and voir()["depot"]["defini"] is False
    assert b.c.post("/api/tournee").status_code == 409, "rien à vider"
    b.c.put("/api/depot", json={"lat": 12.36, "lon": -1.53}).raise_for_status()
    b.mesurer(90); b.mesurer(90)
    assert [a["statut"] for a in voir()["arrets"]] == ["a_faire"] and voir()["demarree_le"] is None
    assert b.c.post("/api/tournee").status_code == 201
    assert b.c.post("/api/tournee").status_code == 409, "une seule à la fois"

    # Déplacer le dépôt ne change pas une tournée en cours.
    b.c.put("/api/depot", json={"lat": 12.40, "lon": -1.50})
    assert voir()["depot"]["lat"] == 12.36

    b.vider()
    assert voir()["arrets"][0]["statut"] == "fait"
    b.mesurer(90); b.mesurer(90)
    assert voir()["arrets"][0]["statut"] == "a_refaire"
    b.vider(); b.mesurer(5)
    assert voir()["arrets"][0]["statut"] == "fait"

    autre = b.c.post("/api/points", json=PANIER).json()
    b.cle = autre["cle"]
    b.mesurer(95); b.mesurer(95)
    assert voir()["hors_tournee"] == 1 and len(voir()["arrets"]) == 1
    b.c.delete(f"/api/points/{b.id}")
    assert voir()["arrets"][0]["statut"] == "retire"
    assert b.c.delete("/api/tournee").status_code == 204
    assert [a["point_id"] for a in voir()["arrets"]] == [autre["point"]["id"]]


def test_panier_deja_declare_vide_non_propose(b):  # noqa: F811
    b.mesurer(90); b.mesurer(90); b.vider()
    assert b.c.get("/api/tournee").json()["arrets"] == []


def test_tournee_protegee(b):  # noqa: F811
    b.c.delete("/api/connexion")
    codes = [b.c.post("/api/tournee"), b.c.delete("/api/tournee"), b.c.put("/api/depot", json={"lat": 1, "lon": 1})]
    assert [r.status_code for r in codes] == [401] * 3
