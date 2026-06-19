"""Web app (FastAPI) — envelopa a engine de palpites de bolão.

NÃO altera a matemática: importa as funções puras de scripts/ e as orquestra.
Mercado real via Polymarket (1X2 limpo) + The Odds API (over/under 2.5), com
cache. Camada Haiku (ai.py) é opcional. Auth por senha compartilhada.

Rodar local:  uvicorn webapp.app:app --reload   (cwd = raiz da skill)
Deploy:       uvicorn webapp.app:app --host 0.0.0.0 --port $PORT
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# Carrega ~/ospa-skills/analise-jogos-bolao/.env automaticamente (se existir).
# Silencioso quando o arquivo não existe; em produção (Render) os secrets vêm
# do ambiente e este load é um no-op.
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Importa a engine sem mexer nela: scripts/ no sys.path.
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from analise import (  # noqa: E402
    REGRAS, calibrar_xg, limpar_odds, matriz_dc, melhor_palpite, mercados,
    ev_com_incerteza, sigma_xg_de_casas, cov_xg_de_casas,
)
from mercados import espn_evento, oddsapi_evento, oddsapi_quota  # noqa: E402

from webapp import ai, cache, comentarista  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
APP_PASSWORD = os.environ.get("APP_PASSWORD")  # se None, sem gate (uso local)
CACHE_TTL = float(os.environ.get("MARKET_CACHE_TTL", "900"))  # 15 min
RHO = -0.13
RHO_SD = 0.06  # incerteza de modelo na correlação (reflete a faixa -0.13…-0.25)

app = FastAPI(title="Análise de Jogos — Bolão")


def _check_auth(x_app_password: str | None):
    if APP_PASSWORD and x_app_password != APP_PASSWORD:
        raise HTTPException(status_code=401, detail="senha incorreta")


class PredictReq(BaseModel):
    query: str | None = None          # linguagem natural (Haiku) — opcional
    casa: str | None = None
    fora: str | None = None
    bolao: str = "ospa"
    estrategia: str = "neutro"
    # fallback manual (sem mercado): odds decimais
    odd_casa: float | None = None
    odd_empate: float | None = None
    odd_fora: float | None = None
    over25: float | None = None


def _fetch_market(casa: str, fora: str):
    """1X2 + over2.5. Fonte principal: ESPN/DraftKings (cobre 100% da Copa).
    Suplemento: Odds API para over25 + consenso entre casas (se houver chave).
    Usa cache. Retorna dict ou None."""
    key = f"mkt:{casa.lower()}|{fora.lower()}"
    cached = cache.get(key, CACHE_TTL)
    if cached is not None:
        return cached
    out = espn_evento(casa, fora)
    if not out:
        return None
    ev = oddsapi_evento(casa, fora, "soccer_fifa_world_cup", "eu,uk")
    if ev["over25"] is not None:
        out["over25"] = ev["over25"]
        out["over_info"] = ev["over_info"]
    if ev["casas_1x2"]:
        out["casas_1x2"] = ev["casas_1x2"]
    cache.put(key, out)
    return out


def _rank(rows_iter):
    return [{"placar": f"{i}x{j}", "ev": round(ev, 2)} for (i, j), ev in rows_iter]


def _run(casa, fora, bolao, estrategia, p_casa, p_empate, p_fora, over25, fonte,
         casas_1x2=None):
    # normaliza 1X2 (Polymarket já vem ~normalizado; idempotente)
    s = p_casa + p_empate + p_fora
    p_casa, p_empate, p_fora = p_casa / s, p_empate / s, p_fora / s

    xg_casa, xg_fora = calibrar_xg(p_casa, p_empate, p_fora, over25, RHO)
    M = matriz_dc(xg_casa, xg_fora, RHO)
    mk = mercados(M)

    # zebra = vitória do azarão (menor prob no 1X2)
    if p_casa >= p_fora:
        zebra_fn = lambda r: r[1] > r[0]   # azarão é o visitante
    else:
        zebra_fn = lambda r: r[0] > r[1]   # azarão é o mandante

    top_placares = sorted(((i, j, float(M[i, j])) for i in range(6) for j in range(6)),
                          key=lambda x: -x[2])[:5]

    rankings = {b: _rank(melhor_palpite(M, REGRAS[b], zebra_fn)[:5]) for b in REGRAS}

    # incerteza data-driven (σ + covariância do desacordo entre casas) + incerteza de
    # MODELO (rho_sd). Fallback: σ=0.20, cov diagonal. lognormal = positividade/assimetria.
    sigma = sigma_xg_de_casas(casas_1x2 or [], over25) or 0.20
    cov_res = cov_xg_de_casas(casas_1x2 or [], over25)
    cov = cov_res[1] if cov_res else None
    inc = ev_com_incerteza(REGRAS[bolao], xg_casa, xg_fora, RHO, zebra_fn,
                           erro=sigma, cov=cov, lognormal=True, rho_sd=RHO_SD)[:5]
    intervalos = {f"{i}x{j}": {"ev": round(m, 2), "p5": round(p5, 2), "p95": round(p95, 2)}
                  for (i, j), m, p5, p95 in inc}

    erro_max = max(abs(mk["casa"] - p_casa), abs(mk["empate"] - p_empate), abs(mk["fora"] - p_fora))

    resultado = {
        "casa": casa, "fora": fora, "bolao": bolao,
        "xg": {"casa": round(xg_casa, 3), "fora": round(xg_fora, 3)},
        "mercados": {k: round(float(v), 4) for k, v in mk.items()},
        "top_placares": [{"placar": f"{i}x{j}", "prob": round(p, 4)} for i, j, p in top_placares],
        "ospa": rankings["ospa"],
        "ifood": rankings["ifood"],
        "intervalos": intervalos,
        "fonte": fonte,
        "over25_usado": round(over25, 3) if over25 is not None else None,
        "erro_ajuste_pp": round(erro_max * 100, 2),
        "sigma_xg": round(sigma, 3),
        "incerteza_fonte": (f"{len(casas_1x2)} casas" if casas_1x2 else "default 0.20"),
    }
    resultado["tip"] = ai.explain(resultado, estrategia)
    return resultado


def _numeros(casa, fora):
    """Bloco numérico (mercado + engine) para as personas. None se sem mercado."""
    mkt = _fetch_market(casa, fora)
    if mkt is None:
        return None
    p_casa, p_empate, p_fora = mkt["p_casa"], mkt["p_empate"], mkt["p_fora"]
    s = p_casa + p_empate + p_fora
    p_casa, p_empate, p_fora = p_casa / s, p_empate / s, p_fora / s
    over25 = mkt["over25"]
    casas = mkt.get("casas_1x2") or []

    xg_casa, xg_fora = calibrar_xg(p_casa, p_empate, p_fora, over25, RHO)
    M = matriz_dc(xg_casa, xg_fora, RHO)
    mk = mercados(M)
    zebra_fn = (lambda r: r[1] > r[0]) if p_casa >= p_fora else (lambda r: r[0] > r[1])
    sigma = sigma_xg_de_casas(casas, over25) or 0.20
    cov_res = cov_xg_de_casas(casas, over25)
    cov = cov_res[1] if cov_res else None

    candidatos = {}
    for b in REGRAS:
        inc = ev_com_incerteza(REGRAS[b], xg_casa, xg_fora, RHO, zebra_fn,
                               erro=sigma, cov=cov, lognormal=True, rho_sd=RHO_SD)
        ivmap = {(i, j): (round(m, 2), round(p5, 2), round(p95, 2)) for (i, j), m, p5, p95 in inc}
        rows = melhor_palpite(M, REGRAS[b], zebra_fn)[:5]
        candidatos[b] = []
        for (i, j), ev in rows:
            iv = ivmap.get((i, j), (round(ev, 2), None, None))
            candidatos[b].append({"placar": f"{i}x{j}", "ev": round(ev, 2),
                                  "p5": iv[1], "p95": iv[2]})

    erro_max = max(abs(mk["casa"] - p_casa), abs(mk["empate"] - p_empate), abs(mk["fora"] - p_fora))
    return {
        "casa": casa, "fora": fora,
        "c1x2": {"casa": round(p_casa, 3), "empate": round(p_empate, 3), "fora": round(p_fora, 3)},
        "xg": {"casa": round(xg_casa, 3), "fora": round(xg_fora, 3)},
        "mercados": {k: round(float(v), 4) for k, v in mk.items()},
        "candidatos": candidatos,
        "sigma_xg": round(sigma, 3), "incerteza_fonte": (f"{len(casas)} casas" if casas else "default 0.20"),
        "erro_ajuste_pp": round(erro_max * 100, 2),
        "fonte": mkt["fonte"],
        "confianca_baixa": ["BTTS", "placar exato"],
    }


@app.post("/api/predict")
def predict(req: PredictReq, x_app_password: str | None = Header(default=None)):
    _check_auth(x_app_password)

    casa, fora, bolao, estrategia = req.casa, req.fora, req.bolao, req.estrategia

    if req.query:
        parsed = ai.parse_query(req.query)
        if parsed:
            casa, fora = parsed["casa"], parsed["fora"]
            bolao, estrategia = parsed["bolao"], parsed["estrategia"]
        elif not (casa and fora):
            raise HTTPException(status_code=422,
                                detail="Não entendi o pedido. Informe os times (casa/fora) ou tente reformular.")

    if not (casa and fora):
        raise HTTPException(status_code=422, detail="Informe os dois times.")
    if bolao not in REGRAS:
        raise HTTPException(status_code=422, detail=f"bolão inválido: {bolao}")

    # caminho manual (odds digitadas) tem prioridade se fornecido
    casas_1x2 = []
    if req.odd_casa and req.odd_empate and req.odd_fora:
        p_casa, p_empate, p_fora = limpar_odds(req.odd_casa, req.odd_empate, req.odd_fora, "shin")
        fonte = f"odds manuais {req.odd_casa}/{req.odd_empate}/{req.odd_fora} (shin)"
        over25 = req.over25
    else:
        mkt = _fetch_market(casa, fora)
        if mkt is None:
            raise HTTPException(
                status_code=404,
                detail=f"Jogo não encontrado no calendário ESPN para {casa} x {fora}. "
                       "Informe odds manuais (odd_casa/odd_empate/odd_fora).")
        p_casa, p_empate, p_fora = mkt["p_casa"], mkt["p_empate"], mkt["p_fora"]
        over25 = req.over25 if req.over25 is not None else mkt["over25"]
        casas_1x2 = mkt.get("casas_1x2") or []
        fonte = mkt["fonte"] + (f"; over2.5 {mkt['over_info']}" if mkt["over25"] is not None else "")

    return _run(casa, fora, bolao, estrategia, p_casa, p_empate, p_fora, over25, fonte, casas_1x2)


# ── Calendário da Copa (ESPN, sem chave) ──────────────────────────────────
ESPN_SB = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"
ESPN_RANGE = "20260611-20260720"  # grupos + início do mata-mata; KO entra conforme o chaveamento
BRT = timezone(timedelta(hours=-3))
_STATE = {"pre": "agendado", "in": "ao vivo", "post": "encerrado"}


def _espn_schedule():
    """Lista os jogos da Copa (cache 1h). Retorna lista de dicts ordenada por data/hora."""
    cached = cache.get("espn:schedule", 3600)
    if cached is not None:
        return cached
    url = f"{ESPN_SB}?dates={ESPN_RANGE}&limit=500"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ospa-skills webapp)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    jogos = []
    for ev in data.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        cs = comp.get("competitors", [])
        if len(cs) != 2:
            continue
        home = next((c for c in cs if c.get("homeAway") == "home"), cs[0])
        away = next((c for c in cs if c.get("homeAway") == "away"), cs[1])
        st = ev.get("status", {}).get("type", {})
        state = st.get("state", "pre")
        try:
            dt = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT)
            data_iso, hora = dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
        except Exception:
            data_iso, hora = (ev.get("date", "")[:10], "")
        placar = None
        if state in ("in", "post"):
            placar = f"{home.get('score','?')}–{away.get('score','?')}"
        jogos.append({
            "id": ev.get("id"),
            "data": data_iso, "hora": hora,
            "casa": home.get("team", {}).get("displayName", "?"),
            "fora": away.get("team", {}).get("displayName", "?"),
            "estado": _STATE.get(state, state), "placar": placar,
        })
    jogos.sort(key=lambda j: (j["data"], j["hora"]))
    cache.put("espn:schedule", jogos)
    return jogos


@app.get("/api/jogos")
def jogos():
    js = _espn_schedule()
    hoje = date.today().isoformat()
    dias: dict[str, list] = {}
    for j in js:
        dias.setdefault(j["data"], []).append(j)
    return {
        "hoje": hoje,
        "dias": [{"data": d, "jogos": dias[d]} for d in sorted(dias)],
    }


def _pick_compacto(casa: str, fora: str):
    """Palpite compacto (sem incerteza, sem tip LLM) para a lista de hoje."""
    mkt = _fetch_market(casa, fora)
    if mkt is None:
        return {"casa": casa, "fora": fora, "erro": "sem odds no ESPN/DraftKings"}
    p_casa, p_empate, p_fora = mkt["p_casa"], mkt["p_empate"], mkt["p_fora"]
    s = p_casa + p_empate + p_fora
    p_casa, p_empate, p_fora = p_casa / s, p_empate / s, p_fora / s
    xg_casa, xg_fora = calibrar_xg(p_casa, p_empate, p_fora, mkt["over25"], RHO)
    M = matriz_dc(xg_casa, xg_fora, RHO)
    zebra_fn = (lambda r: r[1] > r[0]) if p_casa >= p_fora else (lambda r: r[0] > r[1])
    top = {b: melhor_palpite(M, REGRAS[b], zebra_fn)[0] for b in REGRAS}
    return {
        "casa": casa, "fora": fora,
        "ospa": f"{top['ospa'][0][0]}x{top['ospa'][0][1]}",
        "ifood": f"{top['ifood'][0][0]}x{top['ifood'][0][1]}",
        "c1x2": [round(p_casa, 2), round(p_empate, 2), round(p_fora, 2)],
        "over25": round(mkt["over25"], 2) if mkt["over25"] is not None else None,
    }


@app.post("/api/palpites-hoje")
def palpites_hoje(req: dict | None = None, x_app_password: str | None = Header(default=None)):
    _check_auth(x_app_password)
    dia = (req or {}).get("data") or date.today().isoformat()
    js = [j for j in _espn_schedule() if j["data"] == dia and j["estado"] != "encerrado"]
    picks = [_pick_compacto(j["casa"], j["fora"]) for j in js]
    return {"data": dia, "total": len(js), "palpites": picks}


def _montar_analise(event_id, usar_ia):
    """Coleta números (mercado+engine) + contexto ESPN e roda as personas.
    usar_ia=True → 3 chamadas Haiku; False → análises determinísticas (templates)."""
    try:
        ctx = comentarista.coletar_contexto(str(event_id))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"falha ao coletar dados do jogo: {e}")
    numeros = _numeros(ctx["casa"], ctx["fora"])
    if numeros is not None:
        numeros["xg_forma"] = ctx.get("xg_forma")  # sinal de divergência p/ a estatística
    est, com, sin = (ai.personas_ia if usar_ia else ai.personas_offline)(numeros, ctx)
    return {**ctx, "ia": usar_ia, "numeros": numeros,
            "estatistica": est, "comentarista": com, "sintese": sin}


@app.post("/api/analise")
def analise(req: dict, x_app_password: str | None = Header(default=None)):
    _check_auth(x_app_password)  # COM IA é gated (gasta tokens Anthropic)
    event_id = (req or {}).get("event_id")
    if not event_id:
        raise HTTPException(status_code=422, detail="event_id é obrigatório")
    return _montar_analise(event_id, usar_ia=True)


@app.post("/api/analise-sem-ia")
def analise_sem_ia(req: dict):
    """Aberto (sem senha): análise determinística, nenhuma chamada Haiku."""
    event_id = (req or {}).get("event_id")
    if not event_id:
        raise HTTPException(status_code=422, detail="event_id é obrigatório")
    return _montar_analise(event_id, usar_ia=False)


@app.get("/api/quota")
def quota():
    """Monitor de quota da The Odds API (chamada grátis). Cache 5 min p/ não pingar a cada load."""
    cached = cache.get("odds:quota", 300)
    if cached is not None:
        return cached
    q = oddsapi_quota() or {"restante": None, "usado": None, "total": None}
    cache.put("odds:quota", q)
    return q


@app.get("/api/health")
def health():
    return {"ok": True, "llm": bool(os.environ.get("ANTHROPIC_API_KEY")),
            "odds_api": bool(os.environ.get("ODDS_API_KEY"))}


@app.get("/")
def index(x_app_password: str | None = Header(default=None)):
    # O gate real é por requisição da API; a página é estática e inofensiva.
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=str(STATIC), html=True), name="static")
