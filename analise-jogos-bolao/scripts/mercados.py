#!/usr/bin/env python3
"""
mercados.py — coleta âncoras de mercado para alimentar o analise.py.

Implementa as etapas 1-2 do fluxo da skill de forma reproduzível:
  - 1X2 limpo (sem overround) do Polymarket  -> --mkt-casa/--mkt-empate/--mkt-fora
  - Over/Under 2.5 de consenso das casas via The Odds API -> --mkt-over25

NÃO toca na engine (analise.py). Só busca números e monta o comando.

Uso:
  python scripts/mercados.py --casa "Uruguay" --fora "Saudi Arabia"
  python scripts/mercados.py --casa Uruguay --fora "Saudi Arabia" --bolao ospa --zebra-fora --run

Segredo:
  A chave da The Odds API é lida de ODDS_API_KEY (env). NUNCA é gravada em disco.
  Sem a chave, o script ainda traz o 1X2 do Polymarket e deixa o over2.5 a definir.

Fontes:
  - Polymarket Gamma API (público, sem auth): https://gamma-api.polymarket.com
  - The Odds API (precisa de chave): https://api.the-odds-api.com/v4
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PM_SEARCH = "https://gamma-api.polymarket.com/public-search"
ODDS_BASE = "https://api.the-odds-api.com/v4"

ESPN_SB = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"
ESPN_SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/summary"
ESPN_RANGE = "20260611-20260720"


def _get(url):
    # User-Agent de navegador: o WAF do Polymarket rejeita o default Python-urllib (403).
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ospa-skills mercados.py)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8")), dict(r.headers)


def _norm(s):
    return (s or "").lower()


def polymarket_1x2(casa, fora):
    """Retorna (p_casa, p_empate, p_fora) limpos do Polymarket, ou None."""
    q = urllib.parse.urlencode({"q": f"{casa} {fora}", "limit_per_type": 8})
    data, _ = _get(f"{PM_SEARCH}?{q}")
    events = data.get("events") or []
    ev = None
    for e in events:
        t = _norm(e.get("title"))
        if _norm(casa).split()[0] in t and _norm(fora).split()[0] in t and not e.get("closed", True):
            ev = e
            break
    if not ev:
        return None, None
    p = {"casa": None, "empate": None, "fora": None}
    for m in ev.get("markets") or []:
        qtext = _norm(m.get("question"))
        prices = m.get("outcomePrices")
        if isinstance(prices, str):
            prices = json.loads(prices)
        if not prices:
            continue
        yes = float(prices[0])  # outcomes = ["Yes","No"] -> P(evento) = Yes
        if "draw" in qtext or "empate" in qtext:
            p["empate"] = yes
        elif _norm(casa).split()[0] in qtext:
            p["casa"] = yes
        elif _norm(fora).split()[0] in qtext:
            p["fora"] = yes
    if None in p.values():
        return None, ev.get("title")
    s = p["casa"] + p["empate"] + p["fora"]
    return (p["casa"] / s, p["empate"] / s, p["fora"] / s), ev.get("title")


def oddsapi_over25(casa, fora, sport, regions):
    """Retorna P(over 2.5) limpo (média entre casas), ou None se sem chave/jogo."""
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        return None, "ODDS_API_KEY não definida no ambiente"
    q = urllib.parse.urlencode({
        "apiKey": key, "regions": regions, "markets": "totals", "oddsFormat": "decimal",
    })
    data, hdr = _get(f"{ODDS_BASE}/sports/{sport}/odds?{q}")
    rem = hdr.get("x-requests-remaining")
    ev = None
    for e in data:
        names = _norm(e.get("home_team")) + " " + _norm(e.get("away_team"))
        if _norm(casa).split()[0] in names and _norm(fora).split()[0] in names:
            ev = e
            break
    if not ev:
        return None, f"jogo não encontrado em {sport} (reqs restantes: {rem})"
    overs = []
    for bk in ev.get("bookmakers", []):
        for mk in bk.get("markets", []):
            if mk["key"] != "totals":
                continue
            o = {x["name"]: x for x in mk["outcomes"] if abs(x.get("point", 0) - 2.5) < 1e-6}
            if "Over" in o and "Under" in o:
                po, pu = 1 / o["Over"]["price"], 1 / o["Under"]["price"]
                overs.append(po / (po + pu))
    if not overs:
        return None, "sem linha de totals 2.5"
    return sum(overs) / len(overs), f"{len(overs)} casas (reqs restantes: {rem})"


def oddsapi_quota():
    """Quota da The Odds API via /v4/sports (GRÁTIS — não consome quota).
    Retorna {restante, usado, total} ou None se sem chave/erro."""
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        return None
    try:
        _, hdr = _get(f"{ODDS_BASE}/sports/?apiKey={key}")
        rem = int(hdr.get("x-requests-remaining"))
        used = int(hdr.get("x-requests-used"))
        return {"restante": rem, "usado": used, "total": rem + used}
    except Exception:
        return None


def oddsapi_evento(casa, fora, sport, regions):
    """UMA chamada (markets=h2h,totals) → {over25, over_info, casas_1x2, n_casas}.

    casas_1x2: lista de (p_casa, p_empate, p_fora) limpas (proporcional), uma por
    casa — usada para medir o desacordo entre casas (σ de incerteza). over25 é a
    média do over 2.5 limpo. Tudo None/[] se sem chave/jogo. Mais barato que duas
    chamadas separadas (h2h + totals) porque pega os dois mercados de uma vez.
    """
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        return {"over25": None, "over_info": "sem ODDS_API_KEY", "casas_1x2": [], "n_casas": 0}
    q = urllib.parse.urlencode({
        "apiKey": key, "regions": regions, "markets": "h2h,totals", "oddsFormat": "decimal",
    })
    data, hdr = _get(f"{ODDS_BASE}/sports/{sport}/odds?{q}")
    rem = hdr.get("x-requests-remaining")
    ev = None
    for e in data:
        names = _norm(e.get("home_team")) + " " + _norm(e.get("away_team"))
        if _norm(casa).split()[0] in names and _norm(fora).split()[0] in names:
            ev = e
            break
    if not ev:
        return {"over25": None, "over_info": f"jogo não encontrado (reqs {rem})",
                "casas_1x2": [], "n_casas": 0}
    home, away = ev.get("home_team"), ev.get("away_team")
    overs, casas_1x2 = [], []
    for bk in ev.get("bookmakers", []):
        for mk in bk.get("markets", []):
            if mk["key"] == "totals":
                o = {x["name"]: x for x in mk["outcomes"] if abs(x.get("point", 0) - 2.5) < 1e-6}
                if "Over" in o and "Under" in o:
                    po, pu = 1 / o["Over"]["price"], 1 / o["Under"]["price"]
                    overs.append(po / (po + pu))
            elif mk["key"] == "h2h":
                pr = {x["name"]: x["price"] for x in mk["outcomes"]}
                if home in pr and away in pr and "Draw" in pr:
                    inv = [1 / pr[home], 1 / pr["Draw"], 1 / pr[away]]
                    s = sum(inv)
                    casas_1x2.append(tuple(v / s for v in inv))  # (casa=home, empate, fora=away)
    return {
        "over25": (sum(overs) / len(overs)) if overs else None,
        "over_info": f"{len(overs)} casas over / {len(casas_1x2)} casas 1X2 (reqs {rem})",
        "casas_1x2": casas_1x2, "n_casas": len(casas_1x2),
    }


def _american_to_prob(american):
    """Converte odds americano (+220, -165) para probabilidade implícita (0-1)."""
    if american > 0:
        return 100 / (american + 100)
    return abs(american) / (abs(american) + 100)


def espn_evento(casa, fora):
    """Retorna odds 1X2 + over2.5 do ESPN/DraftKings para um jogo.

    API pública da ESPN — sem chave, sem custo, cobre 100% dos jogos da Copa.
    Retorna dict: {p_casa, p_empate, p_fora, over25, fonte, over_info, casas_1x2}
    ou None se não encontrar o jogo.
    """
    from analise import limpar_odds

    # 1. Buscar event_id pelo calendário ESPN
    data, _ = _get(f"{ESPN_SB}?dates={ESPN_RANGE}&limit=500")
    event_id = None
    for ev in data.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        cs = comp.get("competitors", [])
        if len(cs) < 2:
            continue
        home = next((c for c in cs if c.get("homeAway") == "home"), cs[0])
        away = next((c for c in cs if c.get("homeAway") == "away"), cs[1])
        hname = _norm((home.get("team") or {}).get("displayName", ""))
        aname = _norm((away.get("team") or {}).get("displayName", ""))
        if _norm(casa) == hname and _norm(fora) == aname:
            event_id = ev.get("id")
            break

    if not event_id:
        return None

    # 2. Buscar summary com odds
    s, _ = _get(f"{ESPN_SUMMARY}?event={event_id}")
    odds = s.get("odds") or []
    if not odds:
        return None

    o = odds[0]  # DraftKings principal
    hto = o.get("homeTeamOdds") or {}
    ato = o.get("awayTeamOdds") or {}
    draw = o.get("drawOdds") or {}

    ml_home = hto.get("moneyLine")
    ml_away = ato.get("moneyLine")
    ml_draw = draw.get("moneyLine")
    if None in (ml_home, ml_away, ml_draw):
        return None

    # 3. Converter American → decimal → Shin (remove overround)
    hp = _american_to_prob(ml_home)
    dp = _american_to_prob(ml_draw)
    ap = _american_to_prob(ml_away)
    p_casa, p_empate, p_fora = limpar_odds(1 / hp, 1 / dp, 1 / ap, "shin")

    # 4. Over/Under 2.5
    over25 = None
    over_info = ""
    if o.get("overOdds") is not None and o.get("underOdds") is not None and o.get("overUnder") == 2.5:
        op = _american_to_prob(o["overOdds"])
        up = _american_to_prob(o["underOdds"])
        over25 = op / (op + up)
        over_info = "ESPN/DraftKings"

    hname = (hto.get("team") or {}).get("displayName") or casa
    aname = (ato.get("team") or {}).get("displayName") or fora
    fonte = f"DraftKings (via ESPN) — {hname} x {aname}"

    return {
        "p_casa": p_casa,
        "p_empate": p_empate,
        "p_fora": p_fora,
        "over25": over25,
        "fonte": fonte,
        "over_info": over_info,
        "casas_1x2": [],
    }


def main():
    ap = argparse.ArgumentParser(description="Coleta âncoras de mercado (Polymarket 1X2 + over2.5)")
    ap.add_argument("--casa", required=True, help="time mandante / 1º citado")
    ap.add_argument("--fora", required=True, help="time visitante / 2º citado")
    ap.add_argument("--sport", default="soccer_fifa_world_cup", help="sport key da The Odds API")
    ap.add_argument("--regions", default="eu,uk", help="regiões de casas (The Odds API)")
    ap.add_argument("--bolao", default="ospa", help="passado adiante ao analise.py")
    ap.add_argument("--zebra-casa", action="store_true")
    ap.add_argument("--zebra-fora", action="store_true")
    ap.add_argument("--run", action="store_true", help="já executa o analise.py com as âncoras")
    args = ap.parse_args()

    p1x2, pm_title = polymarket_1x2(args.casa, args.fora)
    if not p1x2:
        print(f"[Polymarket] não consegui o 1X2 limpo (evento: {pm_title}).", file=sys.stderr)
        sys.exit(2)
    pc, pe, pf = p1x2
    print(f"[Polymarket] {pm_title}", file=sys.stderr)
    print(f"  1X2 limpo -> {args.casa} {pc:.3f} | empate {pe:.3f} | {args.fora} {pf:.3f}", file=sys.stderr)

    over, info = oddsapi_over25(args.casa, args.fora, args.sport, args.regions)
    if over is not None:
        print(f"[The Odds API] over/under 2.5 -> P(over)={over:.3f}  [{info}]", file=sys.stderr)
    else:
        print(f"[The Odds API] over2.5 indisponível: {info}", file=sys.stderr)

    flags = [
        "--mkt-casa", f"{pc:.3f}", "--mkt-empate", f"{pe:.3f}", "--mkt-fora", f"{pf:.3f}",
    ]
    if over is not None:
        flags += ["--mkt-over25", f"{over:.3f}"]
    flags += ["--bolao", args.bolao]
    if args.zebra_casa:
        flags.append("--zebra-casa")
    if args.zebra_fora:
        flags.append("--zebra-fora")

    analise = Path(__file__).with_name("analise.py")
    cmd = [sys.executable, str(analise)] + flags + ["--incerteza"]
    print("\n# comando pronto:", file=sys.stderr)
    print("python3 scripts/analise.py " + " ".join(flags) + " --incerteza")

    if args.run:
        print("", file=sys.stderr)
        subprocess.run(cmd)


if __name__ == "__main__":
    main()
