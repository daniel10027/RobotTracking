"""
Stratégies, simulateur et backtest.

Toutes les stratégies répondent à la même question : à partir des derniers prix,
faut-il acheter HAUSSE (CALL), BAISSE (PUT), ou ne rien faire (None) ?

Le "laboratoire" les fait toutes tourner en même temps sur les vrais prix, sans
rien acheter, pour comparer honnêtement leurs résultats au témoin aléatoire.
"""
from __future__ import annotations

import random
from collections import deque

STRATEGIES = {
    "tendance": "Tendance (suit la direction récente)",
    "contre": "Contre-tendance (parie sur un retournement)",
    "rsi": "RSI 14 (achète en survente, vend en surachat)",
    "ema": "Croisement de moyennes mobiles (EMA 5 / 20)",
    "aleatoire": "Pile ou face (témoin de comparaison)",
}


def _trend(prices: list[float], n: int) -> str | None:
    if len(prices) < n + 1:
        return None
    p = prices[-(n + 1):]
    ups = sum(1 for a, b in zip(p, p[1:]) if b > a)
    downs = sum(1 for a, b in zip(p, p[1:]) if b < a)
    move = p[-1] - p[0]
    if ups >= 0.6 * n and move > 0:
        return "CALL"
    if downs >= 0.6 * n and move < 0:
        return "PUT"
    return None


def _rsi(prices: list[float], period: int = 14) -> float | None:
    if len(prices) < period + 1:
        return None
    p = prices[-(period + 1):]
    gains = sum(max(0.0, b - a) for a, b in zip(p, p[1:]))
    losses = sum(max(0.0, a - b) for a, b in zip(p, p[1:]))
    if losses == 0:
        return 100.0
    rs = gains / losses
    return 100 - 100 / (1 + rs)


def _ema(prices: list[float], n: int) -> float:
    k = 2 / (n + 1)
    e = prices[0]
    for x in prices[1:]:
        e = x * k + e * (1 - k)
    return e


def signal(name: str, prices: list[float], lookback: int = 20, rng: random.Random | None = None) -> str | None:
    if name == "tendance":
        return _trend(prices, lookback)
    if name == "contre":
        d = _trend(prices, lookback)
        return None if d is None else ("PUT" if d == "CALL" else "CALL")
    if name == "rsi":
        r = _rsi(prices, 14)
        if r is None:
            return None
        if r < 30:
            return "CALL"
        if r > 70:
            return "PUT"
        return None
    if name == "ema":
        if len(prices) < 41:
            return None
        w = prices[-60:]
        fast_now, slow_now = _ema(w, 5), _ema(w, 20)
        fast_prev, slow_prev = _ema(w[:-1], 5), _ema(w[:-1], 20)
        if fast_prev <= slow_prev and fast_now > slow_now:
            return "CALL"
        if fast_prev >= slow_prev and fast_now < slow_now:
            return "PUT"
        return None
    if name == "aleatoire":
        r = rng or random
        # Un achat au hasard environ une fois sur trois ticks.
        x = r.random()
        return "CALL" if x < 0.17 else "PUT" if x < 0.34 else None
    return None


def ratio_for(payout, direction: str) -> float:
    """Le paiement peut dépendre du sens (ex. Boom/Crash) : dict {"CALL": x, "PUT": y} ou nombre."""
    if isinstance(payout, dict):
        return payout.get(direction) or mean_ratio(payout)
    return payout


def mean_ratio(payout) -> float:
    if isinstance(payout, dict):
        vals = [v for v in payout.values() if v]
        return sum(vals) / len(vals) if vals else 0.89
    return payout


def needed_win_rate(payout_ratio: float) -> float:
    """Taux de réussite minimal (en %) pour ne pas perdre, ex. 0.89 -> 52.9 %."""
    return 100.0 / (1.0 + payout_ratio)


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalle de confiance à 95 % du taux de réussite (en %)."""
    if n == 0:
        return (0.0, 100.0)
    p = wins / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
    return (max(0.0, (centre - half) * 100), min(100.0, (centre + half) * 100))


class Sim:
    """Simule une stratégie : un contrat à la fois, pause entre deux, fin après N ticks."""

    def __init__(self, name: str, seed: int = 0):
        self.name = name
        self.rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.open = None          # (direction, prix d'entrée, ticks restants)
        self.waiting = None       # direction décidée, entrée au prochain tick
        self.cool = 0
        self.trades = 0
        self.wins = 0
        self.pnl = 0.0
        self.peak = 0.0
        self.max_dd = 0.0
        self.streak = 0
        self.max_streak = 0

    def step(self, prices: list[float], duration: int, lookback: int, cooldown_ticks: int,
             stake: float, payout_ratio: float):
        price = prices[-1]
        if self.waiting is not None:
            # Comme chez Deriv : le prix d'entrée est le tick qui suit l'achat.
            self.open = (self.waiting, price, duration)
            self.waiting = None
            return
        if self.open is not None:
            d, entry, left = self.open
            left -= 1
            if left > 0:
                self.open = (d, entry, left)
                return
            won = (price > entry) if d == "CALL" else (price < entry)
            self.trades += 1
            if won:
                self.wins += 1
                self.pnl += stake * ratio_for(payout_ratio, d)
                self.streak = 0
            else:
                self.pnl -= stake
                self.streak += 1
                self.max_streak = max(self.max_streak, self.streak)
            self.peak = max(self.peak, self.pnl)
            self.max_dd = max(self.max_dd, self.peak - self.pnl)
            self.open = None
            self.cool = cooldown_ticks
            return
        if self.cool > 0:
            self.cool -= 1
            return
        d = signal(self.name, prices, lookback, self.rng)
        if d:
            self.waiting = d

    def summary(self, payout_ratio) -> dict:
        payout_ratio = mean_ratio(payout_ratio)
        lo, hi = wilson(self.wins, self.trades)
        return {
            "name": self.name, "label": STRATEGIES[self.name], "trades": self.trades,
            "wins": self.wins, "win_rate": (self.wins / self.trades * 100) if self.trades else None,
            "ci_low": lo, "ci_high": hi, "pnl": round(self.pnl, 2), "max_drawdown": round(self.max_dd, 2),
            "max_losing_streak": self.max_streak, "needed": needed_win_rate(payout_ratio),
            "open": self.open is not None or self.waiting is not None,
        }


class Lab:
    """Fait tourner toutes les stratégies en parallèle sur le flux de prix en direct."""

    def __init__(self):
        self.sims = {name: Sim(name, seed=i + 1) for i, name in enumerate(STRATEGIES)}
        self.prices: deque = deque(maxlen=200)
        self.started_at = None

    def reset(self):
        for s in self.sims.values():
            s.reset()
        self.prices.clear()
        self.started_at = None

    def on_tick(self, price: float, epoch: float, duration: int, lookback: int, cooldown_steps: int,
                stake: float, payout_ratio: float):
        """Un "pas" = un tick (marchés rapides) ou une bougie d'une minute (marchés lents)."""
        if self.started_at is None:
            self.started_at = epoch
        self.prices.append(price)
        p = list(self.prices)
        for s in self.sims.values():
            s.step(p, duration, lookback, cooldown_steps, stake, payout_ratio)

    def summary(self, payout_ratio) -> list[dict]:
        return [s.summary(payout_ratio) for s in self.sims.values()]

    _KEYS = ("trades", "wins", "pnl", "peak", "max_dd", "streak", "max_streak")

    def to_dict(self) -> dict:
        return {"started_at": self.started_at,
                "sims": {n: {k: getattr(s, k) for k in self._KEYS} for n, s in self.sims.items()}}

    def load(self, d: dict):
        self.started_at = d.get("started_at")
        for n, vals in (d.get("sims") or {}).items():
            if n in self.sims:
                for k in type(self)._KEYS:
                    if k in vals:
                        setattr(self.sims[n], k, vals[k])


def backtest(prices: list[float], duration: int, lookback: int, cooldown_steps: int,
             stake: float, payout_ratio: float) -> list[dict]:
    sims = {name: Sim(name, seed=100 + i) for i, name in enumerate(STRATEGIES)}
    window: deque = deque(maxlen=200)
    for price in prices:
        window.append(price)
        p = list(window)
        for s in sims.values():
            s.step(p, duration, lookback, cooldown_steps, stake, payout_ratio)
    return [s.summary(payout_ratio) for s in sims.values()]


# --------------------------------------------------------------------------- #
#  Multiplicateurs : « acheter sur un repli, revendre dès que ça remonte »
# --------------------------------------------------------------------------- #
MULT_STRATEGIES = {
    "repli": "Achat sur repli (achète après une baisse, revend au rebond)",
    "aleatoire": "Achat au hasard (témoin de comparaison)",
}


def dip_signal(prices: list[float], lookback: int, dip_sigma: float) -> bool:
    """Vrai si le prix vient de baisser nettement (en écarts-types) puis repart à la hausse."""
    if len(prices) < lookback + 2:
        return False
    w = prices[-(lookback + 1):]
    diffs = [b - a for a, b in zip(w, w[1:])]
    m = sum(diffs) / len(diffs)
    var = sum((d - m) ** 2 for d in diffs) / len(diffs)
    sigma = var ** 0.5
    if sigma <= 0:
        return False
    drop = max(w) - w[-2]               # baisse depuis le plus haut récent
    rebound = w[-1] > w[-2]             # le dernier tick remonte
    return rebound and drop >= dip_sigma * sigma * (lookback ** 0.5)


class MultSim:
    """Simule un contrat Multiplicateur HAUSSE : prise de gain, stop de perte, durée max."""

    def __init__(self, name: str, seed: int = 0):
        self.name = name
        self.rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.open = None      # (prix d'entrée, epoch d'entrée)
        self.waiting = False
        self.cool = 0
        self.trades = self.wins = 0
        self.pnl = self.peak = self.max_dd = 0.0
        self.streak = self.max_streak = 0
        self.sum_win = self.sum_loss = 0.0

    def _close(self, pnl: float, cooldown: int):
        self.trades += 1
        if pnl > 0:
            self.wins += 1
            self.sum_win += pnl
            self.streak = 0
        else:
            self.sum_loss += -pnl
            self.streak += 1
            self.max_streak = max(self.max_streak, self.streak)
        self.pnl += pnl
        self.peak = max(self.peak, self.pnl)
        self.max_dd = max(self.max_dd, self.peak - self.pnl)
        self.open = None
        self.cool = cooldown

    def step(self, prices: list[float], epoch: float, p: dict):
        price = prices[-1]
        stake, mult = p["stake"], p["mult"]
        if self.waiting:
            self.open = (price, epoch)
            self.waiting = False
            return
        if self.open is not None:
            entry, t0 = self.open
            pnl = stake * mult * (price / entry - 1) - stake * mult * p["comm_rate"]
            if pnl >= p["tp"]:
                self._close(pnl, p["cooldown"])
            elif pnl <= -p["sl"]:
                self._close(max(pnl, -stake), p["cooldown"])
            elif epoch - t0 >= p["max_hold"]:
                self._close(max(pnl, -stake), p["cooldown"])
            return
        if self.cool > 0:
            self.cool -= 1
            return
        if self.name == "aleatoire":
            go = self.rng.random() < 0.05
        else:
            go = dip_signal(prices, p["lookback"], p["dip_sigma"])
        if go:
            self.waiting = True

    def summary(self, _payout=None) -> dict:
        from_wins = self.sum_win / self.wins if self.wins else None
        losses = self.trades - self.wins
        from_losses = self.sum_loss / losses if losses else None
        if from_wins and from_losses:
            needed = from_losses / (from_wins + from_losses) * 100
        else:
            needed = None
        lo, hi = wilson(self.wins, self.trades)
        return {
            "name": self.name, "label": MULT_STRATEGIES[self.name], "trades": self.trades,
            "wins": self.wins, "win_rate": (self.wins / self.trades * 100) if self.trades else None,
            "ci_low": lo, "ci_high": hi, "pnl": round(self.pnl, 2), "max_drawdown": round(self.max_dd, 2),
            "max_losing_streak": self.max_streak,
            # Seuil réel : taux de réussite qu'il faut pour couvrir la perte moyenne avec le gain moyen.
            "needed": needed if needed is not None else (100.0 if self.trades and not self.wins else 50.0),
            "avg_win": round(from_wins, 2) if from_wins else None,
            "avg_loss": round(from_losses, 2) if from_losses else None,
            "open": self.open is not None or self.waiting,
        }


class MultLab:
    _KEYS = ("trades", "wins", "pnl", "peak", "max_dd", "streak", "max_streak", "sum_win", "sum_loss")

    def __init__(self):
        self.sims = {name: MultSim(name, seed=i + 7) for i, name in enumerate(MULT_STRATEGIES)}
        self.prices: deque = deque(maxlen=400)
        self.started_at = None

    def reset(self):
        for s in self.sims.values():
            s.reset()
        self.prices.clear()
        self.started_at = None

    def on_tick(self, price: float, epoch: float, params: dict):
        if self.started_at is None:
            self.started_at = epoch
        self.prices.append(price)
        p = list(self.prices)
        for s in self.sims.values():
            s.step(p, epoch, params)

    def summary(self, _payout=None) -> list[dict]:
        return [s.summary() for s in self.sims.values()]

    def to_dict(self) -> dict:
        return {"started_at": self.started_at,
                "sims": {n: {k: getattr(s, k) for k in self._KEYS} for n, s in self.sims.items()}}

    def load(self, d: dict):
        Lab.load(self, d)
