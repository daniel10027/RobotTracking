<div align="center">

# 🤖 RobotTracking

### Automated trading robot for Deriv synthetic indices

📈 📉 💹 📊 💰

[![License](https://img.shields.io/badge/license-MIT-2ea44f.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-macOS-999999.svg?logo=apple&logoColor=white)](#installation)
[![API](https://img.shields.io/badge/API-Deriv-FF444F.svg)](https://developers.deriv.com)
[![Status](https://img.shields.io/badge/status-experimental-orange.svg)](#warning)

[🇫🇷 Français](README.md)&nbsp;·&nbsp;🇬🇧 **English**&nbsp;·&nbsp;[🇩🇪 Deutsch](README.de.md)&nbsp;·&nbsp;[🇪🇸 Español](README.es.md)

</div>

---

Automated trading robot for **Deriv** synthetic indices (Volatility, Jump, Step, Boom/Crash…), with a
local web dashboard to control, monitor, and analyze results in real time.

<p align="center">
  <img src="docs/images/dashboard.png" alt="Robot dashboard" width="100%">
</p>

## Warning

> ⚠️ **Deriv's synthetic indices are generated at random.** The price from one second to the next
> does not depend on the past: no strategy, no indicator, can reliably predict it.

- 📉 A winning contract pays roughly **+95%** of the stake, a losing contract costs **−100%**. You
  therefore need to win more than ~51.5% of contracts just to break even. On a random market, you
  win 50%.
- 💸 **Over time, the expected outcome is a loss**, regardless of the strategy used.
- 🧪 Only use money you accept to lose entirely. Test in **demo mode** for several days first before
  considering real money.
- 🎓 This project is provided for **educational and experimental purposes** (studying algorithmic
  trading strategies, WebSocket, real-time dashboards). It is **not** financial advice and it is
  **not** a money-making machine.

## Table of contents

- 🚀 [Features](#features)
- 📸 [Screenshots](#screenshots)
- ⚙️ [Installation](#installation)
- 🔧 [Configuration](#configuration)
- 🕹️ [Usage](#usage)
- 🛡️ [Risk management](#risk-management)
- 🧠 [Available strategies](#available-strategies)
- 🗂️ [Project structure](#project-structure)
- 🩺 [Troubleshooting](#troubleshooting)
- 🤝 [Contributing](#contributing)
- 📄 [License](#license)

## Features

- 📡 **Direct connection to the Deriv API** (official `api.derivws.com` WebSocket), demo and real
  accounts.
- 📊 **Local web dashboard** (http://127.0.0.1:8765): balance, open positions, purchase history,
  cumulative profit curve, statistics, live activity log.
- 🌍 **All markets at once**: fast synthetic indices (tick-based contracts) and slow markets (gold,
  forex, crypto, stock indices — minute-based contracts), with automatic detection of open markets
  and their allowed contract durations.
- 🧪 **Risk-free strategy lab**: live simulation and backtest on the last 20,000 ticks, with a 95%
  confidence interval on the win rate, to compare every strategy against a random buy (the control).
- 🤖 **Auto mode**: continuously picks the market + strategy pair with the best simulated edge over
  its break-even threshold.
- 🛡️ **Built-in risk management**: fixed stake (no martingale), maximum daily loss, profit target,
  maximum consecutive losses, minimum balance, pause between trades, automatic resume.
- 📄 **CSV export** of the purchase history and comparison against the official Deriv statement.
- 🖱️ **One-click launch** on macOS via `lancer.command` (sets up the Python environment
  automatically).

## Screenshots

| View | Description |
|---|---|
| ![Dashboard](docs/images/dashboard.png) | Full view: balance, controls, analyzed markets, strategy lab, history, and settings. |

> 💡 Screenshots live in `docs/images/`. To add or update them, see
> [Contributing → Adding interface screenshots](#adding-interface-screenshots).

## Installation

Requirements: **macOS**, **Python 3.10+**.

```bash
git clone https://github.com/daniel10027/RobotTracking.git
cd RobotTracking
chmod +x lancer.command
./lancer.command
```

The `lancer.command` script:
1. creates a Python virtual environment (`.venv/`) on first run;
2. installs dependencies (`requirements.txt`);
3. creates the `.env` file from `modele-config.txt` and opens it in TextEdit so you can paste your
   API tokens;
4. starts the robot and opens the dashboard in your browser.

After that, you can simply double-click `lancer.command` in Finder (right-click → Open if macOS
blocks the file the first time).

## Configuration

The robot is configured through the `.env` file (copied from `modele-config.txt`, **never
committed** — it holds your private tokens).

### 1. Create a Deriv application and tokens

1. Log in at [developers.deriv.com](https://developers.deriv.com).
2. In **Dashboard**, register a **PAT**-type application and note its **App ID**.
3. Still in **Dashboard → API tokens**, create a **personal access token (PAT)** with the **trade**
   scope. It starts with `pat_` — copy it immediately, it won't be shown again.

> 🔒 Never share your API tokens. They should only ever live in your local `.env` file.

### 2. Fill in `.env`

```dotenv
DERIV_TOKEN_DEMO=pat_...      # your demo account token
DERIV_TOKEN_REEL=             # leave empty while testing in demo
DERIV_APP_ID=12345            # your App ID
MODE=demo                     # demo or reel
SYMBOL=1HZ50V                 # default market, or AUTO
```

All available variables (stake, risk limits, strategy, port…) are documented and commented in
[`modele-config.txt`](modele-config.txt).

## Usage

- ▶️ **Start / Stop**: starts or stops automatic buying from the dashboard. A contract already
  bought runs to completion.
- 🔄 **Demo / Real**: switches account (the robot must be stopped to switch).
- 📍 **Open positions**: current contract, entry price, current price, live result.
- 📜 **Purchase history**: *Robot* tab (the robot's purchases) and *Deriv statement* (the account's
  official statement). CSV export available.
- 📈 **Profit curve**: cumulative evolution of gains/losses.
- 🗒️ **Log**: connections, purchases, results, stops, with real execution time (ms).

### Switching to real money

Only do this after several days of demo testing, having honestly reviewed the results.

1. Set `DERIV_TOKEN_REEL` in `.env`, then restart the robot.
2. In the dashboard, click **Real**.
3. Click **Enable real money…** and type the confirmation phrase `I CAN LOSE IT ALL`
   (`JE PEUX TOUT PERDRE` in the interface).
4. Check your risk settings, then click **Start**.

This confirmation is required again every time the robot is launched, for safety.

## Risk management

The robot automatically stops as soon as one of these limits is reached (default values, editable
in **Settings**):

| Setting | Default | Role |
|---|---|---|
| 💵 Stake per trade | $0.35 | Fixed stake, Deriv minimum. Never increased after a loss (no martingale). |
| 📉 Max daily loss | $1.50 | Stops if the day reaches −$1.50. |
| 📈 Daily profit target | $1.00 | Stops if the day reaches +$1.00 (0 = disabled). |
| 🔴 Max consecutive losses | 3 | Stops after 3 losses in a row. |
| 🔢 Max trades per day | 30 | Caps the total number of purchases. |
| 🧱 Minimum balance | $5.00 | No purchase if the balance would drop below this threshold. |
| ⏱️ Pause between trades | 10 s | Prevents firing trades too fast. |

The stake can never exceed 10% of the balance. Daily counters persist in `data/`: restarting the
robot does not reset them.

## Available strategies

- 📈 **Trend**: buys in the direction of a clear recent move.
- 📉 **Counter-trend**: the opposite.
- 🧮 **RSI 14**, **Moving average crossover (EMA 5/20)**.
- 🎲 **Coin flip**: random purchase — acts as the **control** to judge whether another strategy
  genuinely beats chance.
- 🤖 **Auto**: continuously picks the market + strategy pair with the best simulated edge over its
  break-even threshold, across all open markets.

The dashboard's lab lets you simulate these strategies live (without buying anything) or backtest
them on recent ticks, with a 95% confidence interval on the win rate.

## Project structure

```
.
├── bot.py                 # robot + dashboard server (aiohttp)
├── strategies.py          # trading strategy implementations
├── static/
│   └── index.html         # dashboard interface
├── modele-config.txt      # configuration template (copied to .env on first run)
├── requirements.txt       # Python dependencies
├── lancer.command         # double-click launcher (macOS)
├── docs/images/           # screenshots used in this README
└── data/                  # purchase history, settings, state (git-ignored)
```

## Troubleshooting

| Message | Solution |
|---|---|
| "No API token" | The token is missing from `.env`, or the file wasn't saved. |
| "Missing App ID" / "Invalid application" | Set `DERIV_APP_ID` in `.env`, then restart. |
| "Unauthorized" | Invalid or revoked token, or missing the *trade* scope. Create a new one. |
| "No demo account for this token" | Create/reactivate your Options demo account on Deriv. |
| "Connection failed" | Check your internet connection; the robot retries automatically. |
| The page won't open | Go to http://127.0.0.1:8765 (keep the Terminal open). |
| "Blocked: …" | A risk limit was reached; it resets the next day, or adjust the setting. |

## Contributing

Contributions are welcome: bug fixes, new strategies, dashboard improvements, translations,
documentation. 🙌

1. **Fork** the repository (the **Fork** button on GitHub), then clone your fork:
   ```bash
   git clone https://github.com/daniel10027/RobotTracking.git
   cd RobotTracking
   ```
2. Create a branch dedicated to your change:
   ```bash
   git checkout -b my-feature
   ```
3. Set up the project (see [Installation](#installation)) and test your change in **demo mode
   only**. Never commit an API token, an `.env` file, or personal trading data (the `data/` folder,
   `data_robot.log`) — they're already excluded by `.gitignore`.
4. Commit with a clear, descriptive message:
   ```bash
   git commit -m "Add MACD strategy"
   ```
5. Push your branch and open a **Pull Request** against `main`:
   ```bash
   git push origin my-feature
   ```
   Describe in the PR: the problem solved or feature added, how you tested it (ideally with a
   screenshot if the UI changes), and any impact on risk management.

### Best practices

- Keep strategies in `strategies.py`, independent from `bot.py`'s networking logic.
- Any new strategy must be simulatable in the **lab** (compared against the "coin flip" control)
  before it can be used for real purchases.
- 🚫 No martingale or any mechanism that increases the stake after a loss.
- Follow the existing style: code comments in French, interface in French (this is a
  French-language project at heart; translated docs describe the same behavior).

### Adding interface screenshots

README images live in `docs/images/`.

1. Launch the robot (`./lancer.command`) in **demo mode**, open http://127.0.0.1:8765.
2. Take a screenshot of the page (full screen or full browser page).
3. Save the file to `docs/images/` with a descriptive, lowercase, hyphenated name, e.g.
   `docs/images/lab.png` or `docs/images/settings.png`.
4. Reference the image in the README with standard Markdown syntax:
   ```markdown
   ![Screenshot description](docs/images/lab.png)
   ```
5. Avoid capturing a real balance, a full account number, or any other personal detail — a demo
   account screenshot works perfectly well.

### Reporting a bug

Open an [issue](https://github.com/daniel10027/RobotTracking/issues) describing: what you did, what
you expected, what happened, and a snippet of the dashboard **Log** or `data_robot.log` if relevant
(with any API token removed, which should never be there in the first place).

## License

Distributed under the **MIT License** — see [`LICENSE`](LICENSE). This project is provided without
warranty, for educational purposes: use it at your own risk, see the [Warning](#warning) above.

<div align="center">

---

Made with 🤖 and ☕ · [daniel10027/RobotTracking](https://github.com/daniel10027/RobotTracking)

</div>
