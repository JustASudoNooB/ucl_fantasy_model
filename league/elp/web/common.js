/* Shared helpers for the Zero xG pages. */
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (p) => p == null ? "" : (p >= 0.995 ? ">99%" : p > 0 && p < 0.005 ? "<1%" : Math.round(p * 100) + "%");
const fmtDay = new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short" });
const fmtTime = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" });
// kick-off time, or "time TBC" while the league has not fixed it (the date is right, the hour a placeholder)
const kickTime = (f) => (f && f.tbc) ? "time TBC" : fmtTime.format(new Date(f.ko));
const fmtDate = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });
const fmtDayShort = new Intl.DateTimeFormat(undefined, { weekday: "short" });
const store = {
  get(k) { try { return localStorage.getItem("zxg:" + k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem("zxg:" + k, v); } catch (e) { /* storage unavailable */ } }
};

async function loadData(url) {
  const r = await fetch(url, { cache: "no-cache" });
  if (!r.ok) throw new Error("data " + r.status);
  const d = await r.json();
  if (d && d.models && d.fixtures) applyModel(d, modelKey(d));
  return d;
}

/* ---- forecast models: the viewer picks which one the pages show (kept on this device) ---- */
const MODEL_KEYS = ["combined", "stat", "trees", "market"];
function modelKey(D) {
  const k = store.get("model");
  return MODEL_KEYS.includes(k) ? k : ((D && D.models && D.models.recommended) || "combined");
}
/* Point every fixture's headline numbers (and its scorers' chances, which scale with the club's expected
   goals) at model k. Idempotent: the per-model numbers in f.m and the original scorer numbers are kept. */
function applyModel(D, k) {
  D.model = k;
  const byId = {};
  (D.fixtures || []).forEach((f) => {
    byId[f.id] = f;
    if (!f.m) return;
    const use = f.m[k] ? k : (f.m.combined ? "combined" : "stat");
    const m = f.m[use], st = f.m.stat;
    f.shown = use;
    f.p = m.p; f.xg = m.xg; f.over = m.over; f.btts = m.btts; f.score = m.top; f.pick = m.pick; f.grid = m.grid;
    f.ratio = [st.xg[0] ? m.xg[0] / st.xg[0] : 1, st.xg[1] ? m.xg[1] / st.xg[1] : 1];
    (f.scorers || []).forEach((x) => {
      if (x.xg0 == null) { x.xg0 = x.xg; }
      x.xg = x.xg0 * f.ratio[x.side === "h" ? 0 : 1];
      x.p = 1 - Math.exp(-x.xg);
    });
    if (f.scorers) f.scorers.sort((a, b) => b.xg - a.xg);
  });
  (D.weeks || []).forEach((w) => {
    w.players.forEach((e) => {
      let tot = 0;
      e.fx.forEach((x) => {
        if (x.xg0 == null) { x.xg0 = x.xg; x.score0 = x.score; }
        const f = byId[x.id];
        x.xg = f && f.ratio && x.g == null ? x.xg0 * f.ratio[x.h ? 0 : 1] : x.xg0;
        x.p = 1 - Math.exp(-x.xg);
        x.score = f && f.pick && x.g == null ? f.pick[0] : x.score0;
        tot += x.xg;
      });
      e.xg = tot; e.p = 1 - Math.exp(-tot);
    });
    w.players.sort((a, b) => b.xg - a.xg);
  });
  (D.results || []).forEach((r) => {
    if (!r.ms) return;
    if (!r.ms0) r.ms0 = { p: r.p, pr: r.p_result, v: r.verdict, rps: r.rps };
    const m = r.ms[k === "stat" ? "stat" : k] || null;
    r.shown = m ? k : "stat";
    const b = m || r.ms0;
    r.p = b.p || r.ms0.p; r.p_result = b.pr != null ? b.pr : r.ms0.pr; r.verdict = b.v || r.ms0.v; r.rps = b.rps != null ? b.rps : r.ms0.rps;
  });
  return D;
}
const MODEL_SHORT = { combined: "Combined", stat: "Statistical", trees: "Trees", market: "Bookmakers" };
/* "Model" button and chooser. onPick(k) re-renders the page (or reloads it). */
function modelPicker(D, onPick) {
  if (!D || !D.models || document.querySelector(".zm-btn")) return;
  const css = `
  .zm-btn { position: fixed; left: max(16px, env(safe-area-inset-left, 0px)); bottom: max(16px, env(safe-area-inset-bottom, 0px)); z-index: 60;
    appearance: none; border: 0; border-radius: 999px; padding: 11px 16px; font: 600 14px/1 system-ui, -apple-system, "Segoe UI", sans-serif;
    background: #142033; color: #fff; box-shadow: 0 6px 20px rgba(0,0,0,.25); cursor: pointer; max-width: calc(50vw - 24px); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .zm-btn:hover { background: #2f5bd3; } .zm-btn small { font-weight: 500; opacity: .75; margin-right: 6px; }
  .zm-back { position: fixed; inset: 0; z-index: 70; background: rgba(6,10,18,.55); display: grid; place-items: center; padding: 16px; }
  .zm-back[hidden] { display: none; }
  .zm-box { width: min(760px, 100%); max-height: calc(100vh - 32px); overflow: auto; border-radius: 18px; padding: 20px 22px 22px;
    background: #fff; color: #142033; font: 15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; box-shadow: 0 20px 60px rgba(0,0,0,.35); }
  .zm-head { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; margin-bottom: 14px; }
  .zm-head h2 { margin: 0; font-size: 22px; } .zm-head p { margin: 0; color: #5a6880; font-size: 14px; order: 3; flex-basis: 100%; }
  .zm-x { order: 2; margin-left: auto; appearance: none; border: 1px solid #dde3ec; background: none; border-radius: 10px; padding: 6px 12px; cursor: pointer; font: inherit; color: inherit; }
  .zm-list { display: grid; gap: 10px; }
  .zm-card { appearance: none; text-align: left; border: 1.5px solid #dde3ec; background: #fff; color: inherit; border-radius: 14px; padding: 12px 14px; cursor: pointer; font: inherit; display: grid; gap: 4px; }
  .zm-card:hover { border-color: #2f5bd3; } .zm-card[aria-current="true"] { border-color: #2f5bd3; box-shadow: 0 0 0 2px #2f5bd3; }
  .zm-card b { font-size: 16px; display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: baseline; }
  .zm-card em { font-style: normal; font-size: 12px; font-weight: 600; color: #fff; background: #1f7a4d; border-radius: 999px; padding: 2px 8px; }
  .zm-card em.use { background: #2f5bd3; }
  .zm-card small { color: #5a6880; font-size: 13.5px; } .zm-card .zm-num { color: #142033; font-size: 13.5px; font-variant-numeric: tabular-nums; }
  @media (prefers-color-scheme: dark) {
    .zm-box, .zm-card { background: #131c2b; color: #e6ecf5; } .zm-card, .zm-x { border-color: #253247; }
    .zm-head p, .zm-card small { color: #93a0b5; } .zm-card .zm-num { color: #e6ecf5; }
  }`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  const M = D.models, season = Object.keys((M.info.stat || {}).backtest || {}).filter((s) => s !== "all").sort().pop();
  const line = (k) => {
    const i = M.info[k], b = (i.backtest || {})[season], lv = i.live;
    const parts = [];
    if (b) parts.push(`This season so far (tested on ${b.n} matches it hadn't seen): ${pct(b.hit)} of results right, accuracy score ${b.rps.toFixed(3)}`);
    if (lv && lv.n) parts.push(`live since 1 December: ${lv.n} graded, ${pct(lv.hit)} right`);
    return parts.join("; ") + (parts.length ? "." : "");
  };
  const btn = document.createElement("button"); btn.className = "zm-btn"; btn.type = "button";
  const label = () => { btn.innerHTML = `<small>Model</small>${esc(MODEL_SHORT[D.model] || "Combined")}`; };
  label();
  const back = document.createElement("div"); back.className = "zm-back"; back.hidden = true;
  const render = () => {
    back.innerHTML = `<div class="zm-box" role="dialog" aria-modal="true" aria-label="Choose a forecast model">
    <div class="zm-head"><h2>Choose a forecast model</h2><p>Every page shows the model you pick: match chances, predicted scores, scorer chances. All four are saved before kick-off and graded after, so you can compare them on the Record page. Lower accuracy score is better. Saved on this device.</p><button class="zm-x" type="button">Close</button></div>
    <div class="zm-list">${M.order.map((k) => `<button class="zm-card" type="button" data-k="${k}" aria-current="${k === D.model}">
      <b>${esc(M.info[k].name)}${k === M.recommended ? "<em>Recommended</em>" : ""}${k === D.model ? '<em class="use">In use</em>' : ""}</b>
      <small>${esc(M.info[k].about)}</small><span class="zm-num">${esc(line(k))}</span></button>`).join("")}</div>
    <p style="margin:14px 0 0;color:#5a6880;font-size:13px">Bookmakers' odds appear a few days before a match; until then that choice shows the Combined forecast. Season tables and title chances always use the statistical model.</p></div>`;
    back.querySelectorAll(".zm-card").forEach((c) => c.addEventListener("click", () => {
      const k = c.dataset.k;
      store.set("model", k);
      applyModel(D, k); label(); close();
      if (onPick) onPick(k);
    }));
  };
  const open = () => { render(); back.hidden = false; back.querySelector(".zm-x").focus(); };
  const close = () => { back.hidden = true; btn.focus(); };
  btn.addEventListener("click", open);
  back.addEventListener("click", (e) => { if (e.target === back || e.target.closest(".zm-x")) close(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !back.hidden) close(); });
  document.body.append(btn, back);
}

/* A plain shield in the club's colours with its three-letter code (not the club's crest). */
function shield(club, size) {
  size = size || 20;
  const c = (club && club.c) || ["#8b97a8", "#ffffff"];
  const light = (hex) => { const n = parseInt(hex.slice(1), 16); return (0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) > 186; };
  const txt = light(c[0]) ? (light(c[1]) ? "#142033" : c[1]) : (c[1] === c[0] ? "#ffffff" : (light(c[1]) ? c[1] : "#ffffff"));
  const stroke = light(c[0]) ? "#8f9bb0" : "none";
  const code = size >= 30 && club && club.tla ? `<text x="12" y="16.2" text-anchor="middle" font-family="Barlow Condensed, Arial Narrow, sans-serif" font-weight="700" font-size="7.2" fill="${txt}">${esc(club.tla)}</text>` : "";
  return `<svg class="shield" width="${size}" height="${Math.round(size * 1.15)}" viewBox="0 0 24 27.6" aria-hidden="true">
    <path d="M12 1.2 22.4 4.6v8.3c0 6.6-4.5 11.1-10.4 13.5C6.1 24 1.6 19.5 1.6 12.9V4.6Z" fill="${c[0]}" stroke="${stroke}" stroke-width="1.4"/>
    <path d="M1.6 9.4h20.8v3.6H1.6Z" fill="${c[1]}" opacity="${code ? 0 : 1}"/>${code}</svg>`;
}

/* Line chart with a crosshair tooltip. series: [{name, color, values (null = gap), dashedUntil}] */
function lineChart(el, opt) {
  const W = Math.max(300, Math.round(el.getBoundingClientRect().width) || 640), H = opt.height || (W < 500 ? 210 : 240), P = { l: 38, r: opt.labels ? 110 : 14, t: 12, b: 26 };
  const xs = opt.xs, n = xs.length;
  if (n < 2) { el.innerHTML = `<div class="empty">${esc(opt.empty || "Not enough data yet.")}</div>`; return; }
  const all = opt.series.flatMap((s) => s.values.filter((v) => v != null));
  let lo = opt.min != null ? opt.min : Math.min(...all), hi = opt.max != null ? opt.max : Math.max(...all);
  if (hi - lo < 1e-9) { hi = lo + 1; }
  const x = (i) => P.l + (W - P.l - P.r) * i / (n - 1);
  const y = (v) => P.t + (H - P.t - P.b) * (1 - (v - lo) / (hi - lo));
  const ticks = opt.ticks || [lo, (lo + hi) / 2, hi];
  let g = ticks.map((t) => `<line x1="${P.l}" x2="${W - P.r}" y1="${y(t)}" y2="${y(t)}" stroke="var(--soft)"/><text x="${P.l - 6}" y="${y(t) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${esc((opt.tfmt || opt.yfmt) ? (opt.tfmt || opt.yfmt)(t) : t)}</text>`).join("");
  const step = Math.max(1, Math.ceil(n / (W < 500 ? 4 : 6)));
  for (let i = 0; i < n; i += step) g += `<text x="${x(i)}" y="${H - 6}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(opt.xfmt ? opt.xfmt(xs[i]) : xs[i])}</text>`;
  const lines = opt.series.map((s) => {
    const pts = s.values.map((v, i) => v == null ? null : [x(i), y(v)]);
    const path = (from, to) => {
      let d = "", pen = false;
      for (let i = from; i <= to; i++) {
        const q = pts[i];
        if (!q) { pen = false; continue; }
        d += (pen ? " L" : " M") + q[0].toFixed(1) + "," + q[1].toFixed(1); pen = true;
      }
      return d;
    };
    const du = s.dashedUntil == null ? -1 : s.dashedUntil;
    const dash = du > 0 ? path(0, du) : "";
    const solid = path(Math.max(0, du), n - 1);
    let lab = "";
    if (opt.labels) {
      const i = s.values.map((v, k) => v == null ? -1 : k).filter((k) => k >= 0).pop();
      if (i != null) lab = `<text x="${x(i) + 6}" y="${y(s.values[i]) + 4 + (s.dy || 0)}" font-size="12" font-weight="600" fill="${s.color}">${esc(s.name)} ${esc(opt.yfmt ? opt.yfmt(s.values[i]) : s.values[i])}</text>`;
    }
    return `<path d="${dash}" fill="none" stroke="${s.color}" stroke-width="2" stroke-dasharray="3 4" stroke-linecap="round" opacity=".9"/>
      <path d="${solid}" fill="none" stroke="${s.color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>${lab}`;
  }).join("");
  el.innerHTML = `<div class="chart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opt.aria || "chart")}">${g}${lines}
    <line class="xh" x1="0" x2="0" y1="${P.t}" y2="${H - P.b}" stroke="var(--muted)" stroke-width="1" opacity="0"/>
    <rect x="${P.l}" y="${P.t}" width="${W - P.l - P.r}" height="${H - P.t - P.b}" fill="transparent"/></svg><div class="tip" hidden></div></div>`;
  const svg = $("svg", el), tip = $(".tip", el), xh = $(".xh", el);
  const move = (ev) => {
    const r = svg.getBoundingClientRect();
    const px = (ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left;
    const sx = px * W / r.width;
    const i = Math.max(0, Math.min(n - 1, Math.round((sx - P.l) / (W - P.l - P.r) * (n - 1))));
    xh.setAttribute("x1", x(i)); xh.setAttribute("x2", x(i)); xh.setAttribute("opacity", ".4");
    tip.hidden = false;
    tip.innerHTML = `<b>${esc(opt.xfmt ? opt.xfmt(xs[i], true) : xs[i])}</b><br>` + opt.series.filter((s) => s.values[i] != null)
      .map((s) => `<span style="color:${s.color}">&#9632;</span> ${esc(s.name)}: ${esc(opt.yfmt ? opt.yfmt(s.values[i]) : s.values[i])}`).join("<br>");
    const left = x(i) * r.width / W;
    tip.style.left = Math.min(r.width - tip.offsetWidth - 4, Math.max(0, left + 10)) + "px";
    tip.style.top = "4px";
  };
  svg.addEventListener("mousemove", move);
  svg.addEventListener("touchstart", move, { passive: true });
  svg.addEventListener("touchmove", move, { passive: true });
  svg.addEventListener("mouseleave", () => { tip.hidden = true; xh.setAttribute("opacity", "0"); });
}

/* A shareable image of a match forecast (1080 x 1080). */
async function shareCard(f, clubs, leagueName, url) {
  try { await document.fonts.ready; } catch (e) { /* fonts optional */ }
  const cv = document.createElement("canvas"); cv.width = 1080; cv.height = 1080;
  const g = cv.getContext("2d");
  const C = { bg: "#142033", ink: "#ffffff", muted: "#9fb0c8", h: "#7c9cff", d: "#6b7a90", a: "#b391f0" };
  g.fillStyle = C.bg; g.fillRect(0, 0, 1080, 1080);
  const cond = (w, s) => `${Math.min(w, 700)} ${s}px "Barlow Condensed", "Arial Narrow", sans-serif`;
  const sans = (w, s) => `${w} ${s}px Inter, "Segoe UI", sans-serif`;
  g.fillStyle = C.ink; g.font = cond(700, 64); g.fillText("Zero", 72, 122);
  const zw = g.measureText("Zero ").width;
  g.fillStyle = C.h; g.fillText("xG", 72 + zw, 122);
  const xw = g.measureText("xG").width;
  g.beginPath(); g.arc(72 + zw + xw + 14, 114, 7, 0, 2 * Math.PI); g.fill();
  const ko = new Date(f.ko);
  g.fillStyle = C.muted; g.font = sans(500, 30); g.fillText(`${leagueName}, ${fmtDay.format(ko)} ${kickTime(f)}`, 72, 178);
  const hc = clubs[f.home] || {}, ac = clubs[f.away] || {};
  const drawShield = (club, cx, cy, s) => {
    const c = club.c || ["#8b97a8", "#ffffff"];
    g.save(); g.translate(cx - 12 * s, cy - 14 * s); g.scale(s, s);
    const p = new Path2D("M12 1.2 22.4 4.6v8.3c0 6.6-4.5 11.1-10.4 13.5C6.1 24 1.6 19.5 1.6 12.9V4.6Z");
    g.fillStyle = c[0]; g.fill(p); g.strokeStyle = "rgba(255,255,255,.35)"; g.lineWidth = 0.6; g.stroke(p);
    g.fillStyle = c[1] === c[0] ? "#ffffff" : c[1]; g.font = cond(800, 7); g.textAlign = "center"; g.fillText(club.tla || "", 12, 16.5);
    g.restore(); g.textAlign = "left";
  };
  drawShield(hc, 200, 330, 7); drawShield(ac, 880, 330, 7);
  g.textAlign = "center"; g.fillStyle = C.ink; g.font = cond(800, 60);
  g.fillText(hc.short || f.home, 200, 500); g.fillText(ac.short || f.away, 880, 500);
  g.fillStyle = C.muted; g.font = cond(600, 44); g.fillText("v", 540, 340);
  const p = f.p, labels = [hc.short || "Home", "Draw", ac.short || "Away"], cols = [C.h, C.d, C.a], xs = [200, 540, 880];
  for (let i = 0; i < 3; i++) {
    g.fillStyle = cols[i] === C.d ? C.ink : cols[i]; g.font = cond(800, 128); g.fillText(pct(p[i]), xs[i], 660);
    g.fillStyle = C.muted; g.font = sans(500, 28); g.fillText(labels[i], xs[i], 705);
  }
  g.textAlign = "left";
  let bx = 72; const bw = 936;
  for (let i = 0; i < 3; i++) { g.fillStyle = cols[i]; const w = bw * p[i]; g.fillRect(bx, 750, w, 22); bx += w; }
  g.fillStyle = C.ink; g.font = sans(500, 32);
  g.fillText(`Expected goals ${f.xg[0].toFixed(1)}-${f.xg[1].toFixed(1)}   Predicted score ${f.pick ? f.pick[0] : f.score}`, 72, 838);
  const top = (f.scorers || [])[0];
  if (top) { g.fillStyle = C.muted; g.fillText(`Likeliest scorer: ${top.player} ${pct(top.p)}`, 72, 888); }
  g.fillStyle = C.muted; g.font = sans(500, 26);
  g.fillText(f.status === "provisional" ? "Provisional forecast" : "Forecast saved before kick-off", 72, 990);
  g.textAlign = "right"; g.fillText("justasudonoob.github.io/ucl_fantasy_model", 1008, 990); g.textAlign = "left";
  const blob = await new Promise((res) => cv.toBlob(res, "image/png"));
  const name = `zero-xg-${(hc.slug || "home")}-${(ac.slug || "away")}.png`;
  const file = new File([blob], name, { type: "image/png" });
  const text = `${hc.short || f.home} ${pct(p[0])}, draw ${pct(p[1])}, ${ac.short || f.away} ${pct(p[2])} (Zero xG)`;
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: "Zero xG", text, url }); return "shared"; } catch (e) { if (e.name === "AbortError") return "cancelled"; }
  }
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
  return "downloaded";
}

/* Install as an app, and keep a copy for offline use. */
let installEvent = null;
window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); installEvent = e; document.dispatchEvent(new Event("zxg-installable")); });
function registerSW(path, scope) {
  if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register(path, { scope }).catch(() => {});
}
