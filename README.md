<div align="center">

# 🤖 RobotTracking

### Robot de trading automatique pour les indices synthétiques Deriv

📈 📉 💹 📊 💰

[![Licence](https://img.shields.io/badge/licence-MIT-2ea44f.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Plateforme](https://img.shields.io/badge/plateforme-macOS-999999.svg?logo=apple&logoColor=white)](#installation)
[![API](https://img.shields.io/badge/API-Deriv-FF444F.svg)](https://developers.deriv.com)
[![Statut](https://img.shields.io/badge/statut-expérimental-orange.svg)](#avertissement)

🇫🇷 **Français**&nbsp;·&nbsp;[🇬🇧 English](README.en.md)&nbsp;·&nbsp;[🇩🇪 Deutsch](README.de.md)&nbsp;·&nbsp;[🇪🇸 Español](README.es.md)

</div>

---

Robot de trading automatique pour les indices synthétiques **Deriv** (Volatility, Jump, Step,
Boom/Crash…), avec un tableau de bord web local pour piloter, surveiller et analyser les résultats
en temps réel.

<p align="center">
  <img src="docs/images/dashboard.png" alt="Tableau de bord du robot" width="100%">
</p>

## Avertissement

> ⚠️ **Les indices synthétiques de Deriv sont générés au hasard.** Le prix d'une seconde à l'autre ne
> dépend pas du passé : aucune stratégie, aucun indicateur, ne peut le prédire de façon fiable.

- 📉 Un contrat gagnant rapporte environ **+95 %** de la mise, un contrat perdant coûte **−100 %**.
  Il faut donc gagner plus de ~51,5 % des contrats juste pour ne rien perdre. Sur un marché aléatoire,
  on en gagne 50 %.
- 💸 **Sur la durée, le résultat attendu est une perte**, quelle que soit la stratégie utilisée.
- 🧪 N'utilisez que de l'argent que vous acceptez de perdre entièrement. Testez d'abord en
  **mode démo** pendant plusieurs jours avant d'envisager l'argent réel.
- 🎓 Ce projet est fourni à but **éducatif et expérimental** (étude de stratégies de trading
  algorithmique, WebSocket, dashboards temps réel). Ce n'est **pas** un conseil financier et ce
  n'est **pas** une machine à gagner de l'argent.

## Sommaire

- 🚀 [Fonctionnalités](#fonctionnalités)
- 📸 [Captures d'écran](#captures-décran)
- ⚙️ [Installation](#installation)
- 🔧 [Configuration](#configuration)
- 🕹️ [Utilisation](#utilisation)
- 🛡️ [Gestion du risque](#gestion-du-risque)
- 🧠 [Stratégies disponibles](#stratégies-disponibles)
- 🗂️ [Structure du projet](#structure-du-projet)
- 🩺 [Dépannage](#dépannage)
- 🤝 [Contribuer](#contribuer)
- 📄 [Licence](#licence)

## Fonctionnalités

- 📡 **Connexion directe à l'API Deriv** (WebSocket officielle `api.derivws.com`), comptes démo et réel.
- 📊 **Tableau de bord web local** (http://127.0.0.1:8765) : solde, positions ouvertes, historique des
  achats, courbe de gains cumulés, statistiques, journal d'activité en direct.
- 🌍 **Tous les marchés en même temps** : indices synthétiques rapides (contrats en ticks) et marchés
  lents (or, forex, cryptos, indices boursiers — contrats en minutes), avec détection automatique des
  marchés ouverts et de leurs durées de contrat autorisées.
- 🧪 **Laboratoire de stratégies sans risque** : simulation en direct et backtest sur les 20 000
  derniers ticks, avec intervalle de confiance à 95 % sur le taux de réussite, pour comparer chaque
  stratégie à un achat au hasard (témoin).
- 🤖 **Mode Auto** : choisit en continu le couple marché + stratégie ayant la meilleure avance simulée
  sur son seuil de rentabilité.
- 🛡️ **Gestion du risque intégrée** : mise fixe (pas de martingale), perte maximale du jour, objectif
  de gain, pertes d'affilée maximum, solde plancher, pause entre achats, reprise automatique.
- 📄 **Export CSV** de l'historique des achats et comparaison avec le relevé officiel Deriv.
- 🖱️ **Lancement en un clic** sur macOS via `lancer.command` (installe l'environnement Python
  automatiquement).

## Captures d'écran

| Vue | Description |
|---|---|
| ![Tableau de bord](docs/images/dashboard.png) | Vue complète : solde, pilotage, marchés analysés, laboratoire de stratégies, historique et réglages. |

> 💡 Les captures sont dans `docs/images/`. Pour en ajouter ou les mettre à jour, voir
> [Contribuer → Ajouter des captures d'écran](#ajouter-des-captures-décran-de-linterface).

## Installation

Prérequis : **macOS**, **Python 3.10+**.

```bash
git clone https://github.com/daniel10027/RobotTracking.git
cd RobotTracking
chmod +x lancer.command
./lancer.command
```

Le script `lancer.command` :
1. crée un environnement virtuel Python (`.venv/`) au premier lancement ;
2. installe les dépendances (`requirements.txt`) ;
3. crée le fichier `.env` à partir de `modele-config.txt` et l'ouvre dans TextEdit pour que vous y
   colliez vos jetons API ;
4. démarre le robot et ouvre le tableau de bord dans votre navigateur.

Vous pouvez ensuite simplement double-cliquer sur `lancer.command` dans le Finder (clic droit →
Ouvrir si macOS bloque le fichier la première fois).

## Configuration

Le robot se configure via le fichier `.env` (copié depuis `modele-config.txt`, **jamais commité** —
il contient vos jetons privés).

### 1. Créer une application et des jetons Deriv

1. Connectez-vous sur [developers.deriv.com](https://developers.deriv.com).
2. Dans **Dashboard**, enregistrez une application de type **PAT** et notez son **App ID**.
3. Toujours dans **Dashboard → API tokens**, créez un **jeton d'accès personnel (PAT)** avec le droit
   **trade**. Il commence par `pat_` — copiez-le immédiatement, il ne sera plus réaffiché.

> 🔒 Ne partagez jamais vos jetons API. Ils ne doivent rester que dans votre fichier `.env` local.

### 2. Remplir `.env`

```dotenv
DERIV_TOKEN_DEMO=pat_...      # votre jeton du compte démo
DERIV_TOKEN_REEL=             # vide tant que vous testez en démo
DERIV_APP_ID=12345            # votre App ID
MODE=demo                     # demo ou reel
SYMBOL=1HZ50V                 # marché par défaut, ou AUTO
```

Toutes les variables disponibles (mise, limites de risque, stratégie, port…) sont documentées et
commentées dans [`modele-config.txt`](modele-config.txt).

## Utilisation

- ▶️ **Démarrer / Arrêter** : lance ou stoppe les achats automatiques depuis le tableau de bord. Un
  contrat déjà acheté va jusqu'à son terme.
- 🔄 **Démo / Réel** : bascule de compte (le robot doit être arrêté pour changer).
- 📍 **Positions ouvertes** : contrat en cours, prix d'entrée, prix actuel, résultat en direct.
- 📜 **Historique des achats** : onglet *Robot* (achats du robot) et *Relevé Deriv* (relevé officiel
  du compte). Export CSV disponible.
- 📈 **Courbe des gains** : évolution cumulée des gains/pertes.
- 🗒️ **Journal** : connexions, achats, résultats, arrêts, avec le temps d'exécution réel (ms).

### Passer en argent réel

À faire uniquement après plusieurs jours de test en démo, avec des résultats observés honnêtement.

1. Renseignez `DERIV_TOKEN_REEL` dans `.env`, puis relancez le robot.
2. Dans le tableau de bord, cliquez sur **Réel**.
3. Cliquez sur **Activer l'argent réel…** et tapez la phrase de confirmation `JE PEUX TOUT PERDRE`.
4. Vérifiez vos réglages de risque, puis cliquez sur **Démarrer**.

Cette confirmation est redemandée à chaque lancement du robot, par sécurité.

## Gestion du risque

Le robot s'arrête automatiquement dès qu'une de ces limites est atteinte (valeurs par défaut,
modifiables dans **Réglages**) :

| Réglage | Défaut | Rôle |
|---|---|---|
| 💵 Mise par achat | 0,35 $ | Mise fixe, minimum Deriv. Jamais augmentée après une perte (pas de martingale). |
| 📉 Perte max du jour | 1,50 $ | Arrêt si la journée atteint −1,50 $. |
| 📈 Objectif de gain du jour | 1,00 $ | Arrêt si la journée atteint +1,00 $ (0 = désactivé). |
| 🔴 Pertes d'affilée max | 3 | Arrêt après 3 pertes consécutives. |
| 🔢 Achats max par jour | 30 | Limite le nombre total d'achats. |
| 🧱 Solde plancher | 5,00 $ | Aucun achat si le solde passerait sous ce seuil. |
| ⏱️ Pause entre achats | 10 s | Évite d'enchaîner les achats trop vite. |

La mise ne peut jamais dépasser 10 % du solde. Les compteurs du jour persistent dans `data/` :
relancer le robot ne les réinitialise pas.

## Stratégies disponibles

- 📈 **Tendance** : achète dans le sens d'un mouvement net récent.
- 📉 **Contre-tendance** : l'inverse.
- 🧮 **RSI 14**, **Croisement de moyennes mobiles (EMA 5/20)**.
- 🎲 **Pile ou face** : achat au hasard — sert de **témoin** pour juger si une autre stratégie fait
  réellement mieux que le hasard.
- 🤖 **Auto** : choisit en continu le couple marché + stratégie ayant la meilleure avance simulée sur
  son seuil de rentabilité, parmi tous les marchés ouverts.

Le laboratoire du tableau de bord permet de simuler ces stratégies en direct (sans rien acheter) ou de
les backtester sur les derniers ticks, avec un intervalle de confiance à 95 % sur le taux de réussite.

## Structure du projet

```
.
├── bot.py                 # robot + serveur du tableau de bord (aiohttp)
├── strategies.py          # implémentation des stratégies de trading
├── static/
│   └── index.html         # interface du tableau de bord
├── modele-config.txt      # modèle de configuration (copié en .env au premier lancement)
├── requirements.txt       # dépendances Python
├── lancer.command         # lancement en double-clic (macOS)
├── docs/images/           # captures d'écran utilisées dans ce README
└── data/                  # historique des achats, réglages, état (ignoré par git)
```

## Dépannage

| Message | Solution |
|---|---|
| « Aucun jeton API » | Le jeton n'est pas dans `.env`, ou le fichier n'a pas été enregistré. |
| « App ID manquant » / « Invalid application » | Renseignez `DERIV_APP_ID` dans `.env`, puis relancez. |
| « Unauthorized » | Jeton invalide, supprimé, ou sans le droit *trade*. Recréez-en un. |
| « Aucun compte démo pour ce jeton » | Créez/réactivez votre compte démo Options sur Deriv. |
| « Connexion impossible » | Vérifiez votre connexion internet ; le robot réessaie automatiquement. |
| La page ne s'ouvre pas | Allez sur http://127.0.0.1:8765 (le Terminal doit rester ouvert). |
| « Bloqué : … » | Une limite de risque est atteinte ; elle se réinitialise le lendemain, ou ajustez le réglage. |

## Contribuer

Les contributions sont bienvenues : correction de bugs, nouvelles stratégies, amélioration du tableau
de bord, traductions, documentation. 🙌

1. **Forkez** le dépôt (bouton **Fork** sur GitHub) puis clonez votre fork :
   ```bash
   git clone https://github.com/daniel10027/RobotTracking.git
   cd RobotTracking
   ```
2. Créez une branche dédiée à votre changement :
   ```bash
   git checkout -b ma-fonctionnalite
   ```
3. Installez le projet (voir [Installation](#installation)) et testez votre changement en **mode
   démo uniquement**. Ne commitez jamais de jeton API, de fichier `.env`, ni de données personnelles
   de trading (dossier `data/`, `data_robot.log`) — ils sont déjà exclus par `.gitignore`.
4. Committez avec un message clair et descriptif :
   ```bash
   git commit -m "Ajoute la stratégie MACD"
   ```
5. Poussez votre branche et ouvrez une **Pull Request** vers `main` :
   ```bash
   git push origin ma-fonctionnalite
   ```
   Décrivez dans la PR : le problème résolu ou la fonctionnalité ajoutée, comment vous l'avez testée
   (idéalement avec une capture d'écran si l'interface change), et tout impact sur la gestion du risque.

### Bonnes pratiques

- Gardez les stratégies dans `strategies.py`, indépendantes de la logique réseau de `bot.py`.
- Toute nouvelle stratégie doit pouvoir être simulée dans le **laboratoire** (comparée au témoin
  « Pile ou face ») avant d'être utilisable en achat réel.
- 🚫 Pas de martingale ni de mécanisme augmentant la mise après une perte.
- Respectez le style existant : code commenté en français, interface en français.

### Ajouter des captures d'écran de l'interface

Les images du README vivent dans `docs/images/`.

1. Lancez le robot (`./lancer.command`) en **mode démo**, ouvrez http://127.0.0.1:8765.
2. Prenez une capture de la page (plein écran ou page entière du navigateur).
3. Enregistrez le fichier dans `docs/images/` avec un nom descriptif en minuscules et tirets, par
   exemple `docs/images/laboratoire.png` ou `docs/images/reglages.png`.
4. Référencez l'image dans le README avec une syntaxe Markdown standard :
   ```markdown
   ![Description de la capture](docs/images/laboratoire.png)
   ```
5. Évitez de capturer un solde réel, un numéro de compte complet ou tout autre détail personnel — une
   capture en compte démo convient parfaitement.

### Signaler un bug

Ouvrez une [issue](https://github.com/daniel10027/RobotTracking/issues) en précisant : ce que vous
avez fait, ce qui était attendu, ce qui s'est passé, et un extrait du **Journal** du tableau de bord ou
de `data_robot.log` si pertinent (en retirant tout jeton API s'il y en avait, ce qui ne devrait jamais
être le cas).

## Licence

Distribué sous licence **MIT** — voir [`LICENSE`](LICENSE). Projet fourni sans garantie, à but
éducatif : utilisez-le à vos propres risques, voir l'[Avertissement](#avertissement) ci-dessus.

<div align="center">

---

Fait avec 🤖 et ☕ · [daniel10027/RobotTracking](https://github.com/daniel10027/RobotTracking)

</div>
