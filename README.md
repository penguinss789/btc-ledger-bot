# BTC Ledger Bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/penguinss789/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/penguinss789/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

## Risk-adjusted research revision

**Not a competition submission.** This branch preserves the version on `main`.
It is a simulated BTC Ledger strategy, with no live orders, keys, or network access.

The bot retains EMA-confirmed momentum but buys 20% instead of 50%, holds at
most one asset, requires a 1.25% 12-bar move, and cuts the hard stop to 1%.
The exact-integer ledger still fills only at the next candle open.

| Metric | GitHub parent e3bb92a | This branch |
|---|---:|---:|
| Make Fun public practice score | 1.04918 | 0.99184 |
| Practice ending BTC | 1.07149 | 0.99617 |
| Practice maximum drawdown | 2.0825% | 0.4351% |
| Practice filled orders / rejected decisions | 14 / 0 | 2 / 0 |
| July–September development mean score (30 windows) | 0.97497 | 0.99547 |
| October–November holdout mean score (20 windows) | 0.94657 | 0.99424 |
| Holdout worst score | 0.91325 | 0.98442 |
| Holdout windows with a filled order | 20/20 | 19/20 |

The lower-exposure version lost less across unseen proxy windows, but
underperformed the parent on the official development tape and did not show
a cash-beating average. An idle window is not reward-eligible. The lower
variance does not imply higher odds of winning a single final.

### Reproduction

- `python3.13 -m unittest -v` runs protocol, fill, and missing-candle tests.
- Run Make Fun's kit from the kit directory: `node cli/makefun.mjs grade-local --kit . --bot /path/to/this/repo --driver process`.
  This reproduces decisions locally (not official Docker or transcript checks).
- Historical proxy replay: use the [Binance spot archive](https://data.binance.vision/?prefix=data/spot/monthly/klines/)
  for BTCUSDT, ETHUSDT, SOLUSDT, and RAYUSDT, 15-minute monthly ZIPs
  from July through November 2026. Save them as e.g. `BTC-07.zip`.
  `git show e3bb92a:main.py > /tmp/btc-ledger-parent.py`,
  then `python3.13 evaluate.py /path/to/zips --previous /tmp/btc-ledger-parent.py`.
  Archives and private logs are not included. Prices are spot USDT OHLC ratios
  to BTC, not Make Fun's Solana pool prices. Evaluation resets to 1 BTC
  for each nonoverlapping 288-bar window and applies 0.3% fees per side.
  Parameter selection used only July–September. Cash/no-fill windows are
  included in all reported historical means.
