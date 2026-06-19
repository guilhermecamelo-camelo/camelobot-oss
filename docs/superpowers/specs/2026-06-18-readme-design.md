# Spec — README do repositório `camelobot-oss`

**Data:** 2026-06-18
**Objetivo:** Criar um `README.md` na raiz do repo, em português, como vitrine
open-source que cobre os dois subprojetos.

## Decisões alinhadas

- **Escopo:** um único `README.md` na raiz cobrindo todo o repo.
- **Idioma:** português (coerente com `SKILL.md`, comentários e commits).
- **Público/objetivo:** vitrine open-source (GitHub) — vende a ideia e o
  diferencial, depois desce para setup e comandos.
- **Licença:** MIT. O README cita MIT; o arquivo `LICENSE` é criado num passo
  posterior (fora deste spec, no plano de implementação).
- **Marca OSPA:** expor cores/regras do `design-system-ospa` é intencional.
- **Visual:** incluir badges (Python 3.12, licença MIT, deploy/Render).
  **Sem** screenshot nem placeholder de imagem.
- **Abordagem escolhida (A):** README-vitrine único com os dois subprojetos
  como "produtos"; o motor de palpites (`analise-jogos-bolao`) recebe o grosso
  do espaço, o `design-system-ospa` um bloco enxuto.

## História do repo

Coleção open-source de **skills do Claude** giradas em torno da OSPA: uma com
substância técnica (o motor de palpites de bolão guiado por mercado, com web
app FastAPI deployável) e uma de design (o design system visual da OSPA).

## Estrutura do `README.md`

1. **Título + tagline + badges.** Tagline curta. Badges: Python 3.12, licença
   MIT, "deploy on Render". Sem imagens.
2. **O que tem aqui.** 2–3 linhas + tabela dos dois subprojetos
   (nome / o que é / link para a pasta e o `SKILL.md`).
3. **`analise-jogos-bolao`** (seção principal):
   - *A ideia* — otimizar o palpite pela **regra do bolão**, não pela
     intuição. As três camadas (probabilidade × pontuação × decisão) e o
     gancho da inversão: mesma distribuição, ótimo OSPA = 1×0, ótimo
     iFood = 2×0.
   - *Como funciona* — calibração a partir do mercado limpo (Polymarket 1X2) +
     âncora over/under 2.5 (The Odds API); Poisson + Dixon-Coleman; ranking de
     palpites por EV sob a regra; propagação de incerteza; backtest com Brier.
   - *Rodar a CLI* — um exemplo do modo calibrado; remeter ao
     `analise-jogos-bolao/SKILL.md` para todas as flags.
   - *Web app* — o que é; rodar local com `uvicorn`; env vars via
     `.env.example` (`ODDS_API_KEY`, `ANTHROPIC_API_KEY` opcional,
     `APP_PASSWORD`); camada Haiku opcional; deploy no Render via `render.yaml`.
4. **`design-system-ospa`** — bloco curto: o que é, os três princípios
   (menos é mais; cor é precisão; hierarquia por tipografia/espaço); doc viva
   no `SKILL.md` e em `references/`.
5. **Stack & estrutura** — árvore de pastas comentada; dependências
   (numpy/scipy na engine; +fastapi/uvicorn/anthropic/dotenv no webapp).
6. **Licença** — MIT (com nota de que o `LICENSE` acompanha o repo).
7. **Nota final** — disclaimer de uso educacional / aposta responsável;
   chaves de API nunca vão no código (sempre via env).

## Princípios de redação

- Tom sóbrio e claro, no espírito da própria OSPA ("clareza primeiro").
- Não duplicar a doc profunda dos `SKILL.md` — linkar para eles.
- Comandos copiáveis e corretos (validados contra `render.yaml`,
  `.env.example` e os caminhos reais dos scripts).

## Fora de escopo

- Criar o arquivo `LICENSE` (vai para o plano de implementação).
- READMEs por subpasta.
- Screenshots / GIFs do webapp.
- Alterar qualquer código ou skill.
