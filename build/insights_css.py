"""Styles and the small script for insights.py."""

INSIGHTS_CSS = r"""
/* ================= insights: form guide, rivalries, season parts, milestones reached, data checks ================= */
.in-av { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc); flex: none; }

/* dashboard: form guide */
.fg { display: grid; gap: 12px; padding: 20px; border-radius: 20px; background: var(--ar-glass); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); min-width: 0; }
.fg-top { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 18px; }
.fg-top h3 { margin: 0; font: 800 17px/1.2 var(--ar-h); letter-spacing: .03em; }
.fg-top p { margin: 0; font-size: 14.5px; line-height: 1.5; color: #C9D1DD; } .fg-top p b { color: var(--ar-fg); }
.fg-h, .fg-r { display: grid; grid-template-columns: minmax(130px, 1fr) minmax(140px, 1.7fr) 120px 254px 160px; align-items: center; gap: 8px 22px; }
.fg-h { padding: 0 10px; font-size: 12.5px; font-weight: 600; color: var(--ar-mut); }
.fg-l { margin: 0; padding: 0; list-style: none; }
.fg-r { width: 100%; padding: 9px 10px; border: 0; border-top: 1px solid var(--ar-line); background: none; color: var(--ar-fg); font: inherit; text-align: left; cursor: pointer; transition: background-color .2s ease; }
.fg-r:hover { background: rgba(255, 255, 255, .04); }
.fg-r:focus-visible, .ri-c:focus-visible, .in-more:focus-visible, .sp-w:focus-visible { outline: 2px solid var(--ar-cyan); outline-offset: 2px; }
.fg-p { display: flex; align-items: center; gap: 10px; min-width: 0; } .fg-p b { font-size: 15px; font-weight: 700; white-space: nowrap; }
.fg-s { position: relative; height: 36px; margin-right: 5px; }
.fg-s svg { display: block; width: 100%; height: 100%; overflow: visible; }
.fg-s polyline { fill: none; stroke: var(--pc); stroke-width: 2; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
.fg-s i { position: absolute; right: -4px; width: 8px; height: 8px; margin-top: -4px; border-radius: 50%; background: var(--pc); }
.fg-e, .fg-w { display: flex; align-items: baseline; gap: 8px; white-space: nowrap; }
.fg-e b, .fg-w b { font: 800 16px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.fg em { font-style: normal; font-size: 13px; font-weight: 700; font-variant-numeric: tabular-nums; } .fg em.up { color: var(--ar-lime); } .fg em.dn { color: #FF8A8A; } .fg em.eq { color: var(--ar-mut); }
.fg-w em { font-weight: 600; }
.fg-d { display: flex; gap: 4px; }
.fg-d i { display: grid; place-items: center; width: 21px; height: 21px; border-radius: 6px; font: 800 10.5px/1 var(--m-body); font-style: normal; }
.fg-d .w { color: #0a0f00; background: var(--ar-lime); } .fg-d .l { color: #FFB3B3; background: rgba(255, 77, 109, .2); }
@media (max-width: 1060px) {
  .fg-h { display: none; }
  .fg-e, .fg-w { justify-content: flex-end; } .fg-e::before, .fg-w::before { font-size: 13px; color: var(--ar-mut); } .fg-e::before { content: "Elo"; } .fg-w::before { content: "Last 20"; }
  .fg-r { grid-template-columns: minmax(0, 1fr) 206px; grid-template-areas: "p e" "s w" "d d"; gap: 8px 16px; padding: 13px 4px; }
  .fg-p { grid-area: p; } .fg-s { grid-area: s; } .fg-e { grid-area: e; } .fg-w { grid-area: w; } .fg-d { grid-area: d; }
}
@media (max-width: 620px) { .fg { padding: 16px 12px; } .fg-d i { flex: 1; width: auto; max-width: 32px; } }

.in-more { justify-self: center; min-height: 44px; padding: 0 20px; border-radius: 12px; border: 1px solid var(--ar-line2); background: rgba(255, 255, 255, .04); color: var(--ar-fg); font: 700 14px/1 var(--m-body); cursor: pointer; }
.in-more:hover { border-color: var(--ar-cyan); }

/* Opponents: rivalry tracker */
.ri { margin: 40px 0 30px; }
.ri-k { justify-self: start; }
.ri-g { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 0; padding: 0; list-style: none; }
.ri-g > li[hidden] { display: none; }
.ri-c { display: grid; gap: 12px; width: 100%; height: 100%; padding: 16px; border-radius: 18px; border: 1px solid var(--ar-line); color: var(--ar-fg); font: inherit; text-align: center; cursor: pointer; transition: border-color .2s ease;
  background: radial-gradient(70% 90% at 0% 0%, color-mix(in srgb, var(--pa) 14%, transparent), transparent 70%), radial-gradient(70% 90% at 100% 0%, color-mix(in srgb, var(--pb) 14%, transparent), transparent 70%), var(--ar-glass); }
.ri-c:hover { border-color: var(--ar-cyan); }
.ri-t { display: flex; align-items: center; justify-content: space-between; min-height: 22px; } .ri-t small { margin-left: auto; font-size: 13px; color: var(--ar-mut); }
.ri-t em { padding: 5px 9px; border-radius: 6px; background: var(--ar-lime); color: #0a0f00; font: 800 11.5px/1 var(--m-body); }
.ri-v { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 8px; }
.ri-p { display: grid; justify-items: center; gap: 6px; min-width: 0; } .ri-p b { font-size: 14px; font-weight: 700; white-space: nowrap; }
.ri-p .in-av { width: 46px; height: 46px; }
.ri-s { display: flex; align-items: baseline; gap: 6px; font: 800 26px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.ri-s b:first-child { color: var(--pa); } .ri-s b:last-child { color: var(--pb); } .ri-s i { font-style: normal; color: rgba(255, 255, 255, .3); }
.ri-b { display: flex; gap: 3px; height: 7px; } .ri-b i { min-width: 4px; border-radius: 4px; background: var(--pa); } .ri-b i + i { background: var(--pb); }
.ri-f { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 12px; font-size: 13.5px; line-height: 1.4; color: #C9D1DD; }
.ri-l { display: flex; align-items: center; gap: 6px; } .ri-l small { margin-right: auto; font-size: 13px; color: var(--ar-mut); } .ri-l i { width: 14px; height: 14px; border-radius: 50%; background: var(--c); }
@media (max-width: 1000px) { .ri-g { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .ri-g { grid-template-columns: minmax(0, 1fr); } }

/* Analytics: season in three parts */
.sp-w { overflow-x: auto; border-radius: 12px; }
.sp { width: 100%; min-width: 640px; border-collapse: separate; border-spacing: 6px; table-layout: fixed; }
.sp th { padding: 8px 10px; text-align: left; font-size: 14px; font-weight: 700; color: var(--ar-fg); } .sp thead small { display: block; margin-top: 2px; font-size: 12.5px; font-weight: 500; color: var(--ar-mut); }
.sp tbody th span { display: flex; align-items: center; gap: 10px; white-space: nowrap; }
.sp td { padding: 10px 12px; border-radius: 12px; border: 1px solid transparent; background: rgba(255, 255, 255, .03); font-variant-numeric: tabular-nums; }
.sp td.best { border-color: var(--pc); background: color-mix(in srgb, var(--pc) 10%, transparent); }
.sp td b { display: block; margin-bottom: 4px; font: 800 18px/1.1 var(--ar-h); } .sp td span { display: block; font-size: 13px; line-height: 1.45; color: #B5BFCD; white-space: nowrap; }
.sp .chg { background: none; } .sp .chg b { margin: 0; } .sp .chg.up b { color: var(--ar-lime); } .sp .chg.dn b { color: #FF8A8A; }
@media (max-width: 760px) { .sp thead th:first-child, .sp tbody th { position: sticky; left: 0; z-index: 1; width: 92px; padding: 8px 6px; background: #111722; } .sp tbody th span { display: grid; gap: 4px; font-size: 13px; } }

/* History: milestones reached */
.mr-g { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; align-items: start; }
.mr-c { min-width: 0; padding: 18px; border-radius: 18px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.hs .mr-c h3 { margin: 0 0 4px; font: 800 16px/1.2 var(--ar-h); }
.mr ol { margin: 0; padding: 0; list-style: none; }
.mr li { display: grid; grid-template-columns: 52px minmax(0, 1fr); gap: 10px; padding: 12px 0; border-top: 1px solid var(--ar-line); } .mr li:first-child { border-top: 0; }
.mr-n { font: 800 20px/30px var(--ar-h); color: var(--ar-gold); font-variant-numeric: tabular-nums; }
.mr-w { display: grid; gap: 6px; }
.mr-p { display: flex; align-items: center; gap: 9px; min-height: 30px; font-size: 14px; } .mr-p b { font-weight: 700; } .mr-p small { margin-left: auto; font-size: 13px; color: var(--ar-mut); white-space: nowrap; font-variant-numeric: tabular-nums; }
.mr-p.new small { color: var(--ar-lime); font-weight: 700; }
.mr-p .in-av { width: 28px; height: 28px; }
@media (max-width: 900px) { .mr-g { grid-template-columns: minmax(0, 1fr); } }

/* Data checks */
.ck { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 28px; margin: 0; padding: 0; list-style: none; }
.ck li { display: grid; grid-template-columns: 66px minmax(0, 1fr); gap: 10px; align-items: start; padding: 11px 0; border-top: 1px solid var(--ar-line); font-size: 14px; line-height: 1.45; color: #C9D1DD; }
.ck b { display: block; color: var(--ar-fg); }
.ck em { justify-self: start; padding: 5px 8px; border-radius: 6px; font: 700 12px/1 var(--m-body); color: #0a0f00; background: var(--ar-lime); } .ck .note em { background: #FFB020; }
@media (max-width: 760px) { .ck { grid-template-columns: minmax(0, 1fr); } }

/* Versus: how a record built up */
.vx-run { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 22px 40px; }
.vx-run h4 { margin: 0 0 4px; font: 600 13px/1.3 var(--m-body); color: var(--ar-mut); } .vx-run p { margin: 0 0 14px; font-size: 14.5px; line-height: 1.5; color: var(--ar-fg); }
.vx-ch { position: relative; height: 130px; } .vx-ch svg { display: block; width: 100%; height: 100%; overflow: visible; }
.vx-ch polyline { fill: none; stroke: var(--c); stroke-width: 2.5; stroke-linejoin: round; vector-effect: non-scaling-stroke; } .vx-ch line { stroke: rgba(137, 147, 164, .45); stroke-width: 1; stroke-dasharray: 3 4; vector-effect: non-scaling-stroke; }
.vx-ax { display: flex; justify-content: space-between; margin-top: 8px; font-size: 12.5px; color: var(--ar-mut); }
.vx-run dl { display: flex; flex-wrap: wrap; gap: 10px 26px; margin: 14px 0 0; } .vx-run dt { font-size: 13px; color: var(--ar-mut); } .vx-run dd { margin: 2px 0 0; font-size: 16px; font-weight: 700; font-variant-numeric: tabular-nums; }
@media (max-width: 760px) { .vx-run { grid-template-columns: minmax(0, 1fr); } }
"""

INSIGHTS_JS = r"""
(() => {
  // rivalry tracker: most played or closest first, six or all
  const root = document.getElementById('rivalries'); if (!root) return;
  const list = root.querySelector('.ri-g'), items = [...list.children], more = root.querySelector('[data-ri-all]'), FIRST = items.filter((x) => !x.hidden).length;
  let key = 'n', all = false;
  const draw = () => {
    items.sort((a, b) => a.dataset[key] - b.dataset[key]).forEach((x, i) => { x.hidden = !all && i >= FIRST; list.append(x); });
    root.querySelectorAll('[data-ri]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.ri === key)));
    if (more) { more.textContent = all ? 'Show fewer' : `Show all ${items.length} pairs`; more.setAttribute('aria-expanded', String(all)); }
  };
  root.addEventListener('click', (e) => {
    const k = e.target.closest('[data-ri]'); if (k) { key = k.dataset.ri; draw(); return; }
    if (e.target.closest('[data-ri-all]')) { all = !all; draw(); if (!all) root.scrollIntoView({ block: 'start' }); }
  });
})();
"""
