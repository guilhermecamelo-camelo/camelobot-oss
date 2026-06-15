#!/usr/bin/env python3
"""
Backtest e calibração do modelo contra resultados reais.

Acumula jogos num CSV (data, odds 1X2, over/under, resultado real) e mede:
  - acerto de vencedor (direção) e de placar exato;
  - viés de gols (real - previsto) — diagnostica se o modelo subestima goleadas;
  - Brier score multiclasse do 1X2 (modelo vs. mercado) — a métrica honesta de
    "o modelo prevê bem?". Quanto menor, melhor; compara contra o próprio
    mercado para saber se o modelo agrega ou só replica.

Uso:
  python3 backtest.py jogos.csv

Formato do CSV (cabeçalho obrigatório):
  nome,odd_casa,odd_empate,odd_fora,over25,gols_casa,gols_fora
  Alemanha x Curacao,1.06,13.0,41.0,0.78,7,1
"""
import csv
import sys
import numpy as np
from analise import (matriz_dc, mercados, limpar_odds, calibrar_xg,
                     k_por_gap)


def prever(odc, ode, odf, ov, usar_cauda=True):
    """Roda o modelo e devolve (p_casa, p_emp, p_fora, placar_ev, xg_casa, xg_fora)."""
    pc, pe, pf = limpar_odds(odc, ode, odf, "shin")
    xc, xf = calibrar_xg(pc, pe, pf, ov)
    M = matriz_dc(xc, xf)
    mk = mercados(M)
    if usar_cauda:
        kc = kf = None
        if mk["casa"] >= mk["fora"] and mk["casa"] >= 0.75:
            kc = k_por_gap(mk["casa"])
        elif mk["fora"] >= 0.75:
            kf = k_por_gap(mk["fora"])
        if kc or kf:
            M = matriz_dc(xc, xf, k_casa=kc, k_fora=kf)
            mk = mercados(M)
    # placar de maior probabilidade (proxy; o EV depende da regra do bolão)
    cells = [((i, j), M[i, j]) for i in range(6) for j in range(6)]
    placar = max(cells, key=lambda x: x[1])[0]
    return mk["casa"], mk["empate"], mk["fora"], placar, xc, xf


def brier_1x2(p, real_idx):
    """Brier multiclasse: soma((p_k - y_k)^2) sobre as 3 classes. 0=perfeito."""
    y = [0, 0, 0]
    y[real_idx] = 1
    return sum((p[k] - y[k])**2 for k in range(3))


def main():
    if len(sys.argv) < 2:
        print("uso: python3 backtest.py jogos.csv")
        sys.exit(1)

    linhas = list(csv.DictReader(open(sys.argv[1])))
    print(f"{'Jogo':<28}{'1X2 modelo':<18}{'Prev':<7}{'Real':<7}"
          f"{'Venc':<6}{'ΔGols':<7}{'Brier'}")
    print("-" * 86)

    n_venc = 0
    n_placar = 0
    soma_bias = 0.0
    brier_modelo = []
    brier_mercado = []

    for r in linhas:
        odc, ode, odf = float(r["odd_casa"]), float(r["odd_empate"]), float(r["odd_fora"])
        ov = float(r["over25"])
        gc, gf = int(r["gols_casa"]), int(r["gols_fora"])
        pc, pe, pf, placar, xc, xf = prever(odc, ode, odf, ov)

        venc_real = 0 if gc > gf else (2 if gf > gc else 1)
        venc_prev = 0 if pc > max(pe, pf) else (2 if pf > max(pc, pe) else 1)
        ok_v = venc_prev == venc_real
        ok_p = placar == (gc, gf)
        n_venc += ok_v
        n_placar += ok_p

        gols_prev = xc + xf
        gols_real = gc + gf
        soma_bias += (gols_real - gols_prev)

        brier_modelo.append(brier_1x2((pc, pe, pf), venc_real))
        pm = np.array(limpar_odds(odc, ode, odf, "shin"))
        brier_mercado.append(brier_1x2(tuple(pm), venc_real))

        nome = r["nome"][:27]
        marca = "~" if r.get("odds_fonte", "").strip() == "estimada" else " "
        print(f"{nome:<28}{f'{pc*100:.0f}/{pe*100:.0f}/{pf*100:.0f}':<18}"
              f"{f'{placar[0]}x{placar[1]}':<7}{f'{gc}x{gf}':<7}"
              f"{'✓' if ok_v else '·':<6}{gols_real-gols_prev:+5.1f}  "
              f"{brier_modelo[-1]:.3f}{marca}")

    n = len(linhas)
    print("-" * 86)
    print(f"Vencedor: {n_venc}/{n} ({n_venc/n*100:.0f}%) | "
          f"Placar exato: {n_placar}/{n} ({n_placar/n*100:.0f}%)")
    print(f"Viés médio de gols (real - previsto): {soma_bias/n:+.2f} "
          f"{'(modelo subestima gols)' if soma_bias/n > 0.3 else ''}")
    print(f"Brier médio — modelo: {np.mean(brier_modelo):.3f} | "
          f"mercado: {np.mean(brier_mercado):.3f} "
          f"{'(modelo melhor)' if np.mean(brier_modelo) < np.mean(brier_mercado) else '(mercado melhor ou igual)'}")
    print("\nNota: Brier menor = melhor. '~' = odds estimadas (não capturadas no "
          "pré-jogo real). Se o modelo não bate o mercado numa amostra grande, "
          "use o mercado direto — o modelo serve para derivar placares/EV, não "
          "para superar o consenso no 1X2.")


if __name__ == "__main__":
    main()
