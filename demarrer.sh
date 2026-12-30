#!/usr/bin/env bash
# ./demarrer.sh                 app seule, avec les vrais capteurs
# ./demarrer.sh --demo [scénario] app + simulateur (normal, pluie ou panne)
# Variables : PORT (8000), HOTE (127.0.0.1 ; 0.0.0.0 pour que l'ESP32 y accède)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
export PORT="${PORT:-8000}" HOTE="${HOTE:-127.0.0.1}"
PY="$PWD/backend/.venv/bin/python"

if [ ! -x "$PY" ]; then
  python3 -m venv backend/.venv
  "$PY" -m pip install -q -r backend/requirements.txt
fi
if [ ! -f frontend/dist/index.html ] || [ -n "$(find frontend/src frontend/public frontend/index.html frontend/vite.config.js -newer frontend/dist/index.html -print -quit)" ]; then
  [ -d frontend/node_modules ] || (cd frontend && npm ci)
  (cd frontend && npm run build)
fi

cd backend
if [ "${1:-}" = "--demo" ]; then
  export SMARTDRAIN_DB="sqlite:///$PWD/data/demo.db"
  "$PY" -m smartdrain.demo
  "$PY" simulateur.py --url "http://127.0.0.1:$PORT" --scenario "${2:-normal}" &
  trap 'kill $! 2>/dev/null || true' EXIT
fi
echo "SmartDrain : http://127.0.0.1:$PORT"
[ -n "${SMARTDRAIN_MOT_DE_PASSE:-}" ] || echo "Mot de passe du gestionnaire : backend/data/mot_de_passe.txt"
echo "Espace agent : http://127.0.0.1:$PORT/agent"
[ -n "${SMARTDRAIN_MOT_DE_PASSE_AGENT:-}" ] || echo "Mot de passe de l'agent : backend/data/mot_de_passe_agent.txt"
"$PY" -m uvicorn --factory smartdrain.app:creer_app --host "$HOTE" --port "$PORT" --no-access-log
