# Especificação Técnica: Breakout H1 GOLD

> **Escopo:** handoff técnico do Breakout Bot.  
> Catálogo geral: [`BOTS.md`](BOTS.md)

Estratégia de rompimento de range em H1 no símbolo **GOLD** (XM). Entrada market quando o fechamento viola suporte/resistência de uma janela deslocada.

**Status:** produção validada — integrado ao `live_portfolio.py`  
**Magic Number:** `90004`

---

## 1. Fundamentação Teórica

O edge captura expansões direcionais após consolidação:

1. **Range:** suporte e resistência definidos por `min(low)` e `max(high)` de uma janela de 18 barras H1, deslocada 3 barras (sem look-ahead).
2. **Confirmação:** fechamento fora do range (não apenas pavio).
3. **Volume:** rompimento só válido se `tick_volume` atual > média da janela — filtra falsos rompimentos em baixa participação.

Saída puramente estrutural: SL no extremo oposto do range, TP em 3R fixo. Sem breakeven ou trailing.

**Regime sensitivity:** forte em expansão (2025–2026); sofre em mercados laterais prolongados (2022–2023, WR ~14–23%).

---

## 2. Arquitetura do Sistema

| Módulo | Função |
|--------|--------|
| `strategy.py` | `BreakoutStrategy` — cálculo range + sinal |
| `engine.py` | `BreakoutEngine` — market execution, lote dinâmico |
| `helpers.py` | `get_rates`, `calc_volume` |
| `profiles/gold_locked.py` | Perfil selado W=18 S=3 RR=3.0 |
| `profiles/core.py` | Parâmetros compartilhados |

### Fluxo de execução (`tick`)

```
1. Verifica max posições (1)
2. strategy.analyze() → Signal ou None
3. engine._execute() → market buy/sell
```

---

## 3. Regras de Negócio

### 3.1 Cálculo do range (sem look-ahead)

```
window = últimas WINDOW barras, excluindo SHIFT barras finais
support    = min(window.low)
resistance = max(window.high)
close      = close da barra atual (fora da janela deslocada)
```

Com params locked: `WINDOW = 18`, `SHIFT = 3`.

### 3.2 Filtro de volume

```
tick_volume_atual > mean(tick_volume da janela)
```

`USE_VOLUME_FILTER = True`

### 3.3 Sinais de entrada

| Direção | Condição | Entry | SL | TP |
|---------|----------|-------|-----|-----|
| Compra | `close > resistance` | ask | support | `entry + (entry−support) × 3.0` |
| Venda | `close < support` | bid | resistance | `entry − (resistance−entry) × 3.0` |

Uma posição por magic (`MAX_TOTAL_POSITIONS = 1`). Sem reentrada na mesma direção se posição aberta.

### 3.4 Gestão de saída

- SL e TP fixos na abertura — sem `exit_manager`
- Saída apenas por TP, SL ou fechamento manual

---

## 4. Parâmetros Locked

| Parâmetro | Valor |
|-----------|-------|
| `SYMBOL` | GOLD (XM) |
| `TIMEFRAME` | H1 |
| `WINDOW` | 18 |
| `SHIFT` | 3 |
| `RR_RATIO` | 3.0 |
| `USE_VOLUME_FILTER` | True |
| `RISK_PERCENT` | 1% |
| `MAGIC_NUMBER` | 90004 |

Grid IS 2025: 96 combinações testadas; 5 passaram IS+OOS. Combo selado: W=18 S=3 RR=3.0 vol=True.

---

## 5. Matriz Homologada @1% / $10k

| Período | Net | Trades | WR | DD máx. |
|---------|-----|--------|-----|---------|
| Full 2025–2026 | +$4.244 | 24 | 62,5% | 2,97% |
| IS 2025 | +$2.830 | 19 | 57,9% | 2,97% |
| OOS 2026 | +$1.358 | 5 | 80,0% | 2,19% |
| Stress 4Y contínuo | +$766 | 82 | 29,3% | 9,68% |

### Leitura de regime (anos isolados $10k)

| Ano | Net GOLD |
|-----|----------|
| 2022 (jun–dez) | −$936 |
| 2023 | −$548 |
| 2024 | +$665 |
| 2025 | +$2.830 |
| 2026 (jan–jun) | +$1.358 |

Backtest contínuo (+$766) ≠ soma anos isolados — perdas 2022–2023 reduzem saldo e lote dinâmico fica subalavancado no rali posterior.

---

## 6. Comandos de Validação

```bash
./run.sh breakout_bot/backtest_symbol.py GOLD --locked
./run.sh breakout_bot/backtest_oos.py gold-is2025
./run.sh breakout_bot/backtest_oos.py gold-oos2026
./run.sh breakout_bot/grid_search.py
```

Portfólio agregado:

```bash
./run.sh portfolio/backtest_locked.py --only gold
./run.sh live_portfolio.py --check
```

---

## 7. Integração Live

```python
# portfolio/sniper_locked.py
("breakout", "gold_locked", 1.0),
```

Engine instanciado em `live_portfolio.py` com perfil `gold_locked` aplicado via `breakout_bot/profiles`.

---

## 8. Blueprint MQL5

| Módulo Python | Equivalente MQL5 |
|---------------|------------------|
| `strategy.py` | `OnBar` H1 — loop janela deslocada, checar close vs range |
| `engine.py` | `OrderSend` market + SL/TP calculados |
| Filtro volume | `iVolume` ou tick volume vs média |
| `profiles/gold_locked.py` | `input int Window=18`, `Shift=3`, `RR=3.0` |

---

## 9. Notas de Segurança

- Símbolo XM: **GOLD** (não XAUUSD).
- Risco 1% por trade; parte do teto agregado ~4% do portfólio.
- Perfil `NAO ALTERAR` sem novo grid + walk-forward.
- Live em **standby** até autorização explícita.
