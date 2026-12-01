"""
Robot de trading Deriv - application locale.

Lance un tableau de bord sur http://127.0.0.1:8765 et se connecte à l'API
WebSocket officielle de Deriv. Le jeton API est lu dans le fichier .env.

AVERTISSEMENT : les indices synthétiques (Volatility 50 (1s), etc.) sont
aléatoires par construction et le paiement d'un contrat Rise/Fall est inférieur
à la mise perdue. Aucune stratégie ne garantit un gain. Vous pouvez perdre
la totalité de votre solde.
"""
from __future__ import annotations

import asyncio
import json
import math
import re
import logging
import os
import sys
import time
import webbrowser
from collections import deque
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path

from aiohttp import web, ClientSession, WSMsgType, ClientTimeout

import strategies
from strategies import STRATEGIES, MULT_STRATEGIES

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
STATIC = BASE / "static"
TRADES_FILE = DATA / "trades.jsonl"
SETTINGS_FILE = DATA / "settings.json"
STATE_FILE = DATA / "state.json"
LABS_FILE = DATA / "labs.json"
MARKETS_FILE = DATA / "markets.json"   # dernière liste de marchés connue (évite de redemander à chaque lancement)

API_BASE = os.environ.get("DERIV_API_BASE", "https://api.derivws.com")
SHARD_SIZE = 40   # marchés par connexion publique (Deriv limite les abonnements par connexion)
PUBLIC_WS = API_BASE.replace("https://", "wss://").replace("http://", "ws://") + "/trading/v1/options/ws/public"

log = logging.getLogger("robot")

AUTO = "AUTO"            # tous les marchés
AUTO_STRAT = "auto"      # meilleure stratégie du moment
GROUP_NAMES = {
    "synthetic_index": "Indices synthétiques", "forex": "Forex", "indices": "Indices boursiers",
    "commodities": "Matières premières", "cryptocurrency": "Cryptomonnaies",
}


def _duration_secs(text: str) -> int | None:
    m = re.match(r"^(\d+)([tsmhd])$", str(text or ""))
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2)
    return {"t": n, "s": n, "m": n * 60, "h": n * 3600, "d": n * 86400}[u]


SYMBOLS = {
    "1HZ10V": "Volatility 10 (1s) Index",
    "1HZ15V": "Volatility 15 (1s) Index",
    "1HZ25V": "Volatility 25 (1s) Index",
    "1HZ30V": "Volatility 30 (1s) Index",
    "1HZ50V": "Volatility 50 (1s) Index",
    "1HZ75V": "Volatility 75 (1s) Index",
    "1HZ90V": "Volatility 90 (1s) Index",
    "1HZ100V": "Volatility 100 (1s) Index",
    "R_10": "Volatility 10 Index",
    "R_25": "Volatility 25 Index",
    "R_50": "Volatility 50 Index",
    "R_75": "Volatility 75 Index",
    "R_100": "Volatility 100 Index",
    "JD10": "Jump 10 Index",
    "JD25": "Jump 25 Index",
    "JD50": "Jump 50 Index",
    "JD75": "Jump 75 Index",
    "JD100": "Jump 100 Index",
    "stpRNG": "Step Index 100",
    "stpRNG2": "Step Index 200",
    "stpRNG3": "Step Index 300",
    "stpRNG4": "Step Index 400",
    "stpRNG5": "Step Index 500",
}


# --------------------------------------------------------------------------- #
#  Configuration
# --------------------------------------------------------------------------- #
def load_env(path: Path) -> dict:
    env = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


@dataclass
class Settings:
    symbol: str = "1HZ50V"
    stake: float = 0.35
    duration_ticks: int = 5
    strategy: str = "tendance"
    lookback_ticks: int = 20
    max_daily_loss: float = 1.50
    daily_profit_target: float = 1.00
    max_consecutive_losses: int = 3
    max_trades_per_day: int = 500
    min_balance: float = 5.00
    cooldown_seconds: float = 10.0
    auto_resume: int = 1            # 1 = pause puis reprise automatique au lieu d'un arrêt
    pause_minutes: float = 5.0      # durée de la pause après une série de pertes
    auto_min_trades: int = 30       # mode Auto : nb minimal de contrats simulés avant de choisir
    slow_duration_minutes: float = 5.0   # durée des contrats sur les marchés lents (or, forex...)
    max_open_positions: int = 3     # positions ouvertes en même temps (une par marché)
    stake_percent: float = 0.0      # 0 = mise fixe ; sinon % du solde (minimum 0,35)
    trade_type: str = "multiplier"  # "multiplier" (acheter puis revendre) ou "risefall" (Hausse/Baisse)
    markets_scope: str = "synth"    # "synth" = indices synthétiques seulement ; "all" = tous les marchés
    tp_percent: float = 10.0        # Multiplicateurs : on revend dès que le gain atteint X % de la mise
    sl_percent: float = 50.0        # Multiplicateurs : on coupe si la perte atteint X % de la mise
    dip_sigma: float = 1.0          # force de la baisse attendue avant d'acheter (en écarts-types)
    max_hold_minutes: float = 30.0  # durée max d'une position (revente forcée)
    multiplier: int = 0             # 0 = le plus petit multiplicateur proposé par Deriv (le moins risqué)
    mult_min_trades: int = 10       # contrats simulés minimum avant d'acheter (Multiplicateurs)
    fast_only: int = 0              # 1 = seulement les marchés rapides (contrats de quelques secondes)

    LIMITS = {
        "stake": (0.35, 50.0),
        "duration_ticks": (1, 10),
        "lookback_ticks": (5, 200),
        "max_daily_loss": (0.10, 1000000.0),
        "daily_profit_target": (0.0, 1000000.0),
        "max_consecutive_losses": (1, 20),
        "max_trades_per_day": (1, 100000),
        "min_balance": (0.0, 100000.0),
        "cooldown_seconds": (1.0, 3600.0),
        "auto_resume": (0, 1),
        "pause_minutes": (0.5, 1440.0),
        "auto_min_trades": (5, 10000),
        "slow_duration_minutes": (1.0, 1440.0),
        "max_open_positions": (1, 20),
        "stake_percent": (0.0, 20.0),
        "tp_percent": (1.0, 1000.0),
        "sl_percent": (5.0, 100.0),
        "dip_sigma": (0.0, 10.0),
        "max_hold_minutes": (0.0, 10080.0),
        "multiplier": (0, 5000),
        "mult_min_trades": (3, 10000),
        "fast_only": (0, 1),
    }
    CHOICES = {"trade_type": ("multiplier", "risefall"), "markets_scope": ("synth", "all")}

    def apply(self, data: dict) -> list[str]:
        """Applique des valeurs venant du .env ou du tableau de bord, bornées."""
        errors = []
        for key, raw in data.items():
            if key not in self.__dataclass_fields__ or raw in (None, ""):
                continue
            try:
                if key == "symbol":
                    if raw != AUTO and not re.match(r"^\w{2,30}$", str(raw)):
                        raise ValueError
                    self.symbol = raw
                elif key == "strategy":
                    if raw not in STRATEGIES and raw not in MULT_STRATEGIES and raw != AUTO_STRAT:
                        raise ValueError
                    self.strategy = raw
                elif key in self.CHOICES:
                    if raw not in self.CHOICES[key]:
                        raise ValueError
                    setattr(self, key, raw)
                else:
                    cur = getattr(self, key)
                    val = type(cur)(float(raw)) if isinstance(cur, int) else float(raw)
                    lo, hi = self.LIMITS[key]
                    if not lo <= val <= hi:
                        errors.append(f"{key} doit être entre {lo} et {hi}")
                        continue
                    setattr(self, key, val)
            except (ValueError, TypeError):
                errors.append(f"Valeur invalide pour {key}: {raw}")
        return errors

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


ENV_KEYS = {
    "SYMBOL": "symbol", "STAKE": "stake", "DURATION_TICKS": "duration_ticks",
    "STRATEGY": "strategy", "LOOKBACK_TICKS": "lookback_ticks",
    "MAX_DAILY_LOSS": "max_daily_loss", "DAILY_PROFIT_TARGET": "daily_profit_target",
    "MAX_CONSECUTIVE_LOSSES": "max_consecutive_losses",
    "MAX_TRADES_PER_DAY": "max_trades_per_day", "MIN_BALANCE": "min_balance",
    "COOLDOWN_SECONDS": "cooldown_seconds", "AUTO_RESUME": "auto_resume",
    "PAUSE_MINUTES": "pause_minutes", "AUTO_MIN_TRADES": "auto_min_trades",
    "SLOW_DURATION_MINUTES": "slow_duration_minutes", "MAX_OPEN_POSITIONS": "max_open_positions",
    "STAKE_PERCENT": "stake_percent", "TRADE_TYPE": "trade_type", "MARKETS_SCOPE": "markets_scope",
    "TP_PERCENT": "tp_percent", "SL_PERCENT": "sl_percent", "DIP_SIGMA": "dip_sigma",
    "MAX_HOLD_MINUTES": "max_hold_minutes", "MULTIPLIER": "multiplier", "MULT_MIN_TRADES": "mult_min_trades", "FAST_ONLY": "fast_only",
}


# --------------------------------------------------------------------------- #
#  Client WebSocket Deriv
# --------------------------------------------------------------------------- #
class DerivError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class DerivClient:
    def __init__(self, on_message):
        self.on_message = on_message
        self.ws = None
        self._session: ClientSession | None = None
        self._req_id = 0
        self._pending: dict[int, asyncio.Future] = {}

    async def connect(self, url: str):
        if self._session is None:
            self._session = ClientSession(timeout=ClientTimeout(total=None, connect=15))
        self.ws = await self._session.ws_connect(url, heartbeat=20, autoping=True,
                                                 max_msg_size=8 * 1024 * 1024)

    async def close(self):
        if self.ws is not None and not self.ws.closed:
            await self.ws.close()
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def send(self, payload: dict, timeout: float = 15.0) -> dict:
        """Envoie une requête et attend la réponse correspondante (req_id)."""
        if self.ws is None or self.ws.closed:
            raise DerivError("NotConnected", "Pas de connexion à Deriv")
        self._req_id += 1
        rid = self._req_id
        payload = {**payload, "req_id": rid}
        fut = asyncio.get_running_loop().create_future()
        self._pending[rid] = fut
        await self.ws.send_str(json.dumps(payload))
        try:
            msg = await asyncio.wait_for(fut, timeout)
        finally:
            self._pending.pop(rid, None)
        if "error" in msg:
            raise DerivError(msg["error"].get("code", "Erreur"), msg["error"].get("message", ""))
        return msg

    async def _keepalive(self):
        # Deriv ferme les connexions inactives : un « ping » applicatif toutes les 15 s les garde ouvertes.
        try:
            while self.ws is not None and not self.ws.closed:
                await asyncio.sleep(15)
                try:
                    await self.send({"ping": 1}, timeout=10)
                except (DerivError, asyncio.TimeoutError, ConnectionError):
                    pass
        except asyncio.CancelledError:
            pass

    async def listen(self):
        pinger = asyncio.create_task(self._keepalive())
        try:
            await self._listen()
        finally:
            pinger.cancel()

    async def _listen(self):
        async for m in self.ws:
            if m.type != WSMsgType.TEXT:
                if m.type in (WSMsgType.CLOSED, WSMsgType.ERROR):
                    break
                continue
            msg = json.loads(m.data)
            rid = msg.get("req_id")
            fut = self._pending.get(rid) if rid is not None else None
            # La première réponse d'un abonnement résout la requête ;
            # toutes les mises à jour passent aussi par on_message.
            if fut is not None and not fut.done():
                fut.set_result(msg)
            await self.on_message(msg)
        for fut in self._pending.values():
            if not fut.done():
                fut.set_exception(DerivError("Disconnected", "Connexion perdue"))


# --------------------------------------------------------------------------- #
#  Robot
# --------------------------------------------------------------------------- #
class Robot:
    def __init__(self, env: dict):
        self.env = env
        self.mode = env.get("MODE", "demo").lower()
        if self.mode not in ("demo", "reel"):
            self.mode = "demo"
        self.tokens = {
            "demo": env.get("DERIV_TOKEN_DEMO", "") or env.get("DERIV_TOKEN", ""),
            "reel": env.get("DERIV_TOKEN_REEL", "") or env.get("DERIV_TOKEN_REAL", ""),
        }
        self.token = self.tokens[self.mode]
        app_id = (env.get("DERIV_APP_ID") or "").strip()
        # 1089 était l'identifiant public de l'ancienne API : il est refusé par la nouvelle.
        self.app_id = "" if app_id == "1089" else app_id
        self.client = DerivClient(self.on_deriv_message)   # compte + achats (OTP)
        self.market = DerivClient(self.on_deriv_message)   # prix (public)
        self._http: ClientSession | None = None
        self.market_connected = False
        self._shard_tasks: list[asyncio.Task] = []
        self._discovered_at = 0.0
        self.max_stake = 1000.0   # mise maximale acceptée par Deriv (mise à jour si Deriv en annonce une autre)
        self._market_task: asyncio.Task | None = None
        self.last_tick_at = time.time()
        self._market_attempt_at = time.time()
        self.catalog_fresh = False

        self.settings = Settings()
        self.settings.apply({ENV_KEYS[k]: v for k, v in env.items() if k in ENV_KEYS})
        if SETTINGS_FILE.exists():
            try:
                self.settings.apply(json.loads(SETTINGS_FILE.read_text()))
            except Exception:
                pass

        self.connected = False
        self.account: dict = {}
        self.balance: float | None = None
        self.currency = "USD"
        self.running = False
        self.real_confirmed = False
        self.stop_reason = ""
        self.open_positions: dict[int, dict] = {}
        self.trades: list[dict] = self._load_trades()
        self.events: deque = deque(maxlen=200)
        self.last_trade_time = 0.0
        self.buying = False
        self.last_latency_ms: float | None = None
        self.last_tick_latency_ms: float | None = None
        self.clients: set[web.WebSocketResponse] = set()
        self.streak_reset_at = 0.0
        # Catalogue des marchés : rempli automatiquement depuis Deriv au démarrage.
        self.catalog: dict[str, dict] = {}
        self.labs: dict[str, strategies.Lab] = {}
        self.mlabs: dict[str, strategies.MultLab] = {}
        self._saved_labs = self._load_labs()
        self.markets: dict[str, deque] = {}
        self.bars: dict[str, deque] = {}
        for sym, name in SYMBOLS.items():
            self._add_market(sym, {"name": name, "group": "Indices synthétiques", "kind": "tick",
                                   "min_secs": 1, "payout": None})
        self.display_symbol = self.settings.symbol if self.settings.symbol in self.catalog else "1HZ50V"
        self.manual_display_until = 0.0
        self._pick_cache = (0.0, None)
        self.paused_until = 0.0
        self.pause_reason = ""
        self.ticks = self.markets[self.display_symbol]
        self.payout_ratio = 0.89      # mis à jour avec le vrai paiement de chaque achat
        self.backtest_result: dict | None = None
        self.backtest_running = False
        self.resume_on_connect = False
        if STATE_FILE.exists():
            try:
                st = json.loads(STATE_FILE.read_text())
                self.streak_reset_at = float(st.get("streak_reset_at", 0))
                # Reprise automatique après un redémarrage : uniquement en démo.
                self.resume_on_connect = bool(st.get("running")) and self.mode == "demo"
            except Exception:
                pass
        self._dirty = True

    # ---------- utilitaires ----------
    def event(self, text: str, level: str = "info"):
        self.events.appendleft({"t": time.time(), "level": level, "text": text})
        getattr(log, "warning" if level in ("warn", "error") else "info")(text)
        self._dirty = True

    def lab_signature(self) -> list:
        st = self.settings
        return [3, st.duration_ticks, st.lookback_ticks, st.slow_duration_minutes, st.cooldown_seconds,
                st.tp_percent, st.sl_percent, st.dip_sigma, st.max_hold_minutes, st.multiplier]

    def _load_labs(self) -> dict:
        try:
            d = json.loads(LABS_FILE.read_text())
            if d.get("sig") == self.lab_signature() and time.time() - d.get("at", 0) < 7 * 86400:
                return d.get("labs") or {}
        except Exception:
            pass
        return {}

    def save_labs(self):
        try:
            tmp = LABS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"at": time.time(), "sig": self.lab_signature(),
                                       "labs": {**{s: l.to_dict() for s, l in self.labs.items()},
                                                **{"m:" + s: l.to_dict() for s, l in self.mlabs.items()}}}))
            tmp.replace(LABS_FILE)
        except OSError:
            pass

    def save_state(self):
        try:
            STATE_FILE.write_text(json.dumps({"streak_reset_at": self.streak_reset_at, "running": self.running}))
        except OSError:
            pass

    def _load_trades(self) -> list[dict]:
        DATA.mkdir(exist_ok=True)
        out = []
        if TRADES_FILE.exists():
            for line in TRADES_FILE.read_text(encoding="utf-8").splitlines():
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
        return out

    def _save_trade(self, trade: dict):
        with TRADES_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(trade, ensure_ascii=False) + "\n")

    def _account_trades(self) -> list[dict]:
        lid = self.account.get("loginid")
        return [t for t in self.trades if not lid or t.get("loginid") == lid]

    def _today_trades(self) -> list[dict]:
        today = datetime.now().strftime("%Y-%m-%d")
        return [t for t in self._account_trades()
                if datetime.fromtimestamp(t["sell_time"]).strftime("%Y-%m-%d") == today]

    @property
    def is_real_account(self) -> bool:
        return bool(self.account) and not self.account.get("is_virtual", 1)

    # ---------- statistiques ----------
    def stats(self) -> dict:
        def summarize(trades):
            wins = [t for t in trades if t["profit"] > 0]
            losses = [t for t in trades if t["profit"] <= 0]
            pnl = sum(t["profit"] for t in trades)
            staked = sum(t["buy_price"] for t in trades)
            return {
                "trades": len(trades), "wins": len(wins), "losses": len(losses),
                "win_rate": (len(wins) / len(trades) * 100) if trades else 0.0,
                "pnl": round(pnl, 2),
                "gross_win": round(sum(t["profit"] for t in wins), 2),
                "gross_loss": round(sum(t["profit"] for t in losses), 2),
                "staked": round(staked, 2),
                "best": round(max((t["profit"] for t in trades), default=0.0), 2),
                "worst": round(min((t["profit"] for t in trades), default=0.0), 2),
                "avg_payout_pct": round(
                    sum((t["payout"] / t["buy_price"] - 1) * 100 for t in wins) / len(wins), 1
                ) if wins else None,
            }
        today = self._today_trades()
        streak = 0
        # Série de pertes : seulement les contrats du type actuel (Multiplicateurs ou Hausse/Baisse).
        same = (lambda t: (t.get("direction") == "MULTUP") == self.is_mult)
        for t in reversed([t for t in today if t["sell_time"] > self.streak_reset_at and same(t)]):
            if t["profit"] > 0:
                break
            streak += 1
        return {"today": summarize(today), "all": summarize(self._account_trades()),
                "consecutive_losses": streak}

    # ---------- gestion du risque ----------
    def risk_status(self) -> tuple[str, str] | None:
        """Renvoie (type, raison) si un achat est interdit, sinon None.
        type = "hard" (arrêt), "streak" (pause courte), "day" (pause jusqu'à demain)."""
        s = self.settings
        st = self.stats()
        today = st["today"]
        if not self.account:
            return ("hard", "Compte non connecté")
        if self.mode == "demo" and self.is_real_account:
            return ("hard", "Le jeton DEMO pointe vers un compte RÉEL : trading refusé")
        if self.is_real_account and not self.real_confirmed:
            return ("hard", "Mode réel non confirmé dans le tableau de bord")
        stake = self.effective_stake()
        if self.balance is not None and self.balance - stake < s.min_balance:
            return ("hard", f"Solde trop bas (plancher {s.min_balance:.2f} {self.currency})")
        cap = 0.20 if not self.is_real_account else 0.10   # démo : jusqu'à 20 % ; réel : 10 % maximum
        if self.balance is not None and stake > self.balance * cap + 0.01 and stake > 0.35:
            return ("hard", f"Mise supérieure à {cap * 100:.0f} % du solde : réduisez la mise")
        if today["pnl"] <= -abs(s.max_daily_loss):
            return ("day", f"Perte du jour atteinte ({today['pnl']:.2f} {self.currency})")
        if s.daily_profit_target > 0 and today["pnl"] >= s.daily_profit_target:
            return ("day", f"Objectif de gain du jour atteint (+{today['pnl']:.2f} {self.currency})")
        if today["trades"] >= s.max_trades_per_day:
            return ("day", f"Nombre maximum d'achats du jour atteint ({today['trades']})")
        if st["consecutive_losses"] >= s.max_consecutive_losses:
            return ("streak", f"{st['consecutive_losses']} pertes d'affilée")
        return None

    def risk_check(self) -> str | None:
        r = self.risk_status()
        return r[1] if r else None

    # ---------- stratégie ----------
    def _add_market(self, sym: str, info: dict):
        self.catalog[sym] = info
        if sym not in self.labs:
            lab = strategies.Lab()
            if sym in self._saved_labs:   # reprendre la simulation d'avant le redémarrage
                lab.load(self._saved_labs.pop(sym))
            self.labs[sym] = lab
        if sym not in self.mlabs:
            ml = strategies.MultLab()
            if "m:" + sym in self._saved_labs:
                ml.load(self._saved_labs.pop("m:" + sym))
            self.mlabs[sym] = ml
        self.markets.setdefault(sym, deque(maxlen=600))
        self.bars.setdefault(sym, deque(maxlen=400))

    @property
    def symbols(self) -> dict[str, str]:
        return {k: v["name"] for k, v in self.catalog.items()}

    @property
    def is_mult(self) -> bool:
        return self.settings.trade_type == "multiplier"

    def tradable_here(self, sym: str) -> bool:
        info = self.catalog.get(sym, {})
        if self.is_mult:
            return bool(info.get("mult_ok"))
        if self.settings.fast_only and info.get("kind") != "tick":
            return False
        # Jamais d'achat sur un paiement deviné : il faut le taux réel annoncé par Deriv.
        return info.get("callput", True) and bool(info.get("payout_dir"))

    def market_list(self) -> list[str]:
        if self.settings.symbol == AUTO:
            return [s for s in self.catalog if self.tradable_here(s)]
        return [self.settings.symbol] if self.settings.symbol in self.catalog else []

    def strategy_list(self) -> list[str]:
        if self.is_mult:
            return ["repli"]
        if self.settings.strategy == AUTO_STRAT or self.settings.strategy not in STRATEGIES:
            return [k for k in STRATEGIES if k != "aleatoire"]
        return [self.settings.strategy]

    def lab_for(self, sym: str):
        return self.mlabs[sym] if self.is_mult else self.labs[sym]

    def mult_for(self, sym: str) -> int:
        info = self.catalog.get(sym, {})
        allowed = info.get("mults") or []
        want = int(self.settings.multiplier)
        if want and (not allowed or want in allowed):
            return want
        return int(info.get("mult_ok") or (min(allowed) if allowed else 100))

    def mult_params(self, sym: str) -> dict:
        st = self.settings
        stake = self.effective_stake()
        return {"stake": stake, "mult": self.mult_for(sym),
                "comm_rate": self.catalog.get(sym, {}).get("mult_comm", 0.0005),
                "tp": stake * st.tp_percent / 100, "sl": stake * st.sl_percent / 100,
                "max_hold": st.max_hold_minutes * 60 if st.max_hold_minutes > 0 else 1e12, "cooldown": int(max(1, st.cooldown_seconds)),
                "lookback": st.lookback_ticks, "dip_sigma": st.dip_sigma}

    def tick_series(self, sym: str) -> list[float]:
        return [q for _, q in self.markets.get(sym, ())]

    def dir_payout(self, sym: str):
        info = self.catalog.get(sym, {})
        d = {k: v for k, v in (info.get("payout_dir") or {}).items() if v}
        if d:
            return d
        return info.get("payout") or (0.89 if info.get("kind") == "tick" else 0.80)

    def market_payout(self, sym: str) -> float:
        return strategies.mean_ratio(self.dir_payout(sym))

    def contract_duration(self, sym: str) -> tuple[int, str]:
        """Durée du contrat pour ce marché : en ticks (rapide) ou en minutes (lent)."""
        info = self.catalog.get(sym, {})
        if info.get("kind") == "tick":
            return (max(1, int(self.settings.duration_ticks)), "t")
        mins = max(self.settings.slow_duration_minutes, math.ceil(info.get("min_secs", 60) / 60))
        return (int(math.ceil(mins)), "m")

    def lab_params(self, sym: str) -> tuple[int, int]:
        n, unit = self.contract_duration(sym)
        if unit == "t":
            return n, int(max(1, self.settings.cooldown_seconds))
        return n, 1  # bougies d'une minute : 1 bougie de pause

    def series(self, sym: str) -> list[float]:
        """Prix utilisés par les stratégies : ticks (rapide) ou clôtures de bougies 1 min (lent)."""
        if self.catalog.get(sym, {}).get("kind") == "tick":
            return [q for _, q in self.markets.get(sym, ())]
        b = list(self.bars.get(sym, ()))
        return [c for _, c in b[:-1]]  # bougies terminées seulement

    def effective_stake(self) -> float:
        s = self.settings
        floor = 1.0 if s.trade_type == "multiplier" else 0.35   # mise minimale Deriv
        if s.stake_percent > 0 and self.balance:
            # arrondi vers le bas : la mise ne dépasse jamais le pourcentage demandé
            return max(floor, min(self.max_stake, math.floor(self.balance * s.stake_percent) / 100))
        return max(floor, round(s.stake, 2))

    def auto_pick(self, exclude: set | None = None) -> dict | None:
        """Choisit le couple (marché, stratégie) dont l'avance sur le seuil de rentabilité
        simulée récemment est la plus grande."""
        s = self.settings
        exclude = exclude or set()
        if s.symbol != AUTO and (self.is_mult or s.strategy != AUTO_STRAT):
            if s.symbol in exclude:
                return None
            strat = "repli" if self.is_mult else s.strategy
            return {"symbol": s.symbol, "strategy": strat, "reason": "manuel", "tradable": True}
        min_trades = s.mult_min_trades if self.is_mult else s.auto_min_trades
        best = None
        for sym in self.market_list():
            if sym in exclude:
                continue
            lab = (self.mlabs if self.is_mult else self.labs).get(sym)
            if lab is None:
                continue
            pay = self.market_payout(sym)
            for name in self.strategy_list():
                r = lab.sims[name].summary(pay)
                need = r["needed"] if self.is_mult else strategies.needed_win_rate(pay)
                if r["trades"] < min_trades or r["win_rate"] is None:
                    continue
                edge = r["win_rate"] - need
                if best is None or edge > best["edge"]:
                    best = {"symbol": sym, "strategy": name, "win_rate": r["win_rate"], "needed": need,
                            "trades": r["trades"], "ci_low": r["ci_low"], "edge": edge}
        if best is None:
            return None
        best["tradable"] = best["edge"] >= 0
        best["reason"] = "au-dessus du seuil" if best["tradable"] else "sous le seuil"
        return best

    def cached_pick(self) -> dict | None:
        t, pick = self._pick_cache
        if time.time() - t > 1.0:
            pick = self.auto_pick(set(p["symbol"] for p in self.open_positions.values()))
            self._pick_cache = (time.time(), pick)
        return pick

    def signal(self) -> str | None:
        pick = self.cached_pick()
        if not pick:
            return None
        if self.is_mult:
            ok = strategies.dip_signal(self.tick_series(pick["symbol"]), self.settings.lookback_ticks,
                                       self.settings.dip_sigma)
            return "MULTUP" if ok else None
        return strategies.signal(pick["strategy"], self.series(pick["symbol"]), self.settings.lookback_ticks)

    # ---------- cycle Deriv ----------
    # Nouvelle API Deriv (api.derivws.com) :
    #  - prix : WebSocket public, sans authentification ;
    #  - compte et achats : REST (jeton PAT + App ID) -> OTP à usage unique -> WebSocket authentifié.
    async def run_market_forever(self):
        delay = 1
        while True:
            listener = None
            self._market_attempt_at = time.time()
            try:
                await self.market.connect(PUBLIC_WS)
                listener = asyncio.create_task(self.market.listen())
                await self.subscribe_ticks()
                delay = 1
                await listener
                self.event("Flux de prix coupé par Deriv : reconnexion (la simulation est conservée)", "warn")
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.event(f"Flux de prix interrompu : {e} (reconnexion, simulation conservée)", "warn")
            finally:
                if listener is not None and not listener.done():
                    listener.cancel()
                if self.market.ws is not None and not self.market.ws.closed:
                    await self.market.ws.close()
            self.market_connected = False
            self._dirty = True
            await asyncio.sleep(delay)
            delay = min(delay * 2, 10)

    async def run_forever(self):
        delay = 2
        while True:
            if not self.token:
                self.event("Aucun jeton API dans le fichier .env : affichage des prix seulement", "warn")
                while not self.token:
                    await asyncio.sleep(1)
            try:
                url = await self._get_trading_url()
                await self.client.connect(url)
                self.connected = True
                self.event("Connecté au compte Deriv")
                listener = asyncio.create_task(self.client.listen())
                await self._after_connect()
                delay = 2
                await listener
            except asyncio.CancelledError:
                raise
            except DerivError as e:
                self.event(f"Erreur Deriv : {e.message}", "error")
                if e.code in ("Unauthorized", "InvalidToken", "AuthorizationRequired", "NoAccount", "AppId"):
                    self.running = False
                    delay = max(delay, 30)
            except Exception as e:  # réseau, DNS...
                self.event(f"Connexion impossible : {e}", "error")
            self.connected = False
            self.buying = False
            self._dirty = True
            if self.stop_reason == "Changement de compte":
                delay = 0.2
                self.stop_reason = ""
            else:
                self.event(f"Compte déconnecté. Nouvelle tentative dans {delay:.0f} s", "warn")
            await asyncio.sleep(delay)
            delay = min(delay * 2, 15)

    async def _rest(self, method: str, path: str, body: dict | None = None) -> dict:
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        if self.app_id:
            headers["Deriv-App-ID"] = self.app_id
        if self._http is None:
            self._http = ClientSession(timeout=ClientTimeout(total=20))
        async with self._http.request(method, API_BASE + path, headers=headers, json=body) as r:
            try:
                data = await r.json(content_type=None)
            except Exception:
                data = {"raw": (await r.text())[:300]}
            if r.status >= 400:
                errs = (data or {}).get("errors") or [{}]
                msg = errs[0].get("message") or data.get("raw") or f"HTTP {r.status}"
                code = errs[0].get("code") or f"HTTP{r.status}"
                if "App" in msg and ("ID" in msg or "application" in msg.lower()):
                    msg += " : renseignez votre App ID (DERIV_APP_ID) dans le fichier .env"
                    code = "AppId"
                elif r.status == 401:
                    code = "Unauthorized"
                raise DerivError(code, msg)
            return data

    @staticmethod
    def _parse_accounts(resp) -> list[dict]:
        items = resp.get("data", resp) if isinstance(resp, dict) else resp
        if isinstance(items, dict):
            items = items.get("accounts") or items.get("items") or [items]
        out = []
        for a in items or []:
            if not isinstance(a, dict):
                continue
            aid = a.get("account_id") or a.get("id") or a.get("loginid") or a.get("accountId")
            if not aid:
                continue
            kind = str(a.get("account_type") or a.get("type") or a.get("accountType") or "").lower()
            demo = (kind in ("demo", "virtual")) or bool(a.get("is_virtual")) or str(aid).upper().startswith(("VR", "DEM", "DOT"))
            out.append({"id": str(aid), "demo": demo, "currency": a.get("currency") or "USD",
                        "balance": a.get("balance"), "raw_keys": sorted(a.keys())})
        return out

    async def _get_trading_url(self) -> str:
        if not self.app_id:
            raise DerivError("AppId", "App ID manquant : mettez DERIV_APP_ID=... dans le fichier .env "
                                      "(à créer sur developers.deriv.com)")
        accounts = self._parse_accounts(await self._rest("GET", "/trading/v1/options/accounts"))
        if not accounts:
            raise DerivError("NoAccount", "Aucun compte Options trouvé pour ce jeton")
        want_demo = self.mode == "demo"
        forced = self.env.get("DERIV_ACCOUNT_ID_" + ("DEMO" if want_demo else "REEL"), "")
        chosen = next((a for a in accounts if a["id"] == forced), None) if forced else None
        if chosen is None:
            same = [a for a in accounts if a["demo"] == want_demo]
            def bal(a):
                try:
                    return float(a["balance"] or 0)
                except (TypeError, ValueError):
                    return 0.0
            # Plusieurs comptes du même type : on prend celui qui a le plus gros solde.
            chosen = max(same, key=bal) if same else None
            if len(same) > 1:
                self.event("Comptes " + ("démo" if want_demo else "réels") + " vus : " + ", ".join(
                    f"{a['id']} ({bal(a):.2f} {a['currency']})" for a in same))
        if chosen is None:
            listing = ", ".join(f"{a['id']} ({'démo' if a['demo'] else 'réel'})" for a in accounts)
            raise DerivError("NoAccount", f"Aucun compte {'démo' if want_demo else 'réel'} pour ce jeton. "
                                          f"Comptes vus : {listing}")
        self.account = {"loginid": chosen["id"], "is_virtual": 1 if chosen["demo"] else 0,
                        "currency": chosen["currency"]}
        self.currency = chosen["currency"]
        if chosen["balance"] is not None:
            try:
                self.balance = float(chosen["balance"])
            except (TypeError, ValueError):
                pass
        otp = await self._rest("POST", f"/trading/v1/options/accounts/{chosen['id']}/otp")
        url = (otp.get("data") or {}).get("url") or otp.get("url")
        if not url:
            raise DerivError("OTP", "Réponse OTP inattendue de Deriv")
        # Le WebSocket indique lui-même s'il est démo ou réel : c'est la source la plus sûre.
        if "/ws/real" in url:
            self.account["is_virtual"] = 0
        elif "/ws/demo" in url:
            self.account["is_virtual"] = 1
        return url

    async def _after_connect(self):
        a = self.account
        kind = "DÉMO" if a.get("is_virtual") else "RÉEL"
        r = await self.client.send({"balance": 1, "subscribe": 1})
        b = r.get("balance") or {}
        if "balance" in b:
            self.balance = float(b["balance"])
            self.currency = b.get("currency") or self.currency
        bal = f"{self.balance:.2f} {self.currency}" if self.balance is not None else "?"
        self.event(f"Compte {a.get('loginid')} ({kind}) connecté, solde {bal}")
        if self.mode == "demo" and not a.get("is_virtual"):
            self.event("ATTENTION : mode démo mais le compte est RÉEL. Le robot ne passera aucun ordre.", "error")
        if self.resume_on_connect and not self.is_real_account:
            self.resume_on_connect = False
            self.running = True
            self.stop_reason = ""
            self.event("Reprise automatique : le robot tournait avant le redémarrage (démo)", "good")
        # Reprendre le suivi des contrats encore ouverts.
        for cid in list(self.open_positions):
            await self.client.send({"proposal_open_contract": 1, "contract_id": cid, "subscribe": 1})

    async def switch_mode(self, mode: str) -> str | None:
        """Bascule démo <-> réel : change de jeton et se reconnecte."""
        if mode not in ("demo", "reel"):
            return "Mode inconnu"
        if mode == self.mode:
            return None
        if self.open_positions or self.buying:
            return "Attendez la fin des positions ouvertes avant de changer de compte"
        if not self.tokens[mode]:
            var = "DERIV_TOKEN_REEL" if mode == "reel" else "DERIV_TOKEN_DEMO"
            return f"Aucun jeton {var} dans le fichier .env"
        self.running = False
        self.real_confirmed = False
        self.mode = mode
        self.token = self.tokens[mode]
        self.account = {}
        self.balance = None
        self.stop_reason = "Changement de compte"
        self.event(f"Passage en mode {'RÉEL' if mode == 'reel' else 'DÉMO'} : reconnexion…", "warn")
        if self.client.ws is not None and not self.client.ws.closed:
            await self.client.ws.close()  # run_forever se reconnecte avec le nouveau jeton
        return None

    async def market_send(self, payload: dict, timeout: float = 30, client: "DerivClient | None" = None) -> dict:
        """Requête sur un canal public, avec nouvelles tentatives si Deriv limite le débit."""
        client = client or self.market
        delay = 1.0
        for attempt in range(6):
            try:
                return await client.send(payload, timeout=timeout)
            except DerivError as e:
                limited = "limit" in e.message.lower() or "limit" in e.code.lower()
                if not limited or attempt == 5:
                    raise
            await asyncio.sleep(delay)
            delay = min(delay * 2, 20)
        raise DerivError("RateLimit", "Limite de débit Deriv")

    async def discover_markets(self):
        """Interroge Deriv : quels marchés sont ouverts, et avec quelles durées de contrat Hausse/Baisse."""
        try:
            r = await self.market_send({"active_symbols": "brief"})
        except Exception as e:
            cached = self._load_market_cache()
            if cached:
                for sym, info in cached.items():
                    self._add_market(sym, info)
                self.event(f"Liste des marchés momentanément refusée par Deriv : utilisation de la dernière "
                           f"liste connue ({len(cached)} marchés)", "warn")
            else:
                self.event(f"Liste des marchés indisponible ({e}) : indices synthétiques seulement. "
                           f"Nouvel essai dans 3 min.", "warn")
                asyncio.get_running_loop().call_later(180, lambda: asyncio.ensure_future(self._retry_discovery()))
            return
        actives = [a for a in r.get("active_symbols", [])
                   if a.get("exchange_is_open") and not a.get("is_trading_suspended")]
        if self.settings.markets_scope == "synth":
            actives = [a for a in actives if a.get("market") == "synthetic_index"]
        sem = asyncio.Semaphore(3)
        found: dict[str, dict] = {}

        async def probe(a):
            sym = a.get("underlying_symbol") or a.get("symbol")
            async with sem:
                try:
                    c = await self.market_send({"contracts_for": sym})
                except Exception:
                    return
            tick_ok, intraday_min, mults = False, None, None
            for k in (c.get("contracts_for") or {}).get("available", []):
                if k.get("contract_type") == "MULTUP":
                    rng = k.get("multiplier_range") or k.get("multipliers") or []
                    mults = sorted({int(x) for x in rng if str(x).replace(".", "", 1).isdigit()}) or []
                    continue
                if k.get("contract_type") not in ("CALL", "PUT") or k.get("contract_category") != "callput":
                    continue
                if k.get("barriers", 1) not in (0, 1) and k.get("barrier_category") not in (None, "euro_atm"):
                    continue
                d = _duration_secs(k.get("min_contract_duration", ""))
                if k.get("expiry_type") == "tick":
                    tick_ok = True
                elif k.get("expiry_type") == "intraday" and d is not None:
                    intraday_min = d if intraday_min is None else min(intraday_min, d)
            callput = True
            if tick_ok:
                kind, min_secs = "tick", 1
            elif intraday_min is not None and intraday_min <= 3600:
                kind, min_secs = "minute", max(60, intraday_min)
            elif mults is not None:
                kind, min_secs, callput = "tick", 1, False   # seulement des Multiplicateurs
            else:
                return
            found[sym] = {"name": a.get("underlying_symbol_name") or sym, "kind": kind,
                          "min_secs": min_secs, "payout": None, "callput": callput,
                          "mult_avail": mults is not None, "mults": mults or [],
                          "mult_ok": min(mults) if mults else None,
                          "market": a.get("market", ""),
                          "group": GROUP_NAMES.get(a.get("market"), a.get("market", "")),
                          "submarket": a.get("submarket", "")}

        await asyncio.gather(*(probe(a) for a in actives))
        if not found:
            self.event("Aucun marché trouvé : indices synthétiques seulement", "warn")
            return
        for sym in list(self.catalog):
            if sym not in found and not self.open_positions_for(sym):
                self.catalog.pop(sym, None)
        for sym, info in found.items():
            old = self.catalog.get(sym) or {}
            if old.get("payout_dir"):   # garder les paiements déjà mesurés
                info["payout_dir"] = old["payout_dir"]
                info["payout"] = old.get("payout")
            for k in ("mult_ok", "mult_comm"):
                if k in old:
                    info[k] = old[k]
            self._add_market(sym, info)
        try:
            MARKETS_FILE.write_text(json.dumps({"at": time.time(), "markets": found}))
        except OSError:
            pass
        n_tick = sum(1 for v in found.values() if v["kind"] == "tick")
        n_mult = sum(1 for v in found.values() if v.get("mult_avail"))
        self.event(f"Multiplicateurs disponibles sur {n_mult} marchés")
        self.event(f"{len(found)} marchés ouverts trouvés : {n_tick} rapides (ticks), "
                   f"{len(found) - n_tick} lents (minutes)")

    def _load_market_cache(self) -> dict:
        try:
            d = json.loads(MARKETS_FILE.read_text())
            if time.time() - d.get("at", 0) < 3 * 86400:
                mk = d.get("markets") or {}
                if self.settings.markets_scope == "synth":
                    mk = {k: v for k, v in mk.items()
                          if v.get("market", "synthetic_index") == "synthetic_index"
                          and v.get("group") == GROUP_NAMES.get("synthetic_index")}
                return mk
        except Exception:
            pass
        return {}

    async def _retry_discovery(self):
        self.catalog_fresh = False
        if self.market.ws is not None and not self.market.ws.closed:
            await self.market.ws.close()   # la boucle des prix se reconnecte et refait la découverte

    def open_positions_for(self, sym: str) -> bool:
        return any(p["symbol"] == sym for p in self.open_positions.values())

    async def probe_payouts(self, only_missing: bool = False):
        """Demande à Deriv le paiement réel de chaque marché (simple cotation, aucun achat)."""
        sem = asyncio.Semaphore(2)

        async def one(sym, ctype):
            n, unit = self.contract_duration(sym)
            async with sem:
                try:
                    r = await self.market_send({
                        "proposal": 1, "amount": self.effective_stake(), "basis": "stake",
                        "contract_type": ctype, "currency": self.currency or "USD",
                        "duration": n, "duration_unit": unit, "underlying_symbol": sym}, timeout=20)
                    pr = r.get("proposal") or {}
                    ratio = float(pr["payout"]) / float(pr.get("ask_price") or self.effective_stake()) - 1
                    if 0.01 < ratio < 20 and sym in self.catalog:
                        self.catalog[sym].setdefault("payout_dir", {})[ctype] = ratio
                        self.catalog[sym]["payout"] = self.market_payout(sym)
                except Exception:
                    pass

        todo = [sym for sym in list(self.catalog) if self.catalog[sym].get("callput", True)
                and (not only_missing or len(self.catalog[sym].get("payout_dir") or {}) < 2)]
        if not self.is_mult:
            await asyncio.gather(*(one(sym, c) for sym in todo for c in ("CALL", "PUT")))

        async def mult(sym):
            info = self.catalog.get(sym) or {}
            tries = list(info.get("mults") or []) or [100, 50, 40, 20, 10, 200, 5, 1000]
            want = int(self.settings.multiplier)
            if want:
                tries = [want] + [m for m in tries if m != want]
            stake = 10.0   # simple cotation pour connaître la commission (proportionnelle à la mise)
            async with sem:
                last = ""
                for m in tries[:4]:
                    try:
                        r = await self.market_send({
                            "proposal": 1, "amount": stake, "basis": "stake", "contract_type": "MULTUP",
                            "currency": self.currency or "USD", "multiplier": m, "underlying_symbol": sym},
                            timeout=20)
                        pr = r.get("proposal") or {}
                        comm = float(pr.get("commission") or 0)
                        info["mult_ok"] = m
                        info["mult_comm"] = comm / (stake * m) if comm > 0 else 0.0005
                        return
                    except DerivError as e:
                        last = e.message
                    except Exception as e:
                        last = str(e)
                info["mult_err"] = last

        mtodo = [sym for sym in list(self.catalog) if self.catalog[sym].get("mult_avail")
                 and (not only_missing or "mult_comm" not in self.catalog[sym])]
        await asyncio.gather(*(mult(sym) for sym in mtodo))
        n_ok = sum(1 for v in self.catalog.values() if v.get("mult_ok"))
        if mtodo:
            errs = [v.get("mult_err") for v in self.catalog.values() if v.get("mult_err") and not v.get("mult_ok")]
            self.event(f"Multiplicateurs prêts sur {n_ok} marchés"
                       + (f" (refus Deriv : {errs[0]})" if errs and not n_ok else ""),
                       "good" if n_ok else "warn")
        if self.is_mult:
            await asyncio.gather(*(one(sym, c) for sym in todo for c in ("CALL", "PUT")))
        known = sum(1 for v in self.catalog.values() if v.get("payout_dir"))
        self.event(f"Taux de paiement récupérés pour {known} marchés sur {len(self.catalog)}")
        self._dirty = True

    async def _subscribe_group(self, client: "DerivClient", syms: list[str]):
        failed = []
        for sym in syms:
            if client.ws is None or client.ws.closed:
                raise DerivError("Disconnected", "Connexion perdue pendant les abonnements")
            try:
                await self.market_send({"ticks": sym, "subscribe": 1}, client=client)
            except DerivError as e:
                if e.code in ("NotConnected", "Disconnected"):
                    raise
                failed.append(f"{self.catalog.get(sym, {}).get('name', sym)} ({e.message})")
            except asyncio.TimeoutError:
                failed.append(f"{self.catalog.get(sym, {}).get('name', sym)} (délai dépassé)")
        if failed:
            self.event(f"{len(failed)} marché(s) sans prix en direct : " + ", ".join(failed[:5])
                       + (" …" if len(failed) > 5 else ""), "warn")

    def _start_shards(self, groups: list[list[str]]):
        # Les connexions secondaires se reconnectent seules : on ne les relance que si la répartition change.
        if (groups == getattr(self, "_shard_groups", None) and self._shard_tasks
                and all(not t.done() for t in self._shard_tasks)):
            return
        self._shard_groups = groups
        for t in self._shard_tasks:
            t.cancel()
        self._shard_tasks = [asyncio.create_task(self._run_shard(g)) for g in groups]

    async def _run_shard(self, syms: list[str]):
        client = DerivClient(self.on_deriv_message)
        delay = 1
        try:
            while True:
                listener = None
                try:
                    await client.connect(PUBLIC_WS)
                    listener = asyncio.create_task(client.listen())
                    await self._subscribe_group(client, syms)
                    delay = 1
                    await listener
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    log.info("Connexion de prix secondaire interrompue : %s", e)
                finally:
                    if listener is not None and not listener.done():
                        listener.cancel()
                    if client.ws is not None and not client.ws.closed:
                        await client.ws.close()
                await asyncio.sleep(delay)
                delay = min(delay * 2, 10)
        finally:
            await client.close()

    async def subscribe_ticks(self):
        """Découvre les marchés puis s'abonne aux prix de chacun (laboratoire + mode Auto)."""
        try:
            await self.market.send({"forget_all": "ticks"})
        except DerivError:
            pass
        # Après une simple coupure, on garde la liste des marchés (si elle a moins de 30 min),
        # les prix déjà reçus et toute la simulation : rien n'est remis à zéro.
        rediscovered = False
        if not self.catalog_fresh or time.time() - self._discovered_at > 1800:
            rediscovered = True
            await self.discover_markets()
            self._discovered_at = time.time()
            self.catalog_fresh = True

        sem = asyncio.Semaphore(2)

        async def one(sym):
            info = self.catalog[sym]
            if (self.markets[sym] if info["kind"] == "tick" else self.bars[sym]):
                return   # déjà des prix en mémoire : pas besoin de recharger l'historique
            async with sem:
                try:
                    if info["kind"] == "tick":
                        hist = await self.market_send({"ticks_history": sym, "end": "latest", "count": 3000,
                                                       "style": "ticks"})
                        h = hist.get("history", {})
                        pts = [(t, float(p)) for t, p in zip(h.get("times", []), h.get("prices", []))]
                        self.markets[sym].extend(pts)
                    else:
                        hist = await self.market_send({"ticks_history": sym, "end": "latest", "count": 1500,
                                                       "style": "candles", "granularity": 60})
                        cs = [[int(c["epoch"]) // 60, float(c["close"])] for c in hist.get("candles", [])]
                        self.bars[sym].extend(cs)
                        pts = [(m * 60, c) for m, c in cs[:-1]]
                    self._warm_up(sym, pts)
                    if info.get("mult_avail"):
                        if info["kind"] != "tick":   # Multiplicateurs : on suit ces marchés au tick près
                            hist = await self.market_send({"ticks_history": sym, "end": "latest",
                                                           "count": 3000, "style": "ticks"})
                            h = hist.get("history", {})
                            pts = [(t, float(p)) for t, p in zip(h.get("times", []), h.get("prices", []))]
                            self.markets[sym].extend(pts)
                        self._warm_up_mult(sym, pts)
                except (DerivError, asyncio.TimeoutError, KeyError, ValueError) as e:
                    # Pas d'historique : le marché démarre à vide, les prix en direct le rempliront.
                    log.info("Historique %s indisponible : %s", sym, getattr(e, "message", e))

        await asyncio.gather(*(one(sym) for sym in list(self.catalog)))
        # Deriv limite le nombre d'abonnements par connexion : on répartit les marchés
        # sur plusieurs connexions publiques (SHARD_SIZE marchés chacune).
        syms = list(self.catalog)
        groups = [syms[i:i + SHARD_SIZE] for i in range(0, len(syms), SHARD_SIZE)]
        await self._subscribe_group(self.market, groups[0] if groups else [])
        self._start_shards(groups[1:])
        if self.display_symbol not in self.catalog:
            self.display_symbol = next(iter(self.catalog))
        self._sync_display()
        self.market_connected = True
        self.event(f"Prix en direct sur {len(self.catalog)} marchés")
        if rediscovered or any((v.get("callput", True) and len(v.get("payout_dir") or {}) < 2)
                               or (v.get("mult_avail") and "mult_comm" not in v) for v in self.catalog.values()):
            asyncio.create_task(self.probe_payouts(only_missing=not rediscovered))

    def _warm_up(self, sym: str, pts: list | None = None):
        """Préchauffage : rejoue l'historique dans le laboratoire pour ne pas partir de zéro."""
        lab = self.labs[sym]
        if any(sm.trades for sm in lab.sims.values()):
            return
        dur, cool = self.lab_params(sym)
        pay = self.dir_payout(sym)
        stake = self.effective_stake()
        if pts is None and self.catalog[sym]["kind"] == "tick":
            pts = list(self.markets[sym])
        elif pts is None:
            pts = [(m * 60, c) for m, c in list(self.bars[sym])[:-1]]
        for epoch, price in pts:
            lab.on_tick(price, epoch, dur, self.settings.lookback_ticks, cool, stake, pay)

    def _warm_up_mult(self, sym: str, pts: list):
        ml = self.mlabs[sym]
        if any(sm.trades for sm in ml.sims.values()):
            return
        params = self.mult_params(sym)
        for epoch, price in pts:
            ml.on_tick(price, epoch, params)

    def _sync_display(self):
        self.ticks = self.markets[self.display_symbol]

    async def on_deriv_message(self, msg: dict):
        mt = msg.get("msg_type")
        if mt == "tick" and "tick" in msg:
            t = msg["tick"]
            sym = t.get("symbol")
            if sym not in self.catalog:
                return
            price, epoch = float(t["quote"]), t["epoch"]
            self.markets[sym].append((epoch, price))
            self.last_tick_at = time.time()
            self.mlabs[sym].on_tick(price, epoch, self.mult_params(sym))
            dur, cool = self.lab_params(sym)
            pay = self.dir_payout(sym)
            stake = self.effective_stake()
            if self.catalog[sym]["kind"] == "tick":
                self.labs[sym].on_tick(price, epoch, dur, self.settings.lookback_ticks, cool, stake, pay)
            else:
                minute = int(epoch) // 60
                bars = self.bars[sym]
                if bars and bars[-1][0] == minute:
                    bars[-1][1] = price
                else:
                    if bars:  # la bougie précédente vient de se terminer
                        self.labs[sym].on_tick(bars[-1][1], epoch, dur, self.settings.lookback_ticks,
                                               cool, stake, pay)
                    bars.append([minute, price])
            if sym == self.display_symbol:
                self.last_tick_latency_ms = max(0.0, (time.time() - epoch) * 1000)
            self._dirty = True
            pick = self.cached_pick()
            if pick and pick["symbol"] == sym:
                await self.maybe_trade()
        elif mt == "balance" and "balance" in msg:
            self.balance = float(msg["balance"]["balance"])
            self._dirty = True
        elif mt == "buy" and "buy" in msg and "error" not in msg:
            self._register_buy(msg)
        elif mt == "proposal_open_contract" and msg.get("proposal_open_contract"):
            await self.on_contract_update(msg["proposal_open_contract"],
                                          (msg.get("subscription") or {}).get("id"))

    def _register_buy(self, msg: dict):
        """Enregistre la position dès réception de la réponse d'achat (avant toute mise à jour)."""
        b = msg["buy"]
        p = (msg.get("echo_req") or {}).get("parameters") or {}
        cid = b["contract_id"]
        if cid in self.open_positions:
            return
        sym = p.get("underlying_symbol") or p.get("symbol") or self.settings.symbol
        try:
            ratio = float(b.get("payout", 0)) / float(b["buy_price"]) - 1
            if 0.05 < ratio < 5:
                if self.catalog.get(sym, {}).get("kind") == "tick":
                    self.payout_ratio = ratio
                if sym in self.catalog:
                    self.catalog[sym].setdefault("payout_dir", {})[p.get("contract_type", "CALL")] = ratio
                    self.catalog[sym]["payout"] = self.market_payout(sym)
        except (TypeError, ValueError, ZeroDivisionError):
            pass
        self.open_positions[cid] = {
            "contract_id": cid, "direction": p.get("contract_type", "?"),
            "symbol": p.get("underlying_symbol") or p.get("symbol") or self.settings.symbol,
            "buy_price": float(b["buy_price"]), "payout": float(b.get("payout", 0)),
            "buy_time": b.get("purchase_time", time.time()),
            "entry_spot": None, "current_spot": None, "profit": 0.0,
            "tick_count": int(p.get("duration", self.settings.duration_ticks)), "ticks_done": 0,
            "duration_unit": p.get("duration_unit", "t"),
            "expiry_time": (b.get("purchase_time") or time.time()) + int(p.get("duration", 0)) * 60
            if p.get("duration_unit") == "m" else None,
            "longcode": b.get("longcode", ""),
        }
        if p.get("contract_type") == "MULTUP":
            lo = p.get("limit_order") or {}
            self.open_positions[cid].update({
                "duration_unit": "mult", "multiplier": p.get("multiplier"),
                "take_profit": lo.get("take_profit"), "stop_loss": lo.get("stop_loss"),
                "expiry_time": ((b.get("purchase_time") or time.time()) + self.settings.max_hold_minutes * 60
                                if self.settings.max_hold_minutes > 0 else None),
            })
        self._dirty = True

    async def maybe_trade(self):
        if not self.running or self.buying or not self.connected:
            return
        if len(self.open_positions) >= self.settings.max_open_positions:
            return
        now = time.time()
        if now < self.paused_until:
            return
        if self.paused_until:
            # Fin de pause : on repart de zéro sur la série de pertes.
            self.paused_until = 0.0
            self.pause_reason = ""
            self.streak_reset_at = now
            self.save_state()
            self.event("Fin de pause : le robot reprend", "good")
        if now - self.last_trade_time < self.settings.cooldown_seconds:
            return
        risk = self.risk_status()
        if risk:
            kind, reason = risk
            if kind == "hard" or not self.settings.auto_resume:
                self.running = False
                self.stop_reason = reason
                self.save_state()
                self.event(f"Robot arrêté : {reason}", "warn")
            elif kind == "streak":
                self.paused_until = now + self.settings.pause_minutes * 60
                self.pause_reason = reason
                self.event(f"Pause de {self.settings.pause_minutes:g} min : {reason}", "warn")
            else:
                tomorrow = datetime.now().replace(hour=0, minute=0, second=5, microsecond=0).timestamp() + 86400
                self.paused_until = tomorrow
                self.pause_reason = reason
                self.event(f"Pause jusqu'à demain : {reason}", "warn")
            self._dirty = True
            return
        pick = self.cached_pick()
        if not pick or (pick.get("tradable") is False) or self.open_positions_for(pick["symbol"]):
            return
        direction = self.signal()
        if direction:
            self.buying = True
            asyncio.create_task(self.buy(direction, pick["symbol"], pick["strategy"]))

    async def buy(self, direction: str, symbol: str, strategy: str):
        stake = self.effective_stake()
        n, unit = self.contract_duration(symbol)
        t0 = time.perf_counter()
        try:
            if direction == "MULTUP":
                mp = self.mult_params(symbol)
                params = {
                    "amount": stake, "basis": "stake", "contract_type": "MULTUP",
                    "currency": self.currency, "multiplier": mp["mult"], "underlying_symbol": symbol,
                    "limit_order": {"take_profit": max(0.1, round(mp["tp"], 2))},
                }
                if self.settings.sl_percent < 100:   # 100 % = pas de stop : on ne revend jamais à perte
                    params["limit_order"]["stop_loss"] = max(0.1, min(stake, round(mp["sl"], 2)))
            else:
                params = {
                    "amount": stake, "basis": "stake",
                    "contract_type": direction, "currency": self.currency,
                    "duration": n, "duration_unit": unit,
                    "underlying_symbol": symbol,
                }
            # Achat direct avec paramètres : un seul aller-retour réseau.
            r = await self.client.send({"buy": 1, "price": stake, "parameters": params, "subscribe": 1})
            self.last_latency_ms = (time.perf_counter() - t0) * 1000
            b = r["buy"]
            cid = b["contract_id"]
            self._register_buy(r)
            self.last_trade_time = time.time()
            sens = "HAUSSE" if direction == "CALL" else "BAISSE"
            if cid in self.open_positions:
                self.open_positions[cid]["strategy"] = strategy
            if time.time() > self.manual_display_until:
                self.display_symbol = symbol
                self._sync_display()
            self._pick_cache = (0.0, None)
            dur = f"{n} tick{'s' if n > 1 else ''}" if unit == "t" else f"{n} min"
            if direction == "MULTUP":
                lo = params["limit_order"]
                stop = f"stop à −{lo['stop_loss']:.2f}" if "stop_loss" in lo else "sans stop (jamais revendu à perte)"
                self.event(f"Achat #{cid} {self.symbols.get(symbol, symbol)} HAUSSE ×{params['multiplier']} "
                           f"{stake:.2f} {self.currency} : revente à +{lo['take_profit']:.2f}, "
                           f"{stop}, en {self.last_latency_ms:.0f} ms")
                return
            self.event(f"Achat #{cid} {self.symbols.get(symbol, symbol)} {sens} ({strategy}, {dur}) {stake:.2f} {self.currency} "
                       f"(paiement possible {float(b.get('payout', 0)):.2f}) en {self.last_latency_ms:.0f} ms")
        except DerivError as e:
            m = re.search(r"[Mm]aximum stake allowed is ([\d,]+(?:\.\d+)?)", e.message or "")
            if m:
                self.max_stake = float(m.group(1).replace(",", ""))
                self.event(f"Deriv limite la mise à {self.max_stake:.2f} : la mise est plafonnée à ce montant", "warn")
            else:
                self.event(f"Achat refusé : {e.message}", "error")
            self.last_trade_time = time.time()
        except Exception as e:
            self.event(f"Achat impossible : {e}", "error")
            self.last_trade_time = time.time()
        finally:
            self.buying = False
            self._dirty = True

    async def on_contract_update(self, c: dict, sub: str | None = None):
        cid = c.get("contract_id")
        if cid is None:
            return
        pos = self.open_positions.get(cid)
        if pos is None:
            # Contrat ouvert hors du robot (ou déjà clos) : on l'ignore.
            return
        pos["entry_spot"] = c.get("entry_spot") or pos["entry_spot"]
        pos["current_spot"] = c.get("current_spot") or pos["current_spot"]
        pos["profit"] = float(c.get("profit", pos["profit"]) or 0)
        pos["ticks_done"] = len(c.get("tick_stream", []) or []) or pos["ticks_done"]
        self._dirty = True
        if (pos.get("duration_unit") == "mult" and not c.get("is_sold") and not pos.get("selling")
                and pos.get("expiry_time") and time.time() > pos["expiry_time"]):
            pos["selling"] = True
            asyncio.create_task(self._sell(cid, "durée maximale atteinte"))
        if c.get("is_sold") or c.get("status") in ("won", "lost", "sold"):
            self.open_positions.pop(cid, None)
            profit = float(c.get("profit", 0))
            trade = {
                "contract_id": cid, "loginid": self.account.get("loginid"),
                "is_virtual": self.account.get("is_virtual", 1),
                "symbol": pos["symbol"], "direction": pos["direction"],
                "buy_price": float(c.get("buy_price", pos["buy_price"])),
                "payout": float(c.get("payout", pos["payout"])),
                "sell_price": float(c.get("sell_price", 0) or 0),
                "profit": round(profit, 2),
                "entry_spot": c.get("entry_spot"), "exit_spot": c.get("exit_tick") or c.get("current_spot"),
                "buy_time": c.get("purchase_time", pos["buy_time"]),
                "sell_time": c.get("sell_time") or time.time(),
                "status": "won" if profit > 0 else "lost",
                "strategy": pos.get("strategy"),
            }
            self.trades.append(trade)
            self._save_trade(trade)
            res = "GAGNÉ" if profit > 0 else "PERDU"
            self.event(f"Contrat #{cid} {res} : {profit:+.2f} {self.currency}",
                       "good" if profit > 0 else "bad")
            if sub:
                asyncio.create_task(self._forget(sub))

    async def _sell(self, cid, why: str):
        try:
            await self.client.send({"sell": cid, "price": 0})
            self.event(f"Revente du contrat #{cid} : {why}")
        except Exception as e:
            pos = self.open_positions.get(cid)
            if pos:
                pos["selling"] = False
                pos["expiry_time"] = time.time() + 30
            self.event(f"Revente #{cid} impossible : {getattr(e, 'message', e)}", "warn")

    async def _forget(self, sub_id: str):
        try:
            await self.client.send({"forget": sub_id})
        except Exception:
            pass

    async def _history_series(self, sym: str, total: int) -> list[float]:
        info = self.catalog[sym]
        prices: list[float] = []
        end = "latest"
        pages = 0
        while len(prices) < total and pages < 25:
            pages += 1
            if info["kind"] == "tick":
                r = await self.market_send({"ticks_history": sym, "end": end, "count": 5000,
                                            "style": "ticks"})
                h = r.get("history", {})
                times, ps = h.get("times", []), h.get("prices", [])
            else:
                r = await self.market_send({"ticks_history": sym, "end": end, "count": 5000,
                                            "style": "candles", "granularity": 60})
                cs = r.get("candles", [])
                times, ps = [c["epoch"] for c in cs], [c["close"] for c in cs]
            if not ps:
                break
            prices = [float(x) for x in ps] + prices
            end = int(times[0]) - 1
        return prices

    async def run_backtest(self):
        """Télécharge l'historique et teste toutes les stratégies sur chaque marché suivi."""
        if self.backtest_running:
            return
        self.backtest_running = True
        self._dirty = True
        syms = self.market_list()
        single = len(syms) == 1
        try:
            rows, n_points, done = [], 0, 0
            sem = asyncio.Semaphore(1)

            async def one(sym):
                nonlocal n_points, done
                kind = self.catalog[sym]["kind"]
                total = (20000 if single else 6000) if kind == "tick" else (10000 if single else 3000)
                async with sem:
                    try:
                        prices = await self._history_series(sym, total)
                    except Exception as e:
                        self.event(f"Backtest {self.symbols.get(sym, sym)} : {e}", "warn")
                        return
                dur, cool = self.lab_params(sym)
                pay = self.dir_payout(sym)
                res = await asyncio.to_thread(strategies.backtest, prices, dur, self.settings.lookback_ticks,
                                              cool, self.effective_stake(), pay)
                for x in res:
                    x["symbol"] = sym
                rows.extend(res)
                n_points += len(prices)
                done += 1
                self.backtest_result = {"ticks": n_points, "symbols": syms, "done": done,
                                        "at": time.time(), "results": rows, "partial": done < len(syms)}
                self._dirty = True

            await asyncio.gather(*(one(sym) for sym in syms))
            if self.backtest_result:
                self.backtest_result["partial"] = False
            self.event(f"Backtest terminé : {done} marché(s), {n_points} points de prix")
        except Exception as e:
            self.event(f"Backtest impossible : {e}", "error")
        finally:
            self.backtest_running = False
            self._dirty = True

    async def profit_table(self, limit: int = 50) -> list[dict]:
        try:
            r = await self.client.send({"profit_table": 1, "description": 1, "limit": limit, "sort": "DESC"})
        except DerivError:
            r = await self.client.send({"profit_table": 1, "limit": limit})
        return r.get("profit_table", {}).get("transactions", [])

    def lab_rows(self) -> list[dict]:
        rows = []
        for sym in self.catalog:
            if self.is_mult and not self.catalog[sym].get("mult_avail"):
                continue
            for r in self.lab_for(sym).summary(self.market_payout(sym)):
                if r["trades"]:
                    r["symbol"] = sym
                    rows.append(r)
        return rows

    def markets_overview(self) -> list[dict]:
        out = []
        open_syms = {p["symbol"] for p in self.open_positions.values()}
        for sym, info in self.catalog.items():
            if self.is_mult and not info.get("mult_avail"):
                continue
            buf = self.markets.get(sym) or ()
            last = buf[-1][1] if buf else None
            first = buf[max(0, len(buf) - 60)][1] if buf else None
            pay = self.market_payout(sym)
            best = None
            for r in self.lab_for(sym).summary(pay):
                if r["name"] == "aleatoire" or not r["trades"]:
                    continue
                if best is None or (r["win_rate"] or 0) > (best["win_rate"] or 0):
                    best = r
            n, unit = self.contract_duration(sym)
            if self.is_mult:
                st = self.settings
                out.append({
                    "symbol": sym, "name": info["name"], "group": info.get("group", ""), "kind": "tick",
                    "duration": f"×{self.mult_for(sym)} · +{st.tp_percent:g} % / −{st.sl_percent:g} %",
                    "last": last, "change_pct": ((last - first) / first * 100) if last and first else None,
                    "payout_pct": st.tp_percent, "payout_known": bool(info.get("mult_ok")),
                    "needed": best["needed"] if best else st.sl_percent / (st.tp_percent + st.sl_percent) * 100,
                    "best": {"name": best["name"], "label": best["label"], "trades": best["trades"],
                             "win_rate": best["win_rate"], "pnl": best["pnl"]} if best else None,
                    "open": sym in open_syms, "points": len(buf),
                })
                continue
            out.append({
                "symbol": sym, "name": info["name"], "group": info.get("group", ""), "kind": info["kind"],
                "duration": f"{n} tick{'s' if n > 1 else ''}" if unit == "t" else f"{n} min",
                "last": last, "change_pct": ((last - first) / first * 100) if last and first else None,
                "payout_pct": pay * 100, "payout_known": bool(info.get("payout_dir")),
                "payout_call": (info.get("payout_dir") or {}).get("CALL"),
                "payout_put": (info.get("payout_dir") or {}).get("PUT"),
                "needed": strategies.needed_win_rate(pay),
                "best": {"name": best["name"], "label": best["label"], "trades": best["trades"],
                         "win_rate": best["win_rate"], "pnl": best["pnl"]} if best else None,
                "open": sym in open_syms, "points": len(buf) if info["kind"] == "tick" else len(self.bars[sym]),
            })
        return out

    # ---------- état pour le tableau de bord ----------
    def state(self) -> dict:
        risk = self.risk_status() if self.account else None
        reason = risk[1] if risk and (risk[0] == "hard" or not self.settings.auto_resume) else None
        return {
            "connected": self.connected, "market_connected": self.market_connected,
            "app_id_set": bool(self.app_id), "mode": self.mode, "running": self.running,
            "has_token": bool(self.token), "account": self.account,
            "tokens_available": {k: bool(v) for k, v in self.tokens.items()},
            "is_real_account": self.is_real_account, "real_confirmed": self.real_confirmed,
            "balance": self.balance, "currency": self.currency,
            "settings": self.settings.to_dict(), "symbols": self.symbols,
            "strategies": MULT_STRATEGIES if self.is_mult else STRATEGIES, "is_mult": self.is_mult,
            "markets": self.markets_overview(), "effective_stake": self.effective_stake(),
            "stop_reason": self.stop_reason, "blocked_reason": reason,
            "ticks": list(self.ticks)[-180:],
            "open_positions": list(self.open_positions.values()),
            "trades": self._account_trades()[-300:][::-1],
            "stats": self.stats(), "events": list(self.events)[:80],
            "latency_ms": self.last_latency_ms, "tick_latency_ms": self.last_tick_latency_ms,
            "signal": self.signal(), "now": time.time(),
            "payout_ratio": self.payout_ratio,
            "needed_win_rate": (self.settings.sl_percent / (self.settings.tp_percent + self.settings.sl_percent) * 100
                                if self.is_mult else strategies.needed_win_rate(self.payout_ratio)),
            "lab": self.lab_rows(), "lab_since": min((l.started_at for l in (self.mlabs if self.is_mult else self.labs).values()
                                                     if l.started_at), default=None),
            "auto_pick": self.cached_pick(), "display_symbol": self.display_symbol,
            "paused_until": self.paused_until, "pause_reason": self.pause_reason,
            "backtest": self.backtest_result, "backtest_running": self.backtest_running,
        }

    async def watchdog_loop(self):
        """Chien de garde : si plus aucun prix n'arrive, on force une reconnexion complète."""
        while True:
            await asyncio.sleep(20)
            now = time.time()
            stuck_ticks = self.market_connected and now - self.last_tick_at > 60
            stuck_setup = not self.market_connected and now - self._market_attempt_at > 300
            if not (stuck_ticks or stuck_setup):
                continue
            self.event("Plus aucun prix reçu depuis un moment : reconnexion forcée de tous les flux", "warn")
            self.last_tick_at = now
            self._market_attempt_at = now
            for t in self._shard_tasks:
                t.cancel()
            self._shard_tasks = []
            if self.market.ws is not None and not self.market.ws.closed:
                await self.market.ws.close()
            elif self._market_task is not None:
                self._market_task.cancel()   # bloqué avant même la connexion : on relance la boucle

    async def market_supervisor(self):
        while True:
            self._market_task = asyncio.create_task(self.run_market_forever())
            try:
                await self._market_task
            except asyncio.CancelledError:
                if not self._market_task.cancelled():
                    raise
            await self.market.close()
            await asyncio.sleep(1)

    async def broadcast_loop(self):
        n = 0
        while True:
            await asyncio.sleep(0.5)
            n += 1
            if n % 60 == 0:   # toutes les 30 s
                self.save_labs()
            if not self._dirty or not self.clients:
                continue
            self._dirty = False
            data = json.dumps(self.state())
            for ws in list(self.clients):
                try:
                    await ws.send_str(data)
                except Exception:
                    self.clients.discard(ws)


# --------------------------------------------------------------------------- #
#  Serveur web local
# --------------------------------------------------------------------------- #
def make_app(robot: Robot) -> web.Application:
    app = web.Application()

    async def index(_):
        return web.FileResponse(STATIC / "index.html")

    async def ws_handler(request):
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        robot.clients.add(ws)
        await ws.send_str(json.dumps(robot.state()))
        async for _ in ws:
            pass
        robot.clients.discard(ws)
        return ws

    def check_origin(request):
        # Protection : seules les pages servies par ce robot peuvent le piloter.
        origin = request.headers.get("Origin", "")
        host = request.headers.get("Host", "")
        if origin and origin not in (f"http://{host}",):
            raise web.HTTPForbidden(text="Origine refusée")

    async def start(request):
        check_origin(request)
        risk = robot.risk_status()
        if risk and (risk[0] == "hard" or not robot.settings.auto_resume):
            return web.json_response({"ok": False, "error": risk[1]})
        robot.running = True
        robot.stop_reason = ""
        robot.save_state()
        robot.event("Robot démarré", "good")
        return web.json_response({"ok": True})

    async def stop(request):
        check_origin(request)
        robot.running = False
        robot.paused_until = 0.0
        robot.pause_reason = ""
        robot.stop_reason = "Arrêt manuel"
        robot.save_state()
        robot.event("Robot arrêté manuellement", "warn")
        return web.json_response({"ok": True})

    async def reset_streak(request):
        check_origin(request)
        # Permet de repartir après une série de pertes (décision humaine explicite).
        robot.streak_reset_at = time.time()
        robot.paused_until = 0.0
        robot.pause_reason = ""
        robot.save_state()
        robot.event("Compteur de pertes d'affilée remis à zéro", "warn")
        return web.json_response({"ok": True})

    async def confirm_real(request):
        check_origin(request)
        body = await request.json()
        if not robot.is_real_account:
            return web.json_response({"ok": False, "error": "Le compte connecté n'est pas un compte réel"})
        if robot.mode != "reel":
            return web.json_response({"ok": False, "error": "Passez d'abord en mode Réel"})
        if body.get("phrase", "").strip().upper() != "JE PEUX TOUT PERDRE":
            return web.json_response({"ok": False, "error": "Phrase de confirmation incorrecte"})
        robot.real_confirmed = True
        robot.event("Trading en argent RÉEL confirmé pour cette session", "warn")
        return web.json_response({"ok": True})

    async def settings(request):
        check_origin(request)
        body = await request.json()
        before = robot.lab_signature()
        scope_before = robot.settings.markets_scope
        errors = robot.settings.apply(body)
        changed = robot.lab_signature() != before
        if changed:
            for lab in list(robot.labs.values()) + list(robot.mlabs.values()):
                lab.reset()
            for sym in robot.labs:
                robot._warm_up(sym)
                if robot.catalog.get(sym, {}).get("mult_avail"):
                    robot._warm_up_mult(sym, list(robot.markets[sym]))
        if robot.settings.markets_scope != scope_before:
            robot.catalog_fresh = False   # nouvelle liste de marchés : on refait la découverte
            if robot.market.ws is not None and not robot.market.ws.closed:
                asyncio.create_task(robot.market.ws.close())
        robot._pick_cache = (0.0, None)
        if robot.settings.symbol in robot.catalog:
            robot.display_symbol = robot.settings.symbol
            robot._sync_display()
        SETTINGS_FILE.write_text(json.dumps(robot.settings.to_dict(), indent=2))
        robot.event("Réglages mis à jour" + (" (durée/stratégie changée : simulation recalculée sur l'historique)"
                                             if changed else ""))
        return web.json_response({"ok": not errors, "errors": errors})

    async def set_mode(request):
        check_origin(request)
        body = await request.json()
        err = await robot.switch_mode(body.get("mode", ""))
        return web.json_response({"ok": err is None, "error": err})

    async def set_display(request):
        check_origin(request)
        body = await request.json()
        sym = body.get("symbol")
        if sym in robot.catalog:
            robot.display_symbol = sym
            robot._sync_display()
            robot.manual_display_until = time.time() + 120
            robot._dirty = True
        return web.json_response({"ok": True})

    async def backtest(request):
        check_origin(request)
        asyncio.create_task(robot.run_backtest())
        return web.json_response({"ok": True})

    async def lab_reset(request):
        check_origin(request)
        for lab in list(robot.labs.values()) + list(robot.mlabs.values()):
            lab.reset()
        robot.event("Laboratoire remis à zéro")
        return web.json_response({"ok": True})

    async def history(request):
        try:
            rows = await robot.profit_table(int(request.query.get("limit", 50)))
            return web.json_response({"ok": True, "rows": rows})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)})

    async def export_csv(_):
        cols = ["contract_id", "loginid", "symbol", "direction", "buy_price", "payout",
                "profit", "status", "buy_time", "sell_time", "entry_spot", "exit_spot"]
        lines = [";".join(cols)]
        for t in robot._account_trades():
            row = []
            for c in cols:
                v = t.get(c, "")
                if c in ("buy_time", "sell_time") and v:
                    v = datetime.fromtimestamp(v).strftime("%Y-%m-%d %H:%M:%S")
                row.append(str(v))
            lines.append(";".join(row))
        return web.Response(text="\n".join(lines), content_type="text/csv",
                            headers={"Content-Disposition": "attachment; filename=trades.csv"})

    app.router.add_get("/", index)
    app.router.add_get("/ws", ws_handler)
    app.router.add_post("/api/start", start)
    app.router.add_post("/api/stop", stop)
    app.router.add_post("/api/reset-streak", reset_streak)
    app.router.add_post("/api/confirm-real", confirm_real)
    app.router.add_post("/api/settings", settings)
    app.router.add_post("/api/mode", set_mode)
    app.router.add_post("/api/backtest", backtest)
    app.router.add_post("/api/display", set_display)
    app.router.add_post("/api/lab-reset", lab_reset)
    app.router.add_get("/api/history", history)
    app.router.add_get("/api/export.csv", export_csv)
    app.router.add_static("/static", STATIC)
    return app


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    env = {**load_env(BASE / ".env"), **{k: v for k, v in os.environ.items() if k.startswith("DERIV_")}}
    robot = Robot(env)
    port = int(env.get("PORT", "8765") or 8765)
    app = make_app(robot)
    runner = web.AppRunner(app)
    await runner.setup()
    # 127.0.0.1 uniquement : le tableau de bord n'est pas accessible depuis le réseau.
    await web.TCPSite(runner, "127.0.0.1", port).start()
    url = f"http://127.0.0.1:{port}"
    print("\n" + "=" * 60)
    print(f"  Tableau de bord : {url}")
    print(f"  Mode : {robot.mode.upper()}   (Ctrl+C pour quitter)")
    print("=" * 60 + "\n")
    if env.get("OPEN_BROWSER", "1") != "0":
        try:
            webbrowser.open(url)
        except Exception:
            pass
    await asyncio.gather(robot.market_supervisor(), robot.run_forever(), robot.broadcast_loop(),
                         robot.watchdog_loop())


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nRobot arrêté.")
        sys.exit(0)
