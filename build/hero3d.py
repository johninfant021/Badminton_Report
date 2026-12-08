<<<<<<< HEAD
"""The Arena page hero, cinematic and minimal.

A thin "season live" line, the title as a huge outline that fills with colour on load, ARENA spread wide
under it, one line of text and one button in the middle of the screen. The season in numbers is a thin bar
along the bottom of the hero. The background court stays behind it.

Only background-size, letter-spacing, transform and opacity move, once, on load; prefers-reduced-motion
shows the finished state at once.
"""

HX_CSS = r"""
/* =====================================================================
   HERO — cinematic minimal
   ===================================================================== */
.hx.ar-hero { grid-template-columns: minmax(0, 1fr); padding-bottom: 128px; }
.hx .hx-in { grid-template-columns: minmax(0, 1fr); justify-items: center; text-align: center; }
.hx-l { display: grid; gap: 28px; width: 100%; max-width: 1200px; min-width: 0; justify-items: center; }

/* season live: small text between two thin lines, no pill */
.hx .ar-kicker { gap: 14px; padding: 0; border: 0; border-radius: 0; background: none; box-shadow: none; clip-path: none;
  -webkit-backdrop-filter: none; backdrop-filter: none; font-size: 11px; font-weight: 700; letter-spacing: .34em; text-transform: uppercase; color: var(--ar-mut); }
.hx .ar-kicker::before, .hx .ar-kicker::after { content: ""; width: 56px; height: 1px; flex: none; background: linear-gradient(90deg, transparent, rgba(198, 255, 0, .75)); }
.hx .ar-kicker::after { background: linear-gradient(270deg, transparent, rgba(198, 255, 0, .75)); }

/* the title: BADMINTON as a huge outline that fills from the left; ARENA spread wide beneath it */
.hx .ar-title { font-size: clamp(40px, 12vw, 176px); line-height: .9; justify-items: center; gap: .1em; transform: none; }
.hx .ar-title .t1 { color: transparent; -webkit-text-stroke: 1.5px rgba(245, 247, 250, .9); text-shadow: none;
  background: linear-gradient(180deg, #ffffff 20%, #BFC9D8) 0 0 / 100% 100% no-repeat; -webkit-background-clip: text; background-clip: text; }
.hx .ar-title .t1::before, .hx .ar-title .t1::after { display: none; }
.hx .ar-title .t2 { font-size: .3em; line-height: 1; letter-spacing: .9em; padding-left: .9em;
  background: linear-gradient(90deg, var(--ar-lime), #E9FF8A 50%, var(--ar-cyan)); -webkit-background-clip: text; background-clip: text; color: transparent;
  filter: drop-shadow(0 0 18px rgba(198, 255, 0, .35)); animation: none; }

/* one line */
.hx .ar-sub { display: block; margin: 0; padding: 10px 44px; font-size: clamp(12px, 1.3vw, 15px); letter-spacing: .5em; text-indent: .5em; text-transform: uppercase; color: #AEB8C7;
  background: linear-gradient(90deg, transparent, rgba(6, 9, 15, .85) 18%, rgba(6, 9, 15, .85) 82%, transparent); }
.hx .ar-sub::before, .hx .ar-sub::after { display: none; }

/* one button: chamfered, the glow from the row so the cut corners keep it, a light sweeping across */
.hx .ar-ctas { justify-content: center; margin-top: 4px; filter: drop-shadow(0 14px 30px rgba(198, 255, 0, .3)); }
.hx .ar-cta { position: relative; overflow: hidden; border-radius: 0; box-shadow: none; padding: 18px 34px; font-size: 13px; letter-spacing: .16em;
  clip-path: polygon(16px 0, 100% 0, 100% calc(100% - 16px), calc(100% - 16px) 100%, 0 100%, 0 16px); }
.hx-play::after { content: ""; position: absolute; top: 0; bottom: 0; left: -40%; width: 30%; transform: skewX(-20deg); pointer-events: none;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .65), transparent); animation: hx-btn 4.5s ease-in-out 3s infinite; }
@keyframes hx-btn { 0%, 70% { translate: 0 0; } 100% { translate: 520% 0; } }

/* the season in numbers: a thin bar along the bottom of the hero */
.hx .hx-stats, html.fx-3d .hx .hx-stats.fx-tilting { transform: none !important; }
.hx.ar-hero .hx-stats { position: absolute; left: 0; right: 0; bottom: 0; z-index: 3; display: flex; justify-content: center; width: auto; max-width: none; margin: 0;
  padding: 0 max(16px, env(safe-area-inset-left)); border: 0; border-top: 1px solid rgba(245, 247, 250, .09); border-radius: 0; overflow: visible; box-shadow: none;
  background: linear-gradient(180deg, rgba(6, 9, 15, .25), rgba(6, 9, 15, .88)); -webkit-backdrop-filter: blur(6px); backdrop-filter: blur(6px); }
.hx .hx-stats::after, html.fx-3d .hx .hx-stats::after { display: none; }
.hx .hx-stats > .hx-tile { display: flex; align-items: baseline; gap: 10px; padding: 20px clamp(18px, 3.4vw, 52px); border: 0 !important; background: none; }
.hx .hx-stats > .hx-tile + .hx-tile { border-left: 1px solid rgba(245, 247, 250, .09) !important; }
.hx .hx-stats b { font-size: clamp(18px, 1.9vw, 26px); color: var(--ar-fg); text-shadow: none; }
.hx .hx-stats > .hx-tile:first-child b { color: var(--ar-lime); text-shadow: 0 0 18px rgba(198, 255, 0, .35); }
.hx .hx-stats span { font-size: 10px; letter-spacing: .22em; }

/* the shuttle's rally: its own layer over the court, in front of the text, fitted like the court */
.ar-rally { position: absolute; inset: 0; z-index: 2; width: 100%; height: 100%; pointer-events: none; overflow: visible; }
.ar-rally .arc { fill: none; stroke: rgba(245, 247, 250, .1); stroke-width: 1.5; stroke-dasharray: 3 10; }
.ar-rally .sh { filter: drop-shadow(0 0 8px rgba(198, 255, 0, .7)); }
.ar-rally .sk { fill: rgba(245, 247, 250, .2); stroke: #fff; stroke-width: 1.6; stroke-linejoin: round; }
.ar-rally .ft { fill: none; stroke: rgba(245, 247, 250, .55); stroke-width: 1; }
.ar-rally .bd { fill: var(--ar-lime); }
.ar-rally .ck { fill: #F5F1E6; }
.ar-ready .ar-rally { animation: hx-rally-in .8s ease-out 1.4s backwards; }
@keyframes hx-rally-in { from { opacity: 0; } }

/* ---------------- entrance ---------------- */
.ar-ready .hx-l > * { animation: ar-rise .9s var(--ar-ease) backwards; }
.ar-ready .hx-l > :nth-child(2) { animation-delay: .1s; } .ar-ready .hx-l > :nth-child(3) { animation-delay: .5s; }
.ar-ready .hx-l > :nth-child(4) { animation-delay: .65s; }
.ar-ready .hx .hx-l { animation: none; }
.ar-ready .hx .ar-title .t1 { animation: hx-fill 1.7s cubic-bezier(.65, 0, .25, 1) .55s backwards; }
@keyframes hx-fill { from { background-size: 0% 100%; } }
.ar-ready .hx .ar-title .t2 { animation: hx-spread 1.5s cubic-bezier(.2, .8, .2, 1) .8s backwards; }
@keyframes hx-spread { from { opacity: 0; letter-spacing: .15em; padding-left: .15em; } }
.ar-ready .hx .hx-stats { animation: hx-bar 1s cubic-bezier(.2, .8, .2, 1) 1.1s backwards; }
@keyframes hx-bar { from { opacity: 0; translate: 0 100%; } }

/* ---------------- tablets and phones ---------------- */
@media (max-width: 760px) {
  .hx.ar-hero { padding-bottom: 104px; }
  .hx.ar-hero .hx-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); padding: 0; }
  .hx .hx-stats > .hx-tile { display: grid; justify-items: center; gap: 5px; padding: 14px 4px; }
  .hx .hx-stats b { font-size: 18px; }
  .hx .hx-stats span { font-size: 8.5px; letter-spacing: .1em; }
}
@media (max-width: 560px) {
  .hx-l { gap: 22px; }
  .hx .ar-kicker { font-size: 10px; letter-spacing: .24em; gap: 10px; } .hx .ar-kicker::before, .hx .ar-kicker::after { width: 26px; }
  .hx .ar-title .t1 { -webkit-text-stroke-width: 1px; }
  .hx .ar-title .t2 { font-size: .4em; letter-spacing: .6em; padding-left: .6em; }
  .hx .ar-sub { padding: 8px 16px; letter-spacing: .3em; text-indent: .3em; }
  .hx .ar-cta { padding: 16px 26px; font-size: 12px; letter-spacing: .12em; }
}
/* touch screens: the button's light rests */
@media (pointer: coarse), (max-width: 760px) {
  .hx-play::after { animation: none; opacity: 0; }
}
.ar-hero.hero-off .hx * { animation-play-state: paused !important; }
@media (prefers-reduced-motion: reduce) {
  .hx *, .hx *::before, .hx *::after { animation: none !important; transition: none !important; }
  .ar-rally { display: none; }
}
/* touch screens: no glow filter on the moving shuttle */
@media (pointer: coarse), (max-width: 760px) {
  .ar-rally .sh { filter: none; }
}
"""

HX_JS = ""
=======
"""The Arena page hero, cinematic and minimal.

A thin "season live" line, the title as a huge outline that fills with colour on load, ARENA spread wide
under it, one line of text and one button in the middle of the screen. The season in numbers is a thin bar
along the bottom of the hero. The background court stays behind it.

Only background-size, letter-spacing, transform and opacity move, once, on load; prefers-reduced-motion
shows the finished state at once.
"""

HX_CSS = r"""
/* =====================================================================
   HERO — cinematic minimal
   ===================================================================== */
.hx.ar-hero { grid-template-columns: minmax(0, 1fr); padding-bottom: 128px; }
.hx .hx-in { grid-template-columns: minmax(0, 1fr); justify-items: center; text-align: center; }
.hx-l { display: grid; gap: 28px; width: 100%; max-width: 1200px; min-width: 0; justify-items: center; }

/* season live: small text between two thin lines, no pill */
.hx .ar-kicker { gap: 14px; padding: 0; border: 0; border-radius: 0; background: none; box-shadow: none; clip-path: none;
  -webkit-backdrop-filter: none; backdrop-filter: none; font-size: 11px; font-weight: 700; letter-spacing: .34em; text-transform: uppercase; color: var(--ar-mut); }
.hx .ar-kicker::before, .hx .ar-kicker::after { content: ""; width: 56px; height: 1px; flex: none; background: linear-gradient(90deg, transparent, rgba(198, 255, 0, .75)); }
.hx .ar-kicker::after { background: linear-gradient(270deg, transparent, rgba(198, 255, 0, .75)); }

/* the title: BADMINTON as a huge outline that fills from the left; ARENA spread wide beneath it */
.hx .ar-title { font-size: clamp(40px, 12vw, 176px); line-height: .9; justify-items: center; gap: .1em; transform: none; }
.hx .ar-title .t1 { color: transparent; -webkit-text-stroke: 1.5px rgba(245, 247, 250, .9); text-shadow: none;
  background: linear-gradient(180deg, #ffffff 20%, #BFC9D8) 0 0 / 100% 100% no-repeat; -webkit-background-clip: text; background-clip: text; }
.hx .ar-title .t1::before, .hx .ar-title .t1::after { display: none; }
.hx .ar-title .t2 { font-size: .3em; line-height: 1; letter-spacing: .9em; padding-left: .9em;
  background: linear-gradient(90deg, var(--ar-lime), #E9FF8A 50%, var(--ar-cyan)); -webkit-background-clip: text; background-clip: text; color: transparent;
  filter: drop-shadow(0 0 18px rgba(198, 255, 0, .35)); animation: none; }

/* one line */
.hx .ar-sub { display: block; margin: 0; padding: 10px 44px; font-size: clamp(12px, 1.3vw, 15px); letter-spacing: .5em; text-indent: .5em; text-transform: uppercase; color: #AEB8C7;
  background: linear-gradient(90deg, transparent, rgba(6, 9, 15, .85) 18%, rgba(6, 9, 15, .85) 82%, transparent); }
.hx .ar-sub::before, .hx .ar-sub::after { display: none; }

/* one button: chamfered, the glow from the row so the cut corners keep it, a light sweeping across */
.hx .ar-ctas { justify-content: center; margin-top: 4px; filter: drop-shadow(0 14px 30px rgba(198, 255, 0, .3)); }
.hx .ar-cta { position: relative; overflow: hidden; border-radius: 0; box-shadow: none; padding: 18px 34px; font-size: 13px; letter-spacing: .16em;
  clip-path: polygon(16px 0, 100% 0, 100% calc(100% - 16px), calc(100% - 16px) 100%, 0 100%, 0 16px); }
.hx-play::after { content: ""; position: absolute; top: 0; bottom: 0; left: -40%; width: 30%; transform: skewX(-20deg); pointer-events: none;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .65), transparent); animation: hx-btn 4.5s ease-in-out 3s infinite; }
@keyframes hx-btn { 0%, 70% { translate: 0 0; } 100% { translate: 520% 0; } }

/* the season in numbers: a thin bar along the bottom of the hero */
.hx .hx-stats, html.fx-3d .hx .hx-stats.fx-tilting { transform: none !important; }
.hx.ar-hero .hx-stats { position: absolute; left: 0; right: 0; bottom: 0; z-index: 3; display: flex; justify-content: center; width: auto; max-width: none; margin: 0;
  padding: 0 max(16px, env(safe-area-inset-left)); border: 0; border-top: 1px solid rgba(245, 247, 250, .09); border-radius: 0; overflow: visible; box-shadow: none;
  background: linear-gradient(180deg, rgba(6, 9, 15, .25), rgba(6, 9, 15, .88)); -webkit-backdrop-filter: blur(6px); backdrop-filter: blur(6px); }
.hx .hx-stats::after, html.fx-3d .hx .hx-stats::after { display: none; }
.hx .hx-stats > .hx-tile { display: flex; align-items: baseline; gap: 10px; padding: 20px clamp(18px, 3.4vw, 52px); border: 0 !important; background: none; }
.hx .hx-stats > .hx-tile + .hx-tile { border-left: 1px solid rgba(245, 247, 250, .09) !important; }
.hx .hx-stats b { font-size: clamp(18px, 1.9vw, 26px); color: var(--ar-fg); text-shadow: none; }
.hx .hx-stats > .hx-tile:first-child b { color: var(--ar-lime); text-shadow: 0 0 18px rgba(198, 255, 0, .35); }
.hx .hx-stats span { font-size: 10px; letter-spacing: .22em; }

/* the shuttle's rally: its own layer over the court, in front of the text, fitted like the court */
.ar-rally { position: absolute; inset: 0; z-index: 2; width: 100%; height: 100%; pointer-events: none; overflow: visible; }
.ar-rally .arc { fill: none; stroke: rgba(245, 247, 250, .1); stroke-width: 1.5; stroke-dasharray: 3 10; }
.ar-rally .sh { filter: drop-shadow(0 0 8px rgba(198, 255, 0, .7)); }
.ar-rally .sk { fill: rgba(245, 247, 250, .2); stroke: #fff; stroke-width: 1.6; stroke-linejoin: round; }
.ar-rally .ft { fill: none; stroke: rgba(245, 247, 250, .55); stroke-width: 1; }
.ar-rally .bd { fill: var(--ar-lime); }
.ar-rally .ck { fill: #F5F1E6; }
.ar-ready .ar-rally { animation: hx-rally-in .8s ease-out 1.4s backwards; }
@keyframes hx-rally-in { from { opacity: 0; } }

/* ---------------- entrance ---------------- */
.ar-ready .hx-l > * { animation: ar-rise .9s var(--ar-ease) backwards; }
.ar-ready .hx-l > :nth-child(2) { animation-delay: .1s; } .ar-ready .hx-l > :nth-child(3) { animation-delay: .5s; }
.ar-ready .hx-l > :nth-child(4) { animation-delay: .65s; }
.ar-ready .hx .hx-l { animation: none; }
.ar-ready .hx .ar-title .t1 { animation: hx-fill 1.7s cubic-bezier(.65, 0, .25, 1) .55s backwards; }
@keyframes hx-fill { from { background-size: 0% 100%; } }
.ar-ready .hx .ar-title .t2 { animation: hx-spread 1.5s cubic-bezier(.2, .8, .2, 1) .8s backwards; }
@keyframes hx-spread { from { opacity: 0; letter-spacing: .15em; padding-left: .15em; } }
.ar-ready .hx .hx-stats { animation: hx-bar 1s cubic-bezier(.2, .8, .2, 1) 1.1s backwards; }
@keyframes hx-bar { from { opacity: 0; translate: 0 100%; } }

/* ---------------- tablets and phones ---------------- */
@media (max-width: 760px) {
  .hx.ar-hero { padding-bottom: 104px; }
  .hx.ar-hero .hx-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); padding: 0; }
  .hx .hx-stats > .hx-tile { display: grid; justify-items: center; gap: 5px; padding: 14px 4px; }
  .hx .hx-stats b { font-size: 18px; }
  .hx .hx-stats span { font-size: 8.5px; letter-spacing: .1em; }
}
@media (max-width: 560px) {
  .hx-l { gap: 22px; }
  .hx .ar-kicker { font-size: 10px; letter-spacing: .24em; gap: 10px; } .hx .ar-kicker::before, .hx .ar-kicker::after { width: 26px; }
  .hx .ar-title .t1 { -webkit-text-stroke-width: 1px; }
  .hx .ar-title .t2 { font-size: .4em; letter-spacing: .6em; padding-left: .6em; }
  .hx .ar-sub { padding: 8px 16px; letter-spacing: .3em; text-indent: .3em; }
  .hx .ar-cta { padding: 16px 26px; font-size: 12px; letter-spacing: .12em; }
}
/* touch screens: the button's light rests */
@media (pointer: coarse), (max-width: 760px) {
  .hx-play::after { animation: none; opacity: 0; }
}
.ar-hero.hero-off .hx * { animation-play-state: paused !important; }
@media (prefers-reduced-motion: reduce) {
  .hx *, .hx *::before, .hx *::after { animation: none !important; transition: none !important; }
  .ar-rally { display: none; }
}
/* touch screens: no glow filter on the moving shuttle */
@media (pointer: coarse), (max-width: 760px) {
  .ar-rally .sh { filter: none; }
}
"""

HX_JS = ""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
