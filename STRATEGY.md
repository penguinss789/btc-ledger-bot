# Strategy: EMA trend-following with momentum confirmation and a drawdown guard

## The game

Start with 1 BTC of paper money, trade ETH, SOL and RAY against BTC on
15-minute candles, 0.3% fee per trade, every trade at least 20% of total
holdings, fills at the next candle's open. Score = final BTC × (1 − worst
drawdown). The drawdown term punishes losses as hard as it rewards gains, so
the bot protects capital first and only trades when a trend is confirmed.

## Entry (per asset, independent)

- Track EMA(6) and EMA(24) of the close, plus a 14-candle ATR (mean
  |close − prev close| in percent).
- Enter only when **all** of these hold:
  1. EMA(6) is above EMA(24) for **2 consecutive candles** (confirmed cross,
     not a one-candle flicker);
  2. the close is up **≥ 1% over the last 12 candles** (3 hours) — a real
     move, not noise. A 15-minute candle moves ~0.3–0.45% on average, and a
     round trip costs ~0.6%, so a sub-1% "trend" is not worth paying for;
  3. at least 24 candles of history exist (EMAs warmed up);
  4. fewer than 2 positions are already open (filled or pending);
  5. the asset has not exited in the last 4 steps (no immediate re-entry
     after a stop-out);
  6. we are not in the final 4 steps of the window (an order there never fills).
- Size: **50% of estimated total holdings** per trade, shrunk to what the BTC
  balance can actually afford after pending buys (never below the 20%
  minimum). Two positions at most, so at most ~100% invested and one bad
  asset cannot sink the run on its own.

## Exit (fast — a reversal costs more than a missed top)

A position closes (sell 100%) on the **first** of:

- **Trailing stop:** close falls 2.5% below the highest close since entry,
  or 1.5× ATR below it, whichever is wider;
- **Profit protection:** once the position is up more than 5% from its fill,
  the trailing stop tightens to 1.5% below the high, so a winner cannot give
  its gain back to a reversal;
- **Hard stop:** close falls 1.5% below the fill price;
- **Trend reversal:** EMA(6) crosses back below EMA(24);
- **Stale:** held 96 steps (24h) without any of the above firing;
- **Portfolio drawdown guard:** tracked equity falls more than 4% below its
  peak — every position is flattened and no new entries are taken for the
  rest of the run. This is the score's safety valve: a 4% drawdown already
  costs 4% of score, and further trading from a hole risks making it worse.

## Portfolio tracking (the replay never reports fills or balances)

The bot reconstructs its own ledger from its decisions plus the candle
opens/closes, using exact integer (pBTC) math that mirrors the engine:

- `E = BTC balance + Σ positions × latest close` (integer floor division).
- A buy's spend is `floor(E × pct / 100)`; it fills at the next candle's
  open: quantity `floor(floor(spend × 9970/10000) × 10^12 / open)`, balance
  falls by the spend at the fill.
- A sell fills at the next open: proceeds
  `floor(value(qty, open) × 9970/10000)`, balance rises by the proceeds.
- A pending order resolves on the asset's next line: filled when that line
  is exactly one step (15 min) later, rejected when it is later (the asset
  had no candle at the next step). Pending buys count against the balance
  and the 2-position cap, so the bot never issues a buy the replay would
  reject for insufficient BTC.

## What it does not do

- No shorting (the protocol has no short side), no leverage, no
  martingale / averaging down.
- No randomness, no network, no clock, no file reads — the same feed always
  produces the same decisions, so the two grading runs agree byte for byte.
- No float money math: prices are compared and settled as integers; floats
  are used only for the EMA/ATR indicators.

## Practice-window validation (Dec 1–4, 2026, 288 steps)

Local `grade-local` on the kit's practice data:

| bot | final BTC | worst drawdown | score | trades |
| --- | --- | --- | --- | --- |
| hold (house baseline) | 1.0000 | 0.00% | 1.0000 | 0 |
| momentum (house baseline) | 0.7880 | 21.20% | 0.6209 | 440 |
| **this bot** | **1.0642** | **2.09%** | **1.0420** | 12 |

The house momentum bot churns (440 trades, ~23% of the starting balance in
fees) and loses a fifth of the account. This bot trades rarely (12 trades):
it roughly breaks even in the flat first half (score 0.9695 on the first 144
steps alone) and captures the second half's uptrend (score 1.0558 on the
last 144 steps alone). Parameters were chosen for robustness across both
halves, not for the best single full-window number — e.g. the 2.5% stop and
the 1% momentum filter beat tighter/looser variants on both halves.
