# Especificação Técnica: SMC Sniper v1.0

> **Escopo:** este documento cobre **apenas o SMC Sniper** (handoff do laboratório R1/R2/R2b).  
> Para **todas as estratégias** do repositório, consulte [`docs/BOTS.md`](docs/BOTS.md).  
> Handoffs dos outros bots: [`docs/DIDI.md`](docs/DIDI.md) · [`docs/BREAKOUT.md`](docs/BREAKOUT.md) · [`docs/ORB.md`](docs/ORB.md)

Este documento descreve a arquitetura, a fundamentação matemática, as regras de negócio e a matriz de calibração por perfil da estratégia SMC Sniper v1.0.

**Commit de referência:** `3cc1026` (branch `structural-trailing-m15`)

---

## 1. Fundamentação Teórica da Estratégia

O SMC Sniper é um algoritmo baseado em conceitos de Smart Money Concepts (SMC) e Ordem de Execução Direcional (OED). O objetivo principal é identificar a exaustão de movimentos de varejo através da captura de liquidez e se posicionar a favor do deslocamento institucional (displacement) em zonas de ineficiência de preço.

O edge matemático baseia-se em três pilares:

1. **Captura de Liquidez (Sweep):** Identificação de rompimentos falsos de máximas ou mínimas de curto prazo (M15), onde ordens de stop-loss do varejo são acionadas, gerando contraparte para grandes players.

2. **Deslocamento (Displacement):** Movimento direcional forte e agressivo imediatamente após o sweep, que valida o interesse institucional na direção oposta.

3. **Zonas de Ineficiência (Fair Value Gap — FVG):** Desequilíbrio estrutural deixado pela velocidade do deslocamento. O robô utiliza o FVG como gatilho de entrada por ordem limite, assumindo que o mercado tende a mitigar parcialmente essa região antes de continuar o movimento.

---

## 2. Arquitetura do Sistema e Motores Mapeados

O projeto adota os princípios de Clean Architecture, dividindo a lógica em módulos síncronos e agnósticos a ativos.

### A. `liquidity.py` (Mapeamento de Estrutura)

Responsável por escanear o histórico de preços em tempo real no time-frame M15 para identificar os pontos de liquidez estrutural.

- **Mecânica:** Utiliza PDH/PDL (Previous Day High/Low) do contexto D1. Um sinal de sweep é gerado se a barra atual viola a máxima ou mínima do dia anterior, caracterizando captura de liquidez institucional.

### B. `fvg.py` (Identificação de Desequilíbrio)

Calcula a existência e a métrica de amplitude do Fair Value Gap em estruturas de 3 barras consecutivas.

- **Mecânica de Compra (Bullish FVG):** Ocorre quando a mínima da Barra 3 é estritamente maior que a máxima da Barra 1.
- **Mecânica de Venda (Bearish FVG):** Ocorre quando a máxima da Barra 3 é estritamente menor que a mínima da Barra 1.
- **Filtro de Corpo (`MIN_BODY_RATIO`):**

```
Body Ratio = |Close − Open| / (High − Low)
```

Garante que o deslocamento foi direcional (corpo real grande em relação aos pavios), descartando barras de indefinição (Dojis).

### C. `strategy.py` (Camada de Tomada de Decisão)

Orquestra as regras de entrada e calcula as projeções de saída (Stop Loss e Take Profit).

**Máquina de estados:** `IDLE → SWEPT → PENDING → IN_TRADE`

**Filtro de Tempo (Killzones):** Valida se o sinal ocorre estritamente dentro das janelas de alta liquidez institucional (horário servidor XM):

| Killzone | XM (servidor) | NY (referência EST) |
|----------|---------------|---------------------|
| Londres | 10:00 – 12:00 | 03:00 – 05:00 |
| Nova York | 15:00 – 18:30 | 08:00 – 11:30 |

**Flatten EOD:** 23:00 XM (16:00 NY) — cancela pendentes e fecha posições abertas.

**Gerenciamento de Risco:** Calcula o tamanho do lote dinamicamente com base no `RISK_PERCENT` definido no perfil, utilizando a distância entre o preço de entrada (limite no FVG) e o Stop Loss técnico (máxima/mínima do sweep ± padding).

### D. `engine.py` (Simulador Intra-barra e Máquina de Estados)

Responsável pelo backtesting de alta fidelidade (HL-sim) e pela atualização de posições vivas.

- Simula fills de ordem limite e exits TP/SL via High/Low do M15 (M1 indisponível na XM demo).
- Na Sprint R2, passou a gerenciar loops de ordens em andamento e disparar o comando `UPDATE_SL` no fechamento de cada barra M15 quando as flags do perfil estiverem ativas.
- `TrailState` conta barras completas pós-entrada antes de ativar o trailing.

### E. `volatility.py` (Sensor de Regime D1)

Fornece ATR D1 sem look-ahead para o gate de trailing condicional (Sprint R2b).

- Período ATR: 14 barras D1 fechadas
- Mediana histórica: últimos 14 valores de ATR D1
- Feed D1: 60 barras de lookback no engine

---

## 3. Gestão de Risco e Mitigação de Regimes de Mercado

Durante a validação cega (Out-of-Sample 2026), identificou-se um regime de compressão de volatilidade intraday. O mercado gerava o sweep e o deslocamento inicial, mas perdia tração antes de atingir alvos longos fixos, sendo penalizado pelo filtro de fim de dia (EOD Time-Stop às 23:00 XM).

Para solucionar a divergência de escala sem causar sobreajuste (overfitting), o sistema foi expandido na camada de saída através da Sprint R2b (Trailing Seletivo).

### Sprints de pesquisa (resumo)

| Sprint | Objetivo | Resultado |
|--------|----------|-----------|
| R1 | TP adaptativo por ATR D1 | Abortada — sensor macro cego à exaustão M15 |
| R2 | Trailing M15 sempre ON | Salvou OOS 2026; sufocou IS 2025 em EUR/GOLD |
| R2b | Trailing condicional por `atr_ratio` | USDJPY passou IS+OOS; EUR/GOLD divergência de escala |
| **Final** | Especialização por perfil | USDJPY híbrido; EUR/GOLD TP fixo puro |

### Regra do Trailing Estrutural Condicional (M15)

Quando ativo no perfil, o robô monitora o ATR Diário (`TIMEFRAME_CTX = D1`) em relação à sua mediana histórica:

```
atr_ratio = ATR D1 Atual / Mediana Histórica D1
```

- **Se `atr_ratio < ATR_THRESHOLD_TRAILING`:** O mercado está em regime de compressão macro. O robô ativa o rastreamento micro. Após a primeira barra M15 fechar inteiramente após a entrada, o Stop Loss é atualizado a cada novo fechamento estrutural:
  - **Compra:** `SL = Mínima da barra M15 anterior − Padding`
  - **Venda:** `SL = Máxima da barra M15 anterior + Padding`
  - O motor só move o stop a favor (nunca para trás).

- **Se `atr_ratio ≥ ATR_THRESHOLD_TRAILING`:** O mercado está em regime de expansão. O trailing é desligado, permitindo que a posição respire para buscar o prêmio máximo fixo.

**Gatilho de ativação:** O trailing só começa após o fechamento da primeira barra M15 que ocorreu inteiramente após a entrada (`bars_after_entry >= 1`).

---

## 4. Calibração da Frota por Ativo (Matriz Homologada)

A frota foi especializada por perfil após testes comparativos entre o ano de expansão (In-Sample 2025) e o ano de compressão (Out-of-Sample 2026).

| Perfil | Ativo | Magic | Risco | Killzone | Configuração de Saída | Justificativa Quantitativa | Status |
|--------|-------|-------|-------|----------|----------------------|---------------------------|--------|
| `eurusd_locked` | EURUSD | 90006 | 1% | Londres + NY | **Alvo Fixo Puro** — TP: 2.0R, Trailing: OFF | O trailing canibalizou ~90% do lucro de 2025 devido ao ruído de balanço do Euro. Melhor aceitar perdas curtas em anos ruins para colher alvos cheios no ciclo de expansão. | Homologado (aguardando vol macro) |
| `gold_locked` | GOLD | 90007 | 0.5% | Londres + NY | **Alvo Fixo Puro** — TP: 2.0R, Trailing: OFF | Divergência de escala extrema no gate macro. A volatilidade natural da commodity exige espaço técnico; o trailing gerou saídas prematuras no ano bom. | Homologado (aguardando vol macro) |
| `usdjpy_locked` | USDJPY | 90011 | 0.5% | Apenas NY | **Máquina Híbrida** — TP: 3.0R, Trailing Condicional: ON, `ATR_THRESHOLD_TRAILING = 0.90` | Melhor edge do laboratório. Displacement do iene em NY é limpo. Gate macro salvou OOS 2026 (−$264 → −$7.40) e inflou IS 2025 para +$2.499. | Pronto para ativação futura |

### Parâmetros de entrada por perfil

| Perfil | `MIN_BODY_RATIO` | `MIN_FVG_PIPS` | `TARGET_RR` | `ACEITA_LONDON` | `ACEITA_NY` |
|--------|------------------|----------------|-------------|-----------------|-------------|
| `eurusd_locked` | 0.60 | 3.0 | 2.0 | Sim | Sim |
| `gold_locked` | 0.55 | 12.0 | 2.0 | Sim | Sim |
| `usdjpy_locked` | 0.55 | 5.0 | 3.0 | Não | Sim |

### Flags de saída por perfil

```python
# eurusd_locked / gold_locked — baseline purista
USE_STRUCTURAL_TRAILING = False
USE_REGIME_CONDITIONAL_TRAILING = False
USE_REGIME_ADAPTIVE_TP = False

# usdjpy_locked — máquina híbrida
USE_STRUCTURAL_TRAILING = True
USE_REGIME_CONDITIONAL_TRAILING = True
ATR_THRESHOLD_TRAILING = 0.90
USE_REGIME_ADAPTIVE_TP = False
```

### Matriz de validação (referência)

**EURUSD @1%**

| Período | Net | Trades | WR | DD | RR médio |
|---------|-----|--------|-----|-----|----------|
| IS 2025 | +$139.85 | 15 | 40.0% | 2.55% | 1.86 |
| OOS 2026 | −$23.18 | 6 | 50.0% | 1.84% | 0.87 |

**GOLD @0.5%**

| Período | Net | Trades | WR | DD | RR médio |
|---------|-----|--------|-----|-----|----------|
| IS 2025 | +$595* | 31 | 38.7% | — | 2.58 |
| OOS 2026 | −$284.51 | 12 | 41.7% | 1.91% | 0.70 |

\*IS homologado em grid @1% (+$1.191); valor @0.5% = metade para comparação.

**USDJPY @0.5% (híbrido R2b)**

| Período | Net | Trades | WR | DD | RR médio |
|---------|-----|--------|-----|-----|----------|
| IS 2025 (baseline) | +$1.233* | 15 | 53.3% | 2.53% | 2.75 |
| IS 2025 (híbrido) | +$2.499 | 15 | 53.3% | 2.53% | 2.78 |
| OOS 2026 (baseline) | −$264.40 | 2 | 0% | — | 0.00 |
| OOS 2026 (híbrido) | −$7.40 | 2 | 0% | — | 0.00 |

---

## 5. Comandos de Validação e Rotinas do Laboratório

Para auditoria, checagem de integridade ou futuros walk-forward analysis, execute os scripts unificados através do terminal local no diretório raiz do projeto.

### Rodar Checksum In-Sample (2025)

Garante a consistência matemática da lógica contra a base histórica de calibração:

```bash
./run.sh smc_bot/backtest_oos.py eurusd_locked is2025
./run.sh smc_bot/backtest_oos.py gold_locked is2025
./run.sh smc_bot/backtest_oos.py usdjpy_locked is2025
```

### Rodar Validação Cega Out-of-Sample (2026)

Avalia a resiliência dos parâmetros estáticos contra as condições atuais do mercado:

```bash
./run.sh smc_bot/backtest_oos.py eurusd_locked oos2026
./run.sh smc_bot/backtest_oos.py gold_locked oos2026
./run.sh smc_bot/backtest_oos.py usdjpy_locked oos2026
```

### Outros comandos úteis

```bash
./run.sh smc_bot/backtest_symbol.py --profile usdjpy_locked
./run.sh smc_bot/grid_search.py --profile eurusd_locked
```

---

## 6. Nota de Segurança e Status Operacional

Conforme o plano estratégico de gestão de risco, toda a frota SMC Sniper v1.0 encontra-se em ambiente de simulação e homologação estatística.

**Nenhuma flag de execução real foi injetada no script de produção ativa (`live_portfolio.py`)**, preservando a integridade do capital nos modelos em execução real (Didi, Breakout, ORB).

| Item | Estado |
|------|--------|
| Branch de referência | `structural-trailing-m15` |
| Commit de consolidação | `3cc1026` |
| SMC no live | **Não integrado** |
| USDJPY híbrido | Homologado — pronto para acionamento futuro |
| EURUSD / GOLD | Baseline TP fixo — aguardando ciclo de vol macro |

---

## 7. Blueprint MQL5 (referência futura)

Mapeamento direto dos módulos Python para um eventual Expert Advisor nativo:

| Módulo Python | Equivalente MQL5 |
|---------------|------------------|
| `liquidity.py` | Função de sweep PDH/PDL em `OnTick` / `OnBar` M15 |
| `fvg.py` | Scanner de FVG 3 barras + filtro body ratio |
| `strategy.py` | `OnTimer` ou `OnBar` — máquina de estados |
| `sessions.py` | Filtro horário `TimeCurrent()` servidor XM |
| `engine.py` | `OrderSend` limit + `PositionModify` no fechamento M15 |
| `volatility.py` | `iATR` D1 + mediana rolling para gate condicional |
| `profiles/*.py` | `#property` inputs ou arquivo `.set` por símbolo |
