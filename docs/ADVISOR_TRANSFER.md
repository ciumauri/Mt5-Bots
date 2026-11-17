# Transferência do advisor (crypto-saas → esta frota)

Especificação de origem: repositório `crypto-saas`, arquivo `docs/ADVISOR.md` (demo Binance spot, 2026-11-17).

Este arquivo diz o que reutilizar **aqui** e o que não copiar. Nenhum bot live deste repositório chama LLM. Os stops já nascem na XM. Não trocar isso pelo modelo sintético do spot.

## O que reutilizar

1. **Perfil antes da nota.** Direcional (Didi, Breakout, ORB, SMC, Cycles) exige fluxo a favor e RR próprio do perfil. Estratégia de range, se um dia existir, não pode ser reprovada só porque o alvo é curto e o mercado está lateral. O break-even dela é taxa de acerto, não `RR ≥ 1`.
2. **Trava barata antes do filtro caro.** No momentum cripto, retorno de lookback `< 0` nem chega no advisor. Aqui o equivalente já existe em parte (buraco da agulha, EMA21 H1 no ORB, vol-guard, gate de ATR). Não acrescentar uma segunda opinião que refaz essa conta a cada tick.
3. **Uma decisão por candle fechado.** O surto da demo foi o mesmo sinal reenviado a cada poll (~35 s, ~210 chamadas). Se um filtro externo for ligado, a chave é `(magic, símbolo, barra)`. Veto não se repete dentro da barra.
4. **Auditoria no preço executado.** A linha de sinal grava o SL/TP do candle. A cesta ou a posição real usa o fill. Slippage e “bateu o alvo?” comparam a saída com o alvo recalculado no preço médio executado, não com o TP estático do sinal.
5. **Stop na corretora é o fail-safe.** No spot cripto o SL/TP vivem no worker e a queda do processo deixa a posição descoberta. No MT5 o stop já está na ordem. Manter. Não remover SL da XM para imitar a saída sintética.

## Mapa da frota

| Magic | Bot | Perfil se houver filtro | O que já faz o papel da trava |
|-------|-----|-------------------------|-------------------------------|
| 90002, 90003 | Didi v1.4 | direcional | Cruzamento + compressão + buraco da agulha |
| 90004 | Breakout GOLD | direcional, RR 3,0 | Range W18/S3, SL/TP fixos na ordem |
| 90016 | Breakout BE | direcional, mesma entrada | ExitManager BE @ 2R; não é grid |
| 90005 | ORB US30 | direcional | Caixote NY + EMA21 H1. Falha de volume pula o dia |
| 90011, 90012 | SMC USDJPY | direcional | Sweep → FVG; 90012 ainda bloqueia ATR D1 alto |
| 90015 | Cycles v2 GOLD | direcional | A700 + vol-guard |
| 90017 | Momentum XM | direcional | Rank trimestral; stop ATR na ordem. Sem TP fixo: a saída é o rebalance |
| 90019 | ORB US30 confirm2 | direcional | Caixote NY + confirmação. 90005 ficou legado |

Não há malha de 3 níveis na frota live. O grid cripto (TP 0,6%, stop 2,5% na média, passo 0,8%, circuit breaker `ret_12 ≤ -3%`) **não** é um perfil para colar em Didi ou Breakout.

## O que não fazer

- Não inventar uma segunda régua. O filtro é o `ai/advisor.py` copiado do crypto-saas: mesma nota, mesmo prompt, mesmo fail-open. Veto com `AI_ENTRY_FILTER` bloqueia a ordem. Não gera trade.
- Não afrouxar o RR 3,0 do Breakout GOLD, nem o RR nativo de quem já foi selado, para “passar no filtro”.
- Não operar stop só na memória do Python. Reinício do Wine não pode ser a única proteção.
- Não tratar o slot gerador de trade por LLM do crypto-saas como modelo. Ele ficou fora da frota de lá.

## Implementado

A estratégia abre. O advisor copiado autoriza. Veto não vira ordem.

| Peça | Onde | O que faz |
|------|------|-----------|
| Filtro | `ai/advisor.py` + `portfolio/ai_gate.py` | Cópia do advisor da demo. Com `AI_ENABLED` e `AI_ENTRY_FILTER`, a ordem só sai se `allow` for verdadeiro. Erro de API entra (fail-open). Um veto por candle, sem segunda chamada. Didi, Breakout, ORB, SMC, Cycles, Momentum e HA passam por aqui antes da ordem |
| Perfil | `portfolio/advisor.py` | Todo magic da frota é `directional`. `range` só entra se o magic for registrado em `RANGE_MAGICS` (hoje vazio). A nota de RR e de mercado é a do advisor copiado, não uma regra paralela |
| Veto único | `journal_veto_once` | Uma linha em `Reports/advisor_decisions.csv` por `(magic, símbolo, barra)`. Allow não grava |
| Auditoria do fill | `portfolio/fill_audit.py` + `portfolio/forward_journal.py` | A ordem guarda SL/TP do sinal. O journal recalcula a mesma distância no preço executado (`fill_sl`, `fill_tp`) e marca `hit_signal_tp` e `hit_fill_tp` separados. `r_fill` usa o stop reancorado |
| Stop na XM | `momentum_bot/engine.py` | Com `USE_ATR_STOP`, a compra não sai se o SL não puder ir na ordem. Não há segunda tentativa sem stop. O emergency stop em memória continua só como rede extra, em cima de posição que já tem stop na corretora |

O momentum (90017) manda `tp=0` e `exit_plan=rebalance`, como na demo. O ORB live é o 90019; o 90005 ficou legado. Os dois são direcionais e passam pelo mesmo filtro.

Não há malha `range` nesta frota. Não criar uma para “usar o perfil”.

## Se um filtro novo for escrito

Checklist mínimo, espelhando `crypto-saas/docs/ADVISOR.md`:

- declarar `directional` ou `range` no contexto, antes do score — usar `profile_for` / `review`, não um `if rr < 1` solto
- payload da posição real (preço médio, stop e alvo da cesta), não só o candle do sinal — colunas `fill_*` do journal
- uma linha de journal por veto por barra — `journal_veto_once`
- colunas separadas: SL/TP do sinal e SL/TP do fill — já estão no `forward_journal.csv`
- erro de API no filtro: fail-open, igual à demo. O gerador de trade por LLM continua de fora
- não prometer lucro. Amostra fechada depois do custo continua sendo o go/no-go
