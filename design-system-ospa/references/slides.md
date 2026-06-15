# Formato: Slides / PPTX

A execução de apresentações em PowerPoint pertence à skill **`ospa-pptx`** (dimensões, layouts, geração via `python-pptx`, templates). **Delegue a ela** quando o material for um `.pptx`. Esta página fornece os princípios visuais que valem para qualquer slide — úteis também enquanto os templates de `ospa-pptx` estão em construção.

## Fluxo

1. Identifique o tipo de deck: comercial, institucional, de projeto, ou de uma vertical específica.
2. O deck é **neutro** (Preto + cinzas), seja qual for a vertical. Cor de vertical só aparece se houver um gráfico que diferencia verticais (ver `references/cores.md` e `dados-redes.md`).
3. Acione a skill `ospa-pptx` para os templates e a geração programática.
4. Para o copy dos slides, acione a skill `revisor-ospa`.

## Princípios visuais do slide OSPA

- **Um slide = uma ideia.** Densidade mínima, tipografia grande, pouco texto. O texto longo mora no documento de apoio, não na tela.
- **Tipografia:** Manrope (Light/Medium) no geral; IBM Plex Serif Light em subtítulos/headers de seção. Título de dois pesos como assinatura.
- **Capa:** título de dois pesos + kicker; fundo neutro ou Preto OSPA (com texto Branco).
- **Divisores de seção:** fundo Preto OSPA, texto em Branco — marcam a virada entre blocos.
- **Slides de conteúdo:** fundo claro, hierarquia por peso e espaço. Sem bullets nativos — prefira blocos, pares, ou prosa curta.
- **Cor:** neutros (Preto + cinzas) em todo o deck. Cor de vertical só dentro de gráficos que diferenciam verticais — nunca em capa, faixa ou texto.
- **Logo:** versão positiva sobre claro, negativa sobre escuro; respeitar área de respiro; nunca colorido.
- **Imagens:** proporção consistente, full-bleed quando fizerem o trabalho; placeholder em cinza claro.

## Checklist (gerar ou auditar)

- [ ] Template/abordagem da skill `ospa-pptx` em uso
- [ ] Manrope + IBM Plex Serif; serif restrita a subtítulo/header
- [ ] Capa e divisores no padrão (dois pesos; divisor escuro)
- [ ] Um slide, uma ideia — densidade baixa, sem bullets nativos
- [ ] Deck 100% neutro; cor de vertical só em gráfico; logo correto e com respiro
- [ ] Contraste AA; cores de dados só dentro de gráficos
