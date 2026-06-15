#!/usr/bin/env python3
"""
Calibra o parâmetro rho (correlação Dixon-Coleman) contra resultados reais.

Em vez de usar o -0.13 "de prateleira" da literatura, encontra o rho que torna
os placares observados mais prováveis sob o modelo (máxima verossimilhança).

Método: para cada rho candidato, recalibra os xG de cada jogo (o rho afeta o
1X2, então a calibração tem de ser consistente com ele), monta a matriz de
placares e lê a probabilidade atribuída ao placar que REALMENTE saiu. Soma o
log dessas probabilidades. O melhor rho é o que maximiza a soma — i.e., o que
menos se "surpreende" com a realidade.

Por que log-likelihood e não casar histogramas: com poucos jogos, contar
"quantos 1x1 saíram" é ruído puro. A verossimilhança usa a probabilidade densa
de cada resultado, aproveitando todos os jogos sem depender de um placar exato
se repetir.

Uso:
  python3 calibrar_rho.py jogos.csv
"""
import csv
import sys
import numpy as np
from analise import matriz_dc, mercados, limpar_odds, calibrar_xg, N


def log_like_rho(linhas, rho):
    """Log-verossimilhança dos placares observados sob um dado rho."""
    ll = 0.0
    for r in linhas:
        odc, ode, odf = float(r["odd_casa"]), float(r["odd_empate"]), float(r["odd_fora"])
        ov = float(r["over25"])
        gc, gf = int(r["gols_casa"]), int(r["gols_fora"])
        # Recalibra os xG COM este rho (consistência: rho entra na matriz_dc
        # que calibrar_xg usa internamente).
        pc, pe, pf = limpar_odds(odc, ode, odf, "shin")
        xc, xf = calibrar_xg(pc, pe, pf, ov, rho=rho)
        M = matriz_dc(xc, xf, rho=rho)
        # Probabilidade do placar real (clampa em N-1 para goleadas extremas).
        gi, gj = min(gc, N - 1), min(gf, N - 1)
        p = max(M[gi, gj], 1e-9)  # evita log(0)
        ll += np.log(p)
    return ll


def main():
    if len(sys.argv) < 2:
        print("uso: python3 calibrar_rho.py jogos.csv")
        sys.exit(1)
    linhas = list(csv.DictReader(open(sys.argv[1])))
    n = len(linhas)

    grade = np.round(np.arange(-0.30, 0.06, 0.01), 2)
    resultados = [(rho, log_like_rho(linhas, rho)) for rho in grade]
    melhor_rho, melhor_ll = max(resultados, key=lambda x: x[1])
    ll_base = log_like_rho(linhas, -0.13)  # valor de prateleira, p/ comparar

    print(f"Calibração de rho sobre {n} jogos (log-verossimilhança, maior=melhor)\n")
    print(f"{'rho':>6}  {'log-L':>9}  {'vs -0.13':>9}")
    print("-" * 30)
    for rho, ll in resultados:
        if rho % 0.05 < 0.001 or abs(rho - melhor_rho) < 0.001:  # mostra a cada 0.05 + o ótimo
            marca = "  <<< ótimo" if abs(rho - melhor_rho) < 0.001 else ""
            print(f"{rho:>6.2f}  {ll:>9.3f}  {ll-ll_base:>+9.3f}{marca}")

    print("-" * 30)
    print(f"\nrho de prateleira (-0.13): log-L = {ll_base:.3f}")
    print(f"rho calibrado ({melhor_rho:+.2f}):    log-L = {melhor_ll:.3f}")
    ganho = melhor_ll - ll_base
    media_jogo = ganho / n
    print(f"Ganho: {ganho:+.3f} total ({media_jogo:+.4f} por jogo)")
    if abs(melhor_rho - (-0.13)) < 0.02:
        print("\n-> O valor de prateleira já está praticamente ótimo; manter -0.13.")
    elif ganho < 0.5:
        print(f"\n-> Ganho pequeno e amostra de {n} jogos é baixa. Tratar {melhor_rho:+.2f} "
              "como provisório; reavaliar com mais jogos antes de trocar o default.")
    else:
        print(f"\n-> {melhor_rho:+.2f} melhora de forma relevante. Considerar como novo "
              "default, confirmando conforme a amostra cresce.")


if __name__ == "__main__":
    main()
