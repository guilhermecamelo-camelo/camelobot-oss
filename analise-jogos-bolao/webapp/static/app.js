const $ = (id) => document.getElementById(id);
const PW_KEY = "bolao_pw";
$("pw").value = localStorage.getItem(PW_KEY) || "";

let DIAS = [];   // [{data, jogos:[...]}]
let HOJE = null;
let idx = 0;

function pct(x) { return Math.round(x * 100) + "%"; }

function diaLabel(iso) {
  const [, m, d] = iso.split("-");
  const wd = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"][new Date(iso + "T12:00:00").getDay()];
  return `${wd} ${d}/${m}`;
}

// ── Carrega o calendário e mostra o dia de hoje ──────────────────────────
async function loadJogos() {
  try {
    const r = await fetch("/api/jogos");
    if (!r.ok) { $("dia-label").textContent = "Erro ao carregar jogos"; return; }
    const data = await r.json();
    DIAS = data.dias || [];
    HOJE = data.hoje;
    idx = Math.max(0, DIAS.findIndex((x) => x.data === HOJE));
    renderDay();
  } catch (e) {
    $("dia-label").textContent = "Falha de rede";
  }
}

function renderDay() {
  if (!DIAS.length) { $("dia-label").textContent = "Sem jogos"; $("jogos-lista").innerHTML = ""; return; }
  const dia = DIAS[idx];
  $("dia-label").textContent = diaLabel(dia.data) + (dia.data === HOJE ? " · hoje" : "");
  $("prev").disabled = idx <= 0;
  $("next").disabled = idx >= DIAS.length - 1;

  $("jogos-lista").innerHTML = dia.jogos.map((j) => {
    const encerrado = j.estado === "encerrado";
    const aovivo = j.estado === "ao vivo";
    let acao;
    if (encerrado) {
      acao = `<span class="est">${j.placar || "encerrado"}</span>`;
    } else {
      const liveTag = aovivo ? `<span class="est aovivo">ao vivo ${j.placar || ""}</span>` : "";
      const eid = j.id || "";
      acao = `${liveTag}` +
             `<button class="analise" data-eid="${eid}" data-ia="0">Análise</button>` +
             `<button class="analise prim" data-eid="${eid}" data-ia="1">Previsão 🔒</button>`;
    }
    return `<div class="jogo-wrap">` +
             `<div class="jogo"><span class="h">${j.hora}</span>` +
             `<span>${j.casa} <span class="vs">×</span> ${j.fora}</span>` +
             `<span class="acao">${acao}</span></div>` +
             `<div class="jana" hidden></div>` +
           `</div>`;
  }).join("");
}

$("prev").addEventListener("click", () => { if (idx > 0) { idx--; renderDay(); } });
$("next").addEventListener("click", () => { if (idx < DIAS.length - 1) { idx++; renderDay(); } });

// ── Analisar um jogo (delegação) ─────────────────────────────────────────
$("jogos-lista").addEventListener("click", (e) => {
  const a = e.target.closest(".analise");
  if (a) analisar(a);
});

function lockedHTML(msg) {
  return `<div class="locked"><span class="lk">🔒</span><div><b>Previsão (IA) precisa de senha.</b>` +
         `<p>${msg}</p></div></div>`;
}

async function analisar(btn) {
  const eid = btn.dataset.eid;
  const ia = btn.dataset.ia === "1";
  const box = btn.closest(".jogo-wrap").querySelector(".jana");
  if (!eid) { box.hidden = false; box.innerHTML = "<p class='hint'>Sem dados deste jogo.</p>"; return; }

  const headers = { "Content-Type": "application/json" };
  if (ia) {
    const pw = $("pw").value.trim();
    if (!pw) {  // sem senha: nem chama a API, mostra o cadeado e foca o campo
      box.hidden = false;
      box.innerHTML = lockedHTML("Digite a senha no topo da página e toque em Previsão de novo. Sem senha, use o botão <b>Análise</b> (sem IA).");
      $("pw").focus();
      $("pw").scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    localStorage.setItem(PW_KEY, pw);
    headers["X-App-Password"] = pw;
  }
  btn.disabled = true;
  box.hidden = false;
  box.innerHTML = `<p class='hint'>${ia ? "Gerando previsão (IA)…" : "Analisando…"} buscando mercado, forma e escalações.</p>`;
  try {
    const r = await fetch(ia ? "/api/analise" : "/api/analise-sem-ia", {
      method: "POST", headers, body: JSON.stringify({ event_id: eid }),
    });
    if (r.status === 401) {  // senha errada → cadeado, não erro cru
      box.innerHTML = lockedHTML("Senha incorreta. Corrija no topo e tente de novo — ou use <b>Análise</b> (sem IA, aberto).");
      $("pw").focus();
      return;
    }
    const d = await r.json();
    if (!r.ok) { box.innerHTML = `<p class='hint'>${d.detail || "Erro " + r.status}</p>`; return; }
    box.innerHTML = analiseHTML(d);
  } catch (e) {
    box.innerHTML = `<p class='hint'>Falha de rede: ${e.message}</p>`;
  } finally {
    btn.disabled = false;
  }
}

function formaLinha(b) {
  const f = (b && b.forma) || [];
  if (!f.length) return "<span class='hint'>sem dados</span>";
  return f.map((g) => {
    const r = g.resultado || "·";
    return `<span class="res res-${r}" title="${g.mando} vs ${g.adversario || ""} · ${g.data || ""}">${r} ${g.placar || ""}</span>`;
  }).join("");
}

function sobrenome(n) {
  if (!n) return "?";
  const p = n.trim().split(/\s+/);
  return p[p.length - 1];
}

function linhaCampo(players, gk) {
  const ps = players.map((p) =>
    `<span class="jog${gk ? " gk" : ""}"><span class="dot"></span><span class="nm">${sobrenome(p.nome)}</span></span>`
  ).join("");
  return `<div class="linha">${ps}</div>`;
}

function escalacaoBloco(nome, b) {
  const e = b && b.escalacao;
  const head = (e && e.titulares && e.titulares.length)
    ? `<p class="meta">${nome} — ${e.formacao || "?"} <span class="hint">(último jogo${e.vs ? " vs " + e.vs : ""})</span></p>`
    : `<p class="meta">${nome}</p>`;
  if (!e || !(e.titulares || []).length) {
    return `<div class="esc">${head}<span class="hint">escalação indisponível</span></div>`;
  }
  const f = (e.formacao || "").split("-").map((n) => parseInt(n, 10)).filter((n) => n > 0);
  const xi = e.titulares.slice();
  let gi = xi.findIndex((t) => t.pos === "G");
  if (gi < 0) gi = 0;
  const gk = xi.splice(gi, 1)[0];
  const soma = f.reduce((a, n) => a + n, 0);
  if (!f.length || soma !== xi.length) {
    // formação não casa com 11 → fallback texto (sem bullets)
    const lst = e.titulares.map((t) => `${t.nome}${t.pos ? " (" + t.pos + ")" : ""}`).join(" · ");
    return `<div class="esc">${head}<p class="xi">${lst}</p></div>`;
  }
  const rows = [];
  let i = 0;
  for (const n of f) { rows.push(xi.slice(i, i + n)); i += n; }
  // ataque no topo, defesa embaixo, goleiro na base
  const linhas = rows.slice().reverse().map((r) => linhaCampo(r, false)).join("");
  return `<div class="esc">${head}<div class="campo">${linhas}${linhaCampo([gk], true)}</div></div>`;
}

function rankingBloco(label, lista, primario) {
  const cards = (lista || []).map((p) =>
    `<div class="rk"><span class="rkp">${p.placar}</span>` +
    `<span class="rkr">${p.rotulo || ""}</span>` +
    `<span class="rkw">${p.porque || ""}</span></div>`).join("")
    || "<span class='hint'>sem ranking (sem mercado)</span>";
  return `<div class="bolaobloco${primario ? " primario" : ""}">` +
         `<div class="bcab"><span class="badge">Bolão ${label}</span>` +
         (primario ? `<span class="escolhido">meu bolão</span>` : "") + `</div>${cards}</div>`;
}

function byTopico(arr) {
  const m = {};
  (arr || []).forEach((t) => { m[t.topico] = t; });
  return m;
}

function analiseHTML(d) {
  const n = d.numeros;
  const est = byTopico((d.estatistica || {}).topicos);
  const com = byTopico((d.comentarista || {}).topicos);
  const sin = byTopico((d.sintese || {}).topicos);
  const ordem = (d.sintese && d.sintese.topicos || []).map((t) => t.topico);
  if (!ordem.length) Object.keys({ ...est, ...com }).forEach((k) => ordem.push(k));

  const rk = d.sintese ? d.sintese.ranking || {} : {};
  const ranking =
    rankingBloco("OSPA", rk.ospa, true) + rankingBloco("iFood", rk.ifood, false);

  const topicos = ordem.map((t) => {
    const e = est[t] || {}, c = com[t] || {}, s = sin[t] || {};
    const selo = s.divergem ? `<span class="divg">divergem</span>` : `<span class="conc">concordam</span>`;
    return `<div class="topa">
      <div class="topa-h"><span class="tt">${t}</span>${selo}</div>
      <div class="cols">
        <div><p class="meta">Estatística</p><p class="pro">✓ ${e.favor || "—"}</p><p class="ctr">✗ ${e.contra || "—"}</p></div>
        <div><p class="meta">Comentarista</p><p class="pro">✓ ${c.favor || "—"}</p><p class="ctr">✗ ${c.contra || "—"}</p></div>
      </div>
      ${s.veredito ? `<p class="ver">→ ${s.veredito}</p>` : ""}
    </div>`;
  }).join("");

  const conf = (d.estatistica && d.estatistica.confianca)
    ? `<div class="tip"><span class="tt">Confiança da estatística:</span> ${d.estatistica.confianca}</div>` : "";

  const metaN = n
    ? `<p class="meta">${n.fonte} · xG mercado ${n.xg.casa}/${n.xg.fora}${n.xg_forma ? " · forma " + n.xg_forma.casa + "/" + n.xg_forma.fora : ""} · σ=${n.sigma_xg} (${n.incerteza_fonte}) · erro ${n.erro_ajuste_pp}pp</p>`
    : `<p class="meta">Sem mercado p/ os números — só leitura do comentarista.</p>`;

  const h2h = (d.h2h || []).length
    ? d.h2h.map((g) => `<span class="chip">${g.data || ""} ${g.adversario || ""} ${g.placar || ""} (${g.resultado || "?"})</span>`).join("")
    : "<span class='hint'>sem confronto direto registrado</span>";

  // resumo de 1 linha (pick por bolão) — pra não enterrar a recomendação
  const tO = (rk.ospa || [])[0], tI = (rk.ifood || [])[0];
  const modo = `<span class="modo">${d.ia ? "previsão · IA" : "análise"}</span>`;
  const head = (tO || tI)
    ? `<p class="head">OSPA <b>${tO ? tO.placar : "—"}</b> &nbsp;·&nbsp; iFood <b>${tI ? tI.placar : "—"}</b> ${modo}</p>`
    : `<p class="head">${modo}</p>`;

  return `
    <div class="resbloco anabloco">
      ${head}
      ${metaN}

      <p class="secao2">Escalação provável (último jogo)</p>
      ${escalacaoBloco(d.casa, d.blocos.casa)}
      ${escalacaoBloco(d.fora, d.blocos.fora)}
      <div class="formarow"><span class="forl">${d.casa}</span>${formaLinha(d.blocos.casa)}</div>
      <div class="formarow"><span class="forl">${d.fora}</span>${formaLinha(d.blocos.fora)}</div>

      <p class="secao2">Análises — Estatística × Comentarista</p>
      ${conf}
      ${topicos}
      <p class="meta" style="margin-top:.6rem">Confronto direto</p>
      <div class="chips">${h2h}</div>

      <p class="secao2">Placares dos bolões (defensivo → agressivo)</p>
      ${ranking}
    </div>`;
}

async function rodape() {
  let txt = "";
  try {
    const h = await (await fetch("/api/health")).json();
    txt = `LLM ${h.llm ? "on" : "off (template)"} · Odds API ${h.odds_api ? "on" : "off"}`;
  } catch (e) { /* ignore */ }
  try {
    const q = await (await fetch("/api/quota")).json();
    if (q.restante != null) {
      const baixa = q.restante < 50 ? " ⚠ baixa" : "";
      txt += ` · quota Odds ${q.restante}/${q.total}${baixa}`;
    }
  } catch (e) { /* ignore */ }
  $("health").textContent = txt;
}
rodape();

loadJogos();
