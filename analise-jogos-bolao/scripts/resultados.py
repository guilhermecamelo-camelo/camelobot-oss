#!/usr/bin/env python3
"""
resultados.py — preenche os placares vazios do jogos_copa.csv a partir de APIs.

Política (combinada): SÓ preenche linhas com gols_casa/gols_fora vazios; NUNCA
sobrescreve placar já existente. Faz backup .bak antes de gravar e imprime o diff.
Não toca na engine (analise.py) nem nas demais colunas.

Fontes de resultado:
  - ESPN scoreboard (público, sem chave, qualquer data): fonte primária.
  - The Odds API /scores (ODDS_API_KEY, últimos 3 dias): fallback.

Uso:
  python scripts/resultados.py                 # preenche o CSV padrão (com backup)
  python scripts/resultados.py --dry-run       # só mostra o que faria
  python scripts/resultados.py --file outro.csv

Nomes: o CSV é em PT; as APIs em EN. A tabela TEAM_MAP cobre as seleções da Copa.
Time não mapeado cai no próprio nome (sem acento) como tentativa.
"""
import argparse
import csv
import os
import shutil
import sys
import unicodedata
import urllib.parse
import urllib.request
import json
from pathlib import Path

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"
ODDS_SCORES = "https://api.the-odds-api.com/v4/sports/soccer_fifa_world_cup/scores"

# PT (normalizado) -> lista de candidatos EN (normalizados) aceitos no match
TEAM_MAP = {
    "mexico": ["mexico"], "africa do sul": ["south africa"],
    "coreia do sul": ["south korea", "korea republic"], "rep tcheca": ["czech"],
    "canada": ["canada"], "bosnia": ["bosnia"], "eua": ["united states", "usa"],
    "paraguai": ["paraguay"], "catar": ["qatar"], "suica": ["switzerland"],
    "brasil": ["brazil"], "marrocos": ["morocco"], "haiti": ["haiti"],
    "escocia": ["scotland"], "alemanha": ["germany"], "curacao": ["curacao"],
    "holanda": ["netherlands"], "japao": ["japan"],
    "costa do marfim": ["ivory coast", "cote d'ivoire", "cote divoire"],
    "equador": ["ecuador"], "suecia": ["sweden"], "tunisia": ["tunisia"],
    "uruguai": ["uruguay"], "arabia saudita": ["saudi arabia"],
    "belgica": ["belgium"], "egito": ["egypt"],
}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.lower().split())


def candidates(pt_name):
    return TEAM_MAP.get(norm(pt_name), [norm(pt_name)])


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ospa-skills resultados.py)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def _match(cands, name):
    n = norm(name)
    return any(c in n or n in c for c in cands)


def espn_results(date_iso):
    """date_iso=YYYY-MM-DD -> lista de (nomes_norm_set, {nome_norm: score}, completed)."""
    d = date_iso.replace("-", "")
    try:
        data = _get(f"{ESPN}?dates={d}")
    except Exception as e:
        print(f"  [ESPN] erro em {date_iso}: {e}", file=sys.stderr)
        return []
    out = []
    for ev in data.get("events", []):
        comp = ev.get("competitions", [{}])[0]
        cs = comp.get("competitors", [])
        if len(cs) != 2:
            continue
        completed = ev.get("status", {}).get("type", {}).get("completed", False)
        scores = {}
        for c in cs:
            nm = c.get("team", {}).get("displayName", "")
            scores[nm] = c.get("score")
        out.append((scores, completed))
    return out


def odds_scores():
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        return []
    q = urllib.parse.urlencode({"apiKey": key, "daysFrom": 3})
    try:
        data = _get(f"{ODDS_SCORES}?{q}")
    except Exception as e:
        print(f"  [OddsAPI] erro: {e}", file=sys.stderr)
        return []
    out = []
    for e in data:
        if not e.get("completed") or not e.get("scores"):
            continue
        scores = {s["name"]: s["score"] for s in e["scores"]}
        out.append((scores, True))
    return out


def find_score(cands_casa, cands_fora, pools):
    """Procura nos pools (lista de (scores_dict, completed)) o jogo e devolve (gc, gf)."""
    for scores, completed in pools:
        if not completed:
            continue
        gc = gf = None
        for name, sc in scores.items():
            if sc is None:
                continue
            if _match(cands_casa, name):
                gc = sc
            elif _match(cands_fora, name):
                gf = sc
        if gc is not None and gf is not None:
            return gc, gf
    return None


def main():
    ap = argparse.ArgumentParser(description="Preenche placares vazios do CSV via APIs")
    default_csv = Path(__file__).with_name("jogos_copa.csv")
    ap.add_argument("--file", default=str(default_csv), help="caminho do CSV")
    ap.add_argument("--dry-run", action="store_true", help="não grava; só mostra o diff")
    args = ap.parse_args()

    path = Path(args.file)
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    if not rows:
        print("CSV vazio.", file=sys.stderr)
        return
    fields = list(rows[0].keys())

    odds_pool = None  # carregado sob demanda
    changes = []
    for row in rows:
        gc, gf = (row.get("gols_casa") or "").strip(), (row.get("gols_fora") or "").strip()
        if gc and gf:
            continue  # já preenchido -> nunca sobrescreve
        nome = row.get("nome", "")
        if " x " not in nome.lower():
            continue
        casa, fora = [p.strip() for p in nome.split(" x ", 1)]
        cc, cf = candidates(casa), candidates(fora)

        res = find_score(cc, cf, espn_results(row.get("data", "")))
        if res is None:
            if odds_pool is None:
                odds_pool = odds_scores()
            res = find_score(cc, cf, odds_pool)
        if res is None:
            print(f"  [sem resultado] {row.get('data')} {nome}", file=sys.stderr)
            continue
        row["gols_casa"], row["gols_fora"] = str(res[0]), str(res[1])
        changes.append((row.get("data"), nome, res))

    if not changes:
        print("Nada a preencher (todos os placares já existem ou sem resultado disponível).")
        return

    print("=== diff (linhas preenchidas) ===")
    for data, nome, (a, b) in changes:
        print(f"  {data}  {nome}:  -> {a} x {b}")

    if args.dry_run:
        print("\n[dry-run] nada gravado.")
        return

    backup = path.with_suffix(path.suffix + ".bak")
    shutil.copy2(path, backup)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"\nGravado. Backup em {backup.name}. {len(changes)} placar(es) preenchido(s).")


if __name__ == "__main__":
    main()
