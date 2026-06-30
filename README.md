# Mt5 Bots — Portfólio Quantitativo

Laboratório de trading algorítmico para **MetaTrader 5** (XM Global) via **Linux + Wine + Python 3.10**.

Portfólio live com **8 bots** (6 famílias de estratégia, 5 instrumentos): **4 locked @ 1%** + **4 forward/lab @ 0,5%** (~**6% agregado** se todos stoparem no mesmo dia). Entry point único: `live_portfolio.py`.

**Catálogo completo (magics 900xx, o que cada bot faz):** [`docs/BOTS.md`](docs/BOTS.md)

| Handoff técnico | Estratégia |
|-----------------|------------|
| [`docs/DIDI.md`](docs/DIDI.md) | Didi Agulhada v1.4 Strict H1 |
| [`docs/BREAKOUT.md`](docs/BREAKOUT.md) | Breakout H1 GOLD |
| [`docs/ORB.md`](docs/ORB.md) | ORB M15 US30Cash |
| [`DOCUMENTATION.md`](DOCUMENTATION.md) | SMC Sniper v1.0 |
| [`docs/MOMENTUM.md`](docs/MOMENTUM.md) | Momentum ETF (Python) + Momentum XM (MT5 → EA JSON) |

---

## Ambiente

| Item | Valor |
|------|-------|
| SO | Linux + Wine |
| Broker | XM Global |
| Símbolo ouro | `GOLD` (não `XAUUSD`) |
| Símbolo Dow XM | `US30Cash` (não `US30` / `NAS100`) |
| Execução Python | `./run.sh script.py` → `C:\Python310\python.exe` |
| Credenciais | `.env` (gitignored) |

```bash
cp .env.example .env
# Edite MT5_LOGIN, MT5_PASSWORD, MT5_SERVER
```

Variáveis em `.env.example`. O `run.sh` carrega `.env` automaticamente.

---

## Frota — resumo

### Portfólio live (8 bots)

| # | Bot | Par | Magic | Risco | Perfil |
|---|-----|-----|-------|-------|--------|
| 1 | Didi v1.4 Strict H1 | EURUSD | 90002 | 1% | `didi_bot/profiles/eurusd_v14_strict.py` |
| 2 | Didi v1.4 Strict H1 | AUDUSD | 90003 | 1% | `didi_bot/profiles/audusd_v14_strict.py` |
| 3 | Breakout H1 (locked) | GOLD | 90004 | 1% | `breakout_bot/profiles/gold_locked.py` |
| 4 | Breakout BE lab | GOLD | 90016 | 0,5% | `breakout_bot/profiles/gold_locked_be.py` |
| 5 | ORB M15 + trend H1 | US30Cash | 90005 | 1% | `orb_bot/profiles/us30_trend_h1.py` |
| 6 | SMC Sniper locked | USDJPY | 90011 | 0,5% | `smc_bot/profiles/usdjpy_locked.py` |
| 7 | SMC Anti-Panic lab | USDJPY | 90012 | 0,5% | `smc_bot/profiles/usdjpy_anti_panic.py` |
| 8 | Cycles v2 vol-guard | GOLD | 90015 | 0,5% | `cycles_bot/profiles/gold_cycles_v2.py` |

**Magic Numbers:** cada valor `900xx` identifica um perfil no MT5 (ordens/posições isoladas). Tabela completa: [`docs/BOTS.md#registro-de-magic-numbers-faixa-900xx`](docs/BOTS.md#registro-de-magic-numbers-faixa-900xx).

### Fora da frota (laboratório)

| Perfil | Par | Magic | Notas |
|--------|-----|-------|-------|
| SMC `eurusd_locked` | EURUSD | 90006 | Lab offline |
| SMC `gold_locked` | GOLD | 90007 | Lab offline |
| Cycles A700 (legado) | GOLD | 90009 | Substituído por 90015 |
| Breakout vol-guard | GOLD | 90013/90014 | Lab |

Detalhes por estratégia: [`docs/BOTS.md`](docs/BOTS.md).

**Arquitetura live:** um processo, uma conexão MT5, engines isolados por Magic Number.

```
live_portfolio.py          ← entry point unificado (8 bots)
portfolio/sniper_locked.py ← config da frota (NAO ALTERAR sem WFA)
portfolio/forward_journal.py ← journal de deals por magic
didi_bot/live_portfolio.py ← redireciona para live_portfolio.py
```

### Gestão de risco

- Lote dinâmico: % do saldo por trade (base $10k nos backtests).
- Locked: 1% cada (90002, 90003, 90004, 90005).
- Labs/forward: 0,5% cada (90011, 90012, 90015, 90016).
- Teto agregado ~6%: evita ruína por correlação em choques globais (GOLD tem 3 engines).
- Perfis **locked** não devem ser alterados após validação.

---

## Validação principal (janela 2025–2026)

Período usado para selar os perfis (walk-forward IS/OOS).

### Didi EURUSD (90002)

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| Full | +$9,14* | 14 | 57,1% | 0,04% |
| IS 2025 | +$5,66 | 12 | 58,3% | — |
| OOS 2026 | +$3,48 | 2 | 50,0% | — |

\*Baseline 1% sobre depósito simulado de referência; escala linear com saldo.

### Didi AUDUSD (90003)

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| Full | +$901 | 18 | 55,6% | 2,49% |
| IS 2025 | +$388 | 13 | 46,2% | 1,41% |
| OOS 2026 | +$496 | 5 | 80,0% | 1,16% |

### Breakout GOLD (90004) — W=18 S=3 RR=3.0 vol filter

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| Full | +$4.244 | 24 | 62,5% | 2,97% |
| IS 2025 | +$2.830 | 19 | 57,9% | 2,97% |
| OOS 2026 | +$1.358 | 5 | 80,0% | 2,19% |

### ORB US30Cash (90005) — R15 MARKET_CLOSE RR2.0 vol filter

Sessão NY na XM: caixote 16:30, entrada até 20:00, EOD 23:00. **STOP_ORDER rejeitado** (OOS negativo no grid).

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| IS 2025 | +$959 | 233 | 43,8% | 8,60% |
| OOS 2026 | +$897 | 90 | 44,4% | 9,28% |
| 4Y contínuo | +$1.896 | 914 | 43,0% | 13,61% |

---

## Stress test — 4 anos (01.06.2022 → 01.06.2026)

Backtest contínuo, depósito $10k por bot, risco 1%, Open price only.

| Bot | Lucro | Trades | WR | DD máx. |
|-----|-------|--------|-----|---------|
| Didi EURUSD | +$1.632 | 53 | 50,9% | 5,16% |
| Didi AUDUSD | +$760 | 46 | 50,0% | 4,00% |
| Breakout GOLD | +$766 | 82 | 29,3% | 9,68% |
| ORB US30Cash | +$1.896 | 914 | 43,0% | 13,61% |
| **Total (contas isoladas)** | **+$5.055** | — | — | — |

Relatórios HTML gerados em `Reports/` (gitignored).

---

## Breakdown por regime (ano a ano)

Cada ano reinicia com $10k (não é composto). Útil para ver **regimes**, não para somar lucro real.

### Lucro líquido ($)

| Ano | EURUSD | AUDUSD | GOLD | US30 | Total |
|-----|--------|--------|------|------|-------|
| 2022 (jun–dez) | −529 | −303 | −936 | −246 | −2.014 |
| 2023 | +588 | +11 | −548 | −646 | −595 |
| 2024 | +890 | −130 | +665 | +403 | +1.828 |
| 2025 | +520 | +388 | +2.830 | +959 | +4.697 |
| 2026 (jan–jun) | +129 | +496 | +1.358 | +897 | +2.880 |

### Leitura dos regimes

- **2022–2023 (inverno):** rompimentos falhavam; GOLD WR 14–23%. Portfólio sangra, Didi EURUSD amortece em 2023.
- **2024 (virada):** EURUSD carrega (+$890); GOLD volta ao verde.
- **2025–2026 (regime atual):** edge validado — GOLD explode, ORB US30 forte, AUDUSD WR 80% em 2026.

### Lição: contínuo vs. isolado

A soma dos anos isolados no GOLD (~+$3.369) **≠** backtest contínuo (+$766). Perdas em 2022–2023 reduzem o saldo; lote dinâmico fica subalavancado quando o rali chega (High-Water Mark lento). Por isso o **teto agregado de 3%** e risco fixo por sniper são essenciais — não é detalhe, é sobrevivência entre ciclos.

---

## Comandos

### Portfólio live (demo — quando autorizado)

```bash
./run.sh live_portfolio.py --check   # valida MT5 + símbolos; não envia ordens
./run.sh live_portfolio.py           # loop live (Algo Trading ON no MT5)
./run.sh portfolio/forward_journal.py --days 7
```

### Backtest portfólio locked

```bash
# 4 anos (default: jun/2022 → jun/2026)
./run.sh portfolio/backtest_locked.py

# Breakdown ano a ano
./run.sh portfolio/backtest_locked.py --yearly --quiet

# Período customizado / um sniper
./run.sh portfolio/backtest_locked.py --from 01.01.2022 --to 01.06.2026
./run.sh portfolio/backtest_locked.py --only gold
```

### Backtest individual

```bash
# Didi
./run.sh didi_bot/backtest_symbol.py EURUSD --locked
./run.sh didi_bot/backtest_symbol.py AUDUSD --locked
./run.sh didi_bot/backtest_oos.py is2025
./run.sh didi_bot/backtest_oos.py oos2026

# Breakout GOLD
./run.sh breakout_bot/backtest_symbol.py GOLD --locked
./run.sh breakout_bot/backtest_oos.py gold-is2025
./run.sh breakout_bot/backtest_oos.py gold-oos2026

# ORB US30Cash
./run.sh orb_bot/backtest_symbol.py --locked
./run.sh orb_bot/backtest_oos.py is2025
./run.sh orb_bot/backtest_oos.py oos2026
./run.sh orb_bot/backtest_stress.py
./run.sh orb_bot/backtest_stress.py --yearly --quiet
./run.sh orb_bot/grid_search.py

# SMC Sniper (laboratório)
./run.sh smc_bot/backtest_oos.py eurusd_locked is2025
./run.sh smc_bot/backtest_oos.py usdjpy_locked oos2026
./run.sh smc_bot/backtest_symbol.py --profile gold_locked
./run.sh smc_bot/grid_search.py --profile usdjpy_locked

# Momentum ETF (Python nativo — fora do MT5)
./run_momentum.sh all
./run_momentum.sh signal       # top-10 JSON (rebalance trimestral)
./run_momentum.sh backtest     # NB3 — default 3m holding, $1/trade

# Momentum XM (Wine + MT5 live Python, magic 90017)
./run.sh live_portfolio.py --check
./run_momentum_mt5.sh --forward          # cache + DQ + monitor + journal
./run_momentum_mt5.sh --fatigue          # scan + OOS + stress completo
./run.sh momentum_bot/monitor_momentum.py --sync-journal
```

### Exploração (não produção)

Pares Didi testados com params v1.4 e **rejeitados**: GBPUSD, USDJPY, USDCAD, USDCHF. Super Bot MR sem edge.

---

## Estrutura do repositório

```
├── live_portfolio.py          # Portfólio unificado (9 bots)
├── portfolio/
│   ├── sniper_locked.py       # Config frota live
│   ├── forward_journal.py     # Journal por magic
│   └── backtest_locked.py
├── didi_bot/
├── breakout_bot/
├── orb_bot/
├── cycles_bot/                # Cycles Theory GOLD v2
├── smc_bot/
├── momentum_bot/              # Momentum ETF US + XM MT5 export
├── docs/BOTS.md               # Catálogo + registro 900xx
├── mt5_connect.py
├── run.sh
├── run_momentum.sh            # Pipeline momentum ETF (venv nativo)
├── run_momentum_mt5.sh        # Momentum XM -> EA JSON (Wine)
└── Reports/                   # HTML + journals (gitignored)
```

---

## Status

| Item | Estado |
|------|--------|
| Frota demo (8 bots) | Ativa — `live_portfolio.py` |
| Magics 90002–90016 | Documentados em `docs/BOTS.md` |
| SMC EUR/GOLD (90006/90007) | Fora do live — lab |
| Cycles 90009 → 90015 | Migração v2 concluída |
| `live_portfolio.py --check` | OK |

**Não alterar** arquivos marcados `LOCKED` / `NAO ALTERAR` nos perfis sem novo ciclo completo de validação (IS/OOS + stress multi-ano).

---

## Dependências

- MetaTrader 5 (XM Global) via Wine
- Python 3.10 (Wine): `MetaTrader5`, `strategytester5`
- Credenciais em `.env`

Scripts numerados (`5. main.py`, etc.) são material de curso; produção MT5 está em `didi_bot/`, `breakout_bot/`, `orb_bot/`, `cycles_bot/`, `smc_bot/` e `portfolio/`. Momentum: `momentum_bot/` — ETF via `./run_momentum.sh`, XM via `./run_momentum_mt5.sh`.
