#!/usr/bin/env python3
"""
Análise de jogo para bolão.
Saída: distribuição de placares (Dixon-Coleman), mercados derivados e o palpite
de maior valor esperado (EV).

Dois modos de entrada para os xG:

  (A) DIRETO — você informa os xG:
      python3 analise.py --xg-casa 1.85 --xg-fora 0.80 --bolao ospa --zebra-fora

  (B) CALIBRADO (recomendado) — você informa o 1X2 do mercado e o script
      RESOLVE quais xG o reproduzem. Ancore também no over/under 2.5 para
      fixar o nível total de gols (sem ele, o 1X2 sozinho não determina o
      total e os xG saem inflados):
      python3 analise.py --mkt-casa 0.61 --mkt-empate 0.24 --mkt-fora 0.17 \
          --mkt-over25 0.49 --bolao ifood --zebra-fora

      O 1X2 pode vir cru de odds (a calibração normaliza, removendo o
      overround) ou já limpo de um mercado preditivo (Kalshi/Polymarket).

rho ~ -0.13 é típico de futebol; menos negativo = menos empates.
"""
import argparse
import numpy as np
from scipy.stats import poisson, nbinom
from scipy.optimize import least_squares

N = 8  # gols máximos modelados por time


def _dist_gols(lam, k=None):
    """Distribuição de gols de um time. Poisson se k=None; binomial negativa
    (cauda mais pesada) se k for dado. Var_NB = lam + lam²/k; k→∞ vira Poisson.
    k menor = mais peso em goleadas. Usado só para o favorito em mismatches
    extremos, onde o Poisson subestima a cauda alta (ex.: Alemanha 7x1)."""
    if k is None:
        return [poisson.pmf(i, lam) for i in range(N)]
    p = k / (k + lam)
    return [nbinom.pmf(i, k, p) for i in range(N)]


def matriz_dc(lam_casa, lam_fora, rho=-0.13, k_casa=None, k_fora=None):
    """Matriz conjunta de placares com correção Dixon-Coleman nas células baixas.
    k_casa/k_fora ativam cauda pesada (binomial negativa) no time correspondente."""
    pc = _dist_gols(lam_casa, k_casa)
    pf = _dist_gols(lam_fora, k_fora)

    def tau(i, j):
        if i == 0 and j == 0: return 1 - lam_casa * lam_fora * rho
        if i == 0 and j == 1: return 1 + lam_casa * rho
        if i == 1 and j == 0: return 1 + lam_fora * rho
        if i == 1 and j == 1: return 1 - rho
        return 1.0

    M = np.array([[pc[i] * pf[j] * tau(i, j) for j in range(N)] for i in range(N)])
    return M / M.sum()


def k_por_gap(p_favorito, k_base=6.0):
    """Decide o k da cauda pesada pelo grau de favoritismo. Só ativa em
    mismatches extremos (favorito >75% no 1X2): quanto mais desigual, menor o k
    (cauda mais pesada). Retorna None se o jogo for equilibrado — aí Poisson puro.
    """
    if p_favorito is None or p_favorito < 0.75:
        return None
    # de 0.75 (k alto, quase Poisson) a 0.95+ (k baixo, cauda gorda)
    escala = min((p_favorito - 0.75) / 0.20, 1.0)
    return k_base - escala * (k_base - 3.0)  # varia de ~6 a 3


def edge_vs_mercado(mk, mkt_obs, limiar=0.03):
    """Compara a prob. do modelo com a do mercado em cada mercado derivado.

    mkt_obs: dict com as prob. limpas observadas no mercado (chaves entre
    'over25','under25','btts_sim','btts_nao','impar','par'). Só compara as que
    forem informadas. Destaca divergências acima do limiar (default 3pp) — é
    onde o modelo discorda do consenso e pode haver valor.
    Retorna lista de (mercado, p_modelo, p_mercado, edge_pp, tem_valor).
    """
    out = []
    for chave, p_mkt in mkt_obs.items():
        if p_mkt is None or chave not in mk:
            continue
        p_mod = mk[chave]
        edge = p_mod - p_mkt
        out.append((chave, p_mod, p_mkt, edge, abs(edge) >= limiar))
    out.sort(key=lambda x: -abs(x[3]))
    return out


def mercados(M):
    """Probabilidades agregadas a partir da matriz de placares."""
    casa = float(np.sum(np.tril(M, -1)))
    empate = float(np.sum(np.diag(M)))
    fora = float(np.sum(np.triu(M, 1)))
    tot = np.zeros(N * 2)
    btts = 0.0
    for i in range(N):
        for j in range(N):
            tot[i + j] += M[i, j]
            if i >= 1 and j >= 1:
                btts += M[i, j]
    over25 = float(sum(tot[3:]))
    impar = float(sum(tot[k] for k in range(N * 2) if k % 2 == 1))
    return {
        "casa": casa, "empate": empate, "fora": fora,
        "over25": over25, "under25": 1 - over25,
        "btts_sim": btts, "btts_nao": 1 - btts,
        "impar": impar, "par": 1 - impar,
    }


def limpar_odds(odd_casa, odd_empate, odd_fora, metodo="proporcional"):
    """Converte odds decimais 1X2 em probabilidade limpa (remove o overround).

    A soma dos inversos das odds passa de 1 — esse excesso é a margem da casa
    (overround). Dois métodos de remoção:
      - "proporcional": divide cada inverso pela soma. Simples; tende a
        superestimar levemente o favorito.
      - "shin": modelo de Shin (1993), que assume parte da margem vem de
        apostadores informados e corrige o viés favorito-azarão. Melhor para
        extrair probabilidade "justa".
    Retorna (p_casa, p_empate, p_fora) somando 1.
    """
    inv = np.array([1/odd_casa, 1/odd_empate, 1/odd_fora])
    booksum = inv.sum()  # > 1; o excesso é a margem

    if metodo == "proporcional":
        return tuple(inv / booksum)

    if metodo == "shin":
        # Resolve z (fração de fluxo informado) que normaliza as prob. de Shin.
        from scipy.optimize import brentq
        def prob_shin(z):
            p = (np.sqrt(z**2 + 4*(1-z)*inv**2/booksum) - z) / (2*(1-z))
            return p
        try:
            z = brentq(lambda z: prob_shin(z).sum() - 1, 1e-6, 0.2)
        except ValueError:
            z = 0.0  # cai no proporcional se não convergir
        p = prob_shin(z) if z > 0 else inv / booksum
        return tuple(p / p.sum())

    raise ValueError("metodo deve ser 'proporcional' ou 'shin'")


def aplicar_mando(xg_t1, xg_t2, mando=0.0):
    """Ajuste de vantagem de campo, para uso SOMENTE no modo direto (xG inventados).

    Em campo neutro (mando=0) não faz nada. Numa Copa, só os anfitriões
    (EUA, México, Canadá) jogam com mando; o resto é neutro. Em liga, o mando
    típico vale ~0.30–0.40 de xG extra para o mandante.

    IMPORTANTE: no modo calibrado (--odd-* ou --mkt-*) NÃO use mando — a
    vantagem de campo já está embutida nas odds do mercado. Aplicá-la de novo
    seria contar duas vezes. Por isso este ajuste só é exposto no modo direto.

    Convenção: mando > 0 favorece o time1 (mandante); reparte metade como
    bônus a ele e metade como ônus ao adversário, preservando o total de gols.
    """
    if mando == 0.0:
        return xg_t1, xg_t2
    return max(xg_t1 + mando / 2, 0.05), max(xg_t2 - mando / 2, 0.05)


def _p_over(M, linha):
    """P(total de gols > linha) a partir da matriz. Ex.: linha=2.5 -> over 2.5."""
    import math
    thr = int(math.floor(linha)) + 1
    tot = np.zeros(2 * N - 1)
    for i in range(N):
        for j in range(N):
            tot[i + j] += M[i, j]
    return float(tot[thr:].sum())


def calibrar_xg(p_casa, p_empate, p_fora, p_over25=None, rho=-0.13, k_disp=None,
                over_anchors=None):
    """Resolve (xg_casa, xg_fora) cujo modelo reproduz o 1X2 do mercado.

    O 1X2 é normalizado (remove overround se vier de odds). Se p_over25 for
    informado, entra como âncora extra que fixa o nível total de gols — sem
    ela o 1X2 sozinho subdetermina o total e os xG saem inflados.
    Otimiza no log dos xG para garantir positividade.

    k_disp (opcional): sobredispersão global (binomial-negativa nos DOIS times).
    None = Poisson (comportamento default, idêntico ao histórico). Quando dado, o
    xG é calibrado JÁ sob a dispersão, mantendo a consistência com o 1X2/over.

    over_anchors (opcional): lista de (linha, prob) p/ ancorar em VÁRIAS linhas de
    totais (ex.: [(1.5,0.78),(2.5,0.55),(3.5,0.30)]). Quando dado, substitui o
    p_over25 escalar. None = comportamento default (só p_over25, ou nenhum).
    """
    alvo = np.array([p_casa, p_empate, p_fora], dtype=float)
    alvo /= alvo.sum()

    def resid(x):
        lc, lf = np.exp(x)
        M = matriz_dc(lc, lf, rho, k_casa=k_disp, k_fora=k_disp)
        mk = mercados(M)
        r = [mk["casa"] - alvo[0], mk["empate"] - alvo[1], mk["fora"] - alvo[2]]
        if over_anchors:
            for linha, prob in over_anchors:
                r.append(_p_over(M, linha) - prob)
        elif p_over25 is not None:
            r.append(mk["over25"] - p_over25)
        return np.array(r)

    sol = least_squares(resid, x0=np.log([1.5, 1.0]))
    lc, lf = np.exp(sol.x)
    return float(lc), float(lf)


def xg_de_forma(gf_casa, ga_casa, gf_fora, ga_fora, base=1.35):
    """xG data-driven a partir da forma recente (gols pró/contra médios).

    Modelo de força ataque×defesa relativo à média da liga (`base`):
      xg_casa = base · (ataque_casa) · (defesa_fora) = gf_casa · ga_fora / base
    Independente do mercado — pode divergir dele (essa é a graça). Clampa em
    [0.1, 5] por sanidade.
    """
    xg_casa = gf_casa * ga_fora / base
    xg_fora = gf_fora * ga_casa / base
    cl = lambda v: float(min(max(v, 0.1), 5.0))
    return cl(xg_casa), cl(xg_fora)


def xg_blend(xg_mercado, xg_forma, w=1.0):
    """Mistura xG do mercado com xG da forma. w=1.0 → mercado puro (default)."""
    return w * xg_mercado + (1 - w) * xg_forma


def sigma_xg_de_casas(probs_1x2, over25=None, rho=-0.13, piso=0.10, teto=0.40):
    """σ de incerteza dos xG a partir do DESACORDO entre casas de aposta.

    probs_1x2: lista de (p_casa, p_empate, p_fora) já limpos, uma por casa.
    Calibra o xG de cada casa e devolve o desvio-padrão médio dos xG entre elas —
    ou seja, "o quanto as casas discordam sobre o xG". Com piso/teto para não zerar
    (sempre há incerteza residual) nem explodir. Retorna None se < 2 casas (o
    chamador cai no σ default). Substitui o 0.20 fixo do ev_com_incerteza.
    """
    xgs = []
    for p in probs_1x2:
        try:
            xc, xf = calibrar_xg(p[0], p[1], p[2], over25, rho)
            xgs.append((xc, xf))
        except Exception:
            continue
    if len(xgs) < 2:
        return None
    arr = np.array(xgs)
    s = float(arr.std(axis=0).mean())  # média do desvio dos dois xG entre casas
    return float(min(max(s, piso), teto))


def cov_xg_de_casas(probs_1x2, over25=None, rho=-0.13, piso=0.10, teto=0.40):
    """Média e COVARIÂNCIA 2×2 de (xg_casa, xg_fora) entre as casas.

    Como sigma_xg_de_casas, mas devolve a correlação data-driven (não suposta)
    entre os dois xG, para amostragem bivariada em ev_com_incerteza. A diagonal é
    clampada em [piso, teto]² (mesma incerteza residual). Retorna (mean, cov) ou
    None se < 2 casas.
    """
    xgs = []
    for p in probs_1x2:
        try:
            xgs.append(calibrar_xg(p[0], p[1], p[2], over25, rho))
        except Exception:
            continue
    if len(xgs) < 2:
        return None
    arr = np.array(xgs)
    mean = arr.mean(axis=0)
    C = np.cov(arr, rowvar=False)
    # clampa os desvios em [piso, teto] preservando a correlação
    sd = np.sqrt(np.clip(np.diag(C), 1e-9, None))
    sd_cl = np.clip(sd, piso, teto)
    corr = C / np.outer(sd, sd)
    C_cl = corr * np.outer(sd_cl, sd_cl)
    return mean, C_cl


def pts_ospa(palpite, real):
    """Bolão OSPA. Faixa intermediária = vencedor + SALDO de gols (mais difícil)."""
    pi, pj = palpite
    ri, rj = real
    if (pi, pj) == (ri, rj):
        return 50  # placar exato
    if np.sign(pi - pj) == np.sign(ri - rj):
        if (pi - pj) == (ri - rj):
            return 30  # vencedor + saldo de gols
        return 20      # só vencedor / empate
    return 0


def pts_ifood(palpite, real):
    """Bolão iFood. Faixa intermediária = vencedor + gols de UMA das seleções
    (mais fácil que saldo: basta cravar a marca de um dos dois times)."""
    pi, pj = palpite
    ri, rj = real
    if (pi, pj) == (ri, rj):
        return 50  # placar exato
    if np.sign(pi - pj) == np.sign(ri - rj):
        if pi == ri or pj == rj:
            return 35  # vencedor + gols de uma das seleções
        return 20      # só vencedor
    if pi == pj and ri == rj:
        return 20      # empate correto (placar exato do empate errado)
    return 0


# Regras disponíveis. Para um novo bolão, adicione uma função e registre aqui.
REGRAS = {"ospa": pts_ospa, "ifood": pts_ifood}


def melhor_palpite(M, pts_fn, zebra_fn=None, bonus=1.5, mult_fixo=1.0, lim=6):
    """Retorna palpites ordenados por EV. pts_fn é a regra do bolão.

    zebra_fn(real)->bool aplica o bônus de zebra (condicional ao resultado).
    mult_fixo aplica-se ao jogo inteiro, independente do placar (ex.: jogo do
    Brasil que multiplica toda a pontuação). Os dois se compõem por produto.
    """
    rows = []
    for pi in range(lim):
        for pj in range(lim):
            ev = 0.0
            for ri in range(N):
                for rj in range(N):
                    base = pts_fn((pi, pj), (ri, rj))
                    if base > 0 and zebra_fn and zebra_fn((ri, rj)):
                        base *= bonus
                    ev += base * M[ri, rj]
            rows.append(((pi, pj), ev * mult_fixo))
    rows.sort(key=lambda x: -x[1])
    return rows


def ev_com_incerteza(pts_fn, xg_casa, xg_fora, rho, zebra_fn=None,
                     erro=0.20, n=200, lim=6, mult_fixo=1.0,
                     cov=None, lognormal=False, rho_sd=0.0, kdisp_set=None):
    """Propaga incerteza dos xG para o EV de cada palpite.

    Amostra xG, reroda o EV em cada amostra e reporta média + intervalo (p5–p95)
    do EV por palpite — mostra quando dois palpites são indistinguíveis.

    Kwargs OPCIONAIS (default = comportamento histórico, mesma sequência de RNG):
      cov: covariância 2×2 de (xg_casa, xg_fora) entre as casas → amostragem
           bivariada CORRELACIONADA (em vez de duas normais independentes).
      lognormal: amostra em log (positividade + assimetria, sem clip artificial).
      rho_sd: amostra rho ~ Normal(rho, rho_sd) por draw (incerteza de CORRELAÇÃO).
      kdisp_set: mistura sobre k de dispersão por draw (incerteza de FORMA).
    Com todos no default, executa o caminho original intacto (regressão zero).
    """
    rng = np.random.default_rng(42)
    avancado = cov is not None or lognormal or rho_sd > 0 or kdisp_set
    if not avancado:
        lc = np.clip(rng.normal(xg_casa, erro, n), 0.05, None)
        lf = np.clip(rng.normal(xg_fora, erro, n), 0.05, None)
        rhos = np.full(n, rho)
        ks = [None] * n
    else:
        mean = np.array([xg_casa, xg_fora], float)
        C = np.array(cov, float) if cov is not None else np.diag([erro ** 2, erro ** 2])
        if lognormal:
            mlog = np.log(mean)
            Clog = C / np.outer(mean, mean)  # delta-method: cov no espaço log
            s = np.exp(rng.multivariate_normal(mlog, Clog, n))
        else:
            s = np.clip(rng.multivariate_normal(mean, C, n), 0.05, None)
        lc, lf = s[:, 0], s[:, 1]
        rhos = np.clip(rng.normal(rho, rho_sd, n), -0.6, 0.0) if rho_sd > 0 else np.full(n, rho)
        ks = list(rng.choice(kdisp_set, n)) if kdisp_set else [None] * n

    acc = {(i, j): [] for i in range(lim) for j in range(lim)}
    for k in range(n):
        M = matriz_dc(lc[k], lf[k], rhos[k], k_casa=ks[k], k_fora=ks[k])
        for (i, j), ev in melhor_palpite(M, pts_fn, zebra_fn, lim=lim, mult_fixo=mult_fixo):
            acc[(i, j)].append(ev)

    rows = []
    for (i, j), evs in acc.items():
        evs = np.array(evs)
        rows.append(((i, j), float(evs.mean()),
                     float(np.percentile(evs, 5)), float(np.percentile(evs, 95))))
    rows.sort(key=lambda x: -x[1])
    return rows


def main():
    ap = argparse.ArgumentParser()
    # Modo A: xG direto
    ap.add_argument("--xg-casa", type=float, help="modo direto: xG do mandante")
    ap.add_argument("--xg-fora", type=float, help="modo direto: xG do visitante")
    # Modo B: calibrar a partir do 1X2 do mercado
    ap.add_argument("--mkt-casa", type=float, help="modo calibrado: prob. vitória casa")
    ap.add_argument("--mkt-empate", type=float, help="modo calibrado: prob. empate")
    ap.add_argument("--mkt-fora", type=float, help="modo calibrado: prob. vitória fora")
    ap.add_argument("--mkt-over25", type=float, default=None,
                    help="modo calibrado: prob. over 2.5 (âncora do total de gols)")
    # Modo B-odds: passar odds decimais e deixar o script limpar o overround
    ap.add_argument("--odd-casa", type=float, help="odds decimais: vitória casa")
    ap.add_argument("--odd-empate", type=float, help="odds decimais: empate")
    ap.add_argument("--odd-fora", type=float, help="odds decimais: vitória fora")
    ap.add_argument("--metodo-overround", choices=["proporcional", "shin"],
                    default="shin", help="método de remoção da margem (default shin)")
    # Mercados observados para cálculo de edge (opcionais)
    ap.add_argument("--obs-over25", type=float, default=None, help="prob. de mercado over 2.5")
    ap.add_argument("--obs-btts", type=float, default=None, help="prob. de mercado ambas marcam")
    ap.add_argument("--edge-limiar", type=float, default=0.03, help="limiar de edge em fração (default 0.03)")
    # Propagação de incerteza
    ap.add_argument("--incerteza", action="store_true",
                    help="reporta EV como intervalo (p5–p95) reamostrando os xG")
    ap.add_argument("--xg-erro", type=float, default=0.20,
                    help="desvio-padrão assumido dos xG na reamostragem (default 0.20)")
    ap.add_argument("--mult-jogo", type=float, default=1.0,
                    help="multiplicador fixo do jogo inteiro (ex.: 2.0 p/ jogo do Brasil)")
    ap.add_argument("--rho", type=float, default=-0.13)
    ap.add_argument("--bolao", choices=list(REGRAS.keys()), default="ospa",
                    help="regra de pontuação do bolão")
    ap.add_argument("--zebra-casa", action="store_true", help="vitória da casa é zebra")
    ap.add_argument("--zebra-fora", action="store_true", help="vitória de fora é zebra")
    ap.add_argument("--cauda", action="store_true",
                    help="ativa cauda pesada (binomial negativa) no favorito em "
                         "mismatches extremos — corrige a subestimação de goleadas")
    ap.add_argument("--mando", type=float, default=0.0,
                    help="vantagem de campo em xG p/ o time1 (SÓ no modo direto; "
                         "0 = campo neutro, default. Liga típica ~0.30. Numa Copa, "
                         "use só p/ anfitriões; no modo calibrado o mando já está nas odds)")
    args = ap.parse_args()

    modo_calibrado = args.mkt_casa is not None or args.odd_casa is not None
    if modo_calibrado:
        if args.odd_casa is not None:
            p_casa, p_empate, p_fora = limpar_odds(
                args.odd_casa, args.odd_empate, args.odd_fora, args.metodo_overround)
            booksum = 1/args.odd_casa + 1/args.odd_empate + 1/args.odd_fora
            fonte = (f"odds {args.odd_casa}/{args.odd_empate}/{args.odd_fora} "
                     f"(overround {(booksum-1)*100:.1f}%, método {args.metodo_overround})")
        else:
            p_casa, p_empate, p_fora = args.mkt_casa, args.mkt_empate, args.mkt_fora
            fonte = f"1X2 {p_casa}/{p_empate}/{p_fora}"
        xg_casa, xg_fora = calibrar_xg(p_casa, p_empate, p_fora, args.mkt_over25, args.rho)
        origem = f"calibrado de {fonte}"
        if args.mkt_over25 is not None:
            origem += f" + over2.5={args.mkt_over25}"
        else:
            origem += " (sem âncora de over/under — total de gols subdeterminado)"
        args.mkt_casa, args.mkt_empate, args.mkt_fora = p_casa, p_empate, p_fora
        if args.mando != 0.0:
            print("AVISO: --mando ignorado no modo calibrado — a vantagem de campo "
                  "já está nas odds do mercado. Use mando apenas no modo direto.\n")
    elif args.xg_casa is not None and args.xg_fora is not None:
        xg_casa, xg_fora = aplicar_mando(args.xg_casa, args.xg_fora, args.mando)
        origem = "informado direto"
        if args.mando != 0.0:
            origem += f" (campo NÃO-neutro: mando +{args.mando} ao time1)"
        else:
            origem += " (campo neutro)"
    else:
        ap.error("informe --xg-casa/--xg-fora (modo direto) "
                 "OU --mkt-casa/--mkt-empate/--mkt-fora (modo calibrado)")

    M = matriz_dc(xg_casa, xg_fora, args.rho)
    mk = mercados(M)

    # Correção de cauda: aplica binomial negativa ao FAVORITO em mismatches
    # extremos (>75% no 1X2). Reconstrói a matriz e os mercados.
    k_casa = k_fora = None
    nota_cauda = ""
    if args.cauda:
        if mk["casa"] >= mk["fora"] and mk["casa"] >= 0.75:
            k_casa = k_por_gap(mk["casa"])
        elif mk["fora"] >= 0.75:
            k_fora = k_por_gap(mk["fora"])
        if k_casa or k_fora:
            M = matriz_dc(xg_casa, xg_fora, args.rho, k_casa, k_fora)
            mk = mercados(M)
            lado = "casa" if k_casa else "fora"
            kval = k_casa or k_fora
            nota_cauda = f" [cauda pesada no favorito ({lado}), k={kval:.1f}]"
        else:
            nota_cauda = " [--cauda ativo mas jogo equilibrado: Poisson mantido]"

    print(f"xG casa={xg_casa:.3f}  xG fora={xg_fora:.3f}  rho={args.rho}{nota_cauda}")
    print(f"({origem})\n")
    print("=== 1X2 ===")
    print(f"Casa {mk['casa']*100:.1f}% | Empate {mk['empate']*100:.1f}% | Fora {mk['fora']*100:.1f}%")
    if modo_calibrado:
        alvo = np.array([args.mkt_casa, args.mkt_empate, args.mkt_fora])
        alvo = alvo / alvo.sum()
        print(f"  (alvo normalizado: {alvo[0]*100:.1f}/{alvo[1]*100:.1f}/{alvo[2]*100:.1f}"
              f" — erro máx {max(abs(mk['casa']-alvo[0]),abs(mk['empate']-alvo[1]),abs(mk['fora']-alvo[2]))*100:.2f}pp)")
    print()
    print("=== Mercados derivados ===")
    print(f"Over 2.5 {mk['over25']*100:.1f}% | Under 2.5 {mk['under25']*100:.1f}%")
    print(f"BTTS Sim {mk['btts_sim']*100:.1f}% | Não {mk['btts_nao']*100:.1f}%")
    print(f"Ímpar {mk['impar']*100:.1f}% | Par {mk['par']*100:.1f}%\n")

    mkt_obs = {}
    if args.obs_over25 is not None:
        mkt_obs["over25"] = args.obs_over25
        mkt_obs["under25"] = 1 - args.obs_over25
    if args.obs_btts is not None:
        mkt_obs["btts_sim"] = args.obs_btts
        mkt_obs["btts_nao"] = 1 - args.obs_btts
    if mkt_obs:
        print("=== Edge vs. mercado (modelo - mercado) ===")
        for chave, p_mod, p_mkt, edge, val in edge_vs_mercado(mk, mkt_obs, args.edge_limiar):
            flag = "  <<< VALOR" if val else ""
            print(f"  {chave:10s} modelo {p_mod*100:5.1f}% | mercado {p_mkt*100:5.1f}% "
                  f"| edge {edge*100:+5.1f}pp{flag}")
        print()

    zebra_fn = None
    if args.zebra_casa:
        zebra_fn = lambda r: r[0] > r[1]
    elif args.zebra_fora:
        zebra_fn = lambda r: r[1] > r[0]

    print("=== Top placares por probabilidade (cravar exato) ===")
    cells = sorted([((i, j), M[i, j]) for i in range(6) for j in range(6)], key=lambda x: -x[1])
    for (i, j), p in cells[:5]:
        print(f"  {i} x {j}: {p*100:.1f}%")

    pts_fn = REGRAS[args.bolao]
    if args.incerteza:
        print(f"\n=== Top palpites por EV com incerteza (bolão: {args.bolao}, "
              f"xG±{args.xg_erro}, intervalo p5–p95) ===")
        rows = ev_com_incerteza(pts_fn, xg_casa, xg_fora, args.rho, zebra_fn,
                                erro=args.xg_erro, mult_fixo=args.mult_jogo)
        topo = rows[:5]
        for (i, j), media, p5, p95 in topo:
            print(f"  {i} x {j}: EV {media:5.2f}  [{p5:5.2f} – {p95:5.2f}]")
        # Diagnóstico de empate técnico: 1º e 2º com intervalos sobrepostos
        if len(topo) >= 2 and topo[1][3] >= topo[0][2]:
            print(f"  -> {topo[0][0][0]}x{topo[0][0][1]} e {topo[1][0][0]}x{topo[1][0][1]} "
                  f"são empate técnico (intervalos se sobrepõem).")
    else:
        rows = melhor_palpite(M, pts_fn, zebra_fn, mult_fixo=args.mult_jogo)
        cab = f"\n=== Top palpites por VALOR ESPERADO (bolão: {args.bolao}"
        cab += f", mult jogo ×{args.mult_jogo}) ===" if args.mult_jogo != 1.0 else ") ==="
        print(cab)
        for (i, j), ev in rows[:5]:
            print(f"  {i} x {j}: EV {ev:.2f} pts")

    # Passo D: melhor palpite de EMPATE como decisão de variância explícita
    empates = [r for r in rows if r[0][0] == r[0][1]]
    if empates:
        e = empates[0]
        ev_e = e[1]
        print(f"\nMelhor palpite de empate: {e[0][0]}x{e[0][1]} (EV {ev_e:.2f}). "
              f"Empate raramente vence em EV (tudo-ou-nada), mas é a única forma "
              f"de pontuar se o jogo empatar — vale se você precisa de variância "
              f"(correndo atrás no ranking) ou se o empate está subvalorizado.")


if __name__ == "__main__":
    main()
