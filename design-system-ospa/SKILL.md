---
name: design-system-ospa
description: 'Sistema de design visual da OSPA — a camada genérica de identidade que vale para qualquer formato (web/HTML, slides, documentos, dados/mapas, redes sociais). Use sempre que estiver criando, revisando ou "deixando com a cara da OSPA" qualquer material visual: uma landing page, um deck, um dashboard, uma proposta, um relatório, um gráfico, um post. Dispara em menções a identidade visual, design, layout, paleta, cores OSPA, tokens, tipografia da marca, "no padrão OSPA", "aplica a marca", "qual cor uso", ou ao gerar HTML/CSS/apresentação para a OSPA — mesmo que a pessoa não diga "design system". Mantém todo material em tons neutros (preto + cinzas OSPA); as cores das verticais ficam reservadas a gráficos. Esta skill cuida do VISUAL; o tom de voz/copy é da skill revisor-ospa, e a aplicação a PPTX é da skill ospa-pptx — delegue a elas quando o foco for esse.'
---

# Design System OSPA

A identidade visual da OSPA é **sóbria, estruturada e neutra**. Esta skill é a camada genérica acima de qualquer formato: os mesmos princípios e tokens valem para uma landing, um slide, um relatório ou um gráfico. Cor e forma são recursos de **precisão**, não de decoração.

O princípio-mãe é o mesmo da escrita da OSPA: **clareza primeiro, menos é mais.**

## Os três princípios (valem para tudo)

1. **Menos é mais.** Whitespace é estrutura, não vazio. Tire antes de acrescentar. Se um elemento não tem função, ele sai.
2. **Cor é precisão, não decoração.** A base é sempre neutra. A cor entra como acento *com função* (diferenciar uma vertical, marcar um dado) — nunca para enfeitar.
3. **Hierarquia por tipografia e espaço, não por ornamento.** Peso e tamanho de fonte, mais o espaço ao redor, criam a hierarquia. Sem linhas decorativas sob títulos, sem molduras gratuitas.

Esses três carregam quase toda decisão. Quando estiver em dúvida, eles desempatam.

## Os inegociáveis (o que nunca errar)

Estas são as regras que, se quebradas, fazem o material deixar de parecer OSPA. Confira contra elas em qualquer geração ou auditoria:

- **Tipografia:** **Manrope** (sans, pesos Light e Medium) é a fonte primária — títulos, corpo, números, legendas. **IBM Plex Serif** (Light) é o contraponto, usado *só* em subtítulos e headers de seção. Não introduza outras fontes.
- **Materiais são neutros por padrão — sempre.** Fundo em Branco (`#F8F8F8`), Lua nova (`#F6F5F3`) ou Marfim (`#E5E4E1`); texto em Preto OSPA (`#191919`) e nos cinzas da paleta. Fundo escuro usa Preto OSPA com texto em Branco. A hierarquia e o destaque vêm de **peso de fonte, tamanho e espaço** — não de cor.
- **As cores das verticais não são acento decorativo.** Amarelo/verde/lilás/azul/rosa **não** entram em botões, títulos, faixas ou fundos de material geral. Elas são reservadas para **gráficos** que precisam distinguir verticais (ver "Cores de vertical" abaixo). Até um material que é *sobre* uma vertical fica em tons de cinza.
- **Cores de dados/mapas nunca viram cor de marca ou fundo institucional.** Elas existem só dentro de gráficos.
- **Logotipo nunca colorido nem fora da paleta.**
- **Sem bullets nativos.** Prosa estruturada e blocos limpos no lugar de listas com marcadores — é o eco visual do tom de escrita.
- **Contraste WCAG AA** (4.5:1 texto, 3:1 texto grande). Na dúvida: Preto OSPA sobre Branco OSPA, o par mais seguro e mais alinhado à marca.
- **O título de dois pesos é a assinatura da marca.** A primeira parte em Manrope Light, a parte destacada em Manrope Medium. O destaque vem do *contraste de peso*, não de cor.

## Cores de vertical — só em gráficos

Cada vertical tem uma cor representativa. Ela **não** é um acento de marca para usar em material geral — serve para **distinguir verticais dentro de uma visualização de dados** (ex.: um gráfico comparando OSPA Place × Capital × Architecture). Fora de gráficos, todo material fica neutro (Preto + cinzas).

| Vertical | Família | Cor (uso em gráfico) |
|---|---|---|
| OSPA Architecture | Amarelo | `#EEA200` |
| OSPA Place | Verde | `#1A7A69` |
| Instituto Cidades Responsivas | Roxo/Lilás | `#7985FF` |
| OSPA Capital / urbe.me | Azul | `#25476C` |
| Comunidade / Arquitetura | Rosa | `#EA4172` |

**Nomenclatura (pós-OSPA Book):** o nome das verticais é sempre **OSPA + inicial maiúscula** — `OSPA Place`, `OSPA Architecture`, `OSPA Capital`. Nunca em minúsculas (`OSPA place`). O produto `urbe.me` permanece em minúsculas. (A regra canônica de nomes mora no `revisor-ospa`/`tom-e-regras.md`; é repetida aqui porque a skill escreve esses nomes em logos, rótulos e gráficos.)

**Exceção única:** peças da **comunidade / arquitetura** podem usar fundo **Rosa 01 (`#EA4172`)** com logo em Branco ou Preto. É a única cor de vertical permitida fora de um gráfico — nenhuma outra vertical tem fundo colorido.

Tons claros/escuros de cada família e a paleta de dados completa estão em `references/cores.md`. Regras de uso em gráfico (categórico, sequencial, cromo neutro) em `references/dados-redes.md`.

## Fluxo de trabalho

### 1. Identifique o formato

Antes de qualquer coisa, descubra **em que formato** o material sai — é isso que define o tratamento visual e qual referência carregar. (A vertical importa para o conteúdo e para gráficos, mas **não** muda a cor de um material geral: ele é neutro de qualquer forma.) O roteador abaixo diz qual referência abrir:

| Formato | Reconheça quando o pedido fala de… | Carregue |
|---|---|---|
| **Web / HTML** | landing, página, deck web, dashboard, HTML, CSS, site | `references/web.md` + `assets/ospa-tokens.css` |
| **Slides / PPTX** | apresentação, deck, slide, `.pptx`, PowerPoint, python-pptx | `references/slides.md` → **delega para a skill `ospa-pptx`** |
| **Documento** | relatório, proposta, documento, markdown, PDF, Word, one-pager | `references/documentos.md` |
| **Dados / mapas** | gráfico, visualização, infográfico, mapa, chart, dataviz | `references/dados-redes.md` (seção dados) + `references/cores.md` (paleta de mapas) |
| **Redes sociais** | post, story, feed, carrossel, legenda + arte | `references/dados-redes.md` (seção redes) |

Para qualquer formato, `references/cores.md` é a fonte canônica e exaustiva de cor — abra-a quando precisar de um tom específico de vertical ou da paleta de dados.

### 2. Gerar ou auditar

**Para GERAR** um material novo:
- Aplique os tokens de `assets/ospa-tokens.css` (em web) ou os valores HEX correspondentes (em outros formatos).
- Siga os princípios, os inegociáveis e o checklist da referência do formato.
- Comece pela estrutura e pelo espaço; cor entra por último, com função.

**Para AUDITAR** um material existente:
- Rode o checklist da referência do formato + os inegociáveis acima.
- Liste cada desvio com **antes × depois** e **o motivo em uma linha** — espelha o método do `revisor-ospa`, só que no visual.
- Priorize o que mais descaracteriza a marca: fonte errada, cor de vertical usada fora de gráfico, falta de contraste, ornamento gratuito.

### 3. Se houver texto, acione o revisor

Esta skill cuida do **visual**. Se o material tem copy — e quase todo material tem — o tom de voz é responsabilidade da skill **`revisor-ospa`**. Acione-a para o texto e mantenha esta skill no comando da forma. As duas se complementam: uma cuida da palavra, a outra da página.

## Como esta skill se relaciona com as outras

- **`cores.md`** (aqui em `references/`) — fonte canônica de cor. Tudo cromático parte dela.
- **skill `ospa-pptx`** — a aplicação desta identidade ao formato de slides (dimensões, layouts, geração via python-pptx). Quando o material for `.pptx`, delegue a execução a ela; esta skill fornece os princípios e a paleta.
- **skill `revisor-ospa`** — o tom de voz e a revisão de copy. Esta skill nunca reescreve texto por conta própria; encaminha para lá.
- **skill `corporate-ospa`** — coerência cultural/institucional. Coexiste sem conflito: ela verifica se o conteúdo representa bem a OSPA; esta verifica se a forma representa.
