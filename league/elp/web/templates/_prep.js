/* Shared data prep for every home-page layout. ZXG_ROOT is "./" on the site root, "../../" under /templates/. */
const ROOT = window.ZXG_ROOT || "./";
const KITS = {   // shirt patterns for the sticker and scarf layouts; anything not listed is a plain shirt
  stripes: ["Brentford", "Sunderland", "Newcastle", "Crystal Palace", "Athletic Club", "Atlético", "Barcelona", "Espanyol",
    "Real Betis", "Juventus", "Internazionale", "AC Milan", "Atalanta", "Udinese", "Bologna", "OGC Nice", "Lecce", "Sassuolo"],
  halves: ["Genoa", "Cagliari"], sash: ["Rayo"], band: ["Stuttgart", "Paris Saint-Germain"], diagonal: ["Monaco"]
};
function kitOf(name) {
  for (const [k, list] of Object.entries(KITS)) if (list.some((x) => name.includes(x))) return k;
  return "plain";
}
function lum(hex) {
  const n = parseInt((hex || "#888888").slice(1), 16);
  const c = [n >> 16, (n >> 8) & 255, n & 255].map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; });
  return .2126 * c[0] + .7152 * c[1] + .0722 * c[2];
}
const onColor = (bg) => lum(bg) > .36 ? "#111318" : "#ffffff";
const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
/* the club's second colour as text on its first, unless the pair is hard to read */
const textOn = (bg, want) => contrast(bg, want) >= 3 ? want : onColor(bg);
/* CSS background for a club's shirt: primary and secondary colour in the club's pattern */
function kitCss(name, colours, scale) {
  const [a, b] = colours, s = scale || 1;
  switch (kitOf(name)) {
    case "stripes": return `repeating-linear-gradient(90deg, ${a} 0 ${14 * s}px, ${b} ${14 * s}px ${28 * s}px)`;
    case "halves": return `linear-gradient(90deg, ${a} 0 50%, ${b} 50% 100%)`;
    case "sash": return `linear-gradient(135deg, ${a} 0 38%, ${b} 38% 52%, ${a} 52% 100%)`;
    case "band": return `linear-gradient(90deg, ${a} 0 40%, ${b} 40% 60%, ${a} 60% 100%)`;
    case "diagonal": return `linear-gradient(135deg, ${a} 0 50%, ${b} 50% 100%)`;
    default: return `linear-gradient(90deg, ${b} 0 9%, ${a} 9% 91%, ${b} 91% 100%)`;
  }
}
async function zxgModel() {
  const D = await loadData(ROOT + "league/data.json");
  modelPicker(D, () => location.reload());
  const club = (n) => D.clubs[n] || { short: n, tla: n.slice(0, 3).toUpperCase(), c: ["#8b97a8", "#ffffff"], strength: 0 };
  const now = Date.now();
  const future = D.fixtures.filter((f) => f.p && f.p[0] != null && new Date(f.ko) > now).sort((a, b) => new Date(a.ko) - new Date(b.ko));
  const soon = future.filter((f) => new Date(f.ko) - now < 3 * 864e5);
  const up = (soon.length >= 6 ? soon : future).slice(0, 12);
  const top = (f) => Math.max(...f.p);
  const close = up.slice().sort((a, b) => top(a) - top(b))[0];
  const fav = up.slice().sort((a, b) => top(b) - top(a))[0];
  const pull = (f) => (club(f.home).strength || 0) + (club(f.away).strength || 0) - Math.abs(f.p[0] - f.p[2]);
  const feature = up.slice(0, 10).sort((a, b) => pull(b) - pull(a))[0];
  const races = D.leagues.map((L) => ({ code: L.code, name: L.name, played: L.played, left: Math.round(L.left * 2 / L.teams.length),
    teams: L.teams.slice().sort((a, b) => b.title - a.title).slice(0, 4) }));
  const week = (D.weeks || []).find((w) => w.current);
  const scorers = week ? week.players.slice(0, 8) : [];
  const B = D.backtest || {};
  const next = (() => { const ist = 5.5 * 3600e3, day = 864e5; return Math.floor((now + ist) / day) * day + day - ist; })();
  const link = (f) => ROOT + "league/#/m/" + encodeURIComponent(f.id);
  const pick = (f) => { const i = f.p.indexOf(top(f)); return { i, who: i === 1 ? "Draw" : club(i === 0 ? f.home : f.away).short }; };
  const season = new Date(Date.UTC(2026, 7, 1));
  const issue = Math.max(1, Math.floor((now - season) / 864e5) + 1);
  return { D, club, up, close, fav, feature, races, scorers, B, next, link, top, pick, issue, names: D.names, kitCss, onColor, textOn };
}
