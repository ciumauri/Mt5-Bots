# Mt5 Bots — Portfólio Quantitativo

Laboratório de trading algorítmico para **MetaTrader 5** (XM Global) via **Linux + Wine + Python 3.10**.

Portfólio live com **4 estratégias locked**, risco **1% por sniper** (~**4% agregado** se todos stoparem no mesmo dia). Módulo **SMC Sniper** em laboratório offline (3 perfis). Infra validada em backtest; **live em standby** até autorização explícita.

**Catálogo geral:** [`docs/BOTS.md`](docs/BOTS.md)

| Handoff técnico | Estratégia |
|-----------------|------------|
| [`docs/DIDI.md`](docs/DIDI.md) | Didi Agulhada v1.4 Strict H1 |
| [`docs/BREAKOUT.md`](docs/BREAKOUT.md) | Breakout H1 GOLD |
| [`docs/ORB.md`](docs/ORB.md) | ORB M15 US30Cash |
| [`DOCUMENTATION.md`](DOCUMENTATION.md) | SMC Sniper v1.0 |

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

### Portfólio live (4 snipers)

| Bot | Par | Magic | Risco | Perfil |
|-----|-----|-------|-------|--------|
| Didi Agulhada v1.4 Strict H1 | EURUSD | 90002 | 1% | `didi_bot/profiles/eurusd_v14_strict.py` |
| Didi Agulhada v1.4 Strict H1 | AUDUSD | 90003 | 1% | `didi_bot/profiles/audusd_v14_strict.py` |
| Breakout H1 | GOLD | 90004 | 1% | `breakout_bot/profiles/gold_locked.py` |
| ORB M15 (NY Open) | US30Cash | 90005 | 1% | `orb_bot/profiles/us30_locked.py` |

### SMC Sniper — laboratório offline

| Perfil | Par | Magic | Risco | Saída | Status |
|--------|-----|-------|-------|-------|--------|
| `eurusd_locked` | EURUSD | 90006 | 1% | TP fixo 2.0R | Aguardando vol macro |
| `gold_locked` | GOLD | 90007 | 0.5% | TP fixo 2.0R | Aguardando vol macro |
| `usdjpy_locked` | USDJPY | 90011 | 0.5% | Híbrido (TP + trailing condicional) | Melhor edge |

Detalhes, sprints R1/R2/R2b e comandos: [`docs/BOTS.md`](docs/BOTS.md#4-smc-sniper-v10-smc_bot).

**Arquitetura live:** um processo, uma conexão MT5, engines isolados por Magic Number.

```
live_portfolio.py          ← entry point unificado
portfolio/sniper_locked.py ← config dos 4 snipers (NAO ALTERAR)
didi_bot/live_portfolio.py ← redireciona para live_portfolio.py
```

### Gestão de risco

- Lote dinâmico: 1% do saldo por trade (base $10k nos backtests).
- Teto agregado ~4%: evita ruína por correlação em choques globais.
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
```

### Exploração (não produção)

Pares Didi testados com params v1.4 e **rejeitados**: GBPUSD, USDJPY, USDCAD, USDCHF. Super Bot MR sem edge.

---

## Estrutura do repositório

```
├── live_portfolio.py          # Portfólio unificado (live)
├── portfolio/
│   ├── sniper_locked.py       # Config 4 snipers
│   └── backtest_locked.py     # Backtest 4Y + yearly
├── didi_bot/                  # Didi Agulhada v1.4 Strict
│   ├── profiles/              # Perfis locked + explore
│   ├── live.py                # Live single-pair
│   └── backtest_*.py
├── breakout_bot/              # Breakout H1 GOLD
│   ├── profiles/gold_locked.py
│   └── backtest_*.py
├── orb_bot/                   # ORB M15 US30Cash (NY open)
│   ├── profiles/us30_locked.py
│   ├── profiles/us30_baseline.py  # exploracao / grid
│   └── backtest_*.py
├── smc_bot/                   # SMC Sniper M15 (laboratório offline)
│   ├── profiles/              # locked + exploratórios
│   ├── engine.py / strategy.py
│   └── backtest_*.py
├── docs/
│   └── BOTS.md                # documentação completa dos bots
├── super_bot/                 # Legado / sem edge (não produção)
├── mt5_connect.py             # Conexão MT5 + .env
├── run.sh                     # Wrapper Wine/Python
└── Reports/                   # HTML backtests (gitignored)
```

---

## Status

| Item | Estado |
|------|--------|
| Portfólio 4 snipers (live) | Selados |
| SMC Sniper (3 perfis) | Laboratório; USDJPY híbrido homologado |
| Backtest 4Y + yearly | Concluído |
| `live_portfolio.py --check` | OK |
| Live / demo forward | **Standby** — aguardando autorização |

**Não alterar** arquivos marcados `LOCKED` / `NAO ALTERAR` nos perfis sem novo ciclo completo de validação (IS/OOS + stress multi-ano).

---

## Dependências

- MetaTrader 5 (XM Global) via Wine
- Python 3.10 (Wine): `MetaTrader5`, `strategytester5`
- Credenciais em `.env`

Scripts numerados (`5. main.py`, etc.) são material de curso; produção está em `didi_bot/`, `breakout_bot/`, `orb_bot/` e `portfolio/`.
