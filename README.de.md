<div align="center">

# 🤖 RobotTracking

### Automatisierter Handelsroboter für synthetische Deriv-Indizes

📈 📉 💹 📊 💰

[![Lizenz](https://img.shields.io/badge/lizenz-MIT-2ea44f.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Plattform](https://img.shields.io/badge/plattform-macOS-999999.svg?logo=apple&logoColor=white)](#installation)
[![API](https://img.shields.io/badge/API-Deriv-FF444F.svg)](https://developers.deriv.com)
[![Status](https://img.shields.io/badge/status-experimentell-orange.svg)](#warnung)

[🇫🇷 Français](README.md)&nbsp;·&nbsp;[🇬🇧 English](README.en.md)&nbsp;·&nbsp;🇩🇪 **Deutsch**&nbsp;·&nbsp;[🇪🇸 Español](README.es.md)

</div>

---

Automatisierter Handelsroboter für synthetische **Deriv**-Indizes (Volatility, Jump, Step,
Boom/Crash…), mit einem lokalen Web-Dashboard zur Steuerung, Überwachung und Echtzeit-Analyse der
Ergebnisse.

<p align="center">
  <img src="docs/images/dashboard.png" alt="Dashboard des Roboters" width="100%">
</p>

## Warnung

> ⚠️ **Die synthetischen Indizes von Deriv werden zufällig erzeugt.** Der Preis einer Sekunde hängt
> nicht von der Vergangenheit ab: Keine Strategie, kein Indikator kann ihn zuverlässig vorhersagen.

- 📉 Ein gewonnener Kontrakt zahlt etwa **+95 %** des Einsatzes aus, ein verlorener kostet **−100 %**.
  Man muss daher mehr als ~51,5 % der Kontrakte gewinnen, nur um keine Verluste zu machen. Auf einem
  zufälligen Markt gewinnt man 50 %.
- 💸 **Auf Dauer ist das erwartete Ergebnis ein Verlust**, unabhängig von der verwendeten Strategie.
- 🧪 Setzen Sie nur Geld ein, dessen vollständigen Verlust Sie akzeptieren. Testen Sie zuerst mehrere
  Tage im **Demo-Modus**, bevor Sie echtes Geld in Betracht ziehen.
- 🎓 Dieses Projekt dient **Bildungs- und Experimentierzwecken** (Studium algorithmischer
  Handelsstrategien, WebSocket, Echtzeit-Dashboards). Es ist **keine** Finanzberatung und **keine**
  Geldmaschine.

## Inhaltsverzeichnis

- 🚀 [Funktionen](#funktionen)
- 📸 [Screenshots](#screenshots)
- ⚙️ [Installation](#installation)
- 🔧 [Konfiguration](#konfiguration)
- 🕹️ [Nutzung](#nutzung)
- 🛡️ [Risikomanagement](#risikomanagement)
- 🧠 [Verfügbare Strategien](#verfügbare-strategien)
- 🗂️ [Projektstruktur](#projektstruktur)
- 🩺 [Fehlerbehebung](#fehlerbehebung)
- 🤝 [Mitwirken](#mitwirken)
- 📄 [Lizenz](#lizenz)

## Funktionen

- 📡 **Direkte Verbindung zur Deriv-API** (offizieller `api.derivws.com`-WebSocket), Demo- und
  Echtkonten.
- 📊 **Lokales Web-Dashboard** (http://127.0.0.1:8765): Kontostand, offene Positionen,
  Kaufhistorie, kumulierte Gewinnkurve, Statistiken, Live-Aktivitätsprotokoll.
- 🌍 **Alle Märkte gleichzeitig**: schnelle synthetische Indizes (Tick-basierte Kontrakte) und
  langsame Märkte (Gold, Forex, Kryptowährungen, Aktienindizes — Minuten-basierte Kontrakte), mit
  automatischer Erkennung geöffneter Märkte und ihrer zulässigen Kontraktlaufzeiten.
- 🧪 **Risikofreies Strategielabor**: Live-Simulation und Backtest über die letzten 20.000 Ticks, mit
  einem 95%-Konfidenzintervall für die Gewinnrate, um jede Strategie mit einem Zufallskauf (der
  Kontrollgruppe) zu vergleichen.
- 🤖 **Auto-Modus**: wählt fortlaufend das Markt-/Strategie-Paar mit dem besten simulierten Vorteil
  gegenüber seiner Gewinnschwelle.
- 🛡️ **Integriertes Risikomanagement**: fester Einsatz (keine Martingale), maximaler Tagesverlust,
  Gewinnziel, maximale aufeinanderfolgende Verluste, Mindestguthaben, Pause zwischen Trades,
  automatische Wiederaufnahme.
- 📄 **CSV-Export** der Kaufhistorie und Vergleich mit dem offiziellen Deriv-Kontoauszug.
- 🖱️ **Ein-Klick-Start** unter macOS über `lancer.command` (richtet die Python-Umgebung automatisch
  ein).

## Screenshots

| Ansicht | Beschreibung |
|---|---|
| ![Dashboard](docs/images/dashboard.png) | Gesamtansicht: Kontostand, Steuerung, analysierte Märkte, Strategielabor, Historie und Einstellungen. |

> 💡 Die Screenshots liegen in `docs/images/`. Zum Hinzufügen oder Aktualisieren siehe
> [Mitwirken → Screenshots der Oberfläche hinzufügen](#screenshots-der-oberfläche-hinzufügen).

## Installation

Voraussetzungen: **macOS**, **Python 3.10+**.

```bash
git clone https://github.com/daniel10027/RobotTracking.git
cd RobotTracking
chmod +x lancer.command
./lancer.command
```

Das Skript `lancer.command`:
1. erstellt beim ersten Start eine virtuelle Python-Umgebung (`.venv/`);
2. installiert die Abhängigkeiten (`requirements.txt`);
3. erstellt die Datei `.env` aus `modele-config.txt` und öffnet sie in TextEdit, damit Sie Ihre
   API-Tokens einfügen können;
4. startet den Roboter und öffnet das Dashboard in Ihrem Browser.

Danach können Sie einfach auf `lancer.command` im Finder doppelklicken (Rechtsklick → Öffnen, falls
macOS die Datei beim ersten Mal blockiert).

## Konfiguration

Der Roboter wird über die Datei `.env` konfiguriert (kopiert aus `modele-config.txt`, **niemals
committet** — sie enthält Ihre privaten Tokens).

### 1. Deriv-Anwendung und Tokens erstellen

1. Melden Sie sich bei [developers.deriv.com](https://developers.deriv.com) an.
2. Registrieren Sie im **Dashboard** eine Anwendung vom Typ **PAT** und notieren Sie sich die
   **App-ID**.
3. Erstellen Sie weiterhin im **Dashboard → API tokens** ein **persönliches Zugriffstoken (PAT)**
   mit der Berechtigung **trade**. Es beginnt mit `pat_` — kopieren Sie es sofort, es wird nicht
   erneut angezeigt.

> 🔒 Geben Sie Ihre API-Tokens niemals weiter. Sie sollten ausschließlich in Ihrer lokalen
> `.env`-Datei verbleiben.

### 2. `.env` ausfüllen

```dotenv
DERIV_TOKEN_DEMO=pat_...      # Ihr Token für das Demokonto
DERIV_TOKEN_REEL=             # leer lassen, solange Sie im Demo-Modus testen
DERIV_APP_ID=12345            # Ihre App-ID
MODE=demo                     # demo oder reel
SYMBOL=1HZ50V                 # Standardmarkt, oder AUTO
```

Alle verfügbaren Variablen (Einsatz, Risikogrenzen, Strategie, Port…) sind in
[`modele-config.txt`](modele-config.txt) dokumentiert und kommentiert.

## Nutzung

- ▶️ **Start / Stopp**: startet oder stoppt automatische Käufe über das Dashboard. Ein bereits
  gekaufter Kontrakt läuft bis zum Ende.
- 🔄 **Demo / Real**: Kontowechsel (der Roboter muss dafür gestoppt sein).
- 📍 **Offene Positionen**: laufender Kontrakt, Einstiegspreis, aktueller Preis, Live-Ergebnis.
- 📜 **Kaufhistorie**: Tab *Robot* (Käufe des Roboters) und *Deriv-Auszug* (offizieller
  Kontoauszug). CSV-Export verfügbar.
- 📈 **Gewinnkurve**: kumulierte Entwicklung von Gewinnen/Verlusten.
- 🗒️ **Protokoll**: Verbindungen, Käufe, Ergebnisse, Stopps, mit tatsächlicher Ausführungszeit (ms).

### Wechsel zu echtem Geld

Nur nach mehreren Tagen Demo-Tests und einer ehrlichen Betrachtung der Ergebnisse durchführen.

1. Tragen Sie `DERIV_TOKEN_REEL` in `.env` ein und starten Sie den Roboter neu.
2. Klicken Sie im Dashboard auf **Real**.
3. Klicken Sie auf **Echtgeld aktivieren…** und geben Sie die Bestätigungsphrase
   `JE PEUX TOUT PERDRE` ein (Oberfläche auf Französisch: „Ich kann alles verlieren“).
4. Überprüfen Sie Ihre Risikoeinstellungen und klicken Sie dann auf **Start**.

Diese Bestätigung wird aus Sicherheitsgründen bei jedem Start des Roboters erneut verlangt.

## Risikomanagement

Der Roboter stoppt automatisch, sobald eines dieser Limits erreicht ist (Standardwerte, änderbar
unter **Einstellungen**):

| Einstellung | Standard | Funktion |
|---|---|---|
| 💵 Einsatz pro Trade | 0,35 $ | Fester Einsatz, Deriv-Minimum. Wird nach einem Verlust nie erhöht (keine Martingale). |
| 📉 Max. Tagesverlust | 1,50 $ | Stopp, wenn der Tag −1,50 $ erreicht. |
| 📈 Tagesgewinnziel | 1,00 $ | Stopp, wenn der Tag +1,00 $ erreicht (0 = deaktiviert). |
| 🔴 Max. aufeinanderfolgende Verluste | 3 | Stopp nach 3 aufeinanderfolgenden Verlusten. |
| 🔢 Max. Trades pro Tag | 30 | Begrenzt die Gesamtzahl der Käufe. |
| 🧱 Mindestguthaben | 5,00 $ | Kein Kauf, wenn das Guthaben darunter fallen würde. |
| ⏱️ Pause zwischen Trades | 10 s | Verhindert zu schnell aufeinanderfolgende Trades. |

Der Einsatz kann niemals 10 % des Guthabens überschreiten. Die Tageszähler bleiben in `data/`
erhalten: ein Neustart des Roboters setzt sie nicht zurück.

## Verfügbare Strategien

- 📈 **Trend**: kauft in Richtung einer klaren jüngsten Bewegung.
- 📉 **Gegentrend**: das Gegenteil.
- 🧮 **RSI 14**, **Crossover gleitender Durchschnitte (EMA 5/20)**.
- 🎲 **Münzwurf**: Zufallskauf — dient als **Kontrollgruppe**, um zu beurteilen, ob eine andere
  Strategie wirklich besser ist als der Zufall.
- 🤖 **Auto**: wählt fortlaufend das Markt-/Strategie-Paar mit dem besten simulierten Vorteil
  gegenüber seiner Gewinnschwelle, über alle offenen Märkte hinweg.

Das Labor im Dashboard ermöglicht es, diese Strategien live zu simulieren (ohne etwas zu kaufen)
oder sie anhand der letzten Ticks zu backtesten, mit einem 95%-Konfidenzintervall für die
Gewinnrate.

## Projektstruktur

```
.
├── bot.py                 # Roboter + Dashboard-Server (aiohttp)
├── strategies.py          # Implementierung der Handelsstrategien
├── static/
│   └── index.html         # Dashboard-Oberfläche
├── modele-config.txt      # Konfigurationsvorlage (wird beim ersten Start zu .env kopiert)
├── requirements.txt       # Python-Abhängigkeiten
├── lancer.command         # Doppelklick-Starter (macOS)
├── docs/images/           # in diesem README verwendete Screenshots
└── data/                  # Kaufhistorie, Einstellungen, Zustand (von git ignoriert)
```

## Fehlerbehebung

| Meldung | Lösung |
|---|---|
| „Kein API-Token“ | Das Token fehlt in `.env`, oder die Datei wurde nicht gespeichert. |
| „App-ID fehlt“ / „Invalid application“ | Tragen Sie `DERIV_APP_ID` in `.env` ein und starten Sie neu. |
| „Unauthorized“ | Token ungültig, gelöscht oder ohne die Berechtigung *trade*. Erstellen Sie ein neues. |
| „Kein Demokonto für dieses Token“ | Erstellen/reaktivieren Sie Ihr Options-Demokonto bei Deriv. |
| „Verbindung nicht möglich“ | Prüfen Sie Ihre Internetverbindung; der Roboter versucht es automatisch erneut. |
| Die Seite öffnet sich nicht | Rufen Sie http://127.0.0.1:8765 auf (das Terminal muss geöffnet bleiben). |
| „Blockiert: …“ | Ein Risikolimit wurde erreicht; es setzt sich am nächsten Tag zurück, oder passen Sie die Einstellung an. |

## Mitwirken

Beiträge sind willkommen: Fehlerbehebungen, neue Strategien, Verbesserungen am Dashboard,
Übersetzungen, Dokumentation. 🙌

1. **Forken** Sie das Repository (Button **Fork** auf GitHub) und klonen Sie dann Ihren Fork:
   ```bash
   git clone https://github.com/daniel10027/RobotTracking.git
   cd RobotTracking
   ```
2. Erstellen Sie einen eigenen Branch für Ihre Änderung:
   ```bash
   git checkout -b meine-funktion
   ```
3. Richten Sie das Projekt ein (siehe [Installation](#installation)) und testen Sie Ihre Änderung
   **ausschließlich im Demo-Modus**. Committen Sie niemals ein API-Token, eine `.env`-Datei oder
   persönliche Handelsdaten (Ordner `data/`, `data_robot.log`) — sie sind bereits über `.gitignore`
   ausgeschlossen.
4. Committen Sie mit einer klaren, beschreibenden Nachricht:
   ```bash
   git commit -m "Füge MACD-Strategie hinzu"
   ```
5. Pushen Sie Ihren Branch und eröffnen Sie einen **Pull Request** gegen `main`:
   ```bash
   git push origin meine-funktion
   ```
   Beschreiben Sie im PR: das gelöste Problem oder die hinzugefügte Funktion, wie Sie es getestet
   haben (idealerweise mit einem Screenshot bei UI-Änderungen) und jegliche Auswirkung auf das
   Risikomanagement.

### Best Practices

- Halten Sie Strategien in `strategies.py`, unabhängig von der Netzwerklogik in `bot.py`.
- Jede neue Strategie muss im **Labor** simulierbar sein (verglichen mit der Kontrollgruppe
  „Münzwurf“), bevor sie für echte Käufe verwendet werden kann.
- 🚫 Keine Martingale oder irgendein Mechanismus, der den Einsatz nach einem Verlust erhöht.
- Halten Sie sich an den bestehenden Stil: Codekommentare auf Französisch, Oberfläche auf
  Französisch (im Kern ein französischsprachiges Projekt; übersetzte Dokumente beschreiben dasselbe
  Verhalten).

### Screenshots der Oberfläche hinzufügen

Die Bilder des READMEs liegen in `docs/images/`.

1. Starten Sie den Roboter (`./lancer.command`) im **Demo-Modus** und öffnen Sie
   http://127.0.0.1:8765.
2. Machen Sie einen Screenshot der Seite (Vollbild oder vollständige Browserseite).
3. Speichern Sie die Datei in `docs/images/` mit einem beschreibenden, kleingeschriebenen Namen mit
   Bindestrichen, z. B. `docs/images/labor.png` oder `docs/images/einstellungen.png`.
4. Referenzieren Sie das Bild im README mit Standard-Markdown-Syntax:
   ```markdown
   ![Beschreibung des Screenshots](docs/images/labor.png)
   ```
5. Vermeiden Sie es, ein echtes Guthaben, eine vollständige Kontonummer oder andere persönliche
   Details abzubilden — ein Screenshot im Demokonto eignet sich hervorragend.

### Einen Fehler melden

Eröffnen Sie ein [Issue](https://github.com/daniel10027/RobotTracking/issues) mit Angabe von: was
Sie getan haben, was erwartet wurde, was passiert ist, und einem Auszug aus dem **Protokoll** des
Dashboards oder aus `data_robot.log`, falls relevant (ohne jegliches API-Token, das dort ohnehin
niemals stehen sollte).

## Lizenz

Veröffentlicht unter der **MIT-Lizenz** — siehe [`LICENSE`](LICENSE). Dieses Projekt wird ohne
Gewähr zu Bildungszwecken bereitgestellt: Nutzung auf eigenes Risiko, siehe die
[Warnung](#warnung) oben.

<div align="center">

---

Gemacht mit 🤖 und ☕ · [daniel10027/RobotTracking](https://github.com/daniel10027/RobotTracking)

</div>
