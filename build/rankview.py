"""Styles for the overall-ranking views: score bars, movement chips, the profile breakdown card and the compare rows.
Colours per measure are shared everywhere so a measure always looks the same."""

RANK_CSS = """
/* ---- overall ranking views ---- */
.bx-web { --m-win: #C6FF00; --m-elo: #00D9FF; --m-adj: #A78BFA; --m-tit: #FFC93C; --m-frm: #FF7AA8; }
.ob-s { display: block; height: 100%; width: var(--w); flex: 0 0 auto; }
.ob-s + .ob-s { box-shadow: inset 1.5px 0 0 rgba(8, 11, 18, .85); }
.ob-win_pct { background: var(--m-win); } .ob-elo { background: var(--m-elo); } .ob-adj { background: var(--m-adj); }
.ob-titles { background: var(--m-tit); } .ob-form10 { background: var(--m-frm); }
.ar-sbar { display: flex; height: 7px; border-radius: 6px; overflow: hidden; background: rgba(137, 147, 164, .16); }
.ar-card .ar-sbar { margin: 2px 0 0; }
.ar-card.is-in .ar-sbar .ob-s { animation: ob-grow 1s var(--ar-ease, ease-out) .25s backwards; }
@keyframes ob-grow { from { width: 0; } }
.ar-ot-t .ar-sbar { width: 96px; height: 5px; margin-top: 7px; }

/* rank movement */
.ar-mv { display: inline-flex; align-items: center; margin-left: 6px; padding: 2px 6px; border-radius: 7px; font: 800 11px/1 var(--m-body, Inter, sans-serif); letter-spacing: 0;
  color: var(--ar-mut); background: rgba(137, 147, 164, .14); }
.ar-mv.up { color: #0b1400; background: var(--ar-lime); } .ar-mv.dn { color: #fff; background: #FF4D6A; }
.ar-card.is-champ .ar-mv.eq { color: #3a2c00; background: rgba(255, 255, 255, .45); }
.ar-at-n .ar-mv { margin: 4px 0 0; display: flex; justify-content: center; }

/* leaderboard breakdown table */
.ar-ovt th small { display: block; margin-top: 3px; font: 600 10px/1 var(--m-body, Inter, sans-serif); letter-spacing: .04em; text-transform: none; color: rgba(137, 147, 164, .8); }
.ar-ot-c small em { display: block; margin-top: 3px; font-style: normal; font-weight: 700; color: var(--ar-fg); }
.ar-ovt tbody tr[data-goto-player] { cursor: pointer; }
.ar-ovt tbody tr[data-goto-player]:hover td { background: rgba(198, 255, 0, .06); }
.ar-ovt tbody tr[data-goto-player]:focus-visible td { outline: 2px solid var(--ar-lime); }
.ar-ovt td:nth-child(4) small em { color: var(--m-win); } .ar-ovt td:nth-child(5) small em { color: var(--m-elo); }
.ar-ovt td:nth-child(6) small em { color: var(--m-adj); } .ar-ovt td:nth-child(7) small em { color: var(--m-tit); } .ar-ovt td:nth-child(8) small em { color: var(--m-frm); }

/* profile: overall ranking card */
.ob { border-color: color-mix(in srgb, var(--pc) 45%, transparent) !important; }
.ob-top { display: grid; grid-template-columns: auto minmax(0, 1fr) minmax(0, 240px); gap: 18px; align-items: center; margin: 4px 0 16px; }
.ob-rank, .ob-score { display: grid; gap: 4px; }
.ob-rank small, .ob-score small, .ob-nb small { font-size: 11px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.ob-rank b { font: 800 44px/1 var(--ar-h); color: var(--pc); }
.ob-score b { font: 800 34px/1 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; } .ob-score b span { font-size: 15px; color: var(--ar-mut); margin-left: 3px; }
.ob-stack { display: flex; height: 12px; margin-top: 8px; border-radius: 7px; overflow: hidden; background: rgba(137, 147, 164, .16); }
.ob-mv { display: inline-flex; align-items: baseline; gap: 6px; font-weight: 800; font-size: 14px; color: var(--ar-mut); }
.ob-mv.up { color: var(--ar-lime); } .ob-mv.dn { color: #FF6B81; } .ob-mv small { font-weight: 600; letter-spacing: .04em; text-transform: none; font-size: 12px; }
.ob-spark { margin: 0; } .ob-spark svg { display: block; width: 100%; height: 54px; } .ob-spark polyline { fill: none; stroke: var(--pc); stroke-width: 2.2; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.ob-spark figcaption { margin-top: 4px; font-size: 12px; color: var(--ar-mut); }
.ob-w { overflow-x: auto; }
.ob-t { width: 100%; min-width: 540px; border-collapse: collapse; font-size: 14px; }
.ob-t th, .ob-t td { padding: 9px 10px; text-align: left; border-bottom: 1px solid rgba(137, 147, 164, .14); font-variant-numeric: tabular-nums; }
.ob-t thead th { font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.ob-t tbody th { font-weight: 700; } .ob-t tbody th small { display: block; margin-top: 3px; font-weight: 500; font-size: 12px; color: var(--ar-mut); }
.ob-dot { display: inline-block; width: 9px; height: 9px; margin-right: 8px; border-radius: 50%; vertical-align: 1px; }
.ob-t td:nth-child(3) { white-space: nowrap; }
.ob-bar { display: inline-block; width: 70px; height: 6px; margin-right: 8px; border-radius: 4px; background: rgba(137, 147, 164, .16); vertical-align: middle; overflow: hidden; }
.ob-bar i { display: block; height: 100%; width: var(--v); background: var(--ar-fg); opacity: .7; }
.ob-c { font-weight: 800; color: var(--ar-lime); text-align: right !important; }
.ob-t tfoot th, .ob-t tfoot td { border-bottom: 0; border-top: 2px solid rgba(137, 147, 164, .3); font-weight: 800; }
.ob-t tfoot .ob-c { font-size: 18px; }
.ob-nbs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 16px; }
.ob-nb { display: grid; gap: 5px; padding: 14px; border-radius: 14px; border: 1px solid rgba(137, 147, 164, .2); background: rgba(8, 11, 18, .45);
  box-shadow: inset 3px 0 0 var(--pc, transparent); }
.ob-nb b { font-size: 17px; } .ob-nb b em { font-style: normal; color: var(--ar-mut); font-weight: 700; margin-left: 6px; }
.ob-nb > span { font-size: 13px; color: var(--ar-mut); }
.ob-nb.ob-none b { color: var(--ar-mut); }
.ob-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.ob-chips span { padding: 4px 8px; border-radius: 8px; font-size: 12px; font-weight: 700; background: rgba(137, 147, 164, .14); color: var(--ar-mut); white-space: nowrap; }
.ob-chips span.up { color: #0b1400; background: color-mix(in srgb, var(--ar-lime) 85%, transparent); }
.ob-chips span.dn { color: #fff; background: rgba(255, 77, 106, .75); }

/* compare view: score points under each ranking measure */
.vs-pts { display: block; margin-top: 4px; font: 700 11px/1 var(--m-body, Inter, sans-serif); color: var(--ar-mut); letter-spacing: 0; }
.vs-row-ov { padding: 10px 0 12px; border-bottom: 1px solid rgba(137, 147, 164, .2); }
.vs-row-ov > b { font-size: 22px !important; }
.vs-sep { margin: 14px 0 2px; font-size: 11px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.vs-row[title] { cursor: help; }

@media (max-width: 720px) {
  .ob-top { grid-template-columns: auto minmax(0, 1fr); }
  .ob-spark { grid-column: 1 / -1; }
  .ob-rank b { font-size: 36px; } .ob-score b { font-size: 28px; }
  .ob-t { min-width: 0; font-size: 13px; }
  .ob-t th, .ob-t td { padding: 8px 6px; }
  .ob-t thead th:nth-child(4), .ob-t tbody td:nth-child(4), .ob-t tfoot td:nth-child(4) { display: none; }
  .ob-t thead th:nth-child(3)::after { content: " score"; }
  .ob-bar { width: 38px; margin-right: 5px; }
  .ob-t tbody th small { font-size: 11px; }
}
@media (max-width: 560px) {
  .ob-nbs { grid-template-columns: 1fr; }
  .ob-bar { display: none; }
  .ar-mv { font-size: 10px; padding: 2px 5px; }
}
@media (prefers-reduced-motion: reduce) { .ar-card.is-in .ar-sbar .ob-s { animation: none; } }
"""
