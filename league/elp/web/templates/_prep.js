/* Shared data prep for the home-page template previews. */
async function zxgModel() {
  const D = await loadData("../../league/data.json");
  const club = (n) => D.clubs[n] || { short: n, tla: n.slice(0, 3).toUpperCase(), c: ["#8b97a8", "#ffffff"] };
  const now = Date.now();
  const future = D.fixtures.filter((f) => f.p && f.p[0] != null && new Date(f.ko) > now).sort((a, b) => new Date(a.ko) - new Date(b.ko));
  const soon = future.filter((f) => new Date(f.ko) - now < 3 * 864e5);
  const up = (soon.length >= 4 ? soon : future).slice(0, 10);
  const top = (f) => Math.max(...f.p);
  const close = up.slice().sort((a, b) => top(a) - top(b))[0];
  const fav = up.slice().sort((a, b) => top(b) - top(a))[0];
  const feature = up.find((f) => (club(f.home).strength || 0) + (club(f.away).strength || 0) > 0.6) || close || up[0];
  const races = D.leagues.map((L) => ({ code: L.code, name: L.name, played: L.played, left: Math.round(L.left * 2 / L.teams.length),
    teams: L.teams.slice().sort((a, b) => b.title - a.title).slice(0, 3) }));
  const week = (D.weeks || []).find((w) => w.current);
  const scorers = week ? week.players.slice(0, 6) : [];
  const shoe = D.leagues.map((L) => (L.scorers || [])[0]).filter(Boolean).sort((a, b) => b.goals - a.goals);
  const B = D.backtest || {};
  const next = (() => { const ist = 5.5 * 3600e3, day = 864e5; return Math.floor((now + ist) / day) * day + day - ist; })();
  const link = (f) => "../../league/#/m/" + encodeURIComponent(f.id);
  const fav3 = (f) => { const i = f.p.indexOf(top(f)); return i === 1 ? "Draw" : club(i === 0 ? f.home : f.away).short; };
  return { D, club, up, close, fav, feature, races, scorers, shoe, B, next, link, top, fav3, names: D.names };
}
