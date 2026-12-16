"""Player cards and rank tiers for the Arena home page.

One collectible card per player. The front has the photo, the Elo rating, the rank tier and six skills; a tap turns the card
over to the real figures behind the skills, the best partner and the toughest rival.

Nothing is set by hand: every figure comes from tables.json, so cards and tiers move with each new match day.
- Tier: fixed Elo steps (TIERS). Everyone started the season on 1,500, which is Gold.
- Skills: the measure is scaled across the group, best 99 and lowest 40; the back of the card shows the measure itself.
- Best partner and toughest rival: the same rule as the Partnerships and Opponents pages (10+ matches together, 15+ meetings).
"""
from html import escape
import season_data as SD

# (name, lowest Elo, colour, second colour)
TIERS = [('Bronze', 0, '#E0965A', '#8A4B22'), ('Silver', 1200, '#CFD8E6', '#76859C'), ('Gold', 1400, '#FFD23F', '#B77F00'),
         ('Diamond', 1600, '#5CE1FF', '#2F6BFF'), ('Legend', 1800, '#FF5FB0', '#8B5CFF')]
TOP, LOW = 99, 40

# emblem drawings inside the shared shield
_EM = {
    'Bronze': '<path d="m8 13 4-3 4 3"/>',
    'Silver': '<path d="m8 11.5 4-3 4 3"/><path d="m8 15.5 4-3 4 3"/>',
    'Gold': '<path d="m12 7.2 1.6 3.2 3.5.5-2.5 2.5.6 3.5-3.2-1.7-3.2 1.7.6-3.5L6.9 10.9l3.5-.5z"/>',
    'Diamond': '<path d="M9 8h6l2.2 3L12 17l-5.2-6z"/><path d="M6.8 11h10.4"/><path d="m10.4 11 1.6 6 1.6-6"/>',
    'Legend': '<path d="M7 15.5h10l1-6-3.4 2.4L12 7.4 9.4 11.9 6 9.5z"/>',
}


def _sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', '−')


def tier_i(elo):
    """Index of the tier an Elo rating is in."""
    return max(i for i, t in enumerate(TIERS) if elo >= t[1])


def emblem(i, cls='tr-em'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true"><path class="tr-sh" d="M12 2 4 5v7c0 5 3.6 8.4 8 10 4.4-1.6 8-5 8-10V5z"/>{_EM[TIERS[i][0]]}</svg>')


def tier_style(i):
    return f'--tc:{TIERS[i][2]};--tc2:{TIERS[i][3]}'


def tier_badge(elo):
    """The small tier chip used on the leaderboard cards and the player reports."""
    i = tier_i(elo)
    return (f'<span class="ar-bdg tr-b" style="{tier_style(i)}" title="{TIERS[i][0]} tier: Elo {elo:,}. {_range(i)}">{emblem(i, "ar-ic")}{TIERS[i][0]}</span>')


def _range(i):
    lo, hi = TIERS[i][1], TIERS[i + 1][1] - 1 if i + 1 < len(TIERS) else None
    return f'{lo:,} and above' if hi is None else f'Below {hi + 1:,}' if not lo else f'{lo:,} to {hi:,}'


def skills(T, P):
    """{player: [(label, score 40-99, real figure, what it is)]}"""
    PL = {x['player']: x for x in T['players']}; E = {x['player']: x for x in T['estimates']}; PR = {x['player']: x for x in T['pressure']}
    S = [  # label, value, how it reads, what it is, True when higher is better
        ('Attack', lambda p: PL[p]['PF'] / PL[p]['P'], lambda p: f'{PL[p]["PF"] / PL[p]["P"]:.1f} pts', 'Points the player’s side scores a match', True),
        ('Clutch', lambda p: PR[p]['c3_W'] / max(1, PR[p]['c3_W'] + PR[p]['c3_L']), lambda p: f'{PR[p]["c3_record"]}', 'Won–lost in matches decided by 3 points or fewer', True),
        ('Knockout', lambda p: PL[p]['ko_pct'], lambda p: PL[p]['ko_record'], 'Won–lost in eliminators and finals', True),
        ('Form', lambda p: E[p]['form10'], lambda p: f'{E[p]["form10_record"]} · {_sg(E[p]["form10"], 1)}', 'Last 10 matches: won–lost, and points a match better or worse than expected', True),
        ('Steady', lambda p: E[p]['daily_sd'], lambda p: f'±{E[p]["daily_sd"]:.1f} a day', 'How much the level changes from day to day; smaller is better', False),
        ('Teamwork', lambda p: E[p]['uplift'], lambda p: f'{_sg(E[p]["uplift"], 1)} a match', 'How much better partners do with this player than without', True),
    ]
    out = {p: [] for p in P}
    for label, get, fmt, what, high in S:
        v = {p: get(p) if high else -get(p) for p in P}
        lo, hi = min(v.values()), max(v.values())
        for p in P:
            sc = round(LOW + (TOP - LOW) * (v[p] - lo) / (hi - lo)) if hi > lo else round((LOW + TOP) / 2)
            out[p].append((label, sc, fmt(p), what))
    return out


def _elo_days(T, P):
    """{player: [(day, Elo after it)]} in day order, days played only."""
    out = {p: [] for p in P}
    for r in sorted(T['daily'], key=lambda r: r['day_index']):
        if r['played'] and r['elo'] and r['player'] in out:
            out[r['player']].append((r['day'], r['elo']))
    return out


def cards_html(T, P, slug, col):
    PL = {x['player']: x for x in T['players']}; E = {x['player']: x for x in T['estimates']}
    SK = skills(T, P); ED = _elo_days(T, P)
    last = T['matches'][-1]['day']; OFF = SD.offline(T)
    order = sorted(P, key=lambda p: -E[p]['elo'])
    cards = []
    for p in order:
        e, x = E[p], PL[p]
        elo, i = e['elo'], tier_i(e['elo'])
        name = TIERS[i][0]
        # distance to the next tier
        if i + 1 < len(TIERS):
            nx = TIERS[i + 1]; span = nx[1] - (TIERS[i][1] or nx[1] - 400)
            fill = max(3, min(100, 100 * (1 - (nx[1] - elo) / span)))
            prog = f'{nx[1] - elo:,} Elo to {nx[0]}'
        else:
            fill, prog = 100, 'Top tier reached'
        # tier change on the latest day
        mv = SD.offline_tag(OFF, p)   # same corner: a tier change only shows on a day the player was there
        if ED[p] and ED[p][-1][0] == last and len(ED[p]) > 1:
            was = tier_i(ED[p][-2][1])
            if was != i:
                mv = f'<span class="pk-mv {"up" if i > was else "dn"}">{"▲ Promoted" if i > was else "▼ Dropped"} · {escape(last)}</span>'
        pday, pelo = max(ED[p], key=lambda d: d[1])
        mates = [r for r in T['partners'] if r['player'] == p and r['P'] >= 10]
        opps = [r for r in T['opponents'] if r['player'] == p and r['P'] >= 15]
        mate = max(mates, key=lambda r: r['dpm']) if mates else None
        riv = min(opps, key=lambda r: r['win_pct']) if opps else None
        sk = ''.join(f'<span class="pk-s{" mx" if sc == TOP else ""}" title="{escape(what)}: {escape(real)}"><b>{sc}</b><small>{lab}</small></span>' for lab, sc, real, what in SK[p])
        rows = ''.join(f'<li title="{escape(what)}"><span>{lab}</span><i aria-hidden="true"><u style="width:{sc}%"></u></i><b>{escape(real)}</b></li>' for lab, sc, real, what in SK[p])
        who = lambda r, k, t, cls: (f'<span class="pk-w {cls}"><img data-ph-avatar="{escape(r[k])}" alt=""><span><small>{t}</small><b>{escape(r[k])}</b></span><em>{r["record"]}</em></span>' if r else '')
        cards.append(
            f'<article class="pk ar-reveal tr-{name.lower()}" style="--pc:{col(p)};{tier_style(i)}" data-pk="{slug[p]}"><div class="pk-in">'
            f'<button type="button" class="pk-f pk-front" data-pk-flip aria-label="{escape(p)}: {"offline, " if p in OFF else ""}{name} tier, Elo {elo:,}. '
            + ', '.join(f'{lab} {sc}' for lab, sc, _r, _w in SK[p]) + '. Turn the card over">'
            f'<span class="pk-ph"><img data-ph-portrait="{escape(p)}" alt=""></span><span class="pk-foil" aria-hidden="true"></span>'
            f'<span class="pk-top"><b>{elo:,}</b><small>Elo</small>{emblem(i)}<span class="pk-rk">#{e["overall_rank"]}</span></span>{mv}'
            f'<span class="pk-body"><span class="pk-n">{escape(p)}</span><span class="pk-t">{name}</span>'
            f'<span class="pk-sk">{sk}</span>'
            f'<span class="pk-pr"><i><u style="width:{fill:.0f}%"></u></i><small>{prog}</small></span></span></button>'
            f'<div class="pk-f pk-back" inert><div class="pk-bh"><b>{escape(p)}</b><span>{emblem(i)}{name}</span></div>'
            f'<ul class="pk-l">{rows}</ul>'
            f'{who(mate, "partner", "Best partner", "ok")}{who(riv, "opponent", "Toughest rival", "bad")}'
            f'<p class="pk-pk">Peak Elo <b>{pelo:,}</b> after {escape(pday)} · {x["titles"]} title{"" if x["titles"] == 1 else "s"}</p>'
            f'<div class="pk-bt"><button type="button" data-pk-flip>Turn back</button><button type="button" class="go" data-goto-player="{slug[p]}">Full report</button></div>'
            f'</div></div></article>')
    ladder = ''.join(
        f'<li style="{tier_style(i)}" class="{"" if any(tier_i(E[p]["elo"]) == i for p in P) else "none"}">{emblem(i)}<span><b>{t[0]}</b><small>{_range(i)}</small></span>'
        f'<span class="tr-who">' + ''.join(f'<img data-ph-avatar="{escape(p)}" alt="{escape(p)}" title="{escape(p)} · {E[p]["elo"]:,}" style="--pc:{col(p)}">' for p in order if tier_i(E[p]['elo']) == i)
        + '</span></li>' for i, t in reversed(list(enumerate(TIERS))))
    return (f'<section class="ar-block pks" id="cards"><div class="ar-head"><p class="ar-eyebrow">Rank tiers · through {escape(last)}</p><h2 class="ar-h">Player cards</h2></div>'
            f'<p class="ar-story">Tap a card to turn it over, tap again to turn it back. The tier comes from the Elo rating: win to climb, lose and you can drop.</p>'
            f'<div class="pk-row ar-reveal">{"".join(cards)}</div>'
            f'<ol class="tr-lad" aria-label="Rank tiers">{ladder}</ol>'
            f'<p class="ar-note">Everyone started the season on 1,500 Elo, in Gold. In each skill the best player in the group gets {TOP} and the lowest {LOW}; the back of the card has the real figures. '
            f'# is the overall rank from the Leaderboard.</p></section>')


CARDS_CSS = r"""
/* ================= player cards + rank tiers ================= */
.tr-b { --bc: var(--tc); }
.tr-em .tr-sh, .ar-bdg .tr-sh { fill: color-mix(in srgb, var(--tc) 18%, transparent); }
.pk-row { position: relative; display: flex; flex-wrap: wrap; justify-content: center; gap: 20px; perspective: 1600px; }
.pk { position: relative; flex: 0 0 auto; width: 270px; height: 432px; perspective: 1100px; }
.pk-in { position: absolute; inset: 0; transform-style: preserve-3d; transition: transform .65s cubic-bezier(.3, .9, .3, 1); }
.pk.on .pk-in { transform: rotateY(180deg); }
@media (hover: hover) { .pk:not(.on):hover .pk-in { transform: translateY(-6px) rotateX(3deg) rotateY(-5deg); } .pk.on:hover .pk-in { transform: translateY(-6px) rotateY(180deg); } }
.pk-f { position: absolute; inset: 0; width: 100%; margin: 0; padding: 0; overflow: hidden; border-radius: 24px; color: #F5F7FA; font: inherit; text-align: left;
  -webkit-backface-visibility: hidden; backface-visibility: hidden; border: 2px solid transparent;
  background: linear-gradient(170deg, color-mix(in srgb, var(--tc2) 46%, #0B0F17), #0B0F17 62%) padding-box, linear-gradient(150deg, var(--tc), var(--tc2) 45%, #18202F 60%, var(--tc)) border-box;
  box-shadow: 0 26px 44px -30px var(--tc), 0 18px 34px -24px #000; }
.pk-front { display: block; cursor: pointer; } .pk-back { cursor: pointer; }
.pk-f:focus-visible, .pk-bt button:focus-visible { outline: 3px solid var(--ar-cyan); outline-offset: 3px; }
.pk-back { display: flex; flex-direction: column; gap: 9px; padding: 16px 15px 14px; transform: rotateY(180deg); }
.pk-ph { position: absolute; inset: 0 0 auto 0; height: 66%; background: radial-gradient(70% 60% at 62% 40%, color-mix(in srgb, var(--tc) 42%, transparent), transparent 75%);
  -webkit-mask-image: linear-gradient(#000 66%, transparent); mask-image: linear-gradient(#000 66%, transparent); }
.pk-ph img { width: 100%; height: 100%; object-fit: cover; object-position: 50% 12%; display: block; }
.pk-ph::after { content: ""; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(8, 11, 18, .78), rgba(8, 11, 18, .1) 46%, transparent); }
.pk-foil { position: absolute; inset: 0; opacity: 0; pointer-events: none; transform: translateX(-70%);
  background: linear-gradient(112deg, transparent 38%, color-mix(in srgb, var(--tc) 38%, transparent) 47%, rgba(255, 255, 255, .34) 50%, color-mix(in srgb, var(--tc2) 40%, transparent) 54%, transparent 64%); }
@media (hover: hover) { .pk:hover .pk-foil { opacity: 1; transform: translateX(70%); transition: transform .9s ease-out, opacity .2s; } }
.pk-top { position: absolute; left: 14px; top: 14px; display: grid; justify-items: center; gap: 3px; text-shadow: 0 2px 10px rgba(0, 0, 0, .8); }
.pk-top > b { font: 800 27px/1 var(--ar-h); color: var(--tc); font-variant-numeric: tabular-nums; }
.pk-top > small { font-size: 11px; font-weight: 700; letter-spacing: .18em; text-transform: uppercase; }
.pk-top .tr-em { width: 42px; height: 42px; margin-top: 6px; color: var(--tc); filter: drop-shadow(0 3px 8px rgba(0, 0, 0, .7)); }
.pk-rk { font: 700 14px/1 var(--ar-h); margin-top: 3px; }
.pk-mv { position: absolute; right: 12px; top: 14px; padding: 5px 9px; border-radius: 999px; font-size: 11px; font-weight: 800; color: #0A0E14; background: var(--ar-lime); }
.pk-mv.dn { color: #fff; background: #C2304C; }
.pk-body { position: absolute; inset: auto 14px 14px 14px; display: grid; justify-items: center; }
.pk-n { font: 800 23px/1.1 var(--ar-h); letter-spacing: .03em; text-transform: uppercase; text-shadow: 0 2px 12px #000; }
.pk-t { margin-top: 4px; font-size: 12px; font-weight: 800; letter-spacing: .26em; text-indent: .26em; text-transform: uppercase; color: var(--tc); }
.pk-sk { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px 4px; width: 100%; margin-top: 10px; padding-top: 10px; border-top: 1px solid color-mix(in srgb, var(--tc) 40%, transparent); }
.pk-s { display: grid; justify-items: center; gap: 2px; }
.pk-s b { font: 800 20px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.pk-s.mx b { color: var(--tc); text-shadow: 0 0 14px color-mix(in srgb, var(--tc) 60%, transparent); }
.pk-s small { font-size: 11px; font-weight: 600; color: #B9C2D0; }
.pk-pr { width: 100%; display: grid; gap: 5px; justify-items: center; margin-top: 11px; }
.pk-pr i, .pk-l i { display: block; width: 100%; height: 5px; border-radius: 9px; background: rgba(255, 255, 255, .12); overflow: hidden; }
.pk-pr u, .pk-l u { display: block; height: 100%; border-radius: 9px; background: linear-gradient(90deg, var(--tc2), var(--tc)); }
.pk-pr small { font-size: 12px; color: #B9C2D0; }
.pk-bh { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.pk-bh b { font: 800 18px/1.1 var(--ar-h); text-transform: uppercase; }
.pk-bh span { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 800; color: var(--tc); }
.pk-bh .tr-em { width: 21px; height: 21px; }
.pk-l { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.pk-l li { display: grid; grid-template-columns: 68px minmax(0, 1fr) auto; align-items: center; gap: 8px; margin: 0; padding: 0; font-size: 12px; color: #B9C2D0; }
.pk-l li::before { content: none; }
.pk-l b { min-width: 72px; text-align: right; font-size: 12px; font-weight: 700; color: #F5F7FA; font-variant-numeric: tabular-nums; white-space: nowrap; }
.pk-w { display: grid; grid-template-columns: 34px minmax(0, 1fr) auto; align-items: center; gap: 9px; padding: 6px 10px 6px 7px; border-radius: 13px; background: rgba(255, 255, 255, .055); }
.pk-w img { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; }
.pk-w > span { display: grid; gap: 1px; }
.pk-w small { font-size: 11px; color: #B9C2D0; }
.pk-w b { font-size: 14px; }
.pk-w em { font: 800 14px/1 var(--ar-h); font-style: normal; color: var(--ar-lime); }
.pk-w.bad em { color: #FF8A9F; }
.pk-pk { margin: 0; font-size: 12px; text-align: center; color: #B9C2D0; }
.pk-pk b { color: var(--tc); }
.pk-bt { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: auto; }
.pk-bt button { min-height: 40px; border-radius: 12px; cursor: pointer; font: 700 12px/1 var(--m-body); color: #F5F7FA; background: rgba(255, 255, 255, .07); border: 1px solid rgba(255, 255, 255, .16); }
.pk-bt .go { color: #0A0E14; background: var(--tc); border-color: transparent; }
.tr-lad { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.tr-lad li { display: grid; grid-template-columns: 34px minmax(0, 1fr); align-items: center; gap: 4px 10px; margin: 0; padding: 12px; border-radius: 16px; background: linear-gradient(180deg, color-mix(in srgb, var(--tc) 13%, #111722), #0D121B); border: 1px solid color-mix(in srgb, var(--tc) 34%, transparent); }
.tr-lad li::before { content: none; }
.tr-lad li.none { opacity: .6; }
.tr-lad .tr-em { width: 34px; height: 34px; color: var(--tc); }
.tr-lad b { display: block; font: 700 14px/1.2 var(--ar-h); color: var(--tc); }
.tr-lad small { font-size: 12px; color: #B9C2D0; }
.tr-who { grid-column: 1 / -1; display: flex; min-height: 28px; padding-left: 6px; }
.tr-who img { width: 28px; height: 28px; margin-left: -6px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); background: #0D121B; }
@media (max-width: 980px) { .tr-lad { grid-template-columns: 1fr; gap: 7px; } .tr-lad li { grid-template-columns: 30px minmax(0, 1fr) auto; padding: 9px 12px; } .tr-lad .tr-em { width: 30px; height: 30px; } .tr-who { grid-column: auto; } }
@media (max-width: 760px) {
  /* one card at a time, always in the middle (the first and last too) */
  .pk-row { flex-wrap: nowrap; justify-content: flex-start; gap: 2px; margin: 0 -16px -20px; padding: 12px calc(50% - 119px) 48px; overflow-x: auto; overflow-y: hidden; overscroll-behavior-x: contain; scroll-snap-type: x mandatory; scrollbar-width: none; perspective: none; }
  .pk-row::-webkit-scrollbar { display: none; }
  .pk { scroll-snap-align: center; scroll-snap-stop: always; }
  /* the row comes in as one piece; its cards must not each wait for their own entrance while being swiped */
  .ar-js .pks .pk.ar-reveal { opacity: 1; animation: none; }
}
@media (min-width: 761px) { .ar-js .pks .pk-row.ar-reveal { opacity: 1; animation: none; } }
/* swiping: the middle card faces you, its neighbours turn away, shrink and dim, following the finger.
   Scroll-linked where the browser has it; elsewhere CARDS_JS sets --k (-1 left .. 1 right) and --a (its size) */
@media (max-width: 760px) and (prefers-reduced-motion: no-preference) {
  .pk-in { rotate: y calc(var(--k, 0) * -18deg); scale: calc(1 - var(--a, 0) * .08); }
  .pk > .pk-in > .pk-f::after { content: ""; position: absolute; inset: -2px; z-index: 3; pointer-events: none; background: #05080E; opacity: calc(var(--a, 0) * .5); }
  @supports (animation-timeline: view()) {
    .pk { view-timeline: --pk inline; }
    .pk-in { animation: pk-turn linear both; animation-timeline: --pk; }
    .pk > .pk-in > .pk-f::after { animation: pk-dim linear both; animation-timeline: --pk; }
  }
}
@keyframes pk-turn { 0% { rotate: y -18deg; scale: .92; } 50% { rotate: y 0deg; scale: 1; } 100% { rotate: y 18deg; scale: .92; } }
@keyframes pk-dim { 0%, 100% { opacity: .5; } 50% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .pk-in, .pk:hover .pk-foil { transition: none; } .pk:not(.on):hover .pk-in { transform: none; } .pk.on:hover .pk-in { transform: rotateY(180deg); } }
"""

CARDS_JS = r"""
(() => {
  const row = document.querySelector('.pk-row'), phone = matchMedia('(max-width: 760px)'), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!row) return;
  // a click anywhere on a card turns it over, the next click turns it back; the face that is turned away cannot be tabbed to or read out
  document.addEventListener('click', (ev) => {
    const c = ev.target.closest('.pk'); if (!c || ev.target.closest('[data-goto-player]')) return;   // Full report opens the report
    const on = c.classList.toggle('on');
    const [front, back] = [c.querySelector('.pk-front'), c.querySelector('.pk-back')];
    front.inert = on; back.inert = !on;
    (on ? back.querySelector('button') : front).focus({ preventScroll: true });
    if (phone.matches) row.scrollTo({ left: c.offsetLeft - (row.clientWidth - c.offsetWidth) / 2, behavior: still ? 'auto' : 'smooth' });   // a tapped neighbour moves to the middle
  });
  // the swipe effect for browsers without scroll-linked animation (see CARDS_CSS)
  if (still || CSS.supports('animation-timeline: view()')) return;
  let raf = 0;
  const turn = () => {
    raf = 0; if (!phone.matches) return;
    const w = row.clientWidth, mid = row.scrollLeft + w / 2;
    for (const c of row.children) {
      const k = Math.max(-1, Math.min(1, (c.offsetLeft + c.offsetWidth / 2 - mid) / ((w + c.offsetWidth) / 2)));
      c.style.setProperty('--k', k.toFixed(3)); c.style.setProperty('--a', Math.abs(k).toFixed(3));
    }
  };
  const ask = () => { raf = raf || requestAnimationFrame(turn); };
  row.addEventListener('scroll', ask, { passive: true }); addEventListener('resize', ask); phone.addEventListener('change', ask); ask();
})();
"""
