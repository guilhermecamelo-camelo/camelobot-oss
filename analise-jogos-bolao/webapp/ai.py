"""Camada de IA (Haiku) — fina e aditiva. A matemática NUNCA passa por aqui.

Duas funções:
  - parse_query(text): linguagem natural -> {casa, fora, bolao, estrategia}
  - explain(resultado, estrategia): números -> 'tip' em prosa (1-3 frases)

Fallback obrigatório: sem ANTHROPIC_API_KEY (ou em erro/refusal) ambas degradam
graciosamente — parse_query devolve None (o front cai no formulário) e explain
devolve um texto de template. O LLM é opcional, não dependência dura.

SDK: anthropic. Modelo: claude-haiku-4-5 (Haiku 4.5 não suporta o parâmetro
'effort', então não o enviamos). Structured output via output_config.format.
"""
import json
import os

MODEL = "claude-haiku-4-5"
# Trava de custo: este app só pode usar Haiku. Se alguém trocar o modelo por um
# mais caro, o import falha alto e cedo em vez de gerar custo silencioso.
assert MODEL.startswith("claude-haiku"), f"Só Haiku é permitido neste app (MODEL={MODEL})"

_PARSE_SCHEMA = {
    "type": "object",
    "properties": {
        "casa": {"type": "string", "description": "time mandante / 1º citado, em inglês se possível"},
        "fora": {"type": "string", "description": "time visitante / 2º citado, em inglês se possível"},
        "bolao": {"type": "string", "enum": ["ospa", "ifood"]},
        "estrategia": {"type": "string", "enum": ["lider", "atras", "neutro"],
                        "description": "lider=jogar baixa variância; atras=buscar variância/zebra; neutro=padrão"},
    },
    "required": ["casa", "fora", "bolao", "estrategia"],
    "additionalProperties": False,
}


def _client():
    """Retorna um client Anthropic, ou None se não houver chave."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    return anthropic.Anthropic()


def parse_query(text: str):
    """Extrai {casa, fora, bolao, estrategia} de um pedido em PT. None se indisponível."""
    client = _client()
    if client is None:
        return None
    try:
        resp = client.messages.create(
            model=MODEL,
            max_tokens=400,
            system=(
                "Você extrai parâmetros de pedidos de palpite de bolão de futebol. "
                "Identifique os dois times do confronto (devolva nomes em inglês quando "
                "reconhecer a seleção, ex.: 'Uruguai'->'Uruguay', 'Arábia Saudita'->'Saudi Arabia'). "
                "bolao: 'ospa' por padrão, 'ifood' só se citado. estrategia: 'atras' se o "
                "usuário diz que está perdendo/atrás/precisa de variância; 'lider' se está "
                "liderando; senão 'neutro'."
            ),
            messages=[{"role": "user", "content": text}],
            output_config={"format": {"type": "json_schema", "schema": _PARSE_SCHEMA}},
        )
        if resp.stop_reason == "refusal":
            return None
        raw = next((b.text for b in resp.content if b.type == "text"), None)
        if not raw:
            return None
        data = json.loads(raw)
        if not data.get("casa") or not data.get("fora"):
            return None
        return data
    except Exception:
        return None


def _template_tip(resultado: dict, estrategia: str) -> str:
    """Tip de fallback (sem LLM) montado por template a partir dos números."""
    casa = resultado["casa"]
    fora = resultado["fora"]
    ospa = resultado["ospa"][0] if resultado.get("ospa") else None
    ifood = resultado["ifood"][0] if resultado.get("ifood") else None
    p = resultado["mercados"]
    partes = []
    if ospa:
        partes.append(f"No bolão OSPA, o maior EV é {ospa['placar']} (EV {ospa['ev']:.1f}).")
    if ifood:
        partes.append(f"No iFood, {ifood['placar']} (EV {ifood['ev']:.1f}).")
    partes.append(
        f"1X2: {casa} {p['casa']*100:.0f}% / empate {p['empate']*100:.0f}% / {fora} {p['fora']*100:.0f}%."
    )
    if estrategia == "atras":
        partes.append("Como você está atrás, considere cravar uma zebra exata: paga mais e descola do pelotão.")
    elif estrategia == "lider":
        partes.append("Liderando, jogue baixa variância: vá no placar de maior EV.")
    return " ".join(partes)


_COMENTARIO_SCHEMA = {
    "type": "object",
    "properties": {
        "topicos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topico": {"type": "string", "description": "rótulo de 1-3 palavras"},
                    "texto": {"type": "string", "description": "1-2 frases diretas"},
                },
                "required": ["topico", "texto"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["topicos"],
    "additionalProperties": False,
}


def _template_comentario(ctx: dict) -> list:
    """Comentário de fallback (sem LLM) em tópicos, montado a partir do contexto."""
    casa, fora = ctx["casa"], ctx["fora"]
    def forma_str(b):
        f = (b or {}).get("forma") or []
        return "".join(g.get("resultado") or "·" for g in f[:5]) or "—"
    tops = [{"topico": "Forma",
             "texto": f"{casa}: {forma_str(ctx['blocos']['casa'])} · {fora}: {forma_str(ctx['blocos']['fora'])} (mais recente à esquerda)."}]
    for lado, nome in (("casa", casa), ("fora", fora)):
        ec = (ctx["blocos"][lado] or {}).get("escalacao")
        if ec and ec.get("formacao"):
            tops.append({"topico": f"Escalação {nome}",
                         "texto": f"{ec['formacao']} no último jogo{(' vs ' + ec['vs']) if ec.get('vs') else ''}."})
    if ctx.get("h2h"):
        tops.append({"topico": "Confronto", "texto": f"{len(ctx['h2h'])} jogo(s) direto(s) no histórico recente."})
    return tops


def comentar(ctx: dict) -> list:
    """Comentário pré-jogo em TÓPICOS (estilo comentarista). Fallback: template."""
    client = _client()
    if client is None:
        return _template_comentario(ctx)
    try:
        resp = client.messages.create(
            model=MODEL,
            max_tokens=600,
            system=(
                "Você é um comentarista de futebol. Faça a prévia do jogo em 4 a 5 "
                "TÓPICOS curtos e escaneáveis (PT-BR), cada um com 'topico' (rótulo de "
                "1-3 palavras, ex.: Momento, Escalação provável, Confronto, Veredito) e "
                "'texto' (1-2 frases diretas). Use SOMENTE os dados fornecidos: forma "
                "recente, H2H, escalação do ÚLTIMO jogo e grupo. Trate a escalação como "
                "'a do último jogo' (provável, não confirmada). NÃO invente lesões, "
                "jogadores, datas ou números fora do JSON. Direto, sem floreio."
            ),
            messages=[{"role": "user", "content": json.dumps(ctx, ensure_ascii=False)}],
            output_config={"format": {"type": "json_schema", "schema": _COMENTARIO_SCHEMA}},
        )
        if resp.stop_reason == "refusal":
            return _template_comentario(ctx)
        raw = next((b.text for b in resp.content if b.type == "text"), None)
        if not raw:
            return _template_comentario(ctx)
        tops = (json.loads(raw) or {}).get("topicos") or []
        return tops if tops else _template_comentario(ctx)
    except Exception:
        return _template_comentario(ctx)


def explain(resultado: dict, estrategia: str) -> str:
    """Gera o tip em prosa. Fallback para template se LLM indisponível."""
    client = _client()
    if client is None:
        return _template_tip(resultado, estrategia)
    try:
        resp = client.messages.create(
            model=MODEL,
            max_tokens=300,
            system=(
                "Você é um analista de bolão. O usuário JÁ escolheu um bolão "
                "(campo 'bolao' no JSON). Em 1-2 frases curtas e diretas (PT-BR), "
                "recomende o palpite SÓ para o bolão escolhido (use o topo de "
                "resultado[bolao]). Cite o outro bolão no máximo de relance, no fim, "
                "se for útil. Aplique a estratégia: quem lidera joga baixa variância "
                "(placar de favorito de maior EV); quem está atrás busca variância "
                "(cravar zebra paga mais). Não repita 'No OSPA… No iFood…' lado a lado "
                "— o layout já separa os dois. Não invente números; use só os fornecidos."
            ),
            messages=[{
                "role": "user",
                "content": f"Estratégia do usuário: {estrategia}\nDados (JSON):\n{json.dumps(resultado, ensure_ascii=False)}",
            }],
        )
        if resp.stop_reason == "refusal":
            return _template_tip(resultado, estrategia)
        txt = next((b.text for b in resp.content if b.type == "text"), None)
        return txt.strip() if txt else _template_tip(resultado, estrategia)
    except Exception:
        return _template_tip(resultado, estrategia)
