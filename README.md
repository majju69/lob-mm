# lob-mm: a C++ limit order book and an Avellaneda–Stoikov market maker

Three parts:

1. **Order book reconstruction from real exchange data.** The project rebuilds the book from a full trading day of Nasdaq BX TotalView-ITCH 5.0 data, using SPY on 30 Dec 2019 (614,578 messages).
2. **Two C++ order books with identical behaviour.**
   - `MapBook` is the readable version: `std::map` levels and an `unordered_map` of orders.
   - `FastBook` is the speed version: tick-indexed arrays, an order pool with a free list, and a flat hash map.
   - Both also work as a price-time-priority matching engine.
3. **An Avellaneda–Stoikov market maker.** It is first simulated as in the 2008 paper, then backtested on the real SPY order flow.

Correctness: a slow Python reference book (`src/lob_mm/book.py`) acts as the referee. All three books print the same 458,782 events for the whole day, line for line.

## Results

**Speed** (`make bench`, Apple M4, clang -O2; throughput is the fastest of 10 runs):

| book | workload | messages | M msgs/s | p50 ns | p99 ns | p99.9 ns |
|---|---|---:|---:|---:|---:|---:|
| MapBook | ITCH replay (SPY day) | 614,578 | 13.7 | 83 | 167 | 209 |
| FastBook | ITCH replay (SPY day) | 614,578 | **38.8** | 41 | 42 | 125 |
| MapBook | 10M synthetic match/cancel | 10,000,000 | 4.6 | 84 | 1,375 | 2,083 |
| FastBook | 10M synthetic match/cancel | 10,000,000 | **18.6** | 42 | 500 | 792 |

The Mac's `steady_clock` ticks every 41.7 ns, so per-message latencies are multiples of about 42 ns. For anything that fast, the throughput column is the better measure. FastBook is 2.8× faster on the real day and 4.0× on matching; across four runs the map book did 12.7–13.7 and the fast book 38.5–38.8 M msgs/s on the ITCH day.

**Avellaneda–Stoikov simulation** (`uv run python -m lob_mm.as_model`; 1000 paths, the paper's parameters):

| γ | strategy | spread | profit | std(profit) | std(final q) | paper: profit / std / std(q) |
|---|---|---:|---:|---:|---:|---|
| 0.1 | inventory | 1.29 | 64.82 | 6.52 | 2.87 | 62.94 / 5.89 / 2.80 |
| 0.1 | symmetric | 1.29 | 68.81 | 13.80 | 8.84 | 67.21 / 13.43 / 8.66 |
| 0.01 | inventory | 1.33 | 68.44 | 8.75 | 5.06 | 66.78 / 8.76 / 4.70 |
| 0.5 | inventory | 1.15 | 48.44 | 5.98 | 1.96 | 33.92 / 4.72 / 1.88 |

The γ = 0.1 and γ = 0.01 rows reproduce the paper's tables. For γ = 0.5 the risk numbers match but the profit does not: 48 against 33.9, stable across seeds.

**Real-data backtest** (`uv run python -m lob_mm.backtest`):
- Calibration uses 9:30–10:00 only: σ = 0.0186 $/√s, k = 110.7 per $, A = 1.32 per second.
- The strategy trades 10:00–16:00, re-quoting every second, with fills of up to 100 shares.

| fill rule | γ | P&L $ | shares | edge ¢/sh | 60 s markout ¢/sh | std(inventory) | std(1-min P&L) $ |
|---|---|---:|---:|---:|---:|---:|---:|
| optimistic | 0 (symmetric) | +2,415 | 123,998 | 1.14 | −0.53 | 6,424 | 1,095 |
| optimistic | 0.005 | −1,733 | 59,073 | 1.11 | −2.21 | 184 | 15 |
| strict | 0 (symmetric) | −574 | 36,762 | 1.22 | −1.64 | 1,493 | 339 |
| strict | 0.005 | −1,128 | 22,446 | 1.13 | −3.24 | 135 | 14 |

What the backtest shows:
- **Risk.** The inventory skew cuts inventory risk by about 35× and P&L volatility by about 70×.
- **The symmetric quoter's profit isn't market making.** It ends the day short about 31,000 shares, and its +$2,415 is the move in SPY's price.
- **Adverse selection.** Both strategies earn about 1.1¢ per share against the mid when they trade. One minute later the mid has moved against them, so the markout is negative. The A–S model assumes fills don't predict prices, and real order flow breaks that assumption.

## Run it

```bash
make                                   # builds build/extract, build/replay, build/bench
tools/download.sh                      # 391 MB from emi.nasdaq.com, ~4 min
gunzip -c data/20191230.BX_ITCH_50.gz | build/extract SPY > data/SPY.itch
make test                              # 29 tests: C++ vs Python on scripts, fixture and the full day
make bench
uv run python -m lob_mm.as_model
uv run python -m lob_mm.backtest
```

## Layout

| file | what |
|---|---|
| `cpp/itch.hpp` | ITCH 5.0 decoding (big-endian), shared structs, `apply()` for any book |
| `cpp/book_map.hpp` | v1 book: `std::map` levels, intrusive FIFO per level, `unordered_map` ids |
| `cpp/book_fast.hpp` | v2 book: arrays by tick, pool + free list, open-addressing `IdMap` |
| `cpp/extract.cpp` | keep one symbol from a full-day file |
| `cpp/replay.cpp` | print trades (T) and top-of-book changes (Q); script mode for the matching engine |
| `cpp/bench.cpp` | throughput and latency, both books, ITCH and synthetic workloads |
| `src/lob_mm/itch.py`, `book.py`, `events.py` | Python decoder, reference book, C++ bridge |
| `src/lob_mm/as_model.py` | A–S simulation (paper Section 3.3) |
| `src/lob_mm/backtest.py` | calibration and backtest on real SPY flow |

## Limitations

- **One venue.** BX is a small part of SPY volume, so this is BX's book, not the national best bid/offer.
- **No queue position or latency model.** "Optimistic" assumes we are first at our price, and "strict" only counts trades through our price. Reality lies between the two.
- **No fees.** BX charges the maker, so real P&L would be lower still.
- **One day.** The P&L figures describe this day only; none of them is an estimate of an edge.
