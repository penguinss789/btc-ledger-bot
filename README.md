# BTC Ledger Bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/penguinss789/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/penguinss789/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A paper-trading bot for the make.fun bounty
[BTC Ledger: Trade 3 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).
It starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC
on 15-minute candles, paying a 0.3% fee per trade, scored on final BTC ×
(1 − worst drawdown).

## How it works

`main.py` (Python 3.13, standard library only) reads one NDJSON candle line
per asset on stdin and answers each with one decision — `hold`, `buy` or
`sell` with a percent of total holdings — before the next line arrives.

The strategy is EMA trend-following with a momentum confirmation and a
drawdown guard; see [STRATEGY.md](STRATEGY.md) for the full description:

- **Enter** only on a confirmed trend: EMA(6) above EMA(24) for 2 candles
  *and* the close up ≥ 1% over the last 12 candles. 50% of estimated total
  holdings per trade, at most 2 positions at once.
- **Exit fast** on a trailing stop (2.5% or 1.5× ATR below the high), a 1.5%
  hard stop, an EMA cross back down, or 96 steps held.
- **Drawdown guard:** if tracked equity falls more than 4% below its peak,
  flatten everything and stop entering.
- The bot **tracks its own ledger** (BTC balance, positions, pending orders)
  from its decisions and the candle opens/closes with exact integer math,
  since the replay never reports fills or balances.

## Practice-window results (Dec 1–4, 2026, kit `grade-local`)

| bot | final BTC | worst drawdown | score | trades |
| --- | --- | --- | --- | --- |
| hold (house baseline) | 1.0000 | 0.00% | 1.0000 | 0 |
| momentum (house baseline) | 0.7880 | 21.20% | 0.6209 | 440 |
| **this bot** | **1.0642** | **2.09%** | **1.0420** | 12 |

## Files

- `main.py` — the bot (the grader runs `python3 -P -s /bot/main.py`)
- `STRATEGY.md` — how the bot decides
- `LICENSE` — MIT
- `.makefun/owner.json` — claim file naming the payout wallet
