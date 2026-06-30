# Momentum ETF — Long-Only Rotation

Estratégia **Momentum Long-Only** (curso Digital Hub Insights): top-10 ETFs equal-weight, rebalance mensal, lookback 12 meses.

**Módulo separado da frota MT5** — roda em Python nativo (não usa `./run.sh` / Wine).

## Parâmetros locked

| Parâmetro | Valor |
|-----------|-------|
| Lookback | 12 meses |
| Holding | 1 mês |
| Top N | 10 ETFs |
| Peso | 10% cada (equal-weight) |
| Long-only | sim (sem short) |
| Anti-lookahead | `shift(1)` / rebalance no 1º dia útil após sinal |
| Return cap (simples) | ±75% |
| Universo | 58 ETFs (equity + fixed income + commodities) |
| Benchmark | SPY |

## Setup

```bash
cd momentum_bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Opcional em `.env`: `FMP_API_KEY`, `EODHD_API_KEY` (default: yfinance).

## Pipeline completo

### NB1 — Validação (deciles)

```bash
python -m momentum_bot.research
python -m momentum_bot.research --refresh --source yf
```

Saídas: `Reports/momentum_deciles.csv`, `Reports/momentum_deciles_heatmap.png`

### NB2 — Sinais + backtest simples

```bash
python -m momentum_bot.build_signals
python -m momentum_bot.build_signals --source yf
```

Gera em `momentum_bot/data/`:
- `df_prices_monthly.pkl`
- `df_prices_daily.pkl`
- `top_etfs_monthly.pkl`

### NB3 — Backtest profissional

```bash
python -m momentum_bot.backtest_pro
python -m momentum_bot.backtest_pro --commission 1.0 --slippage-mode random
```

Saídas:
- `momentum_bot/data/trades_log.txt` — log auditável BUY/SELL
- `Reports/momentum_pro_report.csv`
- `Reports/momentum_equity_curve.png`
- `Reports/momentum_tear_sheet.csv`

### Sinal atual (rebalance manual)

```bash
python -m momentum_bot.current_signal
```

Exporta `Reports/momentum_signal_YYYY-MM.json` com top-10 e pesos.

## Arquitetura

```
momentum_bot/
├── config.py           # parâmetros locked
├── universe.py         # 58 ETFs
├── data.py             # download + cache
├── signals.py          # momentum 12m → ranks → top_10
├── backtest_simple.py  # NB2 equal-weight + shift(1)
├── engine.py           # NB3 event-driven
├── research.py         # NB1 deciles
├── build_signals.py    # CLI NB2
├── backtest_pro.py     # CLI NB3
├── current_signal.py   # export JSON
└── dhi.py              # wrapper examples/7. functions.py
```

## Referências

- `examples/7. functions.py` — funções do curso DHI
- Notebooks: `examples/17.*` (NB2), `examples/23.*` (NB3)
