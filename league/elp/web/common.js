/* Shared helpers for the Zero xG pages. */
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (p) => p == null ? "" : (p >= 0.995 ? ">99%" : p > 0 && p < 0.005 ? "<1%" : Math.round(p * 100) + "%");
const fmtDay = new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short" });
const fmtTime = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" });
const fmtDate = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });
const store = {
  get(k) { try { return localStorage.getItem("zxg:" + k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem("zxg:" + k, v); } catch (e) { /* storage unavailable */ } }
};

async function loadData(url) {
  const r = await fetch(url, { cache: "no-cache" });
  if (!r.ok) throw new Error("data " + r.status);
  return r.json();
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
  g.fillStyle = C.muted; g.font = sans(500, 30); g.fillText(`${leagueName}, ${fmtDay.format(ko)} ${fmtTime.format(ko)}`, 72, 178);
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
  g.fillText(`Expected goals ${f.xg[0].toFixed(1)}-${f.xg[1].toFixed(1)}   Likeliest score ${f.score}`, 72, 838);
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

/* Theme picker in the top bar. */
(function () {
  if (typeof ZXG_SKINS === "undefined" || window.ZXG_LAYOUT) return;   // home pages have the layout picker instead
  const bar = document.querySelector(".topbar .wrap");
  if (!bar) return;
  const cur = () => document.documentElement.dataset.skin || "classic";
  const box = document.createElement("div"); box.className = "skin";
  box.innerHTML = `<button type="button" aria-haspopup="true" aria-expanded="false"><i aria-hidden="true"></i>Theme</button>
    <ul role="menu" hidden>${Object.entries(ZXG_SKINS).map(([k, v]) => `<li><button type="button" role="menuitemradio" data-k="${k}">
      <span class="sw" style="background:${v.sw[0]};color:${v.sw[1]};font-family:'${v.face}',serif;font-weight:700">Aa</span><b>${v.name}</b><small>${v.note}</small></button></li>`).join("")}</ul>`;
  bar.appendChild(box);
  const btn = box.querySelector("button"), menu = box.querySelector("ul");
  const mark = () => menu.querySelectorAll("[data-k]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.k === cur())));
  const close = () => { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); };
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (!menu.hidden) return close();
    Object.keys(ZXG_SKINS).forEach(zxgFonts); mark(); menu.hidden = false; btn.setAttribute("aria-expanded", "true");
  });
  menu.addEventListener("click", (e) => {
    const b = e.target.closest("[data-k]"); if (!b) return;
    const k = b.dataset.k;
    if (k === "classic") delete document.documentElement.dataset.skin; else { document.documentElement.dataset.skin = k; zxgFonts(k); }
    try { localStorage.setItem("zxg:skin", k); } catch (err) { /* not saved */ }
    mark(); close();
  });
  document.addEventListener("click", (e) => { if (!box.contains(e.target)) close(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
})();
