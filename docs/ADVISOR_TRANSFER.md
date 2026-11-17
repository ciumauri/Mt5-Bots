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

Não há malha de 3 níveis na frota live. O grid cripto (TP 0,6%, stop 2,5% na média, passo 0,8%, circuit breaker `ret_12 ≤ -3%`) **não** é um perfil para colar em Didi ou Breakout.

## O que não fazer

- Não pendurar um chat em `live_portfolio.py` para vetar os locked com uma régua única de `RR ≥ 1` e “mercado lateral é ruim”. Foi isso que vetou o grid cripto até o perfil `range` existir.
- Não afrouxar o RR 3,0 do Breakout GOLD, nem o RR nativo de quem já foi selado, para “passar no filtro”.
- Não operar stop só na memória do Python. Reinício do Wine não pode ser a única proteção.
- Não tratar o slot gerador de trade por LLM do crypto-saas como modelo. Ele ficou fora da frota de lá.

## Se um filtro novo for escrito

Checklist mínimo, espelhando `crypto-saas/docs/ADVISOR.md`:

- declarar `directional` ou `range` no contexto, antes do score
- payload da posição real (preço médio, stop e alvo da cesta), não só o candle do sinal
- uma linha de journal por veto por barra
- colunas separadas: SL/TP do sinal e SL/TP do fill
- erro de API em filtro: decidir fail-open ou fail-closed de propósito; no cripto o filtro é fail-open e o gerador é fail-closed
- não prometer lucro. Amostra fechada depois do custo continua sendo o go/no-go
