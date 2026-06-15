# Formato: Web / HTML

Aplicação do design system OSPA a páginas e decks em HTML/CSS — landings, dashboards, apresentações web (estilo slide), one-pagers. O exemplo de referência completo é o `apresentacao.html` do talk AI Fluency: deck slide-a-slide, neutro, tipografia grande, um acento por material.

## Ponto de partida

1. Cole o `<link>` do Google Fonts (Manrope + IBM Plex Serif) no `<head>`.
2. Importe ou cole o `:root` de `assets/ospa-tokens.css`.
3. Trabalhe só com neutros (Preto + cinzas). O destaque vem de peso e espaço, não de cor. Cor de vertical entra apenas se a página tiver um gráfico que diferencia verticais.

## Tipografia na tela

- **Corpo e títulos em Manrope.** Peso 300 (Light) é o padrão; 500 (Medium) é o destaque.
- **IBM Plex Serif só em kickers e headers de seção** (o "olho" acima do título, legendas de seção). É o respiro da composição — não use em corpo.
- **Título de dois pesos** (assinatura): `<h1>AI <span class="m">Fluency</span></h1>` com `.m { font-weight:500 }`. O destaque vem do peso, não da cor.
- **Tamanhos fluidos** com `clamp()` — ex.: `font-size: clamp(2.4rem, 7vw, 6rem)` para títulos. Isso mantém a hierarquia em qualquer tela.
- **Largura de medida controlada:** títulos `max-width: ~18ch`, leads/parágrafos `~34ch`. Texto largo demais quebra a leitura.
- Tracking levemente negativo em títulos grandes (`letter-spacing: -0.02em`); entrelinha ~1.05 em título, ~1.4 em corpo.

## Layout e espaço

- **Whitespace é estrutura.** `padding` generoso e fluido nas seções: `clamp(2.5rem, 7vw, 9rem)`.
- **Sem bullets nativos.** Use grids, pares chave→valor, cards limpos ou prosa. Listas com marcadores são um anti-padrão da marca.
- **Sem linhas decorativas sob títulos, sem molduras gratuitas.** Bordas só quando separam de fato (use `--ospa-cinza-01`).
- **Estruturas idiomáticas:** divisão 50/50, coluna única alinhada à esquerda, blocos/cards. Seções divisórias em fundo escuro (`--ospa-preto`) com texto em Branco funcionam como respiro entre partes.
- Fundo padrão Lua nova (`#F6F5F3`) ou Branco; cards um tom acima/abaixo do fundo.

## Cor na tela

- **Neutros, sempre.** Preto, Branco, Lua nova, Marfim e os cinzas resolvem 100% de um material geral. Destaque = peso de fonte e espaço, não cor.
- Seções escuras invertem: fundo Preto, texto Branco, kicker em Pedra clara.
- **Cor de vertical só dentro de gráficos** na página (não em botões, títulos, faixas ou fundos). Em gráficos/SVG, siga `references/dados-redes.md` (linha em Preto sobre fundo neutro, eixos em Cinza 03).

## Imagem

- Placeholders em cinza claro.
- Imagem pode ser full-bleed (cobrir metade ou todo o espaço); fora isso, respeite as margens da seção.

## Checklist (gerar ou auditar)

- [ ] Só Manrope + IBM Plex Serif carregadas; serif restrita a kicker/header de seção
- [ ] Título de dois pesos onde há destaque (peso, não cor)
- [ ] Fundo neutro; texto Preto sobre claro / Branco sobre escuro
- [ ] Material 100% neutro — nenhuma cor de vertical em botão/título/faixa/fundo
- [ ] Cor de vertical (se houver) confinada a gráficos
- [ ] Zero bullets nativos; zero linhas decorativas/molduras gratuitas
- [ ] Margens generosas e consistentes; medida de texto controlada (≤ ~34ch no corpo)
- [ ] Contraste WCAG AA (Preto/Branco resolve na dúvida)
- [ ] Cores de dados confinadas a gráficos, nunca como cor de marca
