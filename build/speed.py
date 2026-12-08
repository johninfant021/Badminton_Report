"""Speed layer, loaded last: removes the costliest drawing work on the Arena page.

What it takes away, and why:
- backdrop-filter blur on ~560 elements (every card, table header cell and number cell). The page
  behind them is a near-solid dark colour, so the blur added almost nothing visible, but every
  blurred element has to be re-blurred on every frame while the page scrolls. Only the sticky nav
  keeps a (lighter) blur; popups are left alone.
- the slowly drifting background glow (body::before) had grown to the full page height (~8000px)
  and was animated forever; it is now a still, screen-sized layer.
- the moving scan line over the whole screen (hud-bg::after), which kept the GPU busy even when
  nothing else moved.
"""

SPEED_CSS = r"""
/* =====================================================================
   SPEED — cut the drawing cost of scrolling
   ===================================================================== */
body.bx-web *:not(.ar-nav):not(.wp):not(.wp *):not(.hud-modal *),
body.bx-web *::before, body.bx-web *::after { -webkit-backdrop-filter: none !important; backdrop-filter: none !important; }
.ar-nav.is-stuck, .ar-nav { -webkit-backdrop-filter: blur(10px) !important; backdrop-filter: blur(10px) !important; }

/* cards lose the blur, so give their fill a touch more body to keep the same look */
.bx-card, .ar-stat, .bx-kpi, .bx-pr-verdict, .rc-table, .rc-matches, .rc-champ, .bx-callout { background-color: rgba(17, 23, 34, .86); }
.bx-tip { background-color: rgba(10, 13, 20, .96); }

body.bx-web::before, body::before { position: fixed !important; inset: 0 !important; width: auto !important; height: auto !important;
  animation: none !important; filter: none !important; transform: none !important; will-change: auto !important; }
.hud-bg::after { animation: none !important; display: none !important; }
.hud-bg::before { animation: none !important; }
"""
