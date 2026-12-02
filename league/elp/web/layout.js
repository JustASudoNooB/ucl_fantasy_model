/* Home-page layout picker: a "Layout" button on every version of the home page. Each layout shows a
   preview and a line about it; the choice is kept on this device and can be changed at any time. */
(function () {
  const ROOT = window.ZXG_ROOT || "./";
  const DEF = "{{DEFAULT}}";
  const L = [
    { k: "floodlights", name: "Floodlights", note: "A night match: the lights come on over the pitch, fixtures run along the LED boards." },
    { k: "programme", name: "Matchday programme", note: "A retro printed programme: halftone cover, a pools coupon of fixtures, ticket stubs." },
    { k: "album", name: "Sticker album", note: "Every fixture is a sticker in its slot, title favourites are shiny foils." },
    { k: "tactics", name: "Tactics board", note: "The dressing-room chalkboard: the big match drawn up in chalk and magnets." },
    { k: "terrace", name: "Terrace", note: "The home end: a card-display tifo, a scarf for every fixture, bunting for the title races." },
    { k: "classic", name: "Classic", note: "The original: big Zero xG title, three doors and three matches to watch." }
  ].map((l) => Object.assign(l, { href: l.k === DEF ? ROOT + "?layout=" + l.k : ROOT + "templates/" + l.k + "/" }));
  const cur = window.ZXG_LAYOUT || DEF;
  const css = `
  .zl-btn { position: fixed; right: max(16px, env(safe-area-inset-right, 0px)); bottom: max(16px, env(safe-area-inset-bottom, 0px)); z-index: 60;
    appearance: none; border: 0; border-radius: 999px; padding: 11px 18px; font: 600 14px/1 system-ui, -apple-system, "Segoe UI", sans-serif;
    background: #142033; color: #fff; box-shadow: 0 6px 20px rgba(0,0,0,.25); cursor: pointer; }
  .zl-btn:hover { background: #2f5bd3; }
  .zl-back { position: fixed; inset: 0; z-index: 70; background: rgba(6,10,18,.55); display: grid; place-items: center; padding: 16px; }
  .zl-back[hidden] { display: none; }
  .zl-box { width: min(980px, 100%); max-height: calc(100vh - 32px); overflow: auto; border-radius: 18px; padding: 20px 22px 22px;
    background: #fff; color: #142033; font: 15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; box-shadow: 0 20px 60px rgba(0,0,0,.35); }
  .zl-head { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; margin-bottom: 14px; }
  .zl-head h2 { margin: 0; font-size: 22px; } .zl-head p { margin: 0; color: #5a6880; font-size: 14px; order: 3; flex-basis: 100%; }
  .zl-x { order: 2; margin-left: auto; appearance: none; border: 1px solid #dde3ec; background: none; border-radius: 10px; padding: 6px 12px; cursor: pointer; font: inherit; color: inherit; }
  .zl-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: 14px; }
  .zl-card { appearance: none; text-align: left; border: 1.5px solid #dde3ec; background: #fff; color: inherit; border-radius: 14px; padding: 0; overflow: hidden; cursor: pointer; display: grid; font: inherit; }
  .zl-card:hover { border-color: #2f5bd3; }
  .zl-card[aria-current="true"] { border-color: #2f5bd3; box-shadow: 0 0 0 2px #2f5bd3; }
  .zl-card img { width: 100%; aspect-ratio: 16 / 10; object-fit: cover; object-position: top; display: block; background: #eef1f5; border-bottom: 1px solid #dde3ec; }
  .zl-card span { padding: 10px 14px 12px; display: grid; gap: 2px; }
  .zl-card b { font-size: 16px; display: flex; justify-content: space-between; gap: 8px; }
  .zl-card b em { font-style: normal; font-size: 12px; color: #2f5bd3; }
  .zl-card small { color: #5a6880; font-size: 13px; }
  @media (prefers-color-scheme: dark) {
    .zl-box, .zl-card { background: #131c2b; color: #e6ecf5; } .zl-card, .zl-x { border-color: #253247; }
    .zl-head p, .zl-card small { color: #93a0b5; } .zl-card img { background: #0d1420; border-color: #253247; }
  }`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  const btn = document.createElement("button"); btn.className = "zl-btn"; btn.type = "button"; btn.textContent = "Layout";
  const back = document.createElement("div"); back.className = "zl-back"; back.hidden = true;
  back.innerHTML = `<div class="zl-box" role="dialog" aria-modal="true" aria-label="Choose a home page layout">
    <div class="zl-head"><h2>Choose your layout</h2><p>It dresses the home page and every other page on Zero xG. Saved on this device; change it whenever you like.</p><button class="zl-x" type="button">Close</button></div>
    <div class="zl-grid">${L.map((l) => `<button class="zl-card" type="button" data-k="${l.k}" aria-current="${l.k === cur}">
      <img src="${ROOT}icons/layouts/${l.k}.webp" alt="" loading="lazy"><span><b>${l.name}${l.k === cur ? "<em>In use</em>" : l.k === DEF ? "<em>Default</em>" : ""}</b><small>${l.note}</small></span></button>`).join("")}</div></div>`;
  document.body.append(btn, back);
  const open = () => { back.hidden = false; back.querySelector(".zl-x").focus(); };
  const close = () => { back.hidden = true; btn.focus(); };
  btn.addEventListener("click", open);
  back.addEventListener("click", (e) => { if (e.target === back || e.target.closest(".zl-x")) close(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !back.hidden) close(); });
  back.querySelectorAll(".zl-card").forEach((c) => c.addEventListener("click", () => {
    const l = L.find((x) => x.k === c.dataset.k);
    try { localStorage.setItem("zxg:layout", l.k); } catch (e) { /* not saved */ }
    if (window.ZXG_INNER && window.zxgSkin) {      // leagues, matches, trivia: re-dress this page, stay here
      zxgSkin(l.k); close();
      back.querySelectorAll(".zl-card").forEach((x) => { x.setAttribute("aria-current", String(x.dataset.k === l.k)); });
      return;
    }
    if (l.k === cur) { close(); return; }
    location.href = l.href;
  }));
})();
