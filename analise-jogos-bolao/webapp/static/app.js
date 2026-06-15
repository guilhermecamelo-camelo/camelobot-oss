const $ = (id) => document.getElementById(id);
const PW_KEY = "bolao_pw";

// senha lembrada localmente
$("pw").value = localStorage.getItem(PW_KEY) || "";

function num(id) {
  const v = parseFloat($(id).value.replace(",", "."));
  return Number.isFinite(v) ? v : null;
}

function showStatus(msg, isErr) {
  const s = $("status");
  s.hidden = false;
  s.textContent = msg;
  s.className = "status" + (isErr ? " err" : "");
}

async function predict() {
  const pw = $("pw").value.trim();
  localStorage.setItem(PW_KEY, pw);

  const body = {
    query: $("q").value.trim() || null,
    casa: $("casa").value.trim() || null,
    fora: $("fora").value.trim() || null,
    bolao: $("bolao").value,
    estrategia: $("estrategia").value,
    odd_casa: num("odd_casa"),
    odd_empate: num("odd_empate"),
    odd_fora: num("odd_fora"),
    over25: num("over25"),
  };

  $("go").disabled = true;
  $("result").hidden = true;
  showStatus("Buscando mercado e calculando…");
  try {
    const r = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-App-Password": pw },
      body: JSON.stringify(body),
    });
    const data = await r.json();
    if (!r.ok) {
      showStatus(data.detail || `Erro ${r.status}`, true);
      return;
    }
    $("status").hidden = true;
    render(data);
  } catch (e) {
    showStatus("Falha de rede: " + e.message, true);
  } finally {
    $("go").disabled = false;
  }
}

function pct(x) { return (x * 100).toFixed(0) + "%"; }

function picks(list, intervalos) {
  return list.map((p, i) => {
    const iv = intervalos && intervalos[p.placar];
    const range = iv ? ` <span class="ev">[${iv.p5}–${iv.p95}]</span>` : "";
    return `<div class="pick"><span>${i === 0 ? "▶ " : ""}${p.placar}</span>` +
           `<span class="ev">EV ${p.ev}${range}</span></div>`;
  }).join("");
}

function render(d) {
  const m = d.mercados;
  const placares = d.top_placares
    .map((p) => `<span class="chip">${p.placar} · ${pct(p.prob)}</span>`).join("");

  const el = $("result");
  el.hidden = false;
  el.innerHTML = `
    <div class="rcard">
      <h2>${d.casa} × ${d.fora}</h2>
      <p class="meta">${d.fonte} · xG ${d.xg.casa} / ${d.xg.fora} · erro de ajuste ${d.erro_ajuste_pp}pp${d.over25_usado != null ? " · over2.5 " + d.over25_usado : ""}</p>
      <div class="tip">${d.tip}</div>
      <div class="bar">
        <div class="casa" style="width:${m.casa * 100}%">${pct(m.casa)}</div>
        <div class="empate" style="width:${m.empate * 100}%">${pct(m.empate)}</div>
        <div class="fora" style="width:${m.fora * 100}%">${pct(m.fora)}</div>
      </div>
      <div class="bar-legend">${d.casa} · empate · ${d.fora} &nbsp;|&nbsp; Over 2.5 ${pct(m.over25)} · BTTS sim ${pct(m.btts_sim)} · Par ${pct(m.par)}</div>
    </div>

    <div class="rcard">
      <h2>Recomendação por bolão</h2>
      <div class="cols">
        <div><p class="meta">OSPA</p>${picks(d.ospa, d.bolao === "ospa" ? d.intervalos : null)}</div>
        <div><p class="meta">iFood</p>${picks(d.ifood, d.bolao === "ifood" ? d.intervalos : null)}</div>
      </div>
    </div>

    <div class="rcard">
      <h2>Placares mais prováveis</h2>
      <div class="chips">${placares}</div>
    </div>`;
  el.scrollIntoView({ behavior: "smooth", block: "start" });
}

$("go").addEventListener("click", predict);
$("q").addEventListener("keydown", (e) => { if (e.key === "Enter") predict(); });

// ── Jogos da Copa ─────────────────────────────────────────────────────────
function diaLabel(iso) {
  const [y, m, d] = iso.split("-");
  const wd = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"][new Date(iso + "T12:00:00").getDay()];
  return `${wd} ${d}/${m}`;
}

async function loadJogos() {
  try {
    const r = await fetch("/api/jogos");
    if (!r.ok) return;
    const data = await r.json();
    const out = data.dias.map((dia) => {
      const ehHoje = dia.data === data.hoje;
      const rows = dia.jogos.map((j) => {
        const est = j.placar
          ? `<span class="est${j.estado === "ao vivo" ? " aovivo" : ""}">${j.placar}${j.estado === "ao vivo" ? " · ao vivo" : ""}</span>`
          : `<span class="est">${j.estado}</span>`;
        return `<div class="jogo"><span class="h">${j.hora}</span>` +
               `<span>${j.casa} <span class="vs">×</span> ${j.fora}</span>${est}</div>`;
      }).join("");
      return `<div class="dia${ehHoje ? " hoje" : ""}">${diaLabel(dia.data)}${ehHoje ? " · hoje" : ""}</div>${rows}`;
    }).join("");
    $("jogos-lista").innerHTML = out || "<p class='hint'>Sem jogos no período.</p>";
  } catch (e) { /* silencioso */ }
}

async function palpitesHoje() {
  const pw = $("pw").value.trim();
  localStorage.setItem(PW_KEY, pw);
  const btn = $("hoje-btn");
  btn.disabled = true;
  const box = $("palpites-hoje");
  box.innerHTML = "<p class='hint'>Buscando mercado e calculando os jogos de hoje…</p>";
  try {
    const r = await fetch("/api/palpites-hoje", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-App-Password": pw },
      body: JSON.stringify({}),
    });
    const data = await r.json();
    if (!r.ok) { box.innerHTML = `<p class='hint'>${data.detail || "Erro " + r.status}</p>`; return; }
    if (!data.total) { box.innerHTML = "<p class='hint'>Nenhum jogo pendente hoje.</p>"; return; }
    const rows = data.palpites.map((p) => {
      if (p.erro) return `<div class="ph"><span>${p.casa} <span class="vs">×</span> ${p.fora}</span><span class="lab semmkt" style="grid-column:2/4">${p.erro}</span></div>`;
      const conf = `${Math.round(p.c1x2[0] * 100)}/${Math.round(p.c1x2[1] * 100)}/${Math.round(p.c1x2[2] * 100)}`;
      return `<div class="ph"><span>${p.casa} <span class="vs">×</span> ${p.fora} <span class="conf">${conf}</span></span>` +
             `<span class="pk">OSPA ${p.ospa}</span><span class="pk">iFood ${p.ifood}</span></div>`;
    }).join("");
    box.innerHTML = `<div class="phoje"><p class="hint">Palpites de ${data.data} (OSPA · iFood)</p>${rows}</div>`;
  } catch (e) {
    box.innerHTML = `<p class='hint'>Falha de rede: ${e.message}</p>`;
  } finally {
    btn.disabled = false;
  }
}

$("hoje-btn").addEventListener("click", palpitesHoje);
loadJogos();

fetch("/api/health").then((r) => r.json()).then((h) => {
  $("health").textContent =
    `LLM ${h.llm ? "on" : "off (forms+template)"} · Odds API ${h.odds_api ? "on" : "off"}`;
}).catch(() => {});
