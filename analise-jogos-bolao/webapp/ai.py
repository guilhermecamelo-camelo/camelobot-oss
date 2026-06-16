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


TOPICOS = ["Quem leva", "Nível de gols", "Risco de zebra", "Cara do placar"]

_PROS_CONTRAS = {
    "type": "object",
    "properties": {
        "topicos": {"type": "array", "items": {
            "type": "object",
            "properties": {"topico": {"type": "string"},
                           "favor": {"type": "string"}, "contra": {"type": "string"}},
            "required": ["topico", "favor", "contra"], "additionalProperties": False}},
        "confianca": {"type": "string"},
    },
    "required": ["topicos", "confianca"], "additionalProperties": False,
}

_SINTESE = {
    "type": "object",
    "properties": {
        "topicos": {"type": "array", "items": {
            "type": "object",
            "properties": {"topico": {"type": "string"}, "veredito": {"type": "string"},
                           "divergem": {"type": "boolean"}},
            "required": ["topico", "veredito", "divergem"], "additionalProperties": False}},
        "ranking": {"type": "object", "properties": {
            "ospa": {"type": "array", "items": {
                "type": "object",
                "properties": {"placar": {"type": "string"}, "rotulo": {"type": "string"},
                               "porque": {"type": "string"}},
                "required": ["placar", "rotulo", "porque"], "additionalProperties": False}},
            "ifood": {"type": "array", "items": {
                "type": "object",
                "properties": {"placar": {"type": "string"}, "rotulo": {"type": "string"},
                               "porque": {"type": "string"}},
                "required": ["placar", "rotulo", "porque"], "additionalProperties": False}},
        }, "required": ["ospa", "ifood"], "additionalProperties": False},
    },
    "required": ["topicos", "ranking"], "additionalProperties": False,
}


def _structured(system, user, schema, max_tokens=700):
    """Chamada Haiku com structured output. Retorna dict ou None (sem chave/erro/refusal)."""
    client = _client()
    if client is None:
        return None
    try:
        resp = client.messages.create(
            model=MODEL, max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"format": {"type": "json_schema", "schema": schema}},
        )
        if resp.stop_reason == "refusal":
            return None
        raw = next((b.text for b in resp.content if b.type == "text"), None)
        return json.loads(raw) if raw else None
    except Exception:
        return None


def persona_estatistica(numeros: dict) -> dict:
    """Leitura da ESTATÍSTICA — só os números, COM humildade metodológica."""
    sys = (
        "Você é a persona ESTATÍSTICA de uma análise de bolão. Use SOMENTE os números "
        "do JSON (1X2, xG do mercado e da forma, over/BTTS, edge, EV e intervalos). "
        f"Para cada um destes tópicos, dê 1 ponto a FAVOR e 1 CONTRA/risco: {TOPICOS}. "
        "HUMILDADE OBRIGATÓRIA: o modelo é calibrado ao mercado, então NÃO afirme bater "
        "o mercado no 1X2; trate BTTS e placar exato como BAIXA confiança (o backtest "
        "mostrou o modelo pior que a base-rate no BTTS); trate 'edge' e a divergência do "
        "xG da forma com CETICISMO (provável erro de especificação, não valor garantido); "
        "lembre que os intervalos subestimam a incerteza de modelo. No campo 'confianca', "
        "resuma em 1 frase onde confiar e onde não. PT-BR, direto, sem inventar números."
    )
    out = _structured(sys, json.dumps(numeros, ensure_ascii=False), _PROS_CONTRAS)
    return out or _fallback_estatistica(numeros)


def persona_comentarista(ctx: dict) -> dict:
    """Leitura do COMENTARISTA — só forma/H2H/escalação do ESPN."""
    sys = (
        "Você é a persona COMENTARISTA de futebol. Use SOMENTE os dados do JSON "
        "(forma recente, confronto direto, escalação do último jogo, médias de gols). "
        f"Para cada tópico, dê 1 ponto a FAVOR e 1 CONTRA/risco: {TOPICOS}. Trate a "
        "escalação como 'do último jogo' (provável). Não invente lesões/jogadores. No "
        "'confianca', diga em 1 frase o quão informativa é a amostra (poucos jogos, "
        "amistosos). PT-BR, direto."
    )
    out = _structured(sys, json.dumps(ctx, ensure_ascii=False), _PROS_CONTRAS)
    return out or _fallback_comentarista(ctx)


def sintese(estat: dict, coment: dict, candidatos: dict) -> dict:
    """Reconcilia as duas personas e ranqueia 2-3 placares POR BOLÃO (def→agg)."""
    sys = (
        "Você é o SINTETIZADOR. Recebe a leitura ESTATÍSTICA, a do COMENTARISTA e os "
        "placares CANDIDATOS por bolão (com EV e intervalo). Para cada tópico, escreva um "
        "'veredito' de 1 frase e marque 'divergem'=true se as duas leituras discordam. "
        "Depois, em 'ranking', escolha 2-3 placares POR BOLÃO (ospa e ifood) APENAS da "
        "lista de candidatos daquele bolão — não invente placares. Ordene de DEFENSIVO "
        "(maior EV/robusto) a AGRESSIVO (mais variância/teto), com 'rotulo' "
        "(defensivo|valor|agressivo) e 'porque' de 1 frase citando a concordância ou a "
        "divergência. Respeite a humildade da estatística (rebaixe BTTS/placar exato). PT-BR."
    )
    payload = {"estatistica": estat, "comentarista": coment, "candidatos": candidatos}
    out = _structured(sys, json.dumps(payload, ensure_ascii=False), _SINTESE, max_tokens=800)
    return out or _fallback_sintese(candidatos)


def _topicos_simples(itens):
    return [{"topico": t, "favor": itens.get(t, ("—", "—"))[0],
             "contra": itens.get(t, ("—", "—"))[1]} for t in TOPICOS]


def _fallback_estatistica(n: dict) -> dict:
    c = n.get("c1x2", {})
    fav = max(("casa", c.get("casa", 0)), ("empate", c.get("empate", 0)),
              ("fora", c.get("fora", 0)), key=lambda x: x[1])
    return {"topicos": _topicos_simples({
        "Quem leva": (f"Favorito por 1X2: {fav[0]} ({fav[1]*100:.0f}%).", "Calibrado ao mercado; sem edge no 1X2."),
        "Nível de gols": (f"Over 2.5 ~{n.get('mercados',{}).get('over25',0)*100:.0f}%.", "BTTS é baixa confiança (modelo fraco)."),
        "Risco de zebra": (f"Azarão com {min(c.values()) * 100:.0f}% se houver.", "Variância alta; placar exato pouco confiável."),
        "Cara do placar": ("xG indicam o nível.", "Placar exato é a parte menos confiável do modelo."),
    }), "confianca": "Confie no 1X2/over (ancorados); desconfie de BTTS e placar exato."}


def _fallback_comentarista(ctx: dict) -> dict:
    def f(b): return "".join(g.get("resultado") or "·" for g in (b or {}).get("forma", [])[:5]) or "—"
    fc, ff = f(ctx["blocos"]["casa"]), f(ctx["blocos"]["fora"])
    return {"topicos": _topicos_simples({
        "Quem leva": (f"Forma: {ctx['casa']} {fc} vs {ctx['fora']} {ff}.", "Amostra de poucos jogos."),
        "Nível de gols": ("Médias recentes indicam o ritmo.", "Adversários de força variada."),
        "Risco de zebra": ("Momento pode favorecer surpresa.", "Sem dado de lesões/desfalques."),
        "Cara do placar": ("Escalação do último jogo como referência.", "Pode mudar no dia."),
    }), "confianca": "Poucos jogos e amistosos — leitura qualitativa."}


def _fallback_sintese(candidatos: dict) -> dict:
    def rk(lst):
        rot = ["defensivo", "valor", "agressivo"]
        return [{"placar": p["placar"], "rotulo": rot[min(i, 2)], "porque": f"EV {p.get('ev','?')}."}
                for i, p in enumerate((lst or [])[:3])]
    return {"topicos": [{"topico": t, "veredito": "—", "divergem": False} for t in TOPICOS],
            "ranking": {"ospa": rk(candidatos.get("ospa")), "ifood": rk(candidatos.get("ifood"))}}


def personas_ia(numeros, ctx):
    """Caminho COM IA: 3 chamadas Haiku (cada uma com fallback template se faltar chave)."""
    est = persona_estatistica(numeros) if numeros else None
    com = persona_comentarista(ctx)
    cand = (numeros or {}).get("candidatos", {"ospa": [], "ifood": []})
    return est, com, sintese(est or {}, com, cand)


def personas_offline(numeros, ctx):
    """Caminho SEM IA: análises determinísticas (templates), nenhuma chamada Haiku."""
    est = _fallback_estatistica(numeros) if numeros else None
    com = _fallback_comentarista(ctx)
    cand = (numeros or {}).get("candidatos", {"ospa": [], "ifood": []})
    return est, com, _fallback_sintese(cand)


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
