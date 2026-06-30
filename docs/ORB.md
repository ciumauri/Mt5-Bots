# Especificação Técnica: ORB M15 US30Cash (NY Open)

> **Escopo:** handoff técnico do ORB Bot.  
> Catálogo geral: [`BOTS.md`](BOTS.md)

Opening Range Breakout na abertura de Nova York no índice **US30Cash** (XM). Caixote de 15 minutos define o range intraday; entrada por fechamento M15 fora do box.

**Status:** produção validada — integrado ao `live_portfolio.py`  
**Magic Number:** `90005`

---

## 1. Fundamentação Teórica

O edge explora a volatilidade estrutural da abertura NY:

1. **Caixote R15:** High/Low dos primeiros 15 minutos da sessão (16:30 XM = 09:30 NY) definem liquidez intraday.
2. **Rompimento:** fechamento M15 fora do range confirma direção institucional.
3. **Filtro volume:** barra de entrada deve ter volume acima da média — descarta rompimentos fracos.
4. **Disciplina temporal:** 1 trade/dia, deadline de entrada, flatten EOD.

Alta frequência (~200+ trades/ano) com WR ~44% compensado por RR 2.0 e volume de oportunidades.

---

## 2. Arquitetura do Sistema

| Módulo | Função |
|--------|--------|
| `strategy.py` | `ORBStrategy` — máquina de estados diária (`DayState`) |
| `engine.py` | `ORBEngine` — market orders, stops opcionais, EOD flatten |
| `helpers.py` | `get_rates`, `calc_volume`, `minutes_of_day` |
| `profiles/us30_locked.py` | Perfil selado R15 MARKET_CLOSE |
| `profiles/us30_baseline.py` | Exploração / grid (não produção) |

### Máquina de estados diária (`DayState`)

```
Novo dia → reset DayState
  → build_box (barra 16:30 XM)
  → box_ready = True, entry_start = 16:45
  → loop M15: volume OK + close fora do box → market entry
  → traded = True (max 1/dia)
  → EOD 23:00: flatten forçado
```

---

## 3. Regras de Negócio

### 3.1 Sessão NY (horário servidor XM)

| Evento | XM | NY (EST) |
|--------|-----|----------|
| Abertura caixote R15 | 16:30 | 09:30 |
| Início entradas | 16:45 | 09:45 |
| Deadline entradas | 20:00 | 13:00 |
| EOD flatten | 23:00 | 16:00 |

Conversão validada contra calendário XM (offset NY +7h no servidor).

### 3.2 Construção do caixote (`RANGE_MINUTES = 15`)

Na barra exata `16:30` XM:

```
box_high = high da barra
box_low  = low da barra
box_mid  = (box_high + box_low) / 2
entry_start_min = 16:45  (box_start + 15 min)
```

Se filtro volume falhar no fechamento do caixote → `traded = True` (dia pulado).

### 3.3 Entrada (`ENTRY_TYPE = MARKET_CLOSE`)

Após `entry_start_min` e antes do deadline:

| Direção | Condição | Entry |
|---------|----------|-------|
| Compra | `close > box_high` | ask |
| Venda | `close < box_low` | bid |

Volume da barra > média dos últimos `VOLUME_LOOKBACK = 10` períodos.

### 3.4 Stop Loss adaptativo

```
box_size = box_high − box_low

Se box_size < NARROW_BOX_POINTS (80):
  SL compra = box_low
  SL venda  = box_high
Senão:
  SL = box_mid (ambas direções)
```

### 3.5 Take Profit

```
risk = |entry − sl|
TP compra = entry + risk × PAYOFF_RR (2.0)
TP venda  = entry − risk × PAYOFF_RR (2.0)
```

### 3.6 EOD flatten (`engine._eod_flatten`)

Às 23:00 XM (ou após):
- Fecha todas as posições do magic
- Cancela ordens pendentes
- `state.eod_done = True`

### 3.7 Modo STOP_ORDER — rejeitado

Grid testou entrada por ordens stop nos extremos do caixote. **OOS negativo** — não usar em produção. Perfil locked usa exclusivamente `MARKET_CLOSE`.

---

## 4. Parâmetros Locked

| Parâmetro | Valor |
|-----------|-------|
| `SYMBOL` | US30Cash (XM) |
| `TIMEFRAME` | M15 |
| `RANGE_MINUTES` | 15 |
| `ENTRY_TYPE` | MARKET_CLOSE |
| `PAYOFF_RR` | 2.0 |
| `USE_VOLUME_FILTER` | True |
| `VOLUME_LOOKBACK` | 10 |
| `NARROW_BOX_POINTS` | 80.0 |
| `MAX_TRADES_PER_DAY` | 1 |
| `RISK_PERCENT` | 1% |
| `MAGIC_NUMBER` | 90005 |

---

## 5. Matriz Homologada @1% / $10k

| Período | Net | Trades | WR | DD máx. |
|---------|-----|--------|-----|---------|
| IS 2025 | +$959 | 233 | 43,8% | 8,60% |
| OOS 2026 | +$897 | 90 | 44,4% | 9,28% |
| Full 4Y contínuo | +$1.896 | 914 | 43,0% | 13,61% |

### Breakdown anual (contas isoladas $10k)

| Ano | Net |
|-----|-----|
| 2022 (jun–dez) | −$246 |
| 2023 | −$646 |
| 2024 | +$403 |
| 2025 | +$959 |
| 2026 (jan–jun) | +$897 |

DD máximo ~13,6% no stress 4Y — maior do portfólio; compensado por frequência e consistência IS/OOS.

---

## 6. Comandos de Validação

```bash
./run.sh orb_bot/backtest_symbol.py --locked
./run.sh orb_bot/backtest_oos.py is2025
./run.sh orb_bot/backtest_oos.py oos2026
./run.sh orb_bot/backtest_stress.py
./run.sh orb_bot/backtest_stress.py --yearly --quiet
./run.sh orb_bot/grid_search.py
```

Portfólio agregado:

```bash
./run.sh portfolio/backtest_locked.py --only orb
./run.sh live_portfolio.py --check
```

---

## 7. Integração Live

```python
# portfolio/sniper_locked.py
("orb", "us30_trend_h1", 1.0),
```

`ORBEngine` roda no loop unificado de `live_portfolio.py` com magic 90005 isolado e filtro EMA21 H1.

---

## 8. Blueprint MQL5

| Módulo Python | Equivalente MQL5 |
|---------------|------------------|
| `DayState` | Struct global resetada em `OnNewDay` |
| `_build_box` | Timer ou `OnBar` na barra 16:30 XM |
| `_market_signal` | `OnBar` M15 — checar close vs box |
| `_eod_flatten` | `OnTimer` 23:00 — `CloseAll` + `DeletePending` |
| `profiles/us30_locked.py` | Inputs: `RangeMin=15`, `RR=2.0`, horários sessão |

**Atenção MQL5:** usar `US30Cash` conforme símbolo XM; não `US30` ou `NAS100`.

---

## 9. Notas de Segurança

- DD histórico até ~13,6% no stress 4Y — maior sniper do portfólio.
- Risco 1% por trade; 1 trade/dia máximo.
- `STOP_ORDER` rejeitado — manter `MARKET_CLOSE`.
- Live em **standby** até autorização explícita.
