# SmartDrain

Suivi des paniers dégrilleurs : carte, alertes et gestion des points.

## Lancer

```bash
./demarrer.sh --demo          # avec 16 paniers simulés
./demarrer.sh --demo pluie    # l'eau monte vite
./demarrer.sh --demo panne    # 2 capteurs silencieux, 1 capteur encrassé
./demarrer.sh                 # vrais capteurs seulement (base séparée)
HOTE=0.0.0.0 ./demarrer.sh    # accessible aux ESP32 du même réseau
```

Puis ouvrir http://127.0.0.1:8000. Le mot de passe du gestionnaire est dans
`backend/data/mot_de_passe.txt` (ou la variable `SMARTDRAIN_MOT_DE_PASSE`).
Les positions des paniers de démo sont approximatives.

## Espace agent (téléphone)

`/agent` est une application installable (PWA) : tournée en cours, itinéraire et bouton « Panier vidé ».
L'agent a son propre mot de passe (`backend/data/mot_de_passe_agent.txt` ou `SMARTDRAIN_MOT_DE_PASSE_AGENT`) ;
il peut déclarer des vidanges, mais pas modifier les points ni la tournée.

Hors ligne, la dernière tournée reste affichée et les vidanges sont gardées dans le téléphone,
puis envoyées avec leur heure réelle au retour du réseau. Le fond de carte, lui, demande Internet.

L'installation et le mode hors ligne exigent HTTPS sur un téléphone. Pour une démo, avec
[cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) :

```bash
./demarrer.sh --demo
cloudflared tunnel --url http://127.0.0.1:8000   # puis ouvrir l'adresse https affichée + /agent
```

Cette adresse est accessible à toute personne qui la connaît : arrêter le tunnel après la démo.

## Envoi d'une mesure (ESP32 ou simulateur)

```
POST /api/mesures
X-Cle-Capteur: <clé affichée à la création du panier>

{"remplissage": 72.5, "eau": 18, "mesure_id": "a1-42", "age_s": 0}
```

- `remplissage` en %, `eau` en cm. Envoyer `null` si le capteur ne lit rien.
- `mesure_id` : identifiant unique de la mesure ; un renvoi n'est pas compté deux fois.
- `age_s` : ancienneté de la mesure, pour celles gardées pendant une coupure.
- La réponse contient `intervalle_s`, le délai à respecter avant le prochain envoi.

## Règles d'alerte (`backend/smartdrain/surveillance.py`)

- **Panier à vider / eau élevée** : 2 mesures valides de suite au-dessus du seuil.
- **Panier vidé** : la déclaration ne ferme pas l'alerte, c'est la mesure suivante qui la confirme.
- **Capteur muet** : aucune mesure valide pendant 3 intervalles.

## Tournée optimisée (`backend/smartdrain/tournee.py`)

1. Arrêts : tous les paniers à vider, plus les paniers à surveiller qui rallongent le trajet de 1,5 km au plus.
2. Distances par les rues avec **Dijkstra**, sens uniques compris.
3. Ordre avec **plus proche voisin**, amélioré par **2-opt**. Les paniers à vider passent avant les autres.

La distance économisée compare ce trajet aux mêmes arrêts visités dans l'ordre d'urgence.
L'ordre est figé au démarrage de la tournée. Les rues sont dans `backend/donnees/rues.json.gz`
(© contributeurs OpenStreetMap, ODbL) ; `outils/telecharger_rues.py` les met à jour.

## Développer

```bash
cd backend && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest
cd frontend && npm run dev    # avec le backend lancé sur le port 8000
```
