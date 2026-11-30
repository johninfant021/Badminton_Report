"""Badminton effect when a section card is revealed on the Arena page.

When arena.py reveals a card (it fires an `ar:reveal` event), the card flies in on a shuttle-like arc
and lands with a small bump. A shuttlecock crosses the top of the card cork-first and lands near the
far corner: an impact ring, feather sparks, an "IN" line call and the card's top and side borders
lighting up like court lines.

The effect is an overlay that is removed once it has played. Pointer events are off, the card's own
content is never hidden by it, and prefers-reduced-motion turns it off.
"""

_SH = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 36'>"
       "<path d='M38 11 L5 1.5 Q1 18 5 34.5 L38 25 Z' fill='%23ffffff' stroke='%23ffffff' stroke-width='1.2' stroke-linejoin='round'/>"
       "<path d='M38 13.5 L9 6 M38 18 L4 18 M38 22.5 L9 30 M22 7 Q19 18 22 29' stroke='%23889' stroke-width='1.2' fill='none'/>"
       "<rect x='36' y='10.5' width='5' height='15' rx='1.5' fill='%23C6FF00'/>"
       "<path d='M41 10.5 h7 a7.5 7.5 0 0 1 0 15 h-7 z' fill='%23F5F1E6'/></svg>")
SHUTTLE_URI = "url(\"data:image/svg+xml," + _SH.replace('<', '%3C').replace('>', '%3E') + "\")"

SR_CSS = r"""
/* =====================================================================
   SHUTTLE REVEAL — badminton effect when a card comes into view
   ===================================================================== */
/* the card itself travels in on a shuttle's arc and lands with a small bump */
.ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in { animation: sr-arc .9s cubic-bezier(.25, .8, .3, 1) var(--d, 0ms) backwards; }
.ar-js .ar-reveal.is-in.sr-r, .ar-js .bx-card.is-in.sr-r { --sr-x: 1; }
@keyframes sr-arc {
  0%   { opacity: 0; transform: translate(calc(var(--sr-x, -1) * 46px), 64px) rotate(calc(var(--sr-x, -1) * 2.4deg)) scale(.95); }
  45%  { opacity: 1; transform: translate(calc(var(--sr-x, -1) * 10px), -12px) rotate(calc(var(--sr-x, -1) * -.5deg)) scale(1); }
  72%  { transform: translate(0, 3px) scale(1.012, .992); }
  86%  { transform: translate(0, -2px) scale(.998, 1.004); }
  100% { transform: none; }
}

.sr-fx { position: absolute; inset: 0; z-index: 6; pointer-events: none; }
.sr-fx.sr-flip { transform: scaleX(-1); }
.sr-fx.sr-flip .sr-in { transform: scaleX(-1); }

/* shuttle flight: the outer span moves across, the inner one rises and falls, so the path is an arc */
.sr-fly { position: absolute; left: 0; top: 0; width: 100%; height: 0; animation: sr-x .72s cubic-bezier(.2, .65, .45, 1) var(--sr-d, 0ms) both; }
.sr-sh { position: absolute; left: 6px; top: 40px; width: 34px; height: 19px; margin: -9.5px 0 0 -28px;
  background: __SH__ center / contain no-repeat; filter: drop-shadow(0 0 6px rgba(198, 255, 0, .75));
  animation: sr-y .72s linear var(--sr-d, 0ms) both; }
.sr-sh::after { content: ""; position: absolute; right: 70%; top: 50%; width: 70px; height: 2px; margin-top: -1px; border-radius: 2px;
  background: linear-gradient(90deg, transparent, rgba(198, 255, 0, .55)); }
@keyframes sr-x { from { transform: translateX(0); } to { transform: translateX(calc(100% - 64px)); } }
@keyframes sr-y {
  0%   { opacity: 0; transform: translateY(18px) rotate(-28deg); }
  10%  { opacity: 1; }
  50%  { transform: translateY(-26px) rotate(0deg); animation-timing-function: cubic-bezier(.5, 0, .9, .5); }
  92%  { opacity: 1; transform: translateY(-14px) rotate(38deg); }
  100% { opacity: 0; transform: translateY(-14px) rotate(38deg) scale(.6); }
}

/* landing: ring, feather sparks and the line call */
.sr-hit { position: absolute; left: 6px; top: 26px; width: 0; height: 0; }
.sr-hit::before { content: ""; position: absolute; left: -12px; top: -12px; width: 24px; height: 24px; border-radius: 50%; opacity: 0;
  border: 2px solid var(--ar-lime, #C6FF00); box-shadow: 0 0 14px var(--ar-lime, #C6FF00);
  animation: sr-ring .55s cubic-bezier(.15, .7, .3, 1) calc(var(--sr-d, 0ms) + .66s) both; }
.sr-hit i { position: absolute; left: -2px; top: -1px; width: 9px; height: 2px; border-radius: 2px; opacity: 0; background: #fff;
  box-shadow: 0 0 6px rgba(255, 255, 255, .9); transform: rotate(var(--a)) translateX(0);
  animation: sr-spark .55s cubic-bezier(.1, .75, .3, 1) calc(var(--sr-d, 0ms) + .68s) both; }
.sr-hit i:nth-child(1) { --a: -160deg; } .sr-hit i:nth-child(2) { --a: -120deg; } .sr-hit i:nth-child(3) { --a: -80deg; }
.sr-hit i:nth-child(4) { --a: -40deg; } .sr-hit i:nth-child(5) { --a: 160deg; } .sr-hit i:nth-child(6) { --a: 20deg; }
.sr-in { position: absolute; left: -44px; top: 12px; padding: 3px 7px 2px; border-radius: 6px; opacity: 0;
  font: 900 10px/1 var(--ar-h, "Orbitron", sans-serif); letter-spacing: .2em; color: #0a0d14; background: var(--ar-lime, #C6FF00);
  box-shadow: 0 0 14px rgba(198, 255, 0, .7); }
.sr-in { animation: sr-call 1s cubic-bezier(.2, .9, .25, 1.3) calc(var(--sr-d, 0ms) + .7s) both; }
.sr-flip .sr-in { animation-name: sr-call-f; }
@keyframes sr-ring { 0% { opacity: 1; transform: scale(.3); } 100% { opacity: 0; transform: scale(3); border-width: 1px; } }
@keyframes sr-spark { 0% { opacity: 1; } 100% { opacity: 0; transform: rotate(var(--a)) translateX(26px) scaleX(.4); } }
@keyframes sr-call { 0% { opacity: 0; transform: translateY(6px) scale(.5); } 20% { opacity: 1; transform: translateY(0) scale(1.1); }
  75% { opacity: 1; transform: translateY(-2px) scale(1); } 100% { opacity: 0; transform: translateY(-8px) scale(1); } }
@keyframes sr-call-f { 0% { opacity: 0; transform: scaleX(-1) translateY(6px) scale(.5); } 20% { opacity: 1; transform: scaleX(-1) translateY(0) scale(1.1); }
  75% { opacity: 1; transform: scaleX(-1) translateY(-2px) scale(1); } 100% { opacity: 0; transform: scaleX(-1) translateY(-8px) scale(1); } }

/* the card's top and side borders light up like court lines from the landing spot */
.sr-line { position: absolute; left: 0; right: 0; top: 0; height: 2px; opacity: 0; transform-origin: 100% 50%;
  background: linear-gradient(270deg, #fff, var(--ar-lime, #C6FF00) 30%, rgba(0, 217, 255, .6) 75%, transparent);
  box-shadow: 0 0 10px rgba(198, 255, 0, .7); animation: sr-line 1.1s cubic-bezier(.2, .8, .3, 1) calc(var(--sr-d, 0ms) + .68s) both; }
.sr-side { position: absolute; right: 0; top: 0; bottom: 0; width: 2px; opacity: 0; transform-origin: 50% 0;
  background: linear-gradient(180deg, #fff, var(--ar-lime, #C6FF00) 25%, rgba(0, 217, 255, .5) 65%, transparent);
  box-shadow: 0 0 10px rgba(198, 255, 0, .6); animation: sr-side 1.1s cubic-bezier(.2, .8, .3, 1) calc(var(--sr-d, 0ms) + .72s) both; }
@keyframes sr-line { 0% { opacity: 1; transform: scaleX(0); } 55% { opacity: 1; transform: scaleX(1); } 100% { opacity: 0; transform: scaleX(1); } }
@keyframes sr-side { 0% { opacity: 1; transform: scaleY(0); } 55% { opacity: 1; transform: scaleY(1); } 100% { opacity: 0; transform: scaleY(1); } }

/* small reveal blocks get only the arc and the court lines */

@media (prefers-reduced-motion: reduce) {
  .sr-fx { display: none !important; }
  .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in { animation: none; }
}
""".replace('__SH__', SHUTTLE_URI)

SR_JS = r"""
(() => {
if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
let n = 0, lastFull = -1e9;
const FX = '<span class="sr-line"></span><span class="sr-side"></span>'
  + '<span class="sr-fly"><span class="sr-sh"></span><span class="sr-hit"><i></i><i></i><i></i><i></i><i></i><i></i><b class="sr-in">IN</b></span></span>';
const LITE = '<span class="sr-line"></span><span class="sr-side"></span>';
// reveals come in batches; the overlays are added together a moment later, without reading any layout
const queue = [];
let flushT = 0;
const flush = () => {
  flushT = 0;
  const now = performance.now();
  for (const el of queue.splice(0)) {
    if (!el.isConnected) continue;
    const right = el.classList.contains('sr-r');
    // one shuttle per batch of cards shown together; the rest of the batch gets the arc and the court lines
    const full = now - lastFull > 650 && el.classList.contains('bx-card');
    if (full) lastFull = now;
    el.querySelector(':scope > .sr-fx')?.remove();
    const fx = document.createElement('span');
    fx.className = 'sr-fx' + (right ? ' sr-flip' : '') + (full ? '' : ' sr-lite');
    fx.setAttribute('aria-hidden', 'true');
    const d = parseInt(el.style.getPropertyValue('--d')) || 0;
    fx.style.setProperty('--sr-d', (d + 180) + 'ms');
    fx.innerHTML = full ? FX : LITE;
    el.appendChild(fx);
    setTimeout(() => fx.remove(), d + 2400);
  }
};
document.addEventListener('ar:reveal', (e) => {
  const el = e.target;
  // only cards that are already positioned (.bx-card is); other reveal blocks just get the arc entrance
  if (!(el instanceof Element) || !el.classList.contains('bx-card') || el.closest('#overview')) return;
  // alternate sides (a class write only, so the arc starts the right way round)
  if ((n++ % 2) === 1) el.classList.add('sr-r');
  queue.push(el);
  if (!flushT) flushT = setTimeout(flush, 0);
});
})();
"""
