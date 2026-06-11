# Documentação dos Bots — Mt5 Bots

Laboratório quantitativo para **MetaTrader 5** (XM Global) em **Linux + Wine + Python 3.10**.

Este arquivo documenta **todas as estratégias de produção e laboratório** do repositório.

| Documento | Escopo |
|-----------|--------|
| **`docs/BOTS.md`** (este arquivo) | Catálogo completo — índice + resumo operacional |
| **`docs/DIDI.md`** | Handoff técnico Didi Agulhada v1.4 Strict |
| **`docs/BREAKOUT.md`** | Handoff técnico Breakout H1 GOLD |
| **`docs/ORB.md`** | Handoff técnico ORB M15 US30Cash |
| **`DOCUMENTATION.md`** | Handoff técnico SMC Sniper v1.0 |
| **`README.md`** | Visão geral do portfólio + comandos rápidos |

Todos os scripts de produção rodam via:

```bash
./run.sh <caminho/do/script.py> [args]
```

Credenciais em `.env` (ver `.env.example`). Símbolos XM: ouro = `GOLD`, Dow = `US30Cash`.

---

## Visão geral da frota

| Bot | Módulo | Par(es) | TF | Magic | Risco | Live | Status |
|-----|--------|---------|-----|-------|-------|------|--------|
| Didi Agulhada v1.4 Strict | `didi_bot/` | EURUSD | H1 | 90002 | 1% | Sim | Produção validada |
| Didi Agulhada v1.4 Strict | `didi_bot/` | AUDUSD | H1 | 90003 | 1% | Sim | Produção validada |
| Breakout | `breakout_bot/` | GOLD | H1 | 90004 | 1% | Sim | Produção validada |
| ORB NY Open | `orb_bot/` | US30Cash | M15 | 90005 | 1% | Sim | Produção validada |
| SMC Sniper | `smc_bot/` | EURUSD | M15 | 90006 | 1% | Não | Homologado IS / OOS parcial |
| SMC Sniper | `smc_bot/` | GOLD | M15 | 90007 | 0.5% | Não | Homologado IS / OOS parcial |
| SMC Sniper | `smc_bot/` | USDJPY | M15 | 90011 | 0.5% | Não | **Melhor edge — híbrido** |

**Portfólio live atual:** 4 snipers (`live_portfolio.py`). SMC ainda **fora do live** — laboratório offline.

---

## Arquitetura comum

```
perfil locked (*.py)  →  config do bot
engine.py             →  execução (fills, SL/TP, trailing)
strategy.py           →  regras de entrada/saída
backtest_*.py         →  validação walk-forward
run.sh                →  Wine + Python 3.10
mt5_connect.py        →  conexão MT5 + .env
```

**Princípios:**
- Perfis `LOCKED` / `NAO ALTERAR` não devem ser editados sem novo ciclo IS/OOS.
- Lote dinâmico: risco % sobre saldo (base $10k nos backtests).
- Magic Number isola ordens/posições por bot no mesmo terminal.

---

## 1. Didi Agulhada v1.4 Strict (`didi_bot/`)

**Handoff completo:** [`DIDI.md`](DIDI.md)

### Fundamentação
Estratégia de tendência H1 baseada no padrão **Agulhada do Didi**: cruzamento simultâneo das linhas rápida e lenta do sistema Didi após período de compressão das médias (as três SMAs “coladas”). O edge exige que o candle do cruzamento contenha as três médias no corpo — filtro de qualidade do “buraco da agulha”.

### Arquitetura

| Arquivo | Função |
|---------|--------|
| `strategy.py` | `DidiAgulhadaStrategy` — detecção de cruzamento + compressão |
| `engine.py` | `DidiBotEngine` — execução market + lote dinâmico |
| `exit_manager.py` | Breakeven + trailing ATR em posições abertas |
| `pair_config.py` | Bridge perfil → engine (magic, risco, símbolo) |
| `profiles/v14_strict_core.py` | Parâmetros compartilhados H1 |
| `profiles/*_v14_strict.py` | Perfis locked por par |

### Lógica de entrada (H1)

1. **Linhas Didi:** `fast_line = SMA(3) − SMA(8)`, `slow_line = SMA(20) − SMA(8)`
2. **Cruzamento (lookback 1 barra):**
   - Compra: `fast_line` cruza de baixo para cima do zero **e** `slow_line` cruza de cima para baixo
   - Venda: inverso
3. **Compressão:** spread máx−mín das 3 SMAs ≤ 25 pips na barra anterior ao sinal
4. **MAs no candle:** as 3 SMAs devem estar dentro do range High/Low do candle gatilho
5. **ADX:** desligado no locked (`USE_ADX_FILTER = False`)

### Lógica de saída

- **SL:** `ATR(14) × 1.5` a partir da entrada
- **TP:** `RR_RATIO = 2.0` (risco fixo 2R)
- **Breakeven:** ativa em `BE_RATIO = 1.0` (1R a favor)
- **Trailing:** ATR × 1.0, só após breakeven (`TRAILING_AFTER_BE = True`)

### Parâmetros locked (core)

| Parâmetro | Valor |
|-----------|-------|
| `SMA_FAST / MID / SLOW` | 3 / 8 / 20 |
| `COMPRESSION_MAX_PIPS` | 25 |
| `ATR_SL_MULT` | 1.5 |
| `RR_RATIO` | 2.0 |
| `RISK_PERCENT` | 1% |

### Perfis locked
| Perfil | Magic | Arquivo |
|--------|-------|---------|
| EURUSD | 90002 | `didi_bot/profiles/eurusd_v14_strict.py` |
| AUDUSD | 90003 | `didi_bot/profiles/audusd_v14_strict.py` |

### Validação (referência)

**EURUSD (90002)**

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| Full 2025–2026 | +$9,14* | 14 | 57,1% | 0,04% |
| IS 2025 | +$5,66 | 12 | 58,3% | — |
| OOS 2026 | +$3,48 | 2 | 50,0% | — |

**AUDUSD (90003)**

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| Full 2025–2026 | +$901 | 18 | 55,6% | 2,49% |
| IS 2025 | +$388 | 13 | 46,2% | 1,41% |
| OOS 2026 | +$496 | 5 | 80,0% | 1,16% |

### Comandos

```bash
./run.sh didi_bot/backtest_symbol.py EURUSD --locked
./run.sh didi_bot/backtest_symbol.py AUDUSD --locked
./run.sh didi_bot/backtest_oos.py is2025
./run.sh didi_bot/backtest_oos.py oos2026
./run.sh didi_bot/live.py              # single-pair (legado)
```

Pares explorados e **rejeitados:** GBPUSD, USDJPY, USDCAD, USDCHF.

---

## 2. Breakout H1 (`breakout_bot/`)

**Handoff completo:** [`BREAKOUT.md`](BREAKOUT.md)

### Fundamentação
Rompimento de range em H1: o preço fecha fora do suporte/resistência formado por uma janela deslocada de barras. Edge validado no GOLD em regime de expansão (2025–2026); sofre em mercados laterais prolongados (2022–2023).

### Arquitetura

| Arquivo | Função |
|---------|--------|
| `strategy.py` | `BreakoutStrategy` — cálculo de suporte/resistência + sinal |
| `engine.py` | Execução market na quebra |
| `profiles/gold_locked.py` | Perfil selado W=18 S=3 RR=3.0 |

### Lógica de entrada (H1)

1. Janela: últimas `WINDOW = 18` barras H1, deslocadas `SHIFT = 3` (sem look-ahead na barra atual)
2. `support = min(low)` da janela, `resistance = max(high)` da janela
3. **Filtro volume:** `tick_volume` atual > média da janela (`USE_VOLUME_FILTER = True`)
4. **Compra:** `close > resistance` → entrada no ask, SL no support
5. **Venda:** `close < support` → entrada no bid, SL no resistance

### Lógica de saída

- **TP:** distância entrada−SL multiplicada por `RR_RATIO = 3.0`
- Sem breakeven/trailing — saída fixa SL/TP

### Parâmetros locked

| Parâmetro | Valor |
|-----------|-------|
| `WINDOW` | 18 |
| `SHIFT` | 3 |
| `RR_RATIO` | 3.0 |
| `USE_VOLUME_FILTER` | True |
| `RISK_PERCENT` | 1% |
| Magic | 90004 |

### Perfil locked
`breakout_bot/profiles/gold_locked.py` — símbolo `GOLD` (XM)

### Validação

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| Full 2025–2026 | +$4.244 | 24 | 62,5% | 2,97% |
| IS 2025 | +$2.830 | 19 | 57,9% | 2,97% |
| OOS 2026 | +$1.358 | 5 | 80,0% | 2,19% |

### Comandos

```bash
./run.sh breakout_bot/backtest_symbol.py GOLD --locked
./run.sh breakout_bot/backtest_oos.py gold-is2025
./run.sh breakout_bot/backtest_oos.py gold-oos2026
```

---

## 3. ORB M15 NY Open (`orb_bot/`)

**Handoff completo:** [`ORB.md`](ORB.md)

### Fundamentação
Opening Range Breakout na abertura de Nova York. O caixote inicial (primeiros 15 minutos da sessão NY na XM) define suporte/resistência intraday; entradas por fechamento de barra M15 fora do range. Alta frequência (~200+ trades/ano).

### Arquitetura

| Arquivo | Função |
|---------|--------|
| `strategy.py` | `ORBStrategy` — máquina de estados diária (`DayState`) |
| `engine.py` | Market orders + flatten EOD |
| `profiles/us30_locked.py` | Perfil selado R15 MARKET_CLOSE |
| `profiles/us30_baseline.py` | Exploração / grid (não produção) |

### Sessão NY (horário servidor XM)

| Evento | XM | NY (EST) |
|--------|-----|----------|
| Abertura caixote R15 | 16:30 | 09:30 |
| Início entradas | 16:45 | 09:45 |
| Deadline entradas | 20:00 | 13:00 |
| EOD flatten | 23:00 | 16:00 |

### Lógica de entrada (M15)

1. **Caixote R15:** High/Low da barra das 16:30 XM formam `box_high` / `box_low`
2. **Entrada:** `ENTRY_TYPE = MARKET_CLOSE` — sinal no fechamento M15 que rompe o caixote
3. **Filtro volume:** volume da barra > média dos últimos 10 períodos
4. **Caixote estreito:** se `box_size < 80 pts`, SL no extremo oposto; senão SL no mid do caixote
5. **1 trade/dia** (`MAX_TRADES_PER_DAY = 1`)
6. **STOP_ORDER:** rejeitado no grid (OOS negativo) — não usar em produção

### Lógica de saída

- **TP:** `PAYOFF_RR = 2.0` sobre distância entrada−SL
- **EOD:** flatten forçado às 23:00 XM

### Parâmetros locked

| Parâmetro | Valor |
|-----------|-------|
| `RANGE_MINUTES` | 15 |
| `ENTRY_TYPE` | MARKET_CLOSE |
| `PAYOFF_RR` | 2.0 |
| `USE_VOLUME_FILTER` | True |
| `RISK_PERCENT` | 1% |
| Magic | 90005 |

### Perfil locked
`orb_bot/profiles/us30_locked.py` — símbolo `US30Cash` (XM)

### Validação

| Período | Lucro | Trades | WR | DD máx. |
|---------|-------|--------|-----|---------|
| IS 2025 | +$959 | 233 | 43,8% | 8,60% |
| OOS 2026 | +$897 | 90 | 44,4% | 9,28% |
| 4Y contínuo | +$1.896 | 914 | 43,0% | 13,61% |

### Comandos

```bash
./run.sh orb_bot/backtest_symbol.py --locked
./run.sh orb_bot/backtest_oos.py is2025
./run.sh orb_bot/backtest_oos.py oos2026
./run.sh orb_bot/backtest_stress.py
./run.sh orb_bot/backtest_stress.py --yearly --quiet
./run.sh orb_bot/grid_search.py
```

---

## 4. SMC Sniper v1.0 (`smc_bot/`)

**Handoff completo:** [`../DOCUMENTATION.md`](../DOCUMENTATION.md)

### Estratégia (método OED)
- **Timeframe:** M15 (execução) + D1 (contexto PDH/PDL)
- **Fluxo:** sweep liquidez PDH/PDL → displacement + FVG → limit na mitigação → RR fixo
- **Killzones XM:** Londres 10–12, NY 15–18:30, flatten EOD 23:00
- **Simulação:** TP/SL intra-barra via High/Low M15 (M1 indisponível na XM)

### Arquivos principais

| Arquivo | Função |
|---------|--------|
| `strategy.py` | Máquina de estados (IDLE → SWEPT → PENDING → IN_TRADE) |
| `engine.py` | Fills limit, exits HL, trailing `UPDATE_SL` |
| `fvg.py` | Detecção Fair Value Gap |
| `liquidity.py` | Sweep PDH/PDL |
| `sessions.py` | Killzones e EOD |
| `volatility.py` | ATR D1 (gate de trailing condicional) |
| `profiles/` | Perfis locked + exploratórios |

### Frota SMC — configuração final (branch `structural-trailing-m15`)

| Perfil | Magic | Params | Saída | Status |
|--------|-------|--------|-------|--------|
| `eurusd_locked` | 90006 | body=0.60, fvg=3.0p, RR=2.0, Londres+NY | **TP fixo puro** | Aguardando vol macro |
| `gold_locked` | 90007 | body=0.55, fvg=12.0p, RR=2.0, Londres+NY, risco 0.5% | **TP fixo puro** | Aguardando vol macro |
| `usdjpy_locked` | 90011 | body=0.55, fvg=5.0p, RR=3.0, NY only, risco 0.5% | **Híbrido** | Melhor edge |

### Flags de saída (por perfil)

```python
# EURUSD e GOLD — baseline purista
USE_STRUCTURAL_TRAILING = False
USE_REGIME_CONDITIONAL_TRAILING = False

# USDJPY — máquina híbrida (Sprint R2b)
USE_STRUCTURAL_TRAILING = True
USE_REGIME_CONDITIONAL_TRAILING = True
ATR_THRESHOLD_TRAILING = 0.90   # trailing só se atr_ratio D1 < 0.90
```

**Trailing estrutural M15 (quando ativo):**
- Ativa após fechamento da 1ª barra M15 completa pós-entrada
- Compra: `novo_sl = low(barra_anterior) - padding` (só sobe)
- Venda: `novo_sl = high(barra_anterior) + padding` (só desce)

### Sprints de pesquisa (laboratório)

| Sprint | Objetivo | Resultado |
|--------|----------|-----------|
| R1 | TP adaptativo por ATR D1 | Abortada — sensor macro cego à exaustão M15 |
| R2 | Trailing M15 sempre ON | Salvou OOS 2026; sufocou IS 2025 em EUR/GOLD |
| R2b | Trailing condicional (`atr_ratio < 0.90`) | USDJPY passou IS+OOS; EUR/GOLD divergência de escala |
| **Final** | Especialização por perfil | USDJPY híbrido; EUR/GOLD TP fixo (anti-overfitting) |

### Validação SMC

**EURUSD (90006) @1%**

| Período | Lucro | Trades | WR | DD | RR médio |
|---------|-------|--------|-----|-----|----------|
| IS 2025 | +$139,85 | 15 | 40,0% | 2,55% | 1,86 |
| OOS 2026 | −$23,18 | 6 | 50,0% | 1,84% | 0,87 |

**GOLD (90007) @0.5%**

| Período | Lucro | Trades | WR | DD | RR médio |
|---------|-------|--------|-----|-----|----------|
| IS 2025 | +$595* | 31 | 38,7% | — | 2,58 |
| OOS 2026 | −$284,51 | 12 | 41,7% | 1,91% | 0,70 |

\*IS homologado em grid @1% (+$1.191); valor @0.5% = metade.

**USDJPY (90011) — híbrido @0.5%**

| Período | Lucro | Trades | WR | DD | RR médio |
|---------|-------|--------|-----|-----|----------|
| IS 2025 (baseline) | +$1.233* | 15 | 53,3% | 2,53% | 2,75 |
| IS 2025 (R2b híbrido) | +$2.499 | 15 | 53,3% | 2,53% | 2,78 |
| OOS 2026 (baseline) | −$264,40 | 2 | 0% | — | 0,00 |
| OOS 2026 (R2b híbrido) | **−$7,40** | 2 | 0% | — | 0,00 |

### Comandos SMC

```bash
# Walk-forward por perfil
./run.sh smc_bot/backtest_oos.py eurusd_locked is2025
./run.sh smc_bot/backtest_oos.py eurusd_locked oos2026
./run.sh smc_bot/backtest_oos.py gold_locked is2025
./run.sh smc_bot/backtest_oos.py gold_locked oos2026
./run.sh smc_bot/backtest_oos.py usdjpy_locked is2025
./run.sh smc_bot/backtest_oos.py usdjpy_locked oos2026

# Backtest single + grid
./run.sh smc_bot/backtest_symbol.py --profile eurusd_locked
./run.sh smc_bot/grid_search.py --profile usdjpy_locked
```

### Perfis exploratórios (não produção)
`audusd_exploratory`, `gbpusd_exploratory`, `gold_exploratory`, `us30_exploratory`, `usdjpy_exploratory`

Handoff técnico completo (sprints R1/R2/R2b, blueprint MQL5): [`../DOCUMENTATION.md`](../DOCUMENTATION.md)

---

## 5. Super Bot (`super_bot/`) — legado

### Status: **sem edge — não produção**

Mean reversion experimental. Grid search não encontrou combinação viável. Mantido no repositório como referência histórica.

| Item | Valor |
|------|-------|
| Live | Não integrado ao portfólio |
| Backtest | `./run.sh super_bot/backtest.py` |
| Uso | Apenas pesquisa / curso |

---

## 6. Estratégias rejeitadas na exploração

| Bot | Par(es) | Motivo |
|-----|---------|--------|
| Didi v1.4 | GBPUSD, USDJPY, USDCAD, USDCHF | Sem edge em walk-forward |
| ORB | STOP_ORDER (vs MARKET_CLOSE) | OOS negativo no grid |
| SMC | GBPUSD exploratory | Baseline negativo IS 2025 |
| Super Bot | — | Sem edge global |

---

## Portfólio live unificado

**Entry point:** `live_portfolio.py`

```bash
./run.sh live_portfolio.py --check   # valida MT5; não envia ordens
./run.sh live_portfolio.py           # loop live (Algo Trading ON)
```

Config: `portfolio/sniper_locked.py` — 4 snipers, 1% cada (~4% agregado).

```bash
./run.sh portfolio/backtest_locked.py
./run.sh portfolio/backtest_locked.py --yearly --quiet
./run.sh portfolio/backtest_locked.py --only gold
```

---

## Stress test 4 anos (portfólio original)

Período: 01.06.2022 → 01.06.2026 | Depósito $10k/bot | Risco 1% | Open price only.

| Bot | Lucro | Trades | WR | DD máx. |
|-----|-------|--------|-----|---------|
| Didi EURUSD | +$1.632 | 53 | 50,9% | 5,16% |
| Didi AUDUSD | +$760 | 46 | 50,0% | 4,00% |
| Breakout GOLD | +$766 | 82 | 29,3% | 9,68% |
| ORB US30Cash | +$1.896 | 914 | 43,0% | 13,61% |

Relatórios HTML em `Reports/` (gitignored).

---

## Status operacional

| Item | Estado |
|------|--------|
| Portfólio 4 snipers (Didi + Breakout + ORB) | Selado, live em **standby** |
| SMC Sniper (3 perfis) | Laboratório offline; USDJPY pronto para acionamento futuro |
| `live_portfolio.py --check` | OK |
| Alterar perfis LOCKED | Exige novo ciclo IS/OOS + stress |

---

## Estrutura do repositório

```
├── live_portfolio.py
├── portfolio/
│   ├── sniper_locked.py       # 4 snipers live
│   └── backtest_locked.py
├── didi_bot/
├── breakout_bot/
├── orb_bot/
├── smc_bot/                   # SMC Sniper (laboratório)
├── docs/
│   ├── BOTS.md                # catálogo (este arquivo)
│   ├── DIDI.md                # handoff Didi v1.4
│   ├── BREAKOUT.md            # handoff Breakout GOLD
│   └── ORB.md                 # handoff ORB US30Cash
├── DOCUMENTATION.md           # handoff SMC Sniper v1.0
├── mt5_connect.py
├── run.sh
└── Reports/                   # HTML (gitignored)
```

---

## Dependências

- MetaTrader 5 (XM Global) via Wine
- Python 3.10 (Wine): `MetaTrader5`, `strategytester5`
- `.env` com `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER`

Scripts numerados na raiz (`5. main.py`, etc.) são material de curso — **não são produção**.
