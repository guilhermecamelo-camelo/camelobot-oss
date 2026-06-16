"""Camada 'comentarista' — coleta contexto qualitativo do jogo via ESPN.

Tudo dado estruturado e gratuito da ESPN (sem chave, sem web search):
  - forma recente (últimos jogos) de cada seleção
  - confronto direto (H2H)
  - provável escalação = escalação do ÚLTIMO jogo de cada seleção (proxy real;
    o summary de um jogo encerrado traz formação + 11 titulares)
  - grupo/classificação (quando disponível)

Não inventa nada: campos ausentes degradam para None/lista vazia.
"""
import json
import urllib.request

from analise import xg_de_forma
from webapp import cache

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world"
_UA = {"User-Agent": "Mozilla/5.0 (ospa-skills webapp)"}
_TTL = 21600  # 6h — forma/H2H/escalação de jogo passado mudam pouco


def _get(url):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def _summary(event_id):
    key = f"espn:summary:{event_id}"
    c = cache.get(key, _TTL)
    if c is not None:
        return c
    d = _get(f"{ESPN}/summary?event={event_id}")
    cache.put(key, d)
    return d


def _forma(events):
    out = []
    for g in (events or [])[:5]:
        out.append({
            "adversario": (g.get("opponent") or {}).get("displayName"),
            "mando": "casa" if g.get("atVs") == "vs" else "fora",
            "placar": g.get("score"),
            "resultado": g.get("gameResult"),   # W / L / D
            "data": (g.get("gameDate") or "")[:10],
            "competicao": g.get("leagueName") or g.get("competitionName"),
        })
    return out


def _escalacao_ultimo(team_id, last_event_id):
    """Formação + XI titular que o time usou no último jogo encerrado."""
    if not last_event_id:
        return None
    try:
        d = _summary(last_event_id)
    except Exception:
        return None
    for r in d.get("rosters") or []:
        if str(r.get("team", {}).get("id")) == str(team_id):
            ath = r.get("roster") or []
            titulares = []
            for a in ath:
                if not a.get("starter"):
                    continue
                pos = a.get("position")
                titulares.append({
                    "nome": (a.get("athlete") or {}).get("displayName"),
                    "pos": pos.get("abbreviation") if isinstance(pos, dict) else None,
                })
            if not titulares:
                return None
            vs = next((rr.get("team", {}).get("displayName")
                       for rr in (d.get("rosters") or [])
                       if str(rr.get("team", {}).get("id")) != str(team_id)), None)
            return {"formacao": r.get("formation"), "titulares": titulares, "vs": vs}
    return None


def _h2h(summary):
    """Últimos confrontos diretos (do ponto de vista do primeiro time da lista)."""
    blocos = summary.get("headToHeadGames") or []
    if not blocos:
        return []
    out = []
    for g in (blocos[0].get("events") or [])[:6]:
        out.append({
            "adversario": (g.get("opponent") or {}).get("displayName"),
            "placar": g.get("score"),
            "resultado": g.get("gameResult"),
            "data": (g.get("gameDate") or "")[:10],
            "competicao": g.get("leagueName") or g.get("competitionName"),
        })
    return out


def _grupo(summary):
    """Classificação do grupo (best-effort; None se o formato não bater)."""
    try:
        groups = (summary.get("standings") or {}).get("groups") or []
        if not groups:
            return None
        g = groups[0]
        nome = (g.get("header") or g.get("standings", {}).get("header") or "")
        entries = (g.get("standings") or {}).get("entries") or []
        tabela = []
        for e in entries:
            stats = {s.get("name"): s.get("displayValue") for s in (e.get("stats") or []) if isinstance(s, dict)}
            tabela.append({
                "time": (e.get("team") or {}).get("displayName"),
                "pts": stats.get("points") or stats.get("total"),
                "pos": stats.get("rank"),
            })
        return {"nome": nome, "tabela": tabela} if tabela else None
    except Exception:
        return None


def _medias_gols(team_id, events):
    """Médias de gols pró/contra do time nos últimos jogos (p/ xG da forma)."""
    gf = ga = n = 0
    for g in events or []:
        try:
            hs, as_ = int(g.get("homeTeamScore")), int(g.get("awayTeamScore"))
        except (TypeError, ValueError):
            continue
        if str(g.get("homeTeamId")) == str(team_id):
            gf += hs; ga += as_
        elif str(g.get("awayTeamId")) == str(team_id):
            gf += as_; ga += hs
        else:
            continue
        n += 1
    if n == 0:
        return None
    return {"gf": gf / n, "ga": ga / n, "n": n}


def coletar_contexto(event_id):
    """Monta o dict de contexto para um jogo (event_id da ESPN)."""
    s = _summary(event_id)
    comp = s["header"]["competitions"][0]
    casa = fora = None
    for c in comp.get("competitors", []):
        info = {"nome": (c.get("team") or {}).get("displayName"),
                "id": c.get("id") or (c.get("team") or {}).get("id")}
        if c.get("homeAway") == "home":
            casa = info
        else:
            fora = info

    lfg = {str(t["team"].get("id")): t for t in (s.get("lastFiveGames") or [])}

    def eventos(team):
        t = lfg.get(str(team["id"])) if team else None
        return (t or {}).get("events", []) if t else []

    def bloco(team):
        events = eventos(team)
        last_id = events[0].get("id") if events else None
        return {
            "forma": _forma(events),
            "medias": _medias_gols(team["id"], events) if team else None,
            "escalacao": _escalacao_ultimo(team["id"], last_id) if team else None,
        }

    bc, bf = bloco(casa), bloco(fora)

    # xG data-driven da forma recente (independente do mercado; pode divergir)
    xg_forma = None
    mc, mf = bc.get("medias"), bf.get("medias")
    if mc and mf:
        xc, xf = xg_de_forma(mc["gf"], mc["ga"], mf["gf"], mf["ga"])
        xg_forma = {"casa": round(xc, 3), "fora": round(xf, 3)}

    return {
        "casa": casa["nome"] if casa else "?",
        "fora": fora["nome"] if fora else "?",
        "blocos": {"casa": bc, "fora": bf},
        "h2h": _h2h(s),
        "grupo": _grupo(s),
        "xg_forma": xg_forma,
    }
