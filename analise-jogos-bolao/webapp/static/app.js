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
  $("dia-label").textContent = "Carregando…";
  $("jogos-lista").innerHTML = skeletonJogos();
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

// ── Analisar / desbloquear (delegação) ───────────────────────────────────
$("jogos-lista").addEventListener("click", (e) => {
  const rt = e.target.closest(".retry");  // antes de .lk-go (compartilham classe)
  if (rt) { runAnalise(rt.dataset.eid, rt.dataset.ia === "1", rt.closest(".jana")); return; }
  const go = e.target.closest(".lk-go");
  if (go) { desbloquear(go.dataset.eid, go.closest(".jana")); return; }
  const a = e.target.closest(".analise");
  if (a) analisar(a);
});
$("jogos-lista").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.classList.contains("lk-pw")) {
    e.preventDefault();
    desbloquear(e.target.dataset.eid, e.target.closest(".jana"));
  }
});

const LOCK_SVG = `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <rect x="4.75" y="10.5" width="14.5" height="9.75" rx="3"/>
  <path d="M8 10.5V7.6a4 4 0 0 1 8 0v2.9"/>
  <circle cx="12" cy="14.8" r="1.35" fill="currentColor" stroke="none"/>
  <path d="M12 16.1v2.1"/>
</svg>`;

function lockedHTML(eid, erro) {
  const pw = (localStorage.getItem(PW_KEY) || "").replace(/"/g, "&quot;");
  return `<div class="lockcard${erro ? " shake" : ""}" role="group" aria-label="Previsão protegida">
    <div class="lock-ic">${LOCK_SVG}</div>
    <div class="lock-body">
      <p class="lock-title">Previsão protegida</p>
      <p class="lock-sub">A previsão usa IA e consome tokens — por isso pede senha. A <b>Análise</b> (sem IA) é aberta.</p>
      <div class="lock-form">
        <input class="lk-pw" type="password" placeholder="senha" aria-label="senha"
               data-eid="${eid}" value="${pw}" autocomplete="current-password">
        <button class="lk-go" data-eid="${eid}">Desbloquear</button>
      </div>
      <p class="lock-cap" aria-live="polite">${erro ? "Senha incorreta. Tente de novo." : ""}</p>
    </div>
  </div>`;
}

function lockFocus(box) {
  const i = box.querySelector(".lk-pw");
  if (i) { i.focus(); i.select(); }
}

const WARN_SVG = `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <circle cx="12" cy="12" r="9"/><path d="M12 7.6v5.1"/><path d="M12 16.3h.01"/>
</svg>`;

function errCard(eid, ia, msg) {
  return `<div class="errcard" role="alert">
    <div class="lock-ic">${WARN_SVG}</div>
    <div class="lock-body">
      <p class="lock-title">Não consegui carregar</p>
      <p class="lock-sub">${msg}</p>
      <div class="lock-form"><button class="lk-go retry" data-eid="${eid}" data-ia="${ia ? 1 : 0}">Tentar de novo</button></div>
    </div>
  </div>`;
}

function skeletonAnalise(ia) {
  return `<div class="resbloco">
    <div class="skel skel-line w40"></div>
    <p class="secao2">Escalação provável</p>
    <div class="skel skel-block"></div>
    <p class="secao2">Análises${ia ? " · IA" : ""}</p>
    <div class="skel skel-line w85"></div><div class="skel skel-line"></div><div class="skel skel-line w55"></div>
    <p class="secao2">Placares dos bolões</p>
    <div class="skel skel-line w40"></div><div class="skel skel-line w55"></div>
  </div>`;
}

function skeletonJogos() {
  return Array.from({ length: 4 }).map(() =>
    `<div class="skel-row"><div class="skel skel-line w40" style="margin:0"></div>` +
    `<div class="skel skel-line w70" style="margin:0"></div>` +
    `<div class="skel" style="width:4.6rem;height:1.7rem;border-radius:6px"></div></div>`).join("");
}

async function runAnalise(eid, ia, box) {
  if (!eid) { box.hidden = false; box.innerHTML = "<p class='hint'>Sem dados deste jogo.</p>"; return; }
  box.hidden = false;
  const headers = { "Content-Type": "application/json" };
  if (ia) {
    const pw = $("pw").value.trim();
    if (!pw) { box.innerHTML = lockedHTML(eid, false); lockFocus(box); return; }
    localStorage.setItem(PW_KEY, pw);
    headers["X-App-Password"] = pw;
  }
  box.innerHTML = skeletonAnalise(ia);
  try {
    const r = await fetch(ia ? "/api/analise" : "/api/analise-sem-ia", {
      method: "POST", headers, body: JSON.stringify({ event_id: eid }),
    });
    if (r.status === 401) { box.innerHTML = lockedHTML(eid, true); lockFocus(box); return; }
    if (r.status >= 500) { box.innerHTML = errCard(eid, ia, "O serviço de dados não respondeu agora."); return; }
    const d = await r.json();
    if (!r.ok) { box.innerHTML = `<p class='hint'>${d.detail || "Erro " + r.status}</p>`; return; }
    box.innerHTML = analiseHTML(d);
  } catch (e) {
    box.innerHTML = errCard(eid, ia, "Falha de rede. Verifique a conexão e tente de novo.");
  }
}

function analisar(btn) {
  runAnalise(btn.dataset.eid, btn.dataset.ia === "1", btn.closest(".jogo-wrap").querySelector(".jana"));
}

function desbloquear(eid, box) {
  const i = box.querySelector(".lk-pw");
  const v = (i ? i.value : "").trim();
  $("pw").value = v;
  if (v) localStorage.setItem(PW_KEY, v);
  runAnalise(eid, true, box);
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
