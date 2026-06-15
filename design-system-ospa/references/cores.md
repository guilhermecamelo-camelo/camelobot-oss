# Cores da Marca OSPA — referência canônica

Fonte única de cor para qualquer material visual da OSPA. Toda decisão cromática parte daqui. Os valores em CSS estão prontos em `assets/ospa-tokens.css`.

A paleta é sóbria e estruturada, com predominância de neutros. **Cor é precisão, não decoração** — a base é sempre neutra; a cor entra como acento com função.

## Paleta institucional (a base, sempre)

| Nome | HEX | RGB | Uso |
|---|---|---|---|
| Preto OSPA | `#191919` | 25, 25, 25 | Texto principal, logo sobre fundo claro |
| Branco OSPA | `#F8F8F8` | 248, 248, 248 | Fundo padrão, logo sobre fundo escuro |
| Lua nova | `#F6F5F3` | 246, 245, 243 | Fundo alternativo, cards, seções |
| Marfim | `#E5E4E1` | 229, 228, 225 | Destaque suave, separadores |
| Pedra clara | `#CCC8C4` | 204, 200, 196 | Bordas, elementos secundários |

## Cinzas (hierarquia tipográfica)

| Nome | HEX | RGB | Uso |
|---|---|---|---|
| Cinza 01 | `#DCDCDC` | 220, 220, 220 | Bordas leves, divisores |
| Cinza 02 | `#929292` | 146, 146, 146 | Texto terciário, placeholders |
| Cinza 03 | `#727272` | 114, 114, 114 | Texto secundário, legendas |
| Cinza 04 | `#292929` | 41, 41, 41 | Texto de alta ênfase (alternativa ao Preto) |

## Cores por vertical (uso exclusivo em gráficos)

Cada vertical tem uma família cromática. **Importante:** essas cores **não** são acento de marca para material geral — elas servem para **distinguir verticais dentro de uma visualização de dados**. Fora de gráficos, todo material OSPA fica neutro (Preto + cinzas). Os tons abaixo entram quando um gráfico compara ou rotula verticais.

### OSPA Architecture → Amarelo
| Nome | HEX | RGB |
|---|---|---|
| Amarelo escuro | `#EEA200` | 238, 162, 0 |
| Amarelo médio | `#FFD873` | 255, 216, 115 |
| Amarelo claro | `#FEE7B1` | 254, 231, 177 |

### OSPA Place → Verde
| Nome | HEX | RGB |
|---|---|---|
| Verde 04 (escuro) | `#1B4643` | 27, 70, 67 |
| Verde 03 | `#195E53` | 25, 94, 83 |
| Verde 02 | `#1A7A69` | 26, 122, 105 |
| Verde 01 (claro) | `#85B6A3` | 133, 182, 163 |

### Instituto Cidades Responsivas → Roxo/Lilás
| Nome | HEX | RGB |
|---|---|---|
| Lilás escuro | `#311760` | 49, 23, 96 |
| Lilás médio | `#7985FF` | 121, 133, 255 |
| Lilás claro | `#D1DAFF` | 209, 218, 255 |

### OSPA Capital / urbe.me → Azul
| Nome | HEX | RGB |
|---|---|---|
| Azul 01 (escuro) | `#082844` | 8, 40, 68 |
| Azul 02 | `#25476C` | 37, 71, 108 |
| Azul 03 | `#536E83` | 83, 110, 131 |
| Azul 04 (claro) | `#9CB2BF` | 156, 178, 191 |

### Comunidade / Arquitetura → Rosa
| Nome | HEX | RGB |
|---|---|---|
| Rosa 01 | `#EA4172` | 234, 65, 114 |

## Paleta de mapas e infográficos (só em dados)

Cores expandidas para visualização de dados: 6 famílias × 3 intensidades. **Usar apenas dentro de gráficos — nunca como cor de marca ou fundo institucional.**

| Família | Escuro | Médio | Claro |
|---|---|---|---|
| Verde | `#055949` | `#04A581` | `#C4F5D8` |
| Laranja | `#84240C` | `#FE7948` | `#FFDFD1` |
| Amarelo | `#EEA200` | `#FFD873` | `#FEE7B1` |
| Lilás | `#311760` | `#7985FF` | `#D1DAFF` |
| Rosa | `#973B64` | `#FFB0A9` | `#FFD3B4` |
| Azul | `#2487A2` | `#84D9ED` | `#CEEDF0` |

## Normativas de aplicação

**Combinações permitidas:**
- Fundo claro (Branco / Lua nova / Marfim) + logo/texto em Preto OSPA
- Fundo Preto OSPA + logo/texto em Branco OSPA
- Fundo em qualquer cor da paleta OSPA + logo em Preto OSPA
- Fundo Rosa 01 + logo em Branco ou Preto OSPA
- Fundo em cinza + logo em Preto ou Branco OSPA

**Proibido:**
- Logotipo colorido (multicolorido ou fora da paleta)
- Cores de mapas/infográficos como cor de marca ou fundo institucional
- Cores de vertical (azul/verde/amarelo/lilás/rosa) em material geral — botões, títulos, faixas, fundos. Elas só vivem dentro de gráficos.
- Misturar cores de verticais diferentes fora do contexto de um gráfico comparativo

**Exceção única:** fundo **Rosa 01 (`#EA4172`)** é permitido como cor de fundo de peça, **apenas** para materiais da **comunidade / arquitetura**, com logo em Branco ou Preto. É a única vez em que uma cor de vertical aparece fora de um gráfico. Qualquer outra vertical (azul/verde/amarelo/lilás) não tem essa permissão.

**Contraste mínimo:** WCAG AA — 4.5:1 para texto, 3:1 para texto grande. Na dúvida, Preto OSPA sobre Branco OSPA.

## Referência rápida por contexto

| Contexto | Cores a usar |
|---|---|
| UI genérica / institucional | Institucional + cinzas |
| Material de vertical específica (deck, proposta, página) | Institucional + cinzas — **sem cor de vertical** |
| Newsletter Cidades Responsivas | Institucional + cinzas |
| Redes sociais | Institucional + cinzas |
| Visualização de dados / mapas (genérico) | Paleta de mapas (escuro/médio/claro) |
| Gráfico que compara/rotula verticais | Cor de cada vertical, só dentro do gráfico |

Regra única: **fora de gráfico, é cinza.** Cor entra apenas quando o gráfico precisa diferenciar séries ou verticais.
