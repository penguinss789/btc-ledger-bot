# Strategy

1. For each asset, maintain a 6-bar and 24-bar EMA. Require their positive
   relationship to persist for two eligible closes and 12-bar momentum of
   at least 125 basis points.
2. At most one position, sized at 20% of marked portfolio equity. Preserve
   the remaining 80% in BTC. Orders fill at the next candle open or lapse
   if the next asset bar is missing. No trade may use a future candle.
3. Exit on EMA reversal, a 1% move below entry, an adaptive trailing stop,
   96 bars held, or the portfolio drawdown guard. A recent exit enforces a
   four-bar cooldown. No time-of-day schedule fitted to the practice tape.
4. Choose this version for lower downside across historical proxy windows,
   not because it won a leaderboard replay. The recent holdout has one
   no-trade window and a below-cash mean. See README for exact results.
