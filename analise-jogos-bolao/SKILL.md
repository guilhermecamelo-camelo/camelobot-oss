---
name: analise-jogos-bolao
description: >
  Palpites de placar para bolão de futebol. Use esta skill toda vez que o
  usuário citar um jogo ou confronto entre dois times/seleções (formato
  "Time A x Time B", ex.: "Brasil x Marrocos", "Catar x Suíça", "EUA x Paraguai",
  "Holanda x Japão", "Alemanha x Curaçao") e quiser ajuda para decidir, prever ou
  apostar o resultado. Dispare com qualquer um destes pedidos: "quanto vai dar",
  "qual o resultado mais provável", "que placar eu coloco", "que placar vale
  mais", "qual a melhor jogada", "roda/manda o palpite", "que palpite dou", ou
  qualquer menção a bolão (da Copa, do iFood, da OSPA) e aposta de placar. Vale
  mesmo sem termos técnicos, mesmo curto, mesmo citando só os dois times. Também
  serve para conferir previsões contra resultados reais. NÃO use para horário de
  jogo, resumo de partida, história de time/seleção ou tradução de regras.
---

# Skill: analise-jogos-bolao

## O que é

Pipeline para transformar contexto de um jogo em uma recomendação de palpite
**otimizada pela regra do bolão**, não pela intuição. A pergunta que a skill
responde não é "qual o placar mais provável?" e sim "qual palpite maximiza meu
valor esperado de pontos, dadas estas regras?". São coisas diferentes — um
empate pode ser o 2º placar mais provável e ainda assim ser uma aposta ruim,
porque erra-tudo-ou-nada.

## Princípio central

Separar três camadas que costumam ser confundidas:

1. **Probabilidade** — o que vai acontecer. Vem do modelo + mercados.
2. **Regra de pontuação** — como o bolão paga cada acerto.
3. **Decisão** — o palpite ótimo = argmax do EV sob a regra. Raramente é o
   placar de maior probabilidade isolada.

## Fluxo (5 etapas)

### 1. Levantar contexto (web_search)
Buscar, para o jogo específico: odds 1X2, escalações/desfalques, forma recente,
histórico direto (H2H) e qualquer modelo público de xG. Sempre verificar a data
e o confronto real antes de analisar — calendários mudam e nomes de jogos são
fáceis de errar.

### 2. Coletar mercados preditivos
Buscar Polymarket e Kalshi para o confronto e para o grupo/avanço. **Distinção
que importa:** odds de casa de aposta embutem margem (overround — soma das
probabilidades implícitas passa de 100%); mercados preditivos (Polymarket,
Kalshi) saem de dinheiro negociado e já são probabilidade limpa. Use os
preditivos como âncora e as odds limpas como conferência. Mercados de grupo/
avanço costumam ter mais volume (preço mais confiável) que o de jogo único.

Quando houver histórico de preço, olhar **movimento de linha**: estabilidade na
janela de divulgação de elenco é sinal de que nada surpreendeu o mercado.

**Atalho automatizado (`scripts/mercados.py`):** em vez de coletar à mão, rodar
`python3 scripts/mercados.py --casa "<Time A>" --fora "<Time B>" --bolao {ospa|ifood} [--zebra-fora] [--run]`.
Ele puxa o 1X2 **limpo** do Polymarket (sem auth) e o over/under 2.5 de consenso
das casas via The Odds API, e monta o comando do `analise.py` já com os
`--mkt-*`. A chave da The Odds API vem da env `ODDS_API_KEY` (nunca no código);
sem ela, traz só o 1X2 e deixa o over2.5 a definir. É só uma camada de coleta —
não altera a engine.

**Atualizar resultados (`scripts/resultados.py`):** preenche os placares vazios
do `jogos_copa.csv` a partir da ESPN (sem chave, qualquer data) com fallback na
The Odds API `/scores`. Só preenche linhas vazias — **nunca sobrescreve** placar
existente —, faz backup `.bak` e imprime o diff. Use `--dry-run` para conferir
antes. É o que alimenta o `backtest.py` conforme a Copa avança.

### 3. Calibrar os xG a partir do mercado (não chutar)
Em vez de adivinhar os xG, **deixe o script resolvê-los** a partir do 1X2 do
mercado preditivo (modo `--mkt-*`). A calibração inverte o modelo: encontra os
xG cujo 1X2 reproduz o do mercado. Assim o modelo não compete com o mercado —
usa-o como entrada calibrada, e os placares/over-under viram uma decomposição
coerente daquele 1X2.

**Ancore SEMPRE no over/under 2.5 também** (`--mkt-over25`). Motivo: o 1X2
informa só o *equilíbrio* entre os times, não o *nível total* de gols. Sem a
segunda âncora, o otimizador acerta o 1X2 com erro zero mas infla os xG — no
caso de referência, 2.02/1.00 sem âncora vs 1.83/0.83 com âncora, e os placares
mudam junto. O script avisa quando a âncora está ausente.

O modo direto (`--xg-casa/--xg-fora`) continua disponível para quando não há
mercado, mas é o caminho secundário.

### 4. Rodar o modelo
Calibrado (recomendado):
`python3 scripts/analise.py --mkt-casa 0.61 --mkt-empate 0.24 --mkt-fora 0.17 --mkt-over25 0.49 --bolao {ospa|ifood} [--zebra-fora]`

Direto (sem mercado):
`python3 scripts/analise.py --xg-casa X --xg-fora Y --bolao {ospa|ifood} [--zebra-casa|--zebra-fora]`

Gera distribuição de placares (Poisson + **Dixon-Coleman**, que corrige o viés
do Poisson independente em placares baixos: realça 0x0 e 1x1, reduz 1x0 e 0x1),
os mercados derivados (over/under, BTTS, par/ímpar) e o ranking de palpites por
EV **sob a regra do bolão escolhido**. No modo calibrado, o script mostra o erro
de ajuste em pontos percentuais — se passar de ~2pp, revise os alvos.

### 5. Recomendar
- **Aposta principal:** o palpite de maior EV (não o de maior probabilidade).
- **Extras** (cada um pontua sozinho): escolher sempre o lado favorito do modelo.
- **Estratégia de torneio:** se o usuário lidera o bolão, jogar baixa variância
  (alto EV, placar de favorito). Se está atrás, buscar variância — cravar uma
  zebra exata paga muito mais e descola do pelotão. É lógica de portfólio:
  beta baixo na frente, alpha agressivo correndo atrás.

## Regras de pontuação (duas implementadas)

O `scripts/analise.py` traz duas regras prontas, selecionáveis por `--bolao`.
A **aposta principal** muda de uma para outra; os extras seguem a mesma lógica
(escolher o lado favorito do modelo).

### `--bolao ospa`
| Acerto | Pontos |
|---|---|
| Placar exato | 50 |
| Vencedor **+ saldo de gols** | 30 |
| Só o vencedor (ou empate) | 20 |
| Errou | 0 |

### `--bolao ifood`
| Acerto | Pontos |
|---|---|
| Placar exato | 50 |
| Vencedor **+ gols de uma das seleções** | 35 |
| Só o vencedor | 20 |
| Empate correto (placar do empate errado) | 20 |
| Errou | 0 |

**A diferença que importa para o EV** está na faixa intermediária:
- OSPA exige acertar o **saldo** (ex.: palpitei 1x0 e saiu 2x1 → saldo +1 bate
  → 30). É uma condição estreita.
- iFood exige acertar **os gols de um dos times** mantendo o vencedor (ex.:
  palpitei 2x0 e saiu 2x1 → acertei a marca do vencedor → 35). É bem mais
  fácil de satisfazer e cobre muito mais células da matriz.

Consequência prática: a regra iFood **premia palpitar mais gols no favorito**,
porque cravar a marca do mandante (2, 3...) tem mais chances de "encostar" no
real. Por isso o palpite ótimo migra para cima.

Bônus de zebra (×1.5) e extras (vencedor 1º tempo, 1º gol, over/under 2.5, BTTS,
par/ímpar) valem para ambos quando o bolão os tiver. **Novo bolão:** adicionar
uma função `pts_xxx()` e registrá-la no dicionário `REGRAS`.

## Caso de referência (validação)

Bélgica x Egito, Copa 2026, xG 1.85 / 0.80, Egito como zebra:
- 1X2 modelo: 60.9 / 24.8 / 14.3 — bate com Kalshi (61 / 24 / 17).
- Placar mais provável de cravar: 2x0 (12.1%).
- **Melhor palpite OSPA: 1x0 (16.93 pts)**, à frente de 2x0 e 2x1 (16.52).
- **Melhor palpite iFood: 2x0 (20.92 pts)**, seguido de 3x0 (20.02) e 1x0 (19.41).

A inversão entre as regras é o ponto pedagógico: a mesma distribuição de
placares produz palpites ótimos diferentes só porque a tabela de pontos mudou.
A faixa "gols de uma seleção" do iFood recompensa apostar mais gols no favorito,
empurrando o ótimo de 1x0 para 2x0/3x0. Rodar o script com `--bolao ospa` e
`--bolao ifood` deve reproduzir esses números.

## Recursos do script (referência de flags)Entrada dos xG:
- `--odd-casa/--odd-empate/--odd-fora` — odds decimais; o script remove o
  overround (`--metodo-overround shin|proporcional`, default shin). Shin corrige
  o viés favorito-azarão melhor que o proporcional.
- `--mkt-casa/--mkt-empate/--mkt-fora` — probabilidades já limpas (preditivo).
- `--mkt-over25` — âncora do total de gols (use sempre que tiver).
- `--xg-casa/--xg-fora` — modo direto, sem mercado.

Análise:
- `--bolao ospa|ifood` — regra de pontuação.
- `--zebra-casa|--zebra-fora` — marca a vitória do azarão como zebra (×1.5).
- `--mult-jogo X` — multiplicador fixo do jogo inteiro (ex.: 2.0 para jogo do
  Brasil, se o regulamento previr). Compõe com a zebra por produto.
- `--obs-over25/--obs-btts` — probabilidades observadas no mercado; ativam a
  tabela de **edge** (modelo − mercado), que flaga divergências acima de
  `--edge-limiar` (default 3pp). É onde o modelo discorda do consenso.
- `--incerteza` — reamostra os xG (`--xg-erro`, default 0.20) e reporta o EV
  como intervalo p5–p95, sinalizando quando dois palpites são empate técnico.
- `--cauda` — ativa cauda pesada (binomial negativa) no favorito em mismatches
  extremos (>75% no 1X2). Corrige o viés do Poisson, que subestima goleadas
  largas (Alemanha 7×1, Suécia 5×1). Quanto mais desigual o jogo, mais pesada a
  cauda (k de ~6 a 3). Em jogo equilibrado não faz nada — Poisson se mantém.
- `--mando X` — vantagem de campo em xG para o time1. **Só no modo direto.**
  Default 0 (campo neutro). Liga típica ~0.30. Numa Copa, use só para os
  anfitriões (EUA, México, Canadá); todos os outros jogos são neutros.

## Premissa de campo neutro (importante)

O modelo assume **campo neutro por padrão**, e isso está correto para o uso
principal. No modo calibrado (`--odd-*`/`--mkt-*`), a vantagem de campo já está
embutida nas odds do mercado — `calibrar_xg` resolve os xG só a partir do 1X2 e
do over/under, sem somar mando em lugar nenhum. Aplicar `--mando` aí seria
contar duas vezes, então o script avisa e ignora.

O mando só importa no modo direto, onde você inventa os xG sem mercado e o
rótulo "casa/fora" poderia te induzir a embutir mando mentalmente num jogo que
é neutro. Por isso o default é neutro e o ajuste é explícito e opt-in. Os
rótulos "casa/fora" são apenas nomes de slot (time1/time2): não implicam
assimetria que o modelo não tenha.

## Backtest e calibração (`scripts/backtest.py`)

Fecha o loop: roda o modelo contra resultados reais e mede se ele presta.
`python3 scripts/backtest.py jogos.csv` (CSV com nome, odds 1X2, over25,
gols reais). Reporta:
- **acerto de vencedor e de placar** — placar exato raro por natureza (cada
  placar tem ~12% de chance; 0 em 4 é estatisticamente normal);
- **viés de gols** (real − previsto) — se positivo e grande, o modelo
  subestima gols e o `--cauda` deve ser usado;
- **Brier score** do 1X2, modelo vs. mercado — a métrica honesta. Se numa
  amostra grande o modelo não bate o mercado, use o mercado direto no 1X2; o
  modelo serve para *derivar placares e EV*, não para superar o consenso.

Acumule os jogos da Copa no mesmo CSV e rode periodicamente — é como saber se
o modelo agrega valor de verdade, em vez de confiar num palpite isolado.

A saída sempre marca o melhor palpite de **empate** e seu EV, lembrando que
empate é decisão de variância (raramente vence em EV, mas é a única forma de
pontuar se o jogo empatar — vale correndo atrás no ranking).

## Limitações

- Assume os dois ataques independentes além da correção D-C; não modela
  dinâmica intra-jogo (cartão, lesão, placar que muda a postura).
- A calibração contra o mercado é a salvaguarda da entrada; a propagação de
  incerteza (`--incerteza`) é a salvaguarda da saída — use-a antes de tratar
  uma diferença pequena de EV como decisão.
- O edge vs. mercado aponta divergência, não certeza: o mercado pode estar
  certo e o modelo errado. Trate como hipótese a investigar, não sinal de compra.
- Para fechar o loop: registrar prob. prevista vs. resultado real e medir o
  Brier score ao longo de vários jogos — saber se o modelo bate o mercado numa
  amostra, em vez de num palpite só.
