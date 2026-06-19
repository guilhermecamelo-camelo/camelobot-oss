# camelobot-oss

**Palpites de bolão guiados por mercado + o design system da OSPA — empacotados como skills do Claude.**

![Python](https://img.shields.io/badge/python-3.12-blue.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)
![Deploy: Render](https://img.shields.io/badge/deploy-Render-46E3B7.svg)

Coleção open-source de **skills do Claude** giradas em torno da OSPA. Uma tem
substância técnica de verdade — um motor que recomenda palpites de bolão de
futebol otimizados pela *regra de pontuação*, não pela intuição, com web app
deployável. A outra descreve a identidade visual da OSPA. As duas vivem aqui
porque foram construídas como ferramentas reutilizáveis para o mesmo contexto.

| Subprojeto | O que é | Doc |
|---|---|---|
| [`analise-jogos-bolao`](analise-jogos-bolao/) | Motor de palpites de bolão (CLI + web app FastAPI) guiado por mercado | [`SKILL.md`](analise-jogos-bolao/SKILL.md) |
| [`design-system-ospa`](design-system-ospa/) | Design system visual da OSPA (tokens, cores, tipografia) | [`SKILL.md`](design-system-ospa/SKILL.md) |

---

## `analise-jogos-bolao`

### A ideia

A pergunta que importa num bolão não é "qual o placar mais provável?", e sim
"qual palpite **maximiza meus pontos esperados**, dada a regra de pontuação?".
São coisas diferentes. O motor separa três camadas que costumam ser confundidas:

1. **Probabilidade** — o que vai acontecer (modelo + mercados).
2. **Regra de pontuação** — como o bolão paga cada acerto.
3. **Decisão** — o palpite ótimo é o `argmax` do EV sob a regra; raramente é o
   placar de maior probabilidade isolada.

O gancho está na inversão entre regras. Para a **mesma** distribuição de placares
(Bélgica × Egito, caso de referência da skill):

- **Bolão OSPA** (premia acertar o *saldo*): melhor palpite **1×0**.
- **Bolão iFood** (premia acertar os *gols de um dos times*): melhor palpite **2×0**.

Mudou só a tabela de pontos — o palpite ótimo migrou. É o ponto pedagógico do projeto.

### Como funciona

- **Entrada calibrada pelo mercado, não chutada.** O modelo não compete com o
  mercado: ele inverte o 1X2 **limpo** do Polymarket (probabilidade sem
  *overround*) para resolver os xG, ancorado também no over/under 2.5 de
  consenso das casas (The Odds API).
- **Distribuição de placares** via Poisson + correção de **Dixon-Coleman**
  (realça 0×0 e 1×1, reduz 1×0 e 0×1 — o viés do Poisson independente em
  placares baixos).
- **Ranking de palpites por EV** sob a regra do bolão escolhido (`--bolao ospa`
  ou `--bolao ifood`), com bônus de zebra e extras.
- **Propagação de incerteza** (`--incerteza`): reamostra os xG e reporta o EV
  como intervalo, sinalizando empates técnicos entre palpites.
- **Backtest** (`scripts/backtest.py`): roda o modelo contra resultados reais e
  reporta acerto de vencedor/placar e o **Brier score** do 1X2, modelo vs.
  mercado — a métrica honesta de se o modelo agrega valor.

### Rodar a CLI

Requer Python 3.12 e as dependências da engine:

```bash
cd analise-jogos-bolao
pip install -r requirements.txt
```

Modo calibrado (recomendado) — passe as probabilidades limpas do mercado e a
âncora de over/under 2.5:

```bash
python3 scripts/analise.py \
  --mkt-casa 0.61 --mkt-empate 0.24 --mkt-fora 0.17 \
  --mkt-over25 0.49 --bolao ospa
```

Troque `--bolao ospa` por `--bolao ifood` para ver a inversão do palpite ótimo.
A lista completa de flags (odds com remoção de overround, `--zebra-*`,
`--cauda`, `--mando`, `--obs-*` para tabela de *edge* etc.) está documentada em
[`analise-jogos-bolao/SKILL.md`](analise-jogos-bolao/SKILL.md).

### Web app

Um app **FastAPI** envelopa a engine sem mexer na matemática: importa as funções
puras de `scripts/` e as orquestra, puxando mercado real (Polymarket + The Odds
API, com cache) e uma camada opcional de comentário via Claude (Haiku).

Rodar local (a partir de `analise-jogos-bolao/`):

```bash
pip install -r requirements-web.txt
uvicorn webapp.app:app --reload
```

Configuração por variáveis de ambiente — copie `.env.example` para `.env`
(que é *gitignored*) e preencha:

| Variável | Para que serve |
|---|---|
| `ODDS_API_KEY` | Âncora de over/under 2.5 (The Odds API). Sem ela, só o 1X2 do Polymarket. |
| `ANTHROPIC_API_KEY` | **Opcional.** Liga a camada de Previsão/IA (Haiku). Sem ela, o app roda só a Análise. |
| `APP_PASSWORD` | Gate de senha do app. Sem ela, o app fica aberto (só use assim local). |

Nunca comite o `.env` nem coloque chaves no código.

**Deploy (Render, free tier).** O `render.yaml` na raiz já descreve o serviço
(`rootDir: analise-jogos-bolao`, build com `requirements-web.txt`, start via
`python -m uvicorn`, health check em `/api/health`). Defina os secrets
`ODDS_API_KEY`, `ANTHROPIC_API_KEY` (opcional) e `APP_PASSWORD` no painel.

---

## `design-system-ospa`

A identidade visual da OSPA é **sóbria, estruturada e neutra** — cor e forma são
recursos de *precisão*, não de decoração. A skill é a camada genérica acima de
qualquer formato (web, slides, documentos, dados, redes). Três princípios
carregam quase toda decisão:

1. **Menos é mais.** Whitespace é estrutura, não vazio.
2. **Cor é precisão, não decoração.** A base é sempre neutra; cor entra como
   acento com função.
3. **Hierarquia por tipografia e espaço, não por ornamento.**

Os inegociáveis (tipografia Manrope + IBM Plex Serif, paleta neutra, cores de
vertical reservadas a gráficos), os tokens e as referências por formato estão em
[`design-system-ospa/SKILL.md`](design-system-ospa/SKILL.md) e em
[`design-system-ospa/references/`](design-system-ospa/references/).

---

## Stack & estrutura

```
camelobot-oss/
├── analise-jogos-bolao/      # motor de palpites + web app
│   ├── scripts/              # engine pura (CLI): analise, backtest, mercados, resultados…
│   ├── webapp/               # app FastAPI que envelopa a engine (app, ai, comentarista, cache)
│   ├── requirements.txt      # deps da engine (superset, usado no deploy)
│   ├── requirements-web.txt  # deps do web app
│   └── .env.example          # variáveis de ambiente
├── design-system-ospa/       # design system da OSPA (skill + references + tokens)
├── render.yaml               # blueprint de deploy (Render)
└── LICENSE                   # MIT
```

- **Engine/CLI:** `numpy`, `scipy`.
- **Web app:** acrescenta `fastapi`, `uvicorn`, `anthropic`, `python-dotenv`.

## Licença

[MIT](./LICENSE).

## Nota

Projeto de uso **educacional**. Palpites são estimativas estatísticas, não
garantia de resultado — aposte com responsabilidade. Chaves de API ficam sempre
em variáveis de ambiente, nunca no código.
