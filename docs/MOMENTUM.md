# Momentum ETF — Long-Only Rotation

Estratégia **Momentum Long-Only** (curso Digital Hub Insights): top-10 ETFs equal-weight, lookback 12 meses.

**Módulo separado da frota MT5** — roda em Python nativo (`./run_momentum.sh`, não usa Wine).

## Parâmetros locked (perfil recomendado)

| Parâmetro | Valor | Notas |
|-----------|-------|-------|
| Lookback | 12 meses | momentum trailing |
| **Holding** | **3 meses** | rebalance **trimestral** (validado > mensal) |
| Top N | 10 ETFs | equal-weight 10% |
| Long-only | sim | sem short |
| Anti-lookahead | `shift(1)` / NB3 no 1º dia útil após sinal | |
| Return cap (NB2 simples) | ±75% | |
| Universo | 58 ETFs | equity + fixed income + commodities |
| Benchmark | SPY | |
| Comissão default NB3 | $1/trade | broker barato US; `--commission 0` para baseline |
| Slippage | 10 bps fixo | `--slippage-mode random` para stress |

**Lab / curso DHI:** `HOLDING_MONTHS_LAB = 1` (mensal) — comparar com `--holding-months 1`.

## Validação (nov/2018 → jun/2026)

| Cenário | Capital | Final | CAGR | Alpha vs SPY | Sharpe |
|---------|---------|-------|------|--------------|--------|
| Trimestral $1/trade | $10k | **$38.518** | 19,2% | +77 pp | 1,01 |
| Mensal $1/trade | $10k | $33.164 | 16,9% | +24 pp | 0,99 |
| Trimestral $1/trade | $100k | **$416.522** | 20,5% | +109 pp | 1,05 |
| Mensal $1/trade | $100k | $370.679 | 18,6% | +63 pp | 1,05 |

Trimestral: ~50% menos trades, max DD ~−20% (vs ~−16% mensal). **Não usar** broker $5+/trade em conta pequena.

## Setup

```bash
# Da raiz do repo (recomendado)
./run_momentum.sh setup
./run_momentum.sh all          # NB1 → NB2 → NB3 → sinal JSON

# Ou manualmente
cd momentum_bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

**Dados:** default `yfinance` via `momentum_bot/providers.py`. Se existir `examples/7. functions.py` (curso DHI), usa esse módulo. Opcional em `.env`: `FMP_API_KEY`, `EODHD_API_KEY`.

## Pipeline completo

### NB1 — Validação (deciles)

```bash
python -m momentum_bot.research --refresh --source yf
```

Saídas: `Reports/momentum_deciles.csv`, `Reports/momentum_deciles_heatmap.png`

### NB2 — Sinais + backtest simples

```bash
python -m momentum_bot.build_signals --source yf
```

Gera em `momentum_bot/data/`:
- `df_prices_monthly.pkl`
- `df_prices_daily.pkl`
- `top_etfs_monthly.pkl`

### NB3 — Backtest profissional (trimestral default)

```bash
python -m momentum_bot.backtest_pro
python -m momentum_bot.backtest_pro --commission 1.0 --capital 10000
python -m momentum_bot.backtest_pro --holding-months 1   # lab mensal
```

Saídas:
- `momentum_bot/data/trades_log.txt`
- `Reports/momentum_pro_report.csv`
- `Reports/momentum_equity_curve.png`
- `Reports/momentum_tear_sheet.csv`

### Sinal atual (rebalance manual)

```bash
python -m momentum_bot.current_signal
```

Exporta `Reports/momentum_signal_YYYY-MM.json` com top-10, `holding_months` e próximo slot trimestral.

## Arquitetura

```
momentum_bot/
├── config.py           # HOLDING_MONTHS=3, COMMISSION=1.0
├── providers.py        # yfinance (fallback sem curso DHI)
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

- `examples/7. functions.py` — funções do curso DHI (opcional)
- Notebooks: `examples/17.*` (NB2), `examples/23.*` (NB3)
