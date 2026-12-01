# Robot Deriv : guide d'installation sur Mac

Ce robot tourne sur votre Mac. Il se connecte à l'API officielle de Deriv, observe les prix du
**Volatility 50 (1s) Index** (ou d'un autre indice de volatilité), achète automatiquement des contrats
**Hausse/Baisse** de quelques ticks et affiche tout dans un tableau de bord :
solde, positions ouvertes, historique des achats, gains et pertes, statistiques et journal.

## ⚠️ À lire avant tout

- Les indices synthétiques de Deriv sont **générés au hasard**. Le prix d'une seconde à l'autre ne dépend
  pas du passé : aucune analyse ne peut le prédire.
- Un contrat gagnant rapporte environ **+95 %** de la mise, un contrat perdant coûte **−100 %**.
  Il faut donc gagner plus de ~51,5 % des achats juste pour ne rien perdre. Au hasard, on en gagne 50 %.
  **Sur la durée, le résultat attendu est une perte**, quelle que soit la stratégie.
- Les gains sur une journée sont possibles, mais c'est de la chance, pas une machine à argent.
- Avec 9,98 $, une mauvaise série peut vider le compte. N'engagez que ce que vous acceptez de perdre.
- Le robot n'utilise **pas de martingale** (doubler la mise après une perte) : c'est la façon la plus
  rapide de perdre tout un solde.

## 1. Installer Python (une seule fois)

Ouvrez le **Terminal** (Cmd+Espace, tapez « Terminal ») et tapez :

```bash
python3 --version
```

Si une version 3.10 ou plus récente s'affiche, c'est bon. Sinon, installez Python depuis
https://www.python.org/downloads/macos/ (ou acceptez l'installation des « outils de développement »
que macOS propose).

## 2. Créer votre App ID et vos jetons Deriv

Deriv a remplacé son ancienne API par une nouvelle (api.derivws.com). Il faut deux choses :

1. Allez sur https://developers.deriv.com et connectez-vous avec votre compte Deriv.
2. Ouvrez **Dashboard** et enregistrez une **application** de type **PAT** (nom au choix,
   ex. `robot-mac`). Notez son **App ID** : c'est un numéro, il n'est pas secret.
   (L'ancien identifiant 1089 ne fonctionne plus.)
3. Toujours dans le Dashboard, section **API tokens**, créez un **jeton d'accès personnel (PAT)**
   avec le droit **trade**. Il commence par `pat_`. Copiez-le tout de suite : il ne sera plus affiché.

Le robot choisit tout seul le compte **démo** ou le compte **réel** lié à ce jeton, selon le mode.
Si vous voulez un jeton différent pour le réel, mettez-le dans `DERIV_TOKEN_REEL` (sinon, mettez
le même jeton dans les deux lignes).

> Ne donnez jamais vos jetons à personne et ne les collez pas dans un chat. Ils restent uniquement
> dans le fichier `.env` sur votre Mac. Vous pouvez les supprimer à tout moment dans le Dashboard.

## 3. Premier lancement

Dans le Terminal :

```bash
cd ~/Documents/robotTrading
chmod +x lancer.command
./lancer.command
```

(Ensuite, vous pourrez simplement double-cliquer sur `lancer.command` dans le Finder. Si macOS bloque
le fichier, faites clic droit → Ouvrir.)

Au premier lancement, le fichier `.env` est créé et s'ouvre dans TextEdit :

```
DERIV_TOKEN_DEMO=pat_...      ← votre jeton
DERIV_TOKEN_REEL=             ← vide pour l'instant (plus tard : le même jeton ou un autre)
DERIV_APP_ID=12345            ← votre App ID
```

Enregistrez (Cmd+S), fermez, puis relancez `./lancer.command`.
Le tableau de bord s'ouvre tout seul dans votre navigateur : **http://127.0.0.1:8765**

Pour arrêter complètement le robot : bouton **Arrêter** dans le tableau de bord, puis **Ctrl+C** dans le Terminal.

## 4. Utiliser le tableau de bord

- **Démarrer / Arrêter** : lance ou stoppe les achats automatiques. Un contrat déjà acheté va jusqu'à
  son terme (quelques secondes).
- **Démo / Réel** (en haut) : change de compte. Le robot doit être arrêté.
- **Positions ouvertes** : le contrat en cours, son prix d'entrée, le prix actuel et le résultat en direct.
- **Historique des achats** : onglet « Robot » (tous les achats du robot) et « Relevé Deriv »
  (le relevé officiel de votre compte). Bouton **Exporter CSV** pour Excel/Numbers.
- **Courbe des gains** : l'évolution cumulée de vos gains et pertes.
- **Journal** : chaque connexion, achat, résultat et arrêt, avec la vitesse d'exécution (en ms).

## 5. Les protections (gestion du risque)

Le robot s'arrête tout seul dès qu'une de ces limites est atteinte. Valeurs par défaut, modifiables dans
**Réglages** :

| Réglage | Défaut | Rôle |
|---|---|---|
| Mise par achat | 0,35 $ | Mise fixe (minimum Deriv). Jamais augmentée après une perte. |
| Perte max du jour | 1,50 $ | Arrêt si la journée est à −1,50 $ |
| Objectif de gain du jour | 1,00 $ | Arrêt si la journée est à +1,00 $ (0 = désactivé) |
| Pertes d'affilée max | 3 | Arrêt après 3 pertes de suite |
| Achats max par jour | 30 | Limite le nombre d'achats |
| Solde plancher | 5,00 $ | Aucun achat si le solde passerait sous 5 $ |
| Pause entre achats | 10 s | Évite d'enchaîner les achats |

La mise ne peut pas dépasser 10 % du solde. Les compteurs du jour sont enregistrés dans `data/` :
relancer le robot ne les remet pas à zéro.

## 6. Passer en argent réel

À faire seulement après plusieurs jours en démo, en ayant regardé honnêtement le résultat.

1. Mettez votre jeton (le même ou un autre `pat_`) après `DERIV_TOKEN_REEL=` dans `.env`, puis relancez.
2. Dans le tableau de bord, cliquez sur **Réel** en haut.
3. Cliquez sur **Activer l'argent réel…** et tapez `JE PEUX TOUT PERDRE`.
4. Vérifiez les réglages (mise, perte max), puis **Démarrer**.

La confirmation est à refaire à chaque lancement du robot. Si votre jeton démo appartient par erreur à
un compte réel, le robot refuse de trader.

## 7. Stratégies disponibles

- **Tendance** : si les derniers ticks montent nettement (60 % de hausses et un prix plus haut qu'au
  début), le robot achète « Hausse », et inversement.
- **Contre-tendance** : l'inverse.

Ce sont des règles simples, pas des secrets gagnants : sur un indice aléatoire, aucune ne change le
résultat attendu. Elles servent surtout à décider quand acheter.

## 7 bis. Le laboratoire des stratégies (sans risque)

Stratégies disponibles : **Tendance**, **Contre-tendance**, **RSI 14**, **Croisement de moyennes
mobiles (EMA 5/20)** et **Pile ou face**. Cette dernière achète au hasard : c'est le **témoin**.

- **Simulation en direct** : dès que le robot reçoit les prix, les 5 stratégies sont simulées en même
  temps, sans rien acheter, avec vos réglages et le vrai taux de paiement de Deriv.
- **Backtest** : le bouton télécharge les 20 000 derniers ticks (≈ 5,5 h pour un indice 1s) et teste
  les 5 stratégies dessus en une seconde.
- **Comment lire le tableau** : le « % gagnés » est suivi d'une fourchette de confiance à 95 %.
  Une stratégie n'a un vrai avantage que si le **bas** de cette fourchette dépasse le **seuil de
  rentabilité** (≈ 53 %). Avec quelques dizaines de contrats, la fourchette est énorme et ne prouve rien.
- **Pire série** : le plus grand nombre de pertes d'affilée. Il dépasse souvent 7 ou 8 : c'est pour cela
  que la martingale (doubler après chaque perte) n'est pas utilisée. Avec 0,35 $ de départ, 5 pertes de
  suite demanderaient déjà 11 $ de mise.

Si aucune stratégie ne fait nettement mieux que « Pile ou face », c'est la confirmation que le marché
est aléatoire : le robot ne peut alors pas gagner sur la durée.

## 7 ter. Fonctionnement continu, tous les marchés, mode Auto

- **Reprise automatique** : après une série de pertes, pause (5 min par défaut) puis reprise. Si la
  perte du jour, l'objectif du jour ou le nombre max d'achats est atteint, il attend minuit puis repart.
  Seul le bouton **Arrêter** l'arrête. Le solde plancher et la mise max (10 % du solde) restent des arrêts.
- **Tous les marchés** : au démarrage, le robot demande à Deriv la liste des marchés **ouverts** et les
  durées de contrat Hausse/Baisse autorisées sur chacun :
  - marchés **rapides** (indices synthétiques Volatility, Jump, Step…) : contrats de quelques **ticks** ;
  - marchés **lents** (or, argent, forex, cryptos, indices boursiers…) : contrats de quelques **minutes**
    (réglage « Durée des contrats sur les marchés lents », au minimum ce que Deriv autorise, souvent
    5 min sur l'or), analysés sur des bougies d'une minute.
  Les marchés fermés (forex le week-end, par exemple) sont ignorés ; relancez le robot pour les retrouver.
- **Taux de paiement réel** de chaque marché : demandé à Deriv (simple cotation), il fixe le seuil de
  rentabilité propre à chaque marché (souvent plus élevé sur les marchés lents).
- **Mode Auto** (Marché = Auto, Stratégie = Auto) : le robot choisit le couple marché + stratégie qui a
  la plus grande avance simulée sur son seuil, et ne trade que si cette avance est positive.
- **Plusieurs positions en même temps** (3 par défaut, une par marché) et **mise en % du solde** en option.
- Carte **Tous les marchés analysés** : prix, variation, paiement, seuil et meilleure stratégie simulée de
  chaque marché. Cliquez sur une ligne pour afficher son graphique.

Rappel honnête : le mode Auto choisit ce qui a eu de la chance récemment. Sur des prix aléatoires, une
stratégie peut paraître gagnante sur 60 contrats puis perdre sur les 1 000 suivants.

## 8. Vitesse

L'achat est envoyé en une seule requête (sans demande de devis préalable) dès qu'un tick arrive et que
le signal est présent. Le journal affiche le temps d'exécution réel. La vitesse dépend surtout de votre
connexion internet vers les serveurs de Deriv ; elle ne change pas vos chances de gagner.

## 9. En cas de problème

| Message | Solution |
|---|---|
| « Aucun jeton API » | Le jeton n'est pas dans `.env`, ou le fichier n'a pas été enregistré. |
| « App ID manquant » ou « Invalid application » | Mettez l'App ID de votre application après `DERIV_APP_ID=` dans `.env`, puis relancez. |
| « Unauthorized » | Le jeton est faux, supprimé, ou n'a pas le droit « trade ». Recréez-en un. |
| « Aucun compte démo pour ce jeton » | Créez ou réactivez votre compte démo Options sur Deriv. |
| « Connexion impossible » | Vérifiez internet. Le robot réessaie tout seul. |
| Les prix s'affichent mais « compte non connecté » | Regardez le Journal : il indique la raison exacte (App ID, jeton…). |
| La page ne s'ouvre pas | Allez sur http://127.0.0.1:8765 (le Terminal doit rester ouvert). |
| « Bloqué : … » | Une limite de risque est atteinte. Elle se réinitialise le lendemain, ou modifiez le réglage. |

## Fichiers

- `bot.py` : le robot et le serveur du tableau de bord
- `static/index.html` : le tableau de bord
- `modele-config.txt` : modèle de configuration (copié en `.env` au premier lancement)
- `.env` : vos jetons et réglages (privé, ne le partagez pas)
- `data/trades.jsonl` : l'historique de tous les achats du robot
- `lancer.command` : lancement en double-clic
