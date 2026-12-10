"""Navigation UX: controls that stay in reach while you scroll.

- Sticky section bars (.stk): the leaderboard sort bar and the Final streaks tabs stay under the top menus while
  their cards scroll past, light up when stuck (with the section's name on wide screens), and a change made while
  stuck brings you back to the top of the cards it changed.
- Page bar (.pb): on pages with several sections (History, Analytics, Rankings, Predictions) a sticky bar of
  section chips, with the current one lit; on Players it is a player switcher (photo chips).
- Back to top: a round button bottom-left once you are a screen and a half down.
"""

NAV_CSS = r"""
/* ================= navigation UX ================= */
:root { --stk-top: 120px; --pb-top: 68px; }
@media (max-width: 620px) { :root { --stk-top: 130px; --pb-top: 66px; } }

/* ---- sticky section bars ---- */
.stz { position: relative; }
.stk { position: sticky; top: var(--stk-top); z-index: 26; display: flex; align-items: center; gap: 10px; width: fit-content; max-width: 100%;
  margin: 0 0 16px; padding: 5px 5px 5px 14px; border-radius: 16px; align-self: start; justify-self: start;
  background: rgba(11, 15, 23, .94); border: 1px solid var(--ar-line2, rgba(255, 255, 255, .12));
  -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px); transition: box-shadow .25s ease, border-color .25s ease; }
.stk.on { border-color: rgba(198, 255, 0, .35); box-shadow: 0 18px 36px -16px #000, 0 0 0 1px rgba(198, 255, 0, .12); }
.stk-k, .stk-l { flex: none; font: 700 10.5px/1 var(--ar-h, var(--m-display)); letter-spacing: .14em; text-transform: uppercase; white-space: nowrap; }
.stk-k { color: var(--ar-mut); }
.stk-l { display: none; color: var(--ar-lime); padding-right: 10px; border-right: 1px solid var(--ar-line2, rgba(255, 255, 255, .12)); }
@media (min-width: 621px) { .stk.on .stk-l { display: inline; } }
.stk .ar-seg-ctl, .st.sk-tabbed .stk .sk-tabs { padding: 0 !important; border: 0 !important; background: none !important; box-shadow: none !important; margin: 0 !important; min-width: 0; }
.sk-stk { padding-left: 5px; }
.sk-stk.on { padding-left: 14px; }
@media (max-width: 620px) {
  .stk { width: 100%; padding: 4px; gap: 6px; border-radius: 14px; margin-bottom: 12px; }
  .stk-k { display: none; }
  .stk .ar-seg-ctl { flex: 1; } .st.sk-tabbed .stk .sk-tabs { flex: 1; }
  .sk-stk.on { padding-left: 4px; }
}

/* ---- page bar: sections of the page, or the players ---- */
.pb { position: sticky; top: var(--pb-top); z-index: 30; margin: 0 0 6px; padding: 8px 0; pointer-events: none; }
.pb[hidden] { display: none; }
.pb-in { pointer-events: auto; display: flex; gap: 4px; width: fit-content; max-width: 100%; margin: 0 auto; padding: 5px; border-radius: 14px; overflow-x: auto; scrollbar-width: none;
  background: #0B0F17; border: 1px solid var(--ar-line2, rgba(255, 255, 255, .12)); box-shadow: 0 14px 34px -18px #000; }
.pb-in::-webkit-scrollbar { display: none; }
.pb button { flex: none; display: inline-flex; align-items: center; gap: 8px; padding: 9px 14px 8px; border: 0; border-radius: 10px; cursor: pointer; white-space: nowrap;
  font: 700 11px/1 var(--ar-h, var(--m-display)); letter-spacing: .08em; text-transform: uppercase; color: var(--ar-mut); background: transparent; }
.pb button:hover { color: var(--ar-fg); }
.pb button:focus-visible { outline: 2px solid var(--ar-cyan); outline-offset: -2px; }
.pb button.on { color: #0A0E14; background: var(--ar-lime); }
.pb-k { flex: none; align-self: center; padding: 0 8px 0 10px; font: 700 10px/1 var(--ar-h, var(--m-display)); letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
/* player chips */
.pb.pb-pl button { padding: 5px 12px 5px 5px; }
.pb.pb-pl button img { width: 26px; height: 26px; border-radius: 50%; object-fit: cover; box-shadow: 0 0 0 2px var(--pc, #888); background: #111722; }
.pb.pb-pl button.on { color: #0A0E14; background: var(--pc, var(--ar-lime)); }
.pb.pb-pl button.on img { box-shadow: 0 0 0 2px #0A0E14; }
.pb.pb-pl button img:not([src]) { visibility: hidden; }
@media (max-width: 620px) {
  .pb { margin-inline: -6px; }
  .pb button { padding: 10px 12px 9px; font-size: 10.5px; }
  .pb.pb-pl button { padding: 4px; } .pb.pb-pl button span { display: none; } .pb.pb-pl button.on span { display: inline; padding-right: 6px; }
  .pb.pb-pl button img { width: 30px; height: 30px; }
  .pb-k { display: none; }
}
.bx-sec { scroll-margin-top: 136px; }

/* ---- back to top ---- */
.btt { position: fixed; left: 18px; bottom: 18px; z-index: 59; display: grid; place-items: center; width: 46px; height: 46px; border-radius: 50%; cursor: pointer;
  color: var(--ar-fg); background: #0B0F17; border: 1px solid var(--ar-line2, rgba(255, 255, 255, .16)); box-shadow: 0 12px 28px -12px #000;
  opacity: 0; transform: translateY(14px); pointer-events: none; transition: opacity .25s ease, transform .25s ease, border-color .2s ease; }
.btt.show { opacity: 1; transform: none; pointer-events: auto; }
.btt:hover { border-color: var(--ar-lime); color: var(--ar-lime); }
.btt:focus-visible { outline: 2px solid var(--ar-cyan); outline-offset: 2px; }
.btt svg { width: 20px; height: 20px; }
html.hud-modal-open .btt { opacity: 0; pointer-events: none; }
@media (max-width: 620px) { .btt { left: 12px; bottom: 12px; width: 44px; height: 44px; } }
@media (prefers-reduced-motion: reduce) { .btt, .stk { transition: none; } }
@media print { .stk, .pb, .btt { position: static; display: none; } }
/* phones: the name on two lines, so it is not cut by the Match Day / Today's result button */
@media (max-width: 480px) {
  .ar-logo > span { white-space: normal; font-size: 10.5px; line-height: 1.25; letter-spacing: .03em; } .ar-logo > span b { display: block; margin: 0; }
  .ar-nav-in .ar-mdlink { font-size: 10.5px; letter-spacing: .04em; }
}
@media (max-width: 359px) { .ar-logo > span { display: none; } }
"""

NAV_JS = r"""
(() => {
const $ = (s, el = document) => el.querySelector(s); const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const px = (v) => parseFloat(getComputedStyle(document.documentElement).getPropertyValue(v)) || 0;
const vis = (el) => !!el && !el.closest('[hidden]') && el.offsetParent !== null;

/* ---------- sticky section bars ---------- */
const bars = $$('.stk');
const stuck = () => {
  const top = px('--stk-top');
  bars.forEach((b) => {
    if (!vis(b)) { b.classList.remove('on'); return; }
    const zone = b.parentElement, r = b.getBoundingClientRect(), z = zone.getBoundingClientRect();
    b.classList.toggle('on', r.top <= top + 1 && z.top < top - 4 && z.bottom > top + r.height + 20);
  });
};
// a sort or tab change made while the bar is stuck takes you back to the start of what changed
const toStart = (b) => {
  if (!b.classList.contains('on')) return;
  const zone = b.parentElement; const first = b.nextElementSibling || zone;
  const y = first.getBoundingClientRect().top + scrollY - px('--stk-top') - b.offsetHeight - 14;
  scrollTo({ top: y, behavior: reduce ? 'auto' : 'smooth' });
};
bars.forEach((b) => b.addEventListener('click', (e) => { if (e.target.closest('button')) requestAnimationFrame(() => toStart(b)); }));

/* ---------- page bar ---------- */
const box = $('.bx');
const NAMES = { 'vs-h2h-h': 'Head to head', 'vs-pred-h': 'Match predictor', 'hs-weeks-h': 'Week by week', 'hs-records-h': 'Records', 'hs-how-h': 'How it works',
  'hs-bios-h': 'Meet the players', weekly: 'Weekly', pressure: 'Pressure', model: 'Advanced stats', rankings: 'Rankings', strengths: 'Strengths',
  outlook: 'Outlook', data: 'Data checks', partners: 'Partnerships', opponents: 'Opponents' };
let pb = null, items = [], mode = '', spyTops = [], spyAt = -1e9;
const make = () => {
  if (!box) return;
  if (!pb) {
    pb = document.createElement('nav'); pb.className = 'pb'; pb.hidden = true; pb.setAttribute('aria-label', 'On this page');
    pb.innerHTML = '<div class="pb-in"></div>'; box.prepend(pb);
    pb.addEventListener('click', onPick);
  }
  const panels = $$('.bx > .bx-sec, .bx > section[data-panel]').filter((p) => !p.hidden);
  const strip = $('.pb-in', pb); items = []; mode = '';
  if (panels.some((p) => p.id === 'summary')) { pb.hidden = true; return; }   // home has its own section bar
  if (panels.length === 1 && panels[0].id === 'players') {
    mode = 'pl';
    const picks = $$('.bx-pick-b', panels[0]);
    strip.innerHTML = '<span class="pb-k">Player</span>' + picks.map((b) => {
      const n = $('.bx-pk-name', b)?.textContent.trim() || b.dataset.player; const img = $('img', b);
      return `<button type="button" data-pl="${b.dataset.player}" style="--pc:${b.style.getPropertyValue('--pc')}"><img alt=""${img && img.getAttribute('src') ? ` src="${img.src}"` : ''}><span>${n}</span></button>`;
    }).join('');
    items = $$('button', strip);
  } else {
    // every section heading of the visible panels (History has several in one panel)
    const tg = [];
    panels.forEach((p) => {
      const subs = $$('h2[id]', p).filter((h) => NAMES[h.id]);
      if (subs.length) subs.forEach((h) => tg.push([h, NAMES[h.id]]));
      else tg.push([p, NAMES[p.id] || ($('h2', p)?.childNodes[0]?.textContent || p.id).trim().split(/\s+/).slice(0, 2).join(' ')]);
    });
    if (tg.length < 2) { pb.hidden = true; return; }
    mode = 'sec';
    strip.innerHTML = tg.map(([, n], i) => `<button type="button" data-i="${i}">${n}</button>`).join('');
    items = $$('button', strip); items.forEach((b, i) => { b._t = tg[i][0]; });
  }
  pb.classList.toggle('pb-pl', mode === 'pl'); pb.hidden = false; spyAt = -1e9; spy();
};
const off = () => ($('#ar-nav')?.offsetHeight || 62) + (pb && !pb.hidden ? pb.offsetHeight : 0) + 4;
function onPick(e) {
  const b = e.target.closest('button'); if (!b) return;
  if (mode === 'pl') {
    const pick = $(`.bx-pick-b[data-player="${b.dataset.pl}"]`); pick?.click();
    requestAnimationFrame(() => { const t = document.getElementById('p-' + b.dataset.pl) || pick; if (t) scrollTo({ top: t.getBoundingClientRect().top + scrollY - off(), behavior: reduce ? 'auto' : 'smooth' }); });
    mark(); return;
  }
  const t = b._t; if (!t) return;
  items.forEach((x) => x.classList.toggle('on', x === b));
  scrollTo({ top: t.getBoundingClientRect().top + scrollY - off(), behavior: reduce ? 'auto' : 'smooth' });
}
const center = (b) => { const s = $('.pb-in', pb); if (b && s.scrollWidth > s.clientWidth) s.scrollTo({ left: b.offsetLeft - (s.clientWidth - b.offsetWidth) / 2, behavior: reduce ? 'auto' : 'smooth' }); };
const mark = () => {
  if (mode !== 'pl') return;
  const on = $('.bx-pick-b[aria-pressed="true"]')?.dataset.player;
  items.forEach((x) => { const i = $('img', x); if (!i.getAttribute('src')) { const s = $(`.bx-pick-b[data-player="${x.dataset.pl}"] img`); if (s && s.getAttribute('src')) i.src = s.src; } });
  items.forEach((x) => x.classList.toggle('on', x.dataset.pl === on)); center(items.find((x) => x.classList.contains('on')));
};
let last = -2;
const spy = () => {
  if (!pb || pb.hidden) return;
  if (mode === 'pl') { mark(); return; }
  const now = performance.now(); if (now - spyAt > 700) { spyAt = now; spyTops = items.map((b) => b._t.getBoundingClientRect().top + scrollY); }
  const y = scrollY + off() + 40; let i = 0; spyTops.forEach((t, k) => { if (t <= y) i = k; });
  if (i !== last) { last = i; items.forEach((x, k) => x.classList.toggle('on', k === i)); center(items[i]); }
};
document.addEventListener('click', (e) => { if (e.target.closest('.bx-pick-b')) setTimeout(mark, 30); });

/* ---------- back to top ---------- */
const btt = document.createElement('button');
btt.type = 'button'; btt.className = 'btt'; btt.setAttribute('aria-label', 'Back to top'); btt.title = 'Back to top';
btt.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>';
btt.addEventListener('click', () => scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' }));
document.body.appendChild(btt);

/* ---------- one scroll handler for all of it ---------- */
let tick = 0;
const run = () => { tick = 0; stuck(); spy(); btt.classList.toggle('show', scrollY > innerHeight * 1.5); };
addEventListener('scroll', () => { if (!tick) tick = requestAnimationFrame(run); }, { passive: true });
addEventListener('resize', () => { spyAt = -1e9; run(); });
const rebuild = () => setTimeout(() => { last = -2; make(); run(); }, 60);
addEventListener('hashchange', rebuild);
addEventListener('load', () => { rebuild(); setTimeout(() => { spyAt = -1e9; mark(); }, 1200); });
rebuild();
})();
"""
