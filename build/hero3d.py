"""The Arena page hero as a game title screen.

The title tilted back like a game logo, the season as HUD tiles with corner brackets, chamfered buttons.
Only transform and opacity move, the hero stops when it is off screen (boost.py), and prefers-reduced-motion
stops it all.
"""

HX_CSS = r"""
/* =====================================================================
   HERO — game title screen
   ===================================================================== */
.hx.ar-hero { grid-template-columns: minmax(0, 1fr); }
.hx .hx-in { grid-template-columns: minmax(0, 1fr); align-items: center; justify-items: center; text-align: center; }
.hx-l { display: grid; gap: 24px; width: 100%; max-width: 980px; min-width: 0; align-content: center; justify-items: center; }

/* title: tilted back like a game logo, a light sweeping across ARENA */
.hx .ar-title { font-size: clamp(42px, 8.4vw, 132px); justify-items: center; transform: perspective(900px) rotateX(10deg); transform-origin: 50% 100%; }
.hx .ar-title .t2 { background-image: linear-gradient(100deg, var(--ar-lime) 0%, #E9FF8A 30%, #ffffff 40%, #E9FF8A 50%, var(--ar-cyan) 85%);
  background-size: 260% 100%; background-position: 100% 0; animation: hx-shine 6s ease-in-out 1.4s infinite; }
@keyframes hx-shine { 0%, 55% { background-position: 100% 0; } 85%, 100% { background-position: 0% 0; } }
.hx .ar-sub { display: flex; align-items: center; justify-content: center; gap: 14px; padding: 9px 28px; color: #B9C2D0;
  background: linear-gradient(90deg, transparent, rgba(6, 9, 15, .88) 16%, rgba(6, 9, 15, .88) 84%, transparent); }
/* stripes on both sides; the last letter's spacing is taken back so the words sit in the middle */
.hx .ar-sub::before, .hx .ar-sub::after { content: ""; width: 46px; height: 10px; flex: none;
  background: repeating-linear-gradient(115deg, var(--ar-lime) 0 3px, transparent 3px 8px); opacity: .85; }
.hx .ar-sub::after { background: repeating-linear-gradient(65deg, var(--ar-lime) 0 3px, transparent 3px 8px); margin-left: -.42em; }
.hx .ar-kicker { border-radius: 4px; clip-path: polygon(10px 0, 100% 0, calc(100% - 10px) 100%, 0 100%); padding-inline: 18px; border-color: rgba(0, 217, 255, .35); }

/* season as HUD tiles */
.hx .hx-stats { width: 100%; max-width: 880px; flex: none; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; background: none; border: 0; border-radius: 0; box-shadow: none; overflow: visible;
  -webkit-backdrop-filter: none; backdrop-filter: none; }
.hx .hx-stats > .hx-tile { position: relative; display: grid; justify-items: center; gap: 6px; padding: 14px 14px 13px; border: 0 !important;
  background: linear-gradient(160deg, rgba(0, 217, 255, .12), rgba(8, 12, 20, .86) 55%);
  clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 14px 100%, 0 calc(100% - 14px)); }
.hx-tile::before { content: ""; position: absolute; inset: 0; pointer-events: none;
  background:
    linear-gradient(var(--ar-lime), var(--ar-lime)) 0 0 / 16px 2px no-repeat, linear-gradient(var(--ar-lime), var(--ar-lime)) 0 0 / 2px 16px no-repeat,
    linear-gradient(var(--ar-cyan), var(--ar-cyan)) 100% 100% / 16px 2px no-repeat, linear-gradient(var(--ar-cyan), var(--ar-cyan)) 100% 100% / 2px 16px no-repeat,
    linear-gradient(90deg, rgba(0, 217, 255, .5), transparent 70%) 0 100% / 100% 1px no-repeat; }
.hx-ic { width: 18px; height: 18px; color: var(--ar-cyan); filter: drop-shadow(0 0 6px rgba(0, 217, 255, .7)); }
.hx .hx-stats b { font-size: clamp(22px, 2.3vw, 34px); }
.hx .hx-stats span { font-size: 10px; }

/* buttons: chamfered, the glow from the row so the cut corners keep it */
.hx .ar-ctas { justify-content: center; filter: drop-shadow(0 12px 26px rgba(198, 255, 0, .28)); }
.hx .ar-cta { position: relative; overflow: hidden; border-radius: 0; clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px); box-shadow: none; }
.hx .ar-cta.ghost { background: linear-gradient(135deg, rgba(0, 217, 255, .16), rgba(8, 12, 20, .86)); box-shadow: inset 0 0 0 1px rgba(0, 217, 255, .45); }
.hx-play::after { content: ""; position: absolute; top: 0; bottom: 0; left: -40%; width: 30%; transform: skewX(-20deg); pointer-events: none;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .65), transparent); animation: hx-btn 4.5s ease-in-out 2s infinite; }
@keyframes hx-btn { 0%, 70% { translate: 0 0; } 100% { translate: 520% 0; } }

/* ---------------- entrance ---------------- */
.ar-ready .hx-l > * { animation: ar-rise .9s var(--ar-ease) backwards; }
.ar-ready .hx-l > :nth-child(2) { animation-delay: .1s; } .ar-ready .hx-l > :nth-child(3) { animation-delay: .2s; }
.ar-ready .hx-l > :nth-child(4) { animation-delay: .3s; } .ar-ready .hx-l > :nth-child(5) { animation-delay: .4s; }
.ar-ready .hx .hx-l { animation: none; }

/* ---------------- tablets and phones: one column ---------------- */
@media (max-width: 900px) {
  .hx-l { gap: 20px; }
  .hx .ar-title { font-size: clamp(38px, 11.6vw, 92px); }
}
@media (max-width: 560px) {
  .hx .ar-kicker { font-size: 10px; letter-spacing: .08em; padding: 6px 14px 6px 12px; }
  .hx .ar-sub { gap: 8px; padding: 8px 10px; font-size: 13px; letter-spacing: .2em; } .hx .ar-sub::before, .hx .ar-sub::after { width: 16px; } .hx .ar-sub::after { margin-left: -.2em; }
  .hx .hx-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .hx .hx-stats > .hx-tile { padding: 12px 12px 11px; }
  .hx .ar-ctas { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; width: 100%; } .hx .ar-cta { justify-content: center; padding: 15px 10px; font-size: 11px; letter-spacing: .08em; }
}
@media (max-width: 380px) {
  .hx .ar-sub { font-size: 12px; letter-spacing: .14em; padding: 8px 6px; } .hx .ar-sub::before, .hx .ar-sub::after { display: none; }
  .hx .ar-cta { padding: 14px 6px; font-size: 10.5px; letter-spacing: .04em; gap: 6px; }
  .hx .ar-cta .ar-ic { display: none; }
}
/* touch screens: the lighter effects rest; the court still turns and the rally plays */
@media (pointer: coarse), (max-width: 760px) {
  .hx .ar-title .t2 { animation: none; }
}
.ar-hero.hero-off .hx * { animation-play-state: paused !important; }
@media (prefers-reduced-motion: reduce) {
  .hx *, .hx *::before, .hx *::after { animation: none !important; transition: none !important; }
}
"""

HX_JS = ""
