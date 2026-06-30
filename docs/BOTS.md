# Documentação dos Bots — Mt5 Bots

Laboratório quantitativo para **MetaTrader 5** (XM Global) em **Linux + Wine + Python 3.10**.

Este arquivo documenta **todas as estratégias de produção e laboratório** do repositório.

| Documento | Escopo |
|-----------|--------|
| **`docs/BOTS.md`** (este arquivo) | Catálogo completo — frota live, magics 900xx, índice por estratégia |
| **`docs/DIDI.md`** | Handoff técnico Didi Agulhada v1.4 Strict |
| **`docs/BREAKOUT.md`** | Handoff técnico Breakout H1 GOLD |
| **`docs/ORB.md`** | Handoff técnico ORB M15 US30Cash |
| **`DOCUMENTATION.md`** | Handoff técnico SMC Sniper v1.0 |
| **`docs/MOMENTUM.md`** | Momentum XM broad — scan universo, export EA JSON, fadiga |

Todos os scripts de produção rodam via:

```bash
./run.sh <caminho/do/script.py> [args]
```

Credenciais em `.env` (ver `.env.example`). Símbolos XM: ouro = `GOLD`, Dow = `US30Cash`.

---

## Visão geral da frota

**Em operação (demo forward):** **8 bots** no mesmo processo `live_portfolio.py` — **6 famílias de estratégia**, **5 instrumentos** (GOLD com 3 engines distintos; USDJPY com 2). Risco agregado **~6%** se todos stoparem no mesmo dia (4× 1% locked + 4× 0,5% lab).

| # | Bot | Módulo | Par | TF | Magic | Risco | Papel |
|---|-----|--------|-----|-----|-------|-------|-------|
| 1 | Didi Agulhada v1.4 Strict | `didi_bot/` | EURUSD | H1 | 90002 | 1% | Locked — produção |
| 2 | Didi Agulhada v1.4 Strict | `didi_bot/` | AUDUSD | H1 | 90003 | 1% | Locked — produção |
| 3 | Breakout H1 | `breakout_bot/` | GOLD | H1 | 90004 | 1% | Locked — SL/TP fixo RR 3.0 |
| 4 | Breakout H1 + BE lab | `breakout_bot/` | GOLD | H1 | 90016 | 0,5% | Lab — mesma entrada; BE @ 2R |
| 5 | ORB NY Open + trend H1 | `orb_bot/` | US30Cash | M15 | 90005 | 1% | MONITOR — filtro EMA21 H1 |
| 6 | SMC Sniper (locked) | `smc_bot/` | USDJPY | M15 | 90011 | 0,5% | Forward — híbrido TP + trailing |
| 7 | SMC Anti-Panic lab | `smc_bot/` | USDJPY | M15 | 90012 | 0,5% | Lab — gate ATR D1 + cap de lote |
| 8 | Cycles Theory v2 | `cycles_bot/` | GOLD | H1 | 90015 | 0,5% | Forward — A700 + vol-guard |

Config central: `portfolio/sniper_locked.py`. Journal forward: `portfolio/forward_journal.py`.

### Fora da frota live (laboratório / legado)

| Bot | Magic | Motivo |
|-----|-------|--------|
| SMC EURUSD locked | 90006 | Lab offline — aguardando vol macro |
| SMC GOLD locked | 90007 | Lab offline — aguardando vol macro |
| Cycles v1 / A700 | 90008, 90009 | Substituído por **90015** (v2 vol-guard) |
| Breakout vol-guard | 90013, 90014 | Lab — não promovidos |
| Super Bot | — | Sem edge — referência histórica |
| **Momentum XM broad** | **90017** | **EA MQL5 externo** — rotação top-10; journal via `forward_journal.py` |

---

## Registro de Magic Numbers (faixa 900xx)

No MetaTrader 5, cada bot usa um **Magic Number** único para isolar ordens e posições no mesmo terminal. A faixa **90002–90016** identifica perfis deste repositório; **90999** é reservado para probe de execução.

| Magic | Estratégia | Perfil (arquivo) | Par | Live | O que faz |
|-------|------------|------------------|-----|------|-----------|
| **90002** | Didi v1.4 | `eurusd_v14_strict` | EURUSD | Sim | Agulhada H1 — cruzamento Didi + compressão MAs |
| **90003** | Didi v1.4 | `audusd_v14_strict` | AUDUSD | Sim | Idem EURUSD, par AUD |
| **90004** | Breakout H1 | `gold_locked` | GOLD | Sim | Rompimento range W18/S3, RR 3.0, SL/TP fixos |
| **90005** | ORB M15 | `us30_trend_h1` | US30Cash | Sim | Caixote NY R15 + filtro tendência EMA21 H1 |
| **90006** | SMC Sniper | `eurusd_locked` | EURUSD | Não | Sweep PDH/PDL → FVG → limit; TP fixo 2R |
| **90007** | SMC Sniper | `gold_locked` | GOLD | Não | Idem SMC, par ouro; TP fixo 2R |
| **90008** | Cycles | `gold_cycles` | GOLD | Não | Teoria dos ciclos CA — v1 legado |
| **90009** | Cycles A700 | `gold_cycles_a700` | GOLD | Não | Cycles com alvos A700 — **retirado da frota** |
| **90010** | Cycles / SMC | `gold_cycles_a700_tp2`, `gbpusd_exploratory` | — | Não | Variantes lab (magics compartilhados em pesquisa) |
| **90011** | SMC Sniper | `usdjpy_locked` | USDJPY | Sim | SMC NY-only; trailing estrutural condicional |
| **90012** | SMC lab | `usdjpy_anti_panic` | USDJPY | Sim | Fork 90011 — bloqueia entrada ATR D1 alto |
| **90013** | Breakout / SMC lab | `gold_vol_guard`, `audusd_exploratory` | — | Não | Filtros vol — laboratório |
| **90014** | Breakout lab | `gold_vol_guard_sp15` | GOLD | Não | Vol-guard spike 1,5× — laboratório |
| **90015** | Cycles v2 | `gold_cycles_v2` | GOLD | Sim | A700 + vol-guard (spike 1,5×, teto ATR 1,25×) |
| **90016** | Breakout lab | `gold_locked_be` | GOLD | Sim | Entrada idêntica ao 90004; ExitManager BE @ 2R |
| **90017** | Momentum XM | `xm_broad` | **Multi** (top-10) | Forward | Rotação momentum 12m; Python → `momentum_target.json`; EA MQL5 |
| **90999** | Probe | — | TEST | Não | Ordem mínima para validar execução MT5 |

**Regra:** um magic = um perfil = um engine no portfólio. Nunca reutilizar um magic em produção com lógica diferente.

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
`breakout_bot/profiles/gold_locked.py` — símbolo `GOLD` (XM), magic **90004**.

### Lab forward — BE @ 2R (90016)

Perfil `breakout_bot/profiles/gold_locked_be.py`: **mesma entrada** que o locked (W18/S3/RR3); diferença é o `ExitManager` com breakeven em **2R** (`BE_RATIO = 2.0`). Roda em paralelo @ **0,5%** para comparar forward vs purista 90004.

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

### Perfis

| Perfil | Magic | Uso |
|--------|-------|-----|
| `us30_locked.py` | 90005 | Baseline selado (sem filtro macro) — referência backtest |
| `us30_trend_h1.py` | 90005 | **Live forward** — adiciona `USE_MACRO_TREND_FILTER` (EMA21 H1) |

Ambos compartilham magic **90005** (mesmo slot ORB; só um roda por vez). Frota atual usa **`us30_trend_h1`** @ 1% (tier MONITOR).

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

### Frota SMC — configuração final

| Perfil | Magic | Params | Saída | Live |
|--------|-------|--------|-------|------|
| `eurusd_locked` | 90006 | body=0.60, fvg=3.0p, RR=2.0, Londres+NY | TP fixo puro | Não — lab offline |
| `gold_locked` | 90007 | body=0.55, fvg=12.0p, RR=2.0, Londres+NY | TP fixo puro | Não — lab offline |
| `usdjpy_locked` | 90011 | body=0.55, fvg=5.0p, RR=3.0, NY only | **Híbrido** | **Sim** @ 0,5% |
| `usdjpy_anti_panic` | 90012 | fork 90011 + gate ATR D1 + cap lote | Híbrido | **Sim** @ 0,5% (lab) |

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

## 5. Cycles Theory GOLD (`cycles_bot/`)

### Fundamentação
Estratégia intraday no ouro baseada na **abertura da sessão de Chicago (CA)** e níveis de extensão/reversão (“virada de mão”). O perfil **A700** define alvos estruturais; a **v2** adiciona **vol-guard** do Breakout (spike de volume 1,5× + teto ATR H1 1,25×) para filtrar falsos rompimentos.

### Arquitetura

| Arquivo | Função |
|---------|--------|
| `strategy.py` | Lógica CA + níveis normal/virada |
| `engine.py` | Execução e gestão de posições |
| `volatility.py` | Gate vol-guard (spike + ATR ceiling) |
| `monitor_cycles.py` | Telemetria live → `Reports/cycles_bot.log` |
| `profiles/gold_cycles_v2.py` | Perfil forward **90015** |

### Perfil live — v2 vol-guard (90015)

| Parâmetro | Valor |
|-----------|-------|
| Base | `gold_cycles_a700` |
| `USE_VOL_GUARD` | True |
| `VOL_SPIKE_MIN` | 1.5× média |
| `ATR_CEILING_RATIO` | 1.25× |
| Magic | **90015** |
| Risco frota | 0,5% |

**Legado:** magic **90009** (A700 puro) saiu da frota após WFA; substituído por **90015**.

### Comandos

```bash
./run.sh cycles_bot/wfa_cycles.py --quiet
./run.sh cycles_bot/monitor_cycles.py --days 7 --sync-journal
```

---

## 6. Super Bot (`super_bot/`) — legado

### Status: **sem edge — não produção**

Mean reversion experimental. Grid search não encontrou combinação viável. Mantido no repositório como referência histórica.

| Item | Valor |
|------|-------|
| Live | Não integrado ao portfólio |
| Backtest | `./run.sh super_bot/backtest.py` |
| Uso | Apenas pesquisa / curso |

---

## 7. Momentum XM Broad (`momentum_bot/`)

Rotação **long-only momentum** em ~120 ativos XM (forex, derivativos, crypto, ações US/EU/BR/CA). **Fora do `live_portfolio.py`** — execução via **EA MQL5** que lê `momentum_target.json`.

| Item | Valor |
|------|-------|
| Magic | **90017** |
| Perfil | `momentum_bot/profiles/xm_broad.py` |
| Top N | 10 equal-weight (10%) |
| Holding | 3 meses (trimestral) |
| Sinais | Python `./run_momentum_mt5.sh` → `MQL5/Files/momentum_target.json` |
| Backtest | NB2 mensal + `backtest_oos.py` + `backtest_stress.py` |
| Doc | `docs/MOMENTUM.md` |

### Forward demo

1. Anexar EA Momentum no gráfico (qualquer símbolo) com **magic 90017**.
2. Rodar mensal/trimestral: `./run_momentum_mt5.sh` (atualiza JSON).
3. Sincronizar journal:

```bash
./run_momentum_mt5.sh --forward
```

Ou passo a passo: `export-only` → `export_validation.py` → `monitor_momentum.py --sync-journal` → `dq_governance.py --sync-journal`.

Trades com magic **90017** aparecem como `bot=momentum` no CSV `Reports/forward_journal.csv`. Governança DQ: `portfolio/promotion_criteria.py` (slug `momentum_xm`).

### Comandos

```bash
./run.sh momentum_bot/discover_xm.py --refresh --max-total 120
./run_momentum_mt5.sh --fatigue
./run_momentum_mt5.sh --export-only
```

---

## 8. Estratégias rejeitadas na exploração

| Bot | Par(es) | Motivo |
|-----|---------|--------|
| Didi v1.4 | GBPUSD, USDJPY, USDCAD, USDCHF | Sem edge em walk-forward |
| ORB | STOP_ORDER (vs MARKET_CLOSE) | OOS negativo no grid |
| SMC | GBPUSD exploratory | Baseline negativo IS 2025 |
| Super Bot | — | Sem edge global |

---

## Portfólio live unificado

**Entry point:** `live_portfolio.py` — **8 engines**, um processo MT5.

```bash
./run.sh live_portfolio.py --check   # valida MT5 + perfis; não envia ordens
./run.sh live_portfolio.py           # loop live (Algo Trading ON)
### Forward journal (inclui momentum 90017)

```bash
./run.sh portfolio/forward_journal.py --days 7   # journal de deals por magic
```

Config: `portfolio/sniper_locked.py` (8 snipers no `live_portfolio.py`):

| Slot | kind | profile | Risco |
|------|------|---------|-------|
| 1 | didi | eurusd_v14_strict | 1% |
| 2 | didi | audusd_v14_strict | 1% |
| 3 | breakout | gold_locked | 1% |
| 4 | breakout | gold_locked_be | 0,5% |
| 5 | orb | us30_trend_h1 | 1% |
| 6 | smc | usdjpy_locked | 0,5% |
| 7 | smc | usdjpy_anti_panic | 0,5% |
| 8 | cycles | gold_cycles_v2 | 0,5% |

**Risco agregado:** ~**6%** (4× locked @ 1% + 4× lab @ 0,5%). Flatten de fim de semana: sexta 21:00 XM → hiberna até domingo 22:00 XM.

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
| Frota demo (8 bots) | Ativa via `live_portfolio.py` |
| Locked @ 1% (90002–90005 exc. labs) | Didi×2, Breakout 90004, ORB 90005 |
| Labs @ 0,5% (90012, 90015, 90016 + SMC 90011 forward) | Forward test em paralelo |
| Momentum XM broad (90017) | Forward demo — EA externo, journal ativo |
| SMC EUR/GOLD (90006/90007) | Fora do live — lab offline |
| Cycles A700 (90009) | Retirado — substituído por 90015 |
| Momentum XM (90017) | Forward demo via EA MQL5 + `forward_journal.py` |
| Alterar perfis LOCKED | Exige novo ciclo IS/OOS + stress |

---

## Estrutura do repositório

```
├── live_portfolio.py
├── portfolio/
│   ├── sniper_locked.py       # 8 bots live (locked + labs)
│   ├── forward_journal.py     # journal por magic
│   └── backtest_locked.py
├── didi_bot/
├── breakout_bot/
├── orb_bot/
├── cycles_bot/                # Cycles Theory GOLD (v2 vol-guard)
├── smc_bot/                   # SMC Sniper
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
