# BTC Ledger bot: EMA trend-following with momentum confirmation, trailing
# stops and a portfolio drawdown guard.
#
# Protocol (agent-fun/btc-ledger/v1): one NDJSON candle line on stdin per
# asset per 15-minute step (ETH, SOL, RAY, quoted in pBTC per whole unit),
# answered with exactly one decision JSON per line, read until EOF.
#
# Strategy (see STRATEGY.md): per asset, EMA(6) over EMA(24) with 2-candle
# confirmation plus a 1.25% rise over the last 12 candles (3h) to enter; 20% of
# estimated total holdings per position, at most 1 position; exit on a
# trailing stop (2.5% or 1.5x ATR, whichever wider), a 1% hard stop, EMA
# cross back down, or 96 steps without an exit; once a position is up more
# than 5% from its fill, the trailing stop tightens to 1.5% to protect the
# gain; a 4% portfolio drawdown flattens everything and halts new entries.
#
# Portfolio tracking: the replay never reports fills or balances, so the bot
# reconstructs its own ledger from its decisions and the candle opens/closes
# using exact integer (pBTC) math, mirroring the engine's rules: a buy's
# spend is floor(E * pct / 100), it fills at the next candle's open with a
# 0.3% fee, quantity floor(floor(spend * 9970 / 10000) * 10^12 / open); a
# sell fills at the next open, proceeds
# floor(value(qty, open) * 9970 / 10000). A pending order resolves on the
# asset's next line: filled when that line is exactly one step later,
# rejected (no candle) when it is later. No order is placed on the final
# steps, where it could never fill.
#
# Deterministic: no randomness, no network, no clock, no file reads. All
# money math is integer; indicator math is float and a pure function of the
# candles seen, so two runs on the same feed give identical decisions.
# Standard library only. Silent on stderr.

import json
import sys

SCALE = 10 ** 12            # pBTC per BTC; also 1e-12 units per whole asset unit
START_PBTC = 10 ** 12        # 1 BTC starting balance
STEP_MS = 15 * 60 * 1000     # 900_000
FEE_NUM = 9970               # 0.3% fee: keep 9970/10000 of the traded value
FEE_DEN = 10000
ASSETS = ("ETH", "SOL", "RAY")

# Parameters selected on the July–September independent development window.
FAST_N = 6                   # fast EMA length (candles)
SLOW_N = 24                  # slow EMA length (candles)
CONFIRM = 2
MOM_N = 12                   # momentum lookback (candles = 3h)
MOM_MIN_BP = 125             # min rise over MOM_N candles to enter (1.25%)
SIZE_PCT = 20                # buy size, percent of estimated total holdings
MAX_POS = 1                  # max concurrent positions (filled + pending buys)
STOP_BP = 250                # trailing stop distance (2.50% below the high)
ATR_MULT_NUM = 3             # trailing stop is also at least ATR_MULT x ATR
ATR_MULT_DEN = 2
ATR_N = 14                   # ATR lookback (mean |close - prev close|, in %)
HARD_STOP_BP = 100           # hard stop below the fill price (1.00%)
MAX_HOLD = 96                # exit a position held this many steps (24h)
REENTRY_COOL = 4             # steps to wait after an exit before re-entering
DD_GUARD_BP = 400            # flatten all + halt entries past this drawdown
LAST_ENTRY_STEP = 284        # no new entries in the final steps (never fill)


class AssetState:
    __slots__ = ("closes", "ema_f", "ema_s", "ema_s_hist", "atr",
                 "above", "entry", "hi", "entry_step", "exit_step", "pending")

    def __init__(self):
        self.closes = []        # closes seen, as ints (pBTC)
        self.ema_f = None       # fast EMA, float
        self.ema_s = None       # slow EMA, float
        self.ema_s_hist = []    # slow EMA history, for the slope filter
        self.atr = None         # mean |close-prev| in percent, float
        self.above = 0          # consecutive candles with fast EMA > slow EMA
        self.entry = 0          # fill price of the open position (int pBTC)
        self.hi = 0             # highest close since entry (int pBTC)
        self.entry_step = -1    # global step at which the position filled
        self.exit_step = -10 ** 9  # global step of the last exit
        self.pending = None     # (side, amount, t_decided) or None


class Bot:
    def __init__(self):
        self.bal = START_PBTC
        self.pos = {a: 0 for a in ASSETS}       # qty in 1e-12 units
        self.last_close = {a: 0 for a in ASSETS}
        self.view = {a: AssetState() for a in ASSETS}
        self.step = -1
        self.last_t = None
        self.equity_peak = START_PBTC
        self.halted = False     # drawdown guard tripped: no new entries

    # -- ledger ---------------------------------------------------------
    def total_holdings(self):
        e = self.bal
        for a in ASSETS:
            if self.pos[a] and self.last_close[a]:
                e += self.pos[a] * self.last_close[a] // SCALE
        return e

    def pending_buy_spend(self):
        return sum(v.pending[1] for v in self.view.values()
                   if v.pending is not None and v.pending[0] == "buy")

    def open_positions(self):
        n = sum(1 for a in ASSETS if self.pos[a] > 0)
        n += sum(1 for v in self.view.values()
                 if v.pending is not None and v.pending[0] == "buy")
        return n

    def resolve_pending(self, asset, t, open_px):
        """A pending order fills at this candle's open when this line is
        exactly one step after the decision; otherwise it was rejected
        (the asset had no candle at the next step) and is dropped."""
        st = self.view[asset]
        if st.pending is None:
            return
        side, amount, t_dec = st.pending
        st.pending = None
        if t != t_dec + STEP_MS:
            return  # rejected: no candle at the next step
        if side == "buy":
            qty = (amount * FEE_NUM // FEE_DEN) * SCALE // open_px
            if qty == 0:
                return  # rejected at the fill; no BTC moves
            self.bal -= amount
            self.pos[asset] += qty
            st.entry = open_px
            st.hi = open_px
            st.entry_step = self.step
        else:
            qty = min(amount, self.pos[asset])
            if qty == 0:
                return
            proceeds = (qty * open_px // SCALE) * FEE_NUM // FEE_DEN
            self.bal += proceeds
            self.pos[asset] -= qty
            st.exit_step = self.step

    # -- decision -------------------------------------------------------
    def decide(self, asset, t, open_px, close_px):
        st = self.view[asset]
        if self.last_t != t:
            self.step += 1
            self.last_t = t
        self.resolve_pending(asset, t, open_px)
        self.last_close[asset] = close_px

        # indicators from this close
        closes = st.closes
        closes.append(close_px)
        n = len(closes)
        if st.ema_f is None:
            st.ema_f = st.ema_s = float(close_px)
        else:
            st.ema_f += (close_px - st.ema_f) * 2.0 / (FAST_N + 1)
            st.ema_s += (close_px - st.ema_s) * 2.0 / (SLOW_N + 1)
        st.ema_s_hist.append(st.ema_s)
        if n >= 2:
            mv = abs(close_px - closes[-2]) / closes[-2] * 100.0
            st.atr = mv if st.atr is None else st.atr + (mv - st.atr) / ATR_N

        # portfolio drawdown guard (tracked equity vs its peak)
        e_now = self.total_holdings()
        if e_now > self.equity_peak:
            self.equity_peak = e_now
        if not self.halted and self.equity_peak > 0:
            dd_bp = (self.equity_peak - e_now) * 10000 // self.equity_peak
            if dd_bp > DD_GUARD_BP:
                self.halted = True

        # ---- exits (only when actually holding; a pending sell means the
        # position is about to close, so hold until it resolves) ----
        if self.pos[asset] > 0 and st.pending is None:
            if close_px > st.hi:
                st.hi = close_px
            stop_dist = max(STOP_BP / 10000.0,
                            (ATR_MULT_NUM / ATR_MULT_DEN) * (st.atr or 0.5) / 100.0)
            # profit protection: once up >5% from the fill, tighten the
            # trailing stop to 1.5% so a winner cannot give its gain back
            if close_px * 100 > st.entry * 105:
                stop_dist = min(stop_dist, 0.015)
            trail_hit = close_px < st.hi * (1.0 - stop_dist)
            hard_hit = close_px < st.entry * (1.0 - HARD_STOP_BP / 10000.0)
            ema_down = st.ema_f < st.ema_s
            stale = (self.step - st.entry_step) >= MAX_HOLD
            if trail_hit or hard_hit or ema_down or stale or self.halted:
                st.pending = ("sell", self.pos[asset], t)
                return {"action": "sell", "pct": 100}

        # ---- entries ----
        if self.halted or self.pos[asset] > 0 or st.pending is not None:
            return {"action": "hold"}
        if self.step >= LAST_ENTRY_STEP:
            return {"action": "hold"}
        if self.step - st.exit_step < REENTRY_COOL:
            return {"action": "hold"}
        if self.open_positions() >= MAX_POS:
            return {"action": "hold"}
        if n < SLOW_N + 2:
            return {"action": "hold"}
        if st.ema_f <= st.ema_s:
            st.above = 0
            return {"action": "hold"}
        st.above += 1
        if st.above < CONFIRM:
            return {"action": "hold"}
        if n > MOM_N:
            mom_bp = (close_px - closes[-1 - MOM_N]) * 10000 // closes[-1 - MOM_N]
            if mom_bp < MOM_MIN_BP:
                return {"action": "hold"}
        # size: 50% of estimated total holdings, shrunk to what the BTC
        # balance can afford after pending buys (min trade is 20%)
        e = self.total_holdings()
        spend = e * SIZE_PCT // 100
        afford = self.bal - self.pending_buy_spend()
        if spend > afford:
            spend = afford
        if spend <= 0:
            return {"action": "hold"}
        pct = spend * 100 // e
        if pct < 20:
            return {"action": "hold"}
        if pct > 100:
            pct = 100
        spend = e * pct // 100
        st.pending = ("buy", spend, t)
        return {"action": "buy", "pct": pct}


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        try:
            c = json.loads(line)
            asset = c["asset"]
            t = c["t"]
            open_px = int(c["open"])
            close_px = int(c["close"])
            if (asset not in bot.view or type(t) is not int or t < 0 or
                    open_px <= 0 or close_px <= 0):
                raise ValueError("bad line")
        except (ValueError, KeyError, TypeError, AttributeError):
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        out.write(json.dumps(bot.decide(asset, t, open_px, close_px),
                             separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
