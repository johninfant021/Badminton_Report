"""Esports layer for the report sections that still read like a document.

1. Per-player text lists become visual widgets drawn from the same embedded data as the charts:
   week extremes (with a weekly sparkline), form meter (last 20 vs season), rising / falling / steady
   board, best and worst partner, easiest and hardest opponent. The original sentences are kept under
   an "Analyst notes" toggle, so nothing is lost.
2. Every other text list in a card is laid out as intel tiles with neon stat pills.
3. Tables become HUD rows, with plus / minus values in green / red.
No data or analysis changes here: presentation only.
"""

ES_CSS = r"""
/* =====================================================================
   ESPORTS v2 — widgets, intel tiles, HUD tables
   ===================================================================== */
.es-w { display: grid; gap: 8px; margin-top: 4px; }
.es-row {
  position: relative; display: grid; grid-template-columns: minmax(150px, 190px) minmax(0, 1fr) minmax(0, 1fr) minmax(120px, 190px); align-items: center; gap: 10px;
  padding: 10px 12px; border-radius: 14px; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 10%, rgba(8, 11, 18, .7)), rgba(8, 11, 18, .55) 40%);
  border: 1px solid color-mix(in srgb, var(--pc) 22%, var(--ar-line)); transition: border-color .2s ease, transform .2s var(--ar-ease), background .2s ease;
}
.es-row::before { content: ""; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 0 3px 3px 0; background: var(--pc); box-shadow: 0 0 10px var(--pc); }
.es-row:hover { border-color: color-mix(in srgb, var(--pc) 60%, transparent); transform: translateX(3px); }
.es-who { display: flex; align-items: center; gap: 10px; min-width: 0; padding-left: 4px; }
.es-av { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; flex: none; box-shadow: 0 0 0 2px var(--pc), 0 0 14px -4px var(--pc); background: #0d121b; }
.es-who b { font-family: var(--ar-h); font-size: 13.5px; font-weight: 800; letter-spacing: .05em; text-transform: uppercase; color: var(--ar-fg); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.es-who small { display: block; font-size: 10.5px; color: var(--ar-mut); letter-spacing: .04em; text-transform: none; font-family: var(--m-body); font-weight: 600; }
.es-chip { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 2px 10px; min-width: 0; padding: 7px 10px; border-radius: 11px;
  background: rgba(8, 11, 18, .6); border: 1px solid var(--ar-line); }
.es-chip small { grid-column: 1 / -1; font-size: 9px; font-weight: 800; letter-spacing: .2em; text-transform: uppercase; color: var(--ar-mut); }
.es-chip .k { font-family: var(--ar-h); font-size: 13px; font-weight: 800; color: var(--ar-fg); white-space: nowrap; display: flex; align-items: center; gap: 6px; min-width: 0; overflow: hidden; text-overflow: ellipsis; }
.es-chip .k img { width: 20px; height: 20px; border-radius: 50%; object-fit: cover; flex: none; }
.es-chip .r { font-size: 12px; color: #C9D1DD; white-space: nowrap; font-variant-numeric: tabular-nums; }
.es-chip .v { font-family: var(--ar-h); font-size: 13.5px; font-weight: 800; white-space: nowrap; font-variant-numeric: tabular-nums; }
.es-chip.up { border-color: rgba(198, 255, 0, .32); background: linear-gradient(90deg, rgba(198, 255, 0, .09), rgba(8, 11, 18, .6)); }
.es-chip.up small, .es-chip.up .v { color: var(--ar-lime); }
.es-chip.dn { border-color: rgba(255, 77, 109, .34); background: linear-gradient(90deg, rgba(255, 77, 109, .09), rgba(8, 11, 18, .6)); }
.es-chip.dn small, .es-chip.dn .v { color: #FF8FA3; }
.es-chip.na { opacity: .55; }
/* weekly sparkline */
.es-spark { display: flex; align-items: center; gap: 3px; height: 40px; padding: 0 2px; }
.es-spark i { position: relative; flex: 1; height: 100%; min-width: 4px; }
.es-spark i::before { content: ""; position: absolute; left: 0; right: 0; bottom: 50%; height: var(--h); border-radius: 3px 3px 0 0; background: var(--ar-lime); box-shadow: 0 0 6px rgba(198, 255, 0, .45); }
.es-spark i.n::before { bottom: auto; top: 50%; border-radius: 0 0 3px 3px; background: var(--ar-red); box-shadow: 0 0 6px rgba(255, 77, 109, .4); }
.es-spark i.x::before { opacity: .35; }
.es-spark i.b::before { outline: 2px solid #fff; outline-offset: 1px; }
.es-spark i::after { content: ""; position: absolute; left: -2px; right: -2px; top: 50%; height: 1px; background: rgba(137, 147, 164, .25); }
/* form meter */
.es-meter { grid-column: 2 / 4; position: relative; height: 34px; border-radius: 10px; background: rgba(8, 11, 18, .6); border: 1px solid var(--ar-line); overflow: hidden; }
.es-meter::before { content: ""; position: absolute; left: 50%; top: 4px; bottom: 4px; width: 1px; background: rgba(137, 147, 164, .4); }
.es-meter .bar { position: absolute; top: 9px; height: 16px; border-radius: 6px; }
.es-meter .bar.up { background: linear-gradient(90deg, rgba(198, 255, 0, .35), var(--ar-lime)); box-shadow: 0 0 12px rgba(198, 255, 0, .45); }
.es-meter .bar.dn { background: linear-gradient(270deg, rgba(255, 77, 109, .35), var(--ar-red)); box-shadow: 0 0 12px rgba(255, 77, 109, .4); }
.es-meter .tick { position: absolute; top: 4px; bottom: 4px; width: 3px; margin-left: -1.5px; border-radius: 2px; background: #fff; box-shadow: 0 0 8px rgba(255, 255, 255, .8); }
.es-meter .lab { position: absolute; top: 50%; transform: translateY(-50%); font-family: var(--ar-h); font-size: 11.5px; font-weight: 800; color: #fff; text-shadow: 0 1px 4px #000; white-space: nowrap; }
.es-delta { justify-self: end; font-family: var(--ar-h); font-size: 13px; font-weight: 800; padding: 6px 10px; border-radius: 10px; white-space: nowrap; }
.es-delta.up { color: #0a0f00; background: var(--ar-lime); box-shadow: 0 0 14px -2px rgba(198, 255, 0, .7); }
.es-delta.dn { color: #fff; background: rgba(255, 77, 109, .3); border: 1px solid rgba(255, 77, 109, .6); }
.es-delta.eq { color: var(--ar-fg); background: rgba(137, 147, 164, .16); }
.es-key { display: flex; flex-wrap: wrap; gap: 14px; font-size: 11px; color: var(--ar-mut); margin: 2px 0 4px; }
.es-key span { display: inline-flex; align-items: center; gap: 6px; }
.es-key i { display: inline-block; width: 14px; height: 8px; border-radius: 3px; }
/* rising / falling / steady board */
.es-tiers { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.es-tier { border-radius: 16px; padding: 12px; background: rgba(8, 11, 18, .55); border: 1px solid var(--tc-l); box-shadow: inset 0 0 30px -14px var(--tc); min-width: 0; }
.es-tier h4 { margin: 0 0 10px; display: flex; align-items: center; gap: 8px; font-family: var(--ar-h); font-size: 13px; letter-spacing: .2em; color: var(--tc); text-shadow: 0 0 12px var(--tc-l); }
.es-tier h4 .n { margin-left: auto; font-size: 11px; color: var(--ar-mut); letter-spacing: .08em; }
.es-tier.t-up { --tc: #C6FF00; --tc-l: rgba(198, 255, 0, .35); }
.es-tier.t-dn { --tc: #FF6B85; --tc-l: rgba(255, 77, 109, .35); }
.es-tier.t-eq { --tc: #00D9FF; --tc-l: rgba(0, 217, 255, .3); }
.es-tile { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 10px; padding: 9px 10px; border-radius: 12px; margin-top: 8px;
  background: rgba(17, 23, 34, .8); border: 1px solid color-mix(in srgb, var(--pc) 25%, var(--ar-line)); }
.es-tile b { font-family: var(--ar-h); font-size: 13px; font-weight: 800; letter-spacing: .04em; text-transform: uppercase; display: block; }
.es-tile small { font-size: 11px; color: var(--ar-mut); }
.es-tile .v { font-family: var(--ar-h); font-weight: 800; font-size: 14px; color: var(--tc); }
.es-tile .es-av { width: 32px; height: 32px; }
/* analyst notes toggle */
.es-notes { margin-top: 12px; border-radius: 12px; border: 1px dashed rgba(137, 147, 164, .25); background: rgba(8, 11, 18, .35); }
.es-notes > summary { cursor: pointer; list-style: none; padding: 10px 14px; font-size: 11px; font-weight: 800; letter-spacing: .18em; text-transform: uppercase; color: var(--ar-cyan); display: flex; align-items: center; gap: 8px; }
.es-notes > summary::-webkit-details-marker { display: none; }
.es-notes > summary::before { content: "\25B8"; transition: transform .2s ease; }
.es-notes[open] > summary::before { transform: rotate(90deg); }
.es-notes > :not(summary) { padding: 0 14px 12px; }

/* ---------------- intel tiles: every remaining text list in a card ---------------- */
.bx-card .bx-list:not(.bx-ol) { list-style: none; padding: 0; margin: 4px 0 0; display: grid; gap: 8px; }
.bx-card.bx-wide .bx-list:not(.bx-ol) { grid-template-columns: repeat(auto-fill, minmax(min(100%, 430px), 1fr)); }
.bx-card .bx-list > li {
  position: relative; margin: 0; padding: 11px 14px 11px 16px !important; border-radius: 12px; line-height: 1.55; font-size: 13.5px; color: #BCC5D3;
  background: linear-gradient(180deg, rgba(23, 31, 46, .55), rgba(12, 16, 25, .55)); border: 1px solid var(--ar-line);
  transition: border-color .2s ease, background .2s ease;
}
.bx-card .bx-list > li:hover { border-color: rgba(0, 217, 255, .3); background: linear-gradient(180deg, rgba(23, 31, 46, .75), rgba(12, 16, 25, .7)); }
.bx-card .bx-list > li::before { left: 0 !important; top: 12px !important; bottom: 12px !important; width: 3px !important; height: auto !important; border-radius: 0 3px 3px 0 !important; transform: none !important; margin: 0 !important; }
.bx-card .bx-list > li > b:first-child { display: block; margin-bottom: 3px; color: var(--ar-fg); font-family: var(--ar-h); font-size: 12.5px; font-weight: 800; letter-spacing: .04em; text-transform: uppercase; line-height: 1.35; }
.bx-card .bx-list > li > b.has-ph:first-child { display: flex; }
.bx-card .bx-list b[data-draw="f"], .bx-card .bx-list b[data-draw="v"], .bx-findings b[data-draw="f"] {
  display: inline-block; padding: 0 6px; margin: 0 1px; border-radius: 6px; line-height: 1.45; font-weight: 700; font-variant-numeric: tabular-nums;
  color: var(--ar-fg); background: rgba(0, 217, 255, .1); box-shadow: inset 0 0 0 1px rgba(0, 217, 255, .22);
}
.bx-card .bx-list b[data-draw].es-pos, .bx-findings b[data-draw].es-pos { color: var(--ar-lime); background: rgba(198, 255, 0, .09); box-shadow: inset 0 0 0 1px rgba(198, 255, 0, .26); }
.bx-card .bx-list b[data-draw].es-neg, .bx-findings b[data-draw].es-neg { color: #FF8FA3; background: rgba(255, 77, 109, .1); box-shadow: inset 0 0 0 1px rgba(255, 77, 109, .28); }

/* ---------------- HUD tables ---------------- */
.bx-table { border-collapse: separate !important; border-spacing: 0 5px !important; }
.bx-table tbody td { background: rgba(17, 23, 34, .72) !important; border-bottom: 0 !important; border-top: 1px solid transparent; }
.bx-table tbody td:first-child { border-radius: 10px 0 0 10px; }
.bx-table tbody td:last-child { border-radius: 0 10px 10px 0; }
.bx-table tbody tr:hover td { background: rgba(0, 217, 255, .08) !important; }
.bx-table td.es-pos { color: var(--ar-lime) !important; font-weight: 700; }
.bx-table td.es-neg { color: #FF8FA3 !important; font-weight: 700; }
.bx-table thead th { border-bottom: 0 !important; }

/* rows adapt to their own card's width (half-width cards, tablets, phones) */
.es-wrap { container-type: inline-size; }
@container (max-width: 820px) {
  .es-row { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); row-gap: 8px; }
  .es-row .es-who { grid-column: 1; grid-row: 1; }
  .es-row .es-spark, .es-row .es-delta { grid-column: 2; grid-row: 1; justify-self: end; }
  .es-row .es-spark { justify-self: stretch; height: 34px; }
  .es-row .es-chip { grid-row: 2; }
  .es-row .es-meter { grid-column: 1 / -1; grid-row: 2; }
  .es-tiers { grid-template-columns: 1fr; }
}
@container (max-width: 430px) {
  .es-row { grid-template-columns: minmax(0, 1fr); }
  .es-row .es-who, .es-row .es-spark, .es-row .es-delta, .es-row .es-chip, .es-row .es-meter { grid-column: 1; grid-row: auto; justify-self: stretch; }
  .es-row .es-delta { justify-self: start; }
}
"""

ES_JS = r"""
(() => {
const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
const rows = (n) => { try { return dash.data(n).data || []; } catch (e) { return []; } };
const P = ['Anto', 'Jothi Sai', 'John', 'Pawan', 'Dinesh', 'Pratap', 'Bhanu'];
const col = (p) => `var(--series-${P.indexOf(p) + 1})`;
const sg = (x, d = 2) => (x > 0 ? '+' : x < 0 ? '−' : '±') + Math.abs(x).toFixed(d);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const EST = rows('estimates'), PLY = rows('players'), WK = rows('weekly'), CMP = rows('comparison'), PRT = rows('partners'), OPP = rows('opponents');
if (!EST.length) return;
const byP = (arr) => Object.fromEntries(arr.map((r) => [r.player, r]));
const E = byP(EST), PL = byP(PLY), C = byP(CMP);
const order = [...P].sort((a, b) => (E[a]?.overall_rank || E[a]?.adj_rank || 9) - (E[b]?.overall_rank || E[b]?.adj_rank || 9));
const av = (p, cls = 'es-av') => `<img class="${cls}" data-ph-avatar="${esc(p)}" alt="">`;
const who = (p, sub) => `<span class="es-who">${av(p)}<span><b>${esc(p)}</b>${sub ? `<small>${sub}</small>` : ''}</span></span>`;

function cardByTitle(t) { return $$('.bx-card').find((c) => ($('.bx-card-head h3', c)?.textContent || '').trim() === t); }
function mount(title, html) {
  const card = cardByTitle(title); if (!card || card.dataset.es) return;
  card.dataset.es = '1';
  const head = $('.bx-card-head', card);
  const notes = document.createElement('details'); notes.className = 'es-notes';
  notes.innerHTML = '<summary>Analyst notes</summary>';
  [...card.children].filter((n) => n !== head).forEach((n) => notes.appendChild(n));
  const w = document.createElement('div'); w.className = 'es-wrap'; w.innerHTML = html;
  card.append(w, notes);
}

/* 1. week extremes with a weekly sparkline */
(() => {
  const weeks = [...new Set(WK.map((r) => r.week))].sort((a, b) => a - b);
  const max = Math.max(1, ...WK.map((r) => Math.abs(r.adj)));
  const out = order.map((p) => {
    const ws = WK.filter((r) => r.player === p); const ok = ws.filter((r) => r.P >= 8);
    if (!ok.length) return '';
    const b = ok.reduce((a, r) => (r.adj > a.adj ? r : a)), w = ok.reduce((a, r) => (r.adj < a.adj ? r : a));
    const spark = weeks.map((k) => {
      const r = ws.find((x) => x.week === k);
      if (!r) return '<i class="x" style="--h:0%" title="Week ' + k + ': did not play"></i>';
      const h = Math.max(4, Math.abs(r.adj) / max * 50).toFixed(1) + '%';
      return `<i class="${r.adj < 0 ? 'n' : ''}${r.P < 8 ? ' x' : ''}${r === b || r === w ? ' b' : ''}" style="--h:${h}" title="Week ${k}: ${r.record}, adjusted ${sg(r.adj)}"></i>`;
    }).join('');
    return `<div class="es-row" style="--pc:${col(p)}">${who(p, ws.length + ' weeks played')}`
      + `<span class="es-chip up"><small>Best week</small><span class="k">Week ${b.week}</span><span class="r">${b.record}</span><span class="v">${sg(b.adj)}</span></span>`
      + `<span class="es-chip dn"><small>Worst week</small><span class="k">Week ${w.week}</span><span class="r">${w.record}</span><span class="v">${sg(w.adj)}</span></span>`
      + `<span class="es-spark" aria-label="Adjusted performance by week">${spark}</span></div>`;
  }).join('');
  mount('Best and worst week', `<div class="es-key"><span><i style="background:var(--ar-lime)"></i>adjusted per match, by week</span><span><i style="background:transparent;outline:2px solid #fff"></i>best and worst</span><span><i style="background:rgba(198,255,0,.35)"></i>under 8 matches (not eligible)</span></div><div class="es-w">${out}</div>`);
})();

/* 2. form meter: last 20 against the season */
(() => {
  const span = Math.max(1, ...PLY.flatMap((r) => [Math.abs(r.recent_dpm), Math.abs(r.dpm)])) * 1.1;
  const x = (v) => 50 + v / span * 50;
  const out = order.map((p) => {
    const r = PL[p]; if (!r) return '';
    const d = r.recent_dpm - r.dpm; const cls = d > 0.25 ? 'up' : (d < -0.25 ? 'dn' : 'eq');
    const a = Math.min(x(0), x(r.recent_dpm)), b = Math.max(x(0), x(r.recent_dpm));
    const lab = r.recent_dpm >= 0 ? `left:calc(${b}% + 8px)` : `right:calc(${100 - a}% + 8px)`;
    return `<div class="es-row" style="--pc:${col(p)}">${who(p, 'Last 20: ' + r.recent_record)}`
      + `<span class="es-meter" title="Last 20: ${sg(r.recent_dpm)} per match; season ${sg(r.dpm)}"><span class="bar ${r.recent_dpm >= 0 ? 'up' : 'dn'}" style="left:${a}%;width:${(b - a).toFixed(1)}%"></span>`
      + `<span class="tick" style="left:${x(r.dpm).toFixed(1)}%" title="Season ${sg(r.dpm)}"></span><span class="lab" style="${lab}">${sg(r.recent_dpm)}</span></span>`
      + `<span class="es-delta ${cls}">${d > 0.25 ? '▲' : d < -0.25 ? '▼' : '●'} ${sg(d)} vs season</span></div>`;
  }).join('');
  mount('Recent form against the season', `<div class="es-key"><span><i style="background:var(--ar-lime)"></i>last 20, points per match</span><span><i style="background:#fff;width:4px"></i>season average</span></div><div class="es-w">${out}</div>`);
})();

/* 3. rising / falling / steady */
(() => {
  // the report's own trend label decides the column
  const tier = (p) => { const t = (C[p]?.trend || '').toLowerCase(); return /improv|rising|climb|surg/.test(t) ? 'up' : (/slump|declin|slip|dip|cool|fall|drop/.test(t) ? 'dn' : 'eq'); };
  const now = (p) => (E[p].recent_adj ?? E[p].adj) - E[p].adj;   // current (recency-weighted) level minus season level
  const T = { up: [], dn: [], eq: [] }; order.forEach((p) => T[tier(p)].push(p));
  T.up.sort((a, b) => now(b) - now(a)); T.dn.sort((a, b) => now(a) - now(b));
  const box = (k, title, icon) => `<div class="es-tier t-${k}"><h4>${icon} ${title}<span class="n">${T[k].length}</span></h4>`
    + T[k].map((p) => `<div class="es-tile" style="--pc:${col(p)}">${av(p)}<span><b>${esc(p)}</b><small>${esc(C[p]?.trend || '')} · halves ${sg(E[p].change)} · trend ${sg(E[p].trend21, 1)}</small></span>`
      + `<span class="v" style="color:${now(p) > 0.05 ? 'var(--ar-lime)' : now(p) < -0.05 ? '#FF8FA3' : 'var(--ar-fg)'}" title="Current level minus season level">${sg(now(p))}</span></div>`).join('')
    + (T[k].length ? '' : '<p class="bx-note">Nobody right now.</p>') + '</div>';
  mount('Who is improving, declining or holding steady', `<div class="es-tiers">${box('up', 'RISING', '▲')}${box('dn', 'FALLING', '▼')}${box('eq', 'STEADY', '●')}</div><p class="bx-note" style="margin-top:10px">Columns follow each player’s trend label in the report. The big number is current form (recency-weighted estimate) minus season level, in points per match; halves is the change between the first and second half of the season.</p>`);
})();

/* 4. best and worst partner */
(() => {
  const out = order.map((p) => {
    const ps = PRT.filter((r) => r.player === p && r.P >= 10); if (!ps.length) return '';
    const b = ps.reduce((a, r) => (r.dpm > a.dpm ? r : a)), w = ps.reduce((a, r) => (r.dpm < a.dpm ? r : a));
    const chip = (r, k, l) => `<span class="es-chip ${k}" style="--pc:${col(r.partner)}"><small>${l}</small><span class="k">${av(r.partner, '')}${esc(r.partner)}</span><span class="r">${r.record}</span><span class="v">${sg(r.dpm)}</span></span>`;
    const up = E[p]?.uplift; const sub = up == null ? '' : `Partners ${sg(up)} per match with ${p.split(' ')[0]}`;
    return `<div class="es-row" style="--pc:${col(p)}">${who(p, sub)}${chip(b, 'up', 'Best partner')}${chip(w, 'dn', 'Weakest partner')}<span class="es-delta ${up > 0.25 ? 'up' : up < -0.25 ? 'dn' : 'eq'}">${up > 0 ? '▲' : '▼'} uplift ${sg(up || 0)}</span></div>`;
  }).join('');
  mount('Best and worst partner for each player', `<div class="es-key"><span>Points difference per match with that partner · 10 or more matches together</span></div><div class="es-w">${out}</div>`);
})();

/* 5. easiest and hardest opponent */
(() => {
  const out = order.map((p) => {
    const os = OPP.filter((r) => r.player === p && r.P >= 15); if (!os.length) return '';
    const e = os.reduce((a, r) => (r.win_pct > a.win_pct ? r : a)), h = os.reduce((a, r) => (r.win_pct < a.win_pct ? r : a));
    const chip = (r, k, l) => `<span class="es-chip ${k}" style="--pc:${col(r.opponent)}"><small>${l}</small><span class="k">${av(r.opponent, '')}${esc(r.opponent)}</span><span class="r">${r.record}</span><span class="v">${Math.round(r.win_pct * 100)}%</span></span>`;
    const pl = PL[p];
    return `<div class="es-row" style="--pc:${col(p)}">${who(p, pl ? 'Season ' + pl.record : '')}${chip(e, 'up', 'Easiest opponent')}${chip(h, 'dn', 'Hardest opponent')}<span class="es-delta eq">${os.length} rivals ≥ 15 games</span></div>`;
  }).join('');
  mount('Each player’s matchups', `<div class="es-key"><span>Win rate in matches with that player on the other side · 15 or more meetings</span></div><div class="es-w">${out}</div>`);
})();

/* 6. signed numbers in tables and text lists: green / red */
// intel tiles put the bold lead on its own line: drop the ":" or "." that used to join it to the sentence
$$('.bx-card .bx-list > li > b:first-child').forEach((b) => {
  const t = b.nextSibling; if (t && t.nodeType === 3) t.textContent = t.textContent.replace(/^\s*[:.—–-]\s*/, '');
  b.textContent.trim().endsWith('.') && b.lastChild?.nodeType === 3 && (b.lastChild.textContent = b.lastChild.textContent.replace(/\.\s*$/, ''));
});
const POS = /^\+\d/, NEG = /^[−-]\d/;
const tagCell = (td) => { const t = td.textContent.trim(); td.classList.toggle('es-pos', POS.test(t)); td.classList.toggle('es-neg', NEG.test(t)); };
const LISTB = '.bx-list b[data-draw], .bx-findings b[data-draw]';
const tagIn = (root) => {
  if (root.nodeType !== 1) return;
  if (root.matches('.bx-table td')) tagCell(root); else if (root.matches(LISTB)) tagCell(root);
  else { root.querySelectorAll('.bx-table td').forEach(tagCell); root.querySelectorAll(LISTB).forEach(tagCell); }
};
tagIn(document.body);
// only what changes: redrawn table bodies and figures filled in after load
let pend = new Set(), q = 0;
new MutationObserver((recs) => {
  for (const r of recs) {
    const t = r.target.nodeType === 1 ? r.target : r.target.parentElement;
    if (!t) continue;
    if (t.matches('tbody, .bx-table td, ' + LISTB)) pend.add(t);
  }
  if (pend.size && !q) q = setTimeout(() => { q = 0; const s = pend; pend = new Set(); s.forEach(tagIn); }, 60);
}).observe(document.body, { childList: true, subtree: true });
})();
"""
