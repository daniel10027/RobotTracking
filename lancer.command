#!/bin/bash
# Double-cliquez sur ce fichier pour lancer le robot (macOS).
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 est introuvable. Installez-le depuis https://www.python.org/downloads/macos/ puis relancez."
  read -r -p "Appuyez sur Entrée pour fermer."
  exit 1
fi

if [ ! -d .venv ]; then
  echo "Première installation (environ 1 minute)…"
  python3 -m venv .venv || { echo "Échec de création de l'environnement Python."; read -r; exit 1; }
fi
source .venv/bin/activate
pip install -q --disable-pip-version-check -r requirements.txt || { echo "Échec d'installation des dépendances (connexion internet ?)."; read -r; exit 1; }

if [ ! -f .env ]; then
  cp modele-config.txt .env
  chmod 600 .env
  echo ""
  echo "Le fichier .env vient d'être créé. Collez votre jeton DÉMO après DERIV_TOKEN_DEMO="
  echo "puis enregistrez (Cmd+S), fermez TextEdit et relancez lancer.command."
  open -e .env
  read -r -p "Appuyez sur Entrée pour fermer."
  exit 0
fi

python3 bot.py
