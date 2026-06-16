#!/usr/bin/env python3
"""
Backtest em nível de PLACAR (não só 1X2).

O backtest.py mede 1X2 (Brier). Mas o modelo é calibrado AO mercado no 1X2, então
ali ele não "ganha" do mercado — e nem deveria. O valor do modelo está na FORMA da
distribuição de placares (total de gols, over/under, BTTS, placar exato). Este
harness mede exatamente isso e aceita um PREDICTOR plugável, para comparar o default
com variantes (dispersão, multi-âncora, xG híbrido) de forma honesta.

Métricas (menor = melhor, exceto onde indicado):
  - RPS: Ranked Probability Score sobre a distribuição de TOTAL de gols (ordinal).
  - Brier over2.5 e Brier BTTS (e baseline de mercado/base-rate p/ comparar).
  - LogLoss do placar exato (-ln P(placar real)).
  - 1X2 Brier (continuidade com o backtest antigo).
  - Calibração (reliability) de over2.5 (amostra pequena — leitura cautelosa).

Uso:
  python3 backtest_placar.py jogos.csv [--predictor default|sem_cauda]
"""
import argparse
import csv
import sys

import numpy as np

from analise import (N, calibrar_xg, k_por_gap, limpar_odds, matriz_dc, mercados)

EPS = 1e-12


# ── Predictors: (odc, ode, odf, ov) -> matriz M ───────────────────────────
def pred_default(odc, ode, odf, ov):
    """Pipeline atual (default): Shin -> calibrar_xg -> DC -> cauda p/ favorito."""
    pc, pe, pf = limpar_odds(odc, ode, odf, "shin")
    xc, xf = calibrar_xg(pc, pe, pf, ov)
    M = matriz_dc(xc, xf)
    mk = mercados(M)
    kc = kf = None
    if mk["casa"] >= mk["fora"] and mk["casa"] >= 0.75:
        kc = k_por_gap(mk["casa"])
    elif mk["fora"] >= 0.75:
        kf = k_por_gap(mk["fora"])
    if kc or kf:
        M = matriz_dc(xc, xf, k_casa=kc, k_fora=kf)
    return M


def pred_sem_cauda(odc, ode, odf, ov):
    """Sem a correção de cauda — Poisson+DC puro (baseline de comparação)."""
    pc, pe, pf = limpar_odds(odc, ode, odf, "shin")
    xc, xf = calibrar_xg(pc, pe, pf, ov)
    return matriz_dc(xc, xf)


def pred_disp(k_disp):
    """Variante: sobredispersão global k_disp (NB nos dois times), xG calibrado sob ela."""
    def f(odc, ode, odf, ov):
        pc, pe, pf = limpar_odds(odc, ode, odf, "shin")
        xc, xf = calibrar_xg(pc, pe, pf, ov, k_disp=k_disp)
        return matriz_dc(xc, xf, k_casa=k_disp, k_fora=k_disp)
    return f


def pred_media_liga(odc, ode, odf, ov):
    """Baseline BURRO: Poisson independente com xG = média da liga, ignora o jogo.
    Se o aparato calibrado não bate isto, não está agregando nada."""
    return matriz_dc(1.35, 1.35)


PREDICTORS = {"default": pred_default, "sem_cauda": pred_sem_cauda,
              "media_liga": pred_media_liga}


# ── Extrações da matriz ───────────────────────────────────────────────────
def dist_total(M):
    """Distribuição do total de gols (vetor de tamanho 2N-1)."""
    tot = np.zeros(2 * N - 1)
    for i in range(N):
        for j in range(N):
            tot[i + j] += M[i, j]
    return tot


def rps(pred_dist, obs_idx):
    """Ranked Probability Score (ordinal). 0 = perfeito."""
    c = len(pred_dist)
    cdf_p = np.cumsum(pred_dist)
    cdf_o = np.array([0.0 if k < obs_idx else 1.0 for k in range(c)])  # degrau em obs_idx
    return float(np.sum((cdf_p - cdf_o) ** 2) / (c - 1))


def p_btts(M):
    return float(sum(M[i, j] for i in range(1, N) for j in range(1, N)))


# ── Avaliação ─────────────────────────────────────────────────────────────
def avaliar(predictor, linhas):
    rps_l, brier_over, brier_over_mkt, brier_btts, logloss, brier_1x2 = ([] for _ in range(6))
    btts_obs, over_pred_obs = [], []
    for r in linhas:
        odc, ode, odf = float(r["odd_casa"]), float(r["odd_empate"]), float(r["odd_fora"])
        ov = float(r["over25"])
        gc, gf = int(r["gols_casa"]), int(r["gols_fora"])
        M = predictor(odc, ode, odf, ov)
        mk = mercados(M)

        total = min(gc + gf, 2 * N - 2)
        rps_l.append(rps(dist_total(M), total))

        y_over = 1.0 if (gc + gf) >= 3 else 0.0
        brier_over.append((mk["over25"] - y_over) ** 2)
        brier_over_mkt.append((ov - y_over) ** 2)      # baseline: over do mercado
        over_pred_obs.append((mk["over25"], y_over))

        y_btts = 1.0 if (gc >= 1 and gf >= 1) else 0.0
        brier_btts.append((mk["btts_sim"] - y_btts) ** 2)
        btts_obs.append(y_btts)

        gci, gfi = min(gc, N - 1), min(gf, N - 1)
        logloss.append(-np.log(max(M[gci, gfi], EPS)))

        venc = 0 if gc > gf else (2 if gf > gc else 1)
        y = [0, 0, 0]; y[venc] = 1
        p = [mk["casa"], mk["empate"], mk["fora"]]
        brier_1x2.append(sum((p[k] - y[k]) ** 2 for k in range(3)))

    base_btts = np.mean(btts_obs)  # base-rate p/ comparar o BTTS (não-ancorado)
    brier_btts_base = [(base_btts - y) ** 2 for y in btts_obs]
    return {
        "n": len(linhas),
        "rps": np.mean(rps_l),
        "brier_over": np.mean(brier_over), "brier_over_mkt": np.mean(brier_over_mkt),
        "brier_btts": np.mean(brier_btts), "brier_btts_base": np.mean(brier_btts_base),
        "logloss": np.mean(logloss),
        "brier_1x2": np.mean(brier_1x2),
        "over_pred_obs": over_pred_obs,
        # listas por jogo (p/ bootstrap)
        "_l": {"rps": rps_l, "brier_over": brier_over, "brier_btts": brier_btts,
               "logloss": logloss, "brier_1x2": brier_1x2},
    }


def _ic(valores, B=2000, seed=0):
    """IC 90% (p5,p95) da média via bootstrap."""
    rng = np.random.default_rng(seed)
    arr = np.asarray(valores, dtype=float)
    n = len(arr)
    means = [arr[rng.integers(0, n, n)].mean() for _ in range(B)]
    return float(np.percentile(means, 5)), float(np.percentile(means, 95))


def _ic_diff(va, vb, B=2000, seed=0):
    """IC 90% da diferença pareada (média vb - média va) via bootstrap dos MESMOS índices."""
    rng = np.random.default_rng(seed)
    a, b = np.asarray(va, float), np.asarray(vb, float)
    n = len(a)
    diffs = []
    for _ in range(B):
        idx = rng.integers(0, n, n)
        diffs.append(b[idx].mean() - a[idx].mean())
    return float(np.percentile(diffs, 5)), float(np.percentile(diffs, 95))


def calibracao(over_pred_obs, nbins=4):
    """Reliability de over2.5 em bins (amostra pequena: leitura cautelosa)."""
    bins = [[] for _ in range(nbins)]
    for p, y in over_pred_obs:
        b = min(int(p * nbins), nbins - 1)
        bins[b].append((p, y))
    linhas = []
    for b, itens in enumerate(bins):
        if not itens:
            continue
        mp = np.mean([p for p, _ in itens])
        mo = np.mean([y for _, y in itens])
        linhas.append((f"{b/nbins:.2f}-{(b+1)/nbins:.2f}", len(itens), mp, mo))
    return linhas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--predictor", default="default", choices=list(PREDICTORS))
    ap.add_argument("--comparar", default=None, choices=list(PREDICTORS),
                    help="roda um segundo predictor e mostra o diff")
    ap.add_argument("--grid-disp", action="store_true",
                    help="varre k_disp (sobredispersão) e mostra as métricas por k")
    ap.add_argument("--bootstrap", type=int, default=0, metavar="B",
                    help="reamostra B vezes p/ IC 90% das métricas (ex.: 2000)")
    args = ap.parse_args()

    linhas = list(csv.DictReader(open(args.csv)))

    if args.grid_disp:
        print(f"Grid de sobredispersão k_disp — {len(linhas)} jogos "
              "(k menor = cauda mais pesada; ∞ = Poisson)")
        print(f"  {'k_disp':>7} {'RPS':>8} {'over2.5':>8} {'BTTS':>8} {'LogLoss':>8} {'1X2':>8}")
        base = avaliar(pred_sem_cauda, linhas)
        print(f"  {'Poisson':>7} {base['rps']:>8.4f} {base['brier_over']:>8.4f} "
              f"{base['brier_btts']:>8.4f} {base['logloss']:>8.4f} {base['brier_1x2']:>8.4f}")
        for k in (3, 4, 5, 6, 8, 12, 20):
            m = avaliar(pred_disp(float(k)), linhas)
            print(f"  {k:>7} {m['rps']:>8.4f} {m['brier_over']:>8.4f} "
                  f"{m['brier_btts']:>8.4f} {m['logloss']:>8.4f} {m['brier_1x2']:>8.4f}")
        print(f"\n(referência BTTS base-rate: {base['brier_btts_base']:.4f} | "
              f"over2.5 mercado: {base['brier_over_mkt']:.4f})")
        return
    m = avaliar(PREDICTORS[args.predictor], linhas)

    LABELS = [("rps", "RPS (total de gols)"), ("brier_over", "Brier over2.5"),
              ("brier_btts", "Brier BTTS"), ("logloss", "LogLoss placar exato"),
              ("brier_1x2", "Brier 1X2")]
    print(f"Backtest de PLACAR — {m['n']} jogos — predictor: {args.predictor}")
    print("-" * 64)
    for k, lab in LABELS:
        ci = f"   IC90 [{_ic(m['_l'][k], args.bootstrap)[0]:.3f}, {_ic(m['_l'][k], args.bootstrap)[1]:.3f}]" if args.bootstrap else ""
        ref = {"brier_over": f"  | mercado {m['brier_over_mkt']:.4f}",
               "brier_btts": f"  | base-rate {m['brier_btts_base']:.4f}"}.get(k, "")
        print(f"  {lab:<24} {m[k]:.4f}{ref}{ci}")
    print("\nCalibração over2.5 (faixa | n | prev média | obs):")
    for faixa, n, mp, mo in calibracao(m["over_pred_obs"]):
        print(f"  {faixa}  n={n}  prev {mp:.2f}  obs {mo:.2f}")

    if args.comparar:
        m2 = avaliar(PREDICTORS[args.comparar], linhas)
        print(f"\nComparação: {args.predictor} → {args.comparar} (Δ negativo = {args.comparar} melhor)")
        for k, lab in LABELS:
            ci = ""
            if args.bootstrap:
                lo, hi = _ic_diff(m["_l"][k], m2["_l"][k], args.bootstrap)
                marca = "  *" if (lo > 0 or hi < 0) else ""  # * = IC inteiro de um lado do zero
                ci = f"   IC90 [{lo:+.4f}, {hi:+.4f}]{marca}"
            print(f"  Δ {k:<12} {m2[k]-m[k]:+.4f}{ci}")
        if args.bootstrap:
            print("  (* = diferença distinguível de zero; sem * = dentro do ruído)")

    print("\nNota: amostra pequena — ler tendências, não decimais. O modelo é "
          "calibrado ao mercado no over2.5 (Brier ~ mercado por construção); o sinal "
          "honesto de refino está em RPS, BTTS e LogLoss do placar.")


if __name__ == "__main__":
    main()
