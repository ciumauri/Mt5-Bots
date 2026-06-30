# Momentum — Long-Only Rotation

Duas variantes no repo:

| Variante | Mercado | Runner | Destino |
|----------|---------|--------|---------|
| **ETF US** | 58 ETFs (yfinance) | `./run_momentum.sh` | Rebalance manual / research |
| **XM MT5** | ~120 ativos XM (scan liquidez) | `./run_momentum_mt5.sh` | **`live_portfolio.py`** (Python, magic 90017) |

---

## Momentum XM Broad (live Python) — **perfil recomendado**

Roda na frota como Didi/Breakout/ORB: `MomentumEngine` em `live_portfolio.py`, rebalance trimestral equal-weight, journal magic **90017**.

Python escaneia **~1.500 símbolos XM**, filtra por liquidez e monta universo diversificado:

| Categoria | Cotas no scan |
|-----------|---------------|
| Forex | 20 |
| Derivativos (índices/energia) | 17 |
| Crypto | 15 |
| Ações US | 35 |
| Ações EU | 18 |
| Ações Brasil | 8 |
| Ações Canadá | 7 |

### Parâmetros (`xm_broad`)

| Parâmetro | Valor |
|-----------|-------|
| Universo | **120 símbolos** (scan `discover_xm.py`) |
| Lookback | 12 meses |
| Holding | 3 meses (trimestral) |
| **Top N** | **10** (equal-weight 10% cada) |
| Benchmark | US30Cash (fallback EU50Cash / GOLD) |
| Magic | 90017 |
| Painel efetivo | ~69 símbolos com D1 desde 2018 |

### Comandos

```bash
# Live na frota (igual Didi/Breakout/ORB)
./run.sh live_portfolio.py --check
./run.sh live_portfolio.py

# Scan universo XM (~15 min, cache em data/xm/universe_scan.json)
./run.sh momentum_bot/discover_xm.py --refresh --max-total 120

# Export + backtest NB2
./run_momentum_mt5.sh --backtest

# Pipeline completo de fadiga (scan + OOS + stress anual)
./run_momentum_mt5.sh --fatigue

# Testes individuais (usa cache .pkl)
./run.sh momentum_bot/backtest_oos.py is2025 --profile xm_broad --use-cache
./run.sh momentum_bot/backtest_oos.py oos2026 --profile xm_broad --use-cache
./run.sh momentum_bot/backtest_stress.py --yearly --profile xm_broad --use-cache
```

### Validação fadiga (universo broad, NB2, jun/2026)

| Período | Estratégia | US30Cash | Alpha | Veredito |
|---------|------------|----------|-------|----------|
| IS 2018–2024 | **+215%** | +76% | **+139 pp** | rejeitada MC* |
| IS 2025 | **+22%** | +8% | **+14 pp** | **APROVADA** |
| OOS 2026 YTD | −0,8% | +7% | −8 pp | amostra curta |

Stress anual: **5 anos alpha+** / 4 alpha− (2021, 2023, 2026 fracos).

\*Veredito institucional usa retornos mensais como pseudo-trades; MC DD 95% é conservador.

### Sinal atual (top-10, rebalance jul/2026)

Flex, HPEnterprise, Google, BarrickGold, Halliburton, Toronto-Dominion, BankofNovaScotia, GeneralMot, Vale, KinrossGold.

### Forward demo + journal

1. Rodar `./run.sh live_portfolio.py` (rebalance automático; comments `MOMENTUM|BUY|rebalance`).
2. Pipeline telemetria:
   ```bash
   ./run_momentum_mt5.sh --forward
   ```
3. Ou manualmente:
   ```bash
   ./run_momentum_mt5.sh --cache-only
   ./run.sh momentum_bot/export_validation.py
   ./run.sh momentum_bot/monitor_momentum.py --sync-journal --days 30
   ./run.sh portfolio/dq_governance.py --sync-journal
   ```

Trades magic **90017** → `bot=momentum` em `Reports/forward_journal.csv`. Tier DQ: `momentum_xm`.

---

## Arquivos XM (lab + live)

```
momentum_bot/
├── discover_xm.py       # scan 1500+ simbolos XM
├── universe_xm.py         # core + cache scan
├── benchmark_xm.py        # fallback US30/EU50/GOLD
├── data_mt5.py            # fetch D1 MT5
├── build_cache_mt5.py     # cache .pkl + sinal JSON (lab)
├── engine.py              # MomentumEngine live
├── backtest_oos.py        # walk-forward IS/OOS
├── backtest_stress.py     # stress anual
└── profiles/xm_broad.py   # perfil producao
run_momentum_mt5.sh
```

**Requisitos:** MT5 aberto e logado (XM). Usa `./run.sh` (Wine Python).

Sinal lab: `Reports/momentum_mt5_signal_YYYY-MM.json`  
Estado live: `momentum_bot/data/xm_broad/live_state.json`  
Cache: `momentum_bot/data/xm/universe_scan.json`, `momentum_bot/data/xm_broad/*.pkl`

---

## Momentum ETF US (research / yfinance)

Estratégia **Momentum Long-Only** (curso Digital Hub Insights): top-10 ETFs equal-weight, lookback 12 meses.

**Módulo separado da frota MT5** — roda em Python nativo (`./run_momentum.sh`, não usa Wine).

### Parâmetros locked (perfil recomendado)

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
