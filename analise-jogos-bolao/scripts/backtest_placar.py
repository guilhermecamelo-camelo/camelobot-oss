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


PREDICTORS = {"default": pred_default, "sem_cauda": pred_sem_cauda}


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
    }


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
    args = ap.parse_args()

    linhas = list(csv.DictReader(open(args.csv)))
    m = avaliar(PREDICTORS[args.predictor], linhas)

    print(f"Backtest de PLACAR — {m['n']} jogos — predictor: {args.predictor}")
    print("-" * 60)
    print(f"  RPS (total de gols)      {m['rps']:.4f}   (menor = melhor)")
    print(f"  Brier over2.5            {m['brier_over']:.4f}   | mercado {m['brier_over_mkt']:.4f}")
    print(f"  Brier BTTS               {m['brier_btts']:.4f}   | base-rate {m['brier_btts_base']:.4f}")
    print(f"  LogLoss placar exato     {m['logloss']:.4f}")
    print(f"  Brier 1X2 (continuidade) {m['brier_1x2']:.4f}")
    print("\nCalibração over2.5 (faixa | n | prev média | obs):")
    for faixa, n, mp, mo in calibracao(m["over_pred_obs"]):
        print(f"  {faixa}  n={n}  prev {mp:.2f}  obs {mo:.2f}")

    if args.comparar:
        m2 = avaliar(PREDICTORS[args.comparar], linhas)
        print(f"\nComparação: {args.predictor} → {args.comparar} (Δ negativo = {args.comparar} melhor)")
        for k in ("rps", "brier_over", "brier_btts", "logloss", "brier_1x2"):
            print(f"  Δ {k:<12} {m2[k]-m[k]:+.4f}")

    print("\nNota: amostra pequena — ler tendências, não decimais. O modelo é "
          "calibrado ao mercado no over2.5 (Brier ~ mercado por construção); o sinal "
          "honesto de refino está em RPS, BTTS e LogLoss do placar.")


if __name__ == "__main__":
    main()
