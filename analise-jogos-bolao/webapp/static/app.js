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
             `<button class="analise" data-eid="${eid}">Análise</button>` +
             `<button class="prever" data-casa="${j.casa}" data-fora="${j.fora}">Prever</button>`;
    }
    return `<div class="jogo-wrap">` +
             `<div class="jogo"><span class="h">${j.hora}</span>` +
             `<span>${j.casa} <span class="vs">×</span> ${j.fora}</span>` +
             `<span class="acao">${acao}</span></div>` +
             `<div class="jana" hidden></div><div class="jres" hidden></div>` +
           `</div>`;
  }).join("");
}

$("prev").addEventListener("click", () => { if (idx > 0) { idx--; renderDay(); } });
$("next").addEventListener("click", () => { if (idx < DIAS.length - 1) { idx++; renderDay(); } });

// ── Prever um jogo (delegação) ───────────────────────────────────────────
$("jogos-lista").addEventListener("click", (e) => {
  const p = e.target.closest(".prever");
  if (p) { prever(p); return; }
  const a = e.target.closest(".analise");
  if (a) analisar(a);
});

async function prever(btn) {
  const casa = btn.dataset.casa, fora = btn.dataset.fora;
  const box = btn.closest(".jogo-wrap").querySelector(".jres");
  const pw = $("pw").value.trim();
  localStorage.setItem(PW_KEY, pw);

  btn.disabled = true;
  box.hidden = false;
  box.innerHTML = "<p class='hint'>Buscando mercado e calculando…</p>";
  try {
    const r = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-App-Password": pw },
      body: JSON.stringify({ casa, fora, bolao: $("bolao").value, estrategia: $("estrategia").value }),
    });
    const d = await r.json();
    if (!r.ok) { box.innerHTML = `<p class='hint'>${d.detail || "Erro " + r.status}</p>`; return; }
    box.innerHTML = resultadoHTML(d);
  } catch (e) {
    box.innerHTML = `<p class='hint'>Falha de rede: ${e.message}</p>`;
  } finally {
    btn.disabled = false;
  }
}

async function analisar(btn) {
  const eid = btn.dataset.eid;
  const box = btn.closest(".jogo-wrap").querySelector(".jana");
  const pw = $("pw").value.trim();
  localStorage.setItem(PW_KEY, pw);
  if (!eid) { box.hidden = false; box.innerHTML = "<p class='hint'>Sem dados deste jogo.</p>"; return; }
  btn.disabled = true;
  box.hidden = false;
  box.innerHTML = "<p class='hint'>Buscando forma, confronto e escalações…</p>";
  try {
    const r = await fetch("/api/analise", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-App-Password": pw },
      body: JSON.stringify({ event_id: eid }),
    });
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

  return `
    <div class="resbloco anabloco">
      ${metaN}
      <p class="meta">Placares para apostar (defensivo → agressivo)</p>
      ${ranking}
      ${conf}
      <p class="meta" style="margin-top:.8rem">Estatística × Comentarista (por tópico)</p>
      ${topicos}
      <p class="meta" style="margin-top:.8rem">Forma recente (mais recente à esquerda)</p>
      <div class="formarow"><span class="forl">${d.casa}</span>${formaLinha(d.blocos.casa)}</div>
      <div class="formarow"><span class="forl">${d.fora}</span>${formaLinha(d.blocos.fora)}</div>
      <p class="meta" style="margin-top:.8rem">Provável escalação</p>
      ${escalacaoBloco(d.casa, d.blocos.casa)}
      ${escalacaoBloco(d.fora, d.blocos.fora)}
      <p class="meta" style="margin-top:.8rem">Confronto direto</p>
      <div class="chips">${h2h}</div>
    </div>`;
}

function picks(list, intervalos) {
  return list.map((p, i) => {
    const iv = intervalos && intervalos[p.placar];
    const range = iv ? ` <span class="ev">[${iv.p5}–${iv.p95}]</span>` : "";
    return `<div class="pick"><span>${i === 0 ? "▶ " : ""}${p.placar}</span>` +
           `<span class="ev">EV ${p.ev}${range}</span></div>`;
  }).join("");
}

const LABELS = { ospa: "OSPA", ifood: "iFood" };

function bolaoBloco(key, list, intervalos, primario) {
  const cab = `<div class="bcab"><span class="badge">Bolão ${LABELS[key]}</span>` +
              (primario ? `<span class="escolhido">seu bolão</span>` : "") + `</div>`;
  return `<div class="bolaobloco${primario ? " primario" : ""}">${cab}${picks(list, intervalos)}</div>`;
}

function resultadoHTML(d) {
  const m = d.mercados;
  const outro = d.bolao === "ospa" ? "ifood" : "ospa";
  const placares = d.top_placares.map((p) => `<span class="chip">${p.placar} · ${pct(p.prob)}</span>`).join("");
  return `
    <div class="resbloco">
      <p class="meta">${d.fonte} · xG ${d.xg.casa} / ${d.xg.fora} · erro ${d.erro_ajuste_pp}pp${d.over25_usado != null ? " · over2.5 " + d.over25_usado : ""}${d.sigma_xg != null ? " · incerteza σ=" + d.sigma_xg + " (" + d.incerteza_fonte + ")" : ""}</p>
      <div class="tip">${d.tip}</div>
      <div class="bar">
        <div class="casa" style="width:${m.casa * 100}%">${pct(m.casa)}</div>
        <div class="empate" style="width:${m.empate * 100}%">${pct(m.empate)}</div>
        <div class="fora" style="width:${m.fora * 100}%">${pct(m.fora)}</div>
      </div>
      <div class="bar-legend">${d.casa} · empate · ${d.fora} &nbsp;|&nbsp; Over 2.5 ${pct(m.over25)} · BTTS sim ${pct(m.btts_sim)} · Par ${pct(m.par)}</div>
      ${bolaoBloco(d.bolao, d[d.bolao], d.intervalos, true)}
      ${bolaoBloco(outro, d[outro], null, false)}
      <p class="meta" style="margin:.9rem 0 .3rem">Placares mais prováveis</p>
      <div class="chips">${placares}</div>
    </div>`;
}

fetch("/api/health").then((r) => r.json()).then((h) => {
  $("health").textContent =
    `LLM ${h.llm ? "on" : "off (template)"} · Odds API ${h.odds_api ? "on" : "off"}`;
}).catch(() => {});

loadJogos();
