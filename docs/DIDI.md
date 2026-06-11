# Especificação Técnica: Didi Agulhada v1.4 Strict H1

> **Escopo:** handoff técnico do Didi Agulhada v1.4 Strict.  
> Catálogo geral: [`BOTS.md`](BOTS.md)

Estratégia de tendência H1 baseada no padrão **Agulhada do Didi** — cruzamento simultâneo das linhas rápida e lenta após compressão das médias móveis.

**Status:** produção validada — integrado ao `live_portfolio.py`  
**Magic Numbers:** EURUSD `90002`, AUDUSD `90003`

---

## 1. Fundamentação Teórica

O edge baseia-se na convergência de três condições:

1. **Cruzamento Didi:** as linhas `SMA(3)−SMA(8)` e `SMA(20)−SMA(8)` cruzam o zero na mesma direção, sinalizando mudança de momentum.
2. **Compressão prévia:** as três SMAs ficam “coladas” (spread ≤ 25 pips), indicando acumulação antes do impulso.
3. **Buraco da agulha:** o candle do cruzamento contém as três médias no range High/Low — filtro de qualidade que descarta sinais fracos.

A saída combina alvo fixo 2R com gestão ativa (breakeven + trailing ATR) para proteger lucros em trends que revertem.

---

## 2. Arquitetura do Sistema

| Módulo | Função |
|--------|--------|
| `strategy.py` | `DidiAgulhadaStrategy` — detecção de cruzamento, compressão, geração de `Signal` |
| `engine.py` | `DidiBotEngine` — execução market, lote dinâmico, 1 posição por magic |
| `exit_manager.py` | Breakeven + trailing ATR via `position_modify` |
| `pair_config.py` | Bridge perfil → engine (magic, risco, slippage) |
| `helpers.py` | `get_rates`, `calc_volume`, `pip_size` |
| `profiles/v14_strict_core.py` | Parâmetros compartilhados entre pares |
| `profiles/*_v14_strict.py` | Perfis locked por símbolo |

### Fluxo de execução (`tick`)

```
1. exit_manager.manage()     → atualiza SL de posições abertas
2. Verifica max posições
3. strategy.analyze()      → gera Signal ou None
4. engine._execute()         → market buy/sell com SL/TP fixos iniciais
```

---

## 3. Regras de Negócio

### 3.1 Linhas Didi

```
fast_line = SMA(close, 3) − SMA(close, 8)
slow_line = SMA(close, 20) − SMA(close, 8)
```

### 3.2 Cruzamento (lookback = 1 barra)

**Compra** na barra `i` se:
- `fast_line[i-1] ≤ 0` e `fast_line[i] > 0`
- `slow_line[i-1] ≥ 0` e `slow_line[i] < 0`

**Venda:** condições inversas.

### 3.3 Filtro de compressão

Nas `COMPRESSION_BARS = 1` barra(s) anteriores ao cruzamento:

```
spread = max(SMA3, SMA8, SMA20) − min(SMA3, SMA8, SMA20)
spread / pip_size ≤ COMPRESSION_MAX_PIPS (25)
```

### 3.4 MAs no candle (`REQUIRE_MAS_IN_CANDLE = True`)

Cada SMA deve satisfazer: `Low ≤ SMA ≤ High` no candle do cruzamento.

### 3.5 Entrada e SL/TP iniciais

| Campo | Cálculo |
|-------|---------|
| SL distance | `ATR(14) × ATR_SL_MULT (1.5)` |
| TP | `entry ± sl_dist × RR_RATIO (2.0)` |
| Execução | Market no ask (compra) / bid (venda) |

### 3.6 Gestão de saída (`exit_manager.py`)

| Regra | Condição | Ação |
|-------|----------|------|
| Breakeven | Lucro ≥ 1R (`BE_RATIO = 1.0`) | SL → `price_open ± 2 points` |
| Trailing | Após BE (`TRAILING_AFTER_BE = True`) | SL → `price ± ATR × 1.0` |
| Atualização | Só move SL a favor | `position_modify` |

ADX filter: **desligado** no locked (`USE_ADX_FILTER = False`).

---

## 4. Parâmetros Locked (core)

| Parâmetro | Valor |
|-----------|-------|
| `TIMEFRAME` | H1 |
| `SMA_FAST / MID / SLOW` | 3 / 8 / 20 |
| `CROSS_LOOKBACK` | 1 |
| `COMPRESSION_BARS` | 1 |
| `COMPRESSION_MAX_PIPS` | 25 |
| `ATR_PERIOD` | 14 |
| `ATR_SL_MULT` | 1.5 |
| `RR_RATIO` | 2.0 |
| `ENABLE_BREAKEVEN` | True |
| `BE_RATIO` | 1.0 |
| `ENABLE_TRAILING` | True |
| `TRAILING_ATR_MULT` | 1.0 |
| `RISK_PERCENT` | 1% |
| `MAX_TOTAL_POSITIONS` | 1 |

---

## 5. Matriz Homologada

### EURUSD (90002) @1%

| Período | Net | Trades | WR | DD máx. |
|---------|-----|--------|-----|---------|
| Full 2025–2026 | +$9,14* | 14 | 57,1% | 0,04% |
| IS 2025 | +$5,66 | 12 | 58,3% | — |
| OOS 2026 | +$3,48 | 2 | 50,0% | — |
| Stress 4Y | +$1.632 | 53 | 50,9% | 5,16% |

\*Referência sobre depósito de calibração; escala linear com saldo.

### AUDUSD (90003) @1%

| Período | Net | Trades | WR | DD máx. |
|---------|-----|--------|-----|---------|
| Full 2025–2026 | +$901 | 18 | 55,6% | 2,49% |
| IS 2025 | +$388 | 13 | 46,2% | 1,41% |
| OOS 2026 | +$496 | 5 | 80,0% | 1,16% |
| Stress 4Y | +$760 | 46 | 50,0% | 4,00% |

### Pares rejeitados na exploração

GBPUSD, USDJPY, USDCAD, USDCHF — sem edge em walk-forward com params v1.4.

---

## 6. Comandos de Validação

```bash
./run.sh didi_bot/backtest_symbol.py EURUSD --locked
./run.sh didi_bot/backtest_symbol.py AUDUSD --locked
./run.sh didi_bot/backtest_oos.py is2025
./run.sh didi_bot/backtest_oos.py oos2026
./run.sh didi_bot/grid_search.py
```

Portfólio live (quando autorizado):

```bash
./run.sh live_portfolio.py --check
./run.sh live_portfolio.py
```

---

## 7. Integração Live

Configurado em `portfolio/sniper_locked.py`:

```python
("didi", "eurusd_v14_strict", 1.0),
("didi", "audusd_v14_strict", 1.0),
```

Cada instância recebe `PairConfig` com magic isolado via `didi_bot/pair_config.py`.

---

## 8. Blueprint MQL5

| Módulo Python | Equivalente MQL5 |
|---------------|------------------|
| `strategy.py` | `OnBar` H1 — calcular SMAs, cruzamento, compressão |
| `engine.py` | `OrderSend` market com SL/TP |
| `exit_manager.py` | `OnTick` — BE + trailing com `PositionModify` |
| `profiles/*.py` | `input` group por símbolo ou `.set` |

---

## 9. Notas de Segurança

- Perfis `LOCKED` / `NAO ALTERAR` — alteração exige novo ciclo IS/OOS.
- Risco 1% por par; agregado Didi = 2% se ambos stoparem no mesmo dia.
- Live em **standby** até autorização explícita.
