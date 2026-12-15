"""Season history sections for the Arena site, drawn from season_data.py (which reads tables.json).

- milestones_html: "Coming up" milestone cards for the home page.
- history_html:    the History page: every final week by week (with a player filter), records, how a match day works, bios.
- profile_html:    a small rivalry strip (and the bio, if one is filled in) for each player's profile.
Nothing here holds a number of its own: every figure is computed from the match list on each rebuild.
"""
import math
from html import escape
import season_data as SD
import insights as IN
import rating_fit as RF

MINUS = '−'


def _sg(x, d=0):
    return (f'{x:+.{d}f}' if d else f'{x:+d}').replace('-', MINUS)


def _av(p, col, cls='ss-av'):
    return f'<img class="{cls}" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'


def _pair(ps, col, cls='ss-av'):
    return f'<span class="ss-pair">{"".join(_av(p, col, cls) for p in ps)}</span>'


def _names(ps):
    return ' + '.join(escape(p) for p in ps)


_I = {
    'trophy': '<path d="M8 21h8"/><path d="M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3"/><path d="M7 5H4v2a3 3 0 0 0 3 3"/>',
    'flag': '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>',
    'swords': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6"/><path d="M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6"/><path d="m8 16-4 4"/>',
    'handshake': '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>',
    'skull': '<circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><path d="M8 20v2h8v-2"/><path d="m12.5 17-.5-1-.5 1h1z"/><path d="M16 20a2 2 0 0 0 1.56-3.25 8 8 0 1 0-11.12 0A2 2 0 0 0 8 20"/>',
    'ghost': '<path d="M9 10h.01"/><path d="M15 10h.01"/><path d="M12 2a8 8 0 0 0-8 8v12l3-3 2.5 2.5L12 19l2.5 2.5L17 19l3 3V10a8 8 0 0 0-8-8z"/>',
    'gap': '<path d="M3 12h4"/><path d="M17 12h4"/><path d="m7 8 4 4-4 4"/><path d="m17 8-4 4 4 4"/>',
    'up': '<path d="m18 15-6-6-6 6"/>',
    'down': '<path d="m6 9 6 6 6-6"/>',
    'fire': '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    'bolt': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'shield': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    'clock': '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    'star': '<path d="m12 2 3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>',
    'book': '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    'medal': '<circle cx="12" cy="15" r="6"/><path d="M8.5 9.5 6 2h4l2 5"/><path d="M15.5 9.5 18 2h-4l-2 5"/>',
}


def ic(n, cls='ss-ic'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


def _head(eyebrow, title, sid, lead=''):
    return (f'<div class="ar-head"><p class="ar-eyebrow">{eyebrow}</p><h2 class="ar-h" id="{sid}-h">{title}</h2></div>'
            + (f'<p class="ar-story">{lead}</p>' if lead else ''))


# ================================================================== milestones (home page)
def milestones_html(T, P, slug, col):
    rows = SD.milestones_each(T, P)
    if not rows:
        return ''
    cards = []
    for r in rows:
        p = r['player']
        soon = r['eta'] < 1
        when = 'could come next match day' if soon else f'about {math.ceil(r["eta"])} match days at the usual pace'
        cards.append(
            f'<button type="button" class="ms-card ar-reveal{" soon" if soon else ""}" data-goto-player="{slug[p]}" style="--pc:{col(p)}" '
            f'aria-label="{escape(p)}: {r["cur"]:,} {escape(r["label"].lower())}, {r["left"]:,} to go to {r["target"]:,}. Open profile">'
            f'<span class="ms-top">{_av(p, col, "ms-av")}<span class="ms-who"><b>{escape(p)}</b><small>{escape(r["label"])}</small></span>'
            f'<span class="ms-goal"><small>Target</small><b>{r["target"]:,}</b></span></span>'
            f'<span class="ms-num"><b>{r["cur"]:,}</b><span>{r["left"]:,} {escape(r["unit"])} to go</span></span>'
            f'<span class="ms-bar" role="progressbar" aria-valuemin="{r["prev"]}" aria-valuemax="{r["target"]}" aria-valuenow="{r["cur"]}">'
            f'<i style="--w:{r["pct"] * 100:.1f}%"></i></span>'
            f'<span class="ms-eta">{ic("clock")}{"Next milestone " if soon else ""}{when}</span></button>')
    return (f'<section class="ar-block ms" id="milestones">'
            + _head('Coming up', 'Player milestones', 'milestones',
                    'The next round number for every player, worked out from every recorded match. The bar runs from the last milestone to the next; '
                    '“usual pace” is the player’s season average per match day. Nearest first.')
            + f'<div class="ms-grid ms-all">{"".join(cards)}</div></section>')


# ================================================================== week by week: every final once, with the story of its week
def _ord(n):
    return f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'


def _day(d):
    return f'Day {escape(d.split()[1][1:])}'


def _facts(s, P, seed):
    """What else the week is remembered for, as (icon, label, text): best player, biggest upset or comeback, ranking move."""
    out = []
    t, t2 = s['top'], s['second']
    if t:
        then = f' <small>then {escape(t2["player"])} {t2["W"]}–{t2["L"]}, {_sg(t2["diff"])}</small>' if t2 else ''
        out.append(('star', 'Best player', f'<b>{escape(t["player"])}</b> {t["W"]}–{t["L"]}, {_sg(t["diff"])} points{then}'))
    u, low = s['upset'], None
    for d, ps, _ in s['champs']:      # a champion from the lowest seed of the week
        for p in ps:
            sd = seed.get((p, d))
            if sd and sd >= 4 and (not low or sd > low[1]):
                low = (p, sd, d)
    if u and (u['rl'] - u['rw'] >= 3 or not low):
        m = u['m']
        out.append(('bolt', 'Upset', f'<b>{_names(m["win"])}</b> beat {_names(m["lose"])} {m["ws"]}–{m["ls"]} '
                                     f'<small>{_day(m["day"])} · rated {u["rw"]} against {u["rl"]}</small>'))
    elif low:
        out.append(('fire', 'Comeback', f'<b>{escape(low[0])}</b> won the title from seed {low[1]} <small>{_day(low[2])}</small>'))
    if s['lead_was'] and s['leader'] != s['lead_was']:
        out.append(('medal', 'Ranking', f'<b>{escape(s["leader"])}</b> took 1st place from {escape(s["lead_was"])}'))
    elif s['moves']:
        p, a, b = max(s['moves'], key=lambda x: (abs(x[1] - x[2]), x[1] > x[2]))
        out.append(('up' if b < a else 'down', 'Ranking', f'<b>{escape(p)}</b> {"up" if b < a else "down"} from {_ord(a)} to {_ord(b)}'))
    return out


OPEN_WEEKS = 3      # the newest weeks start open; older ones open with a tap


def _weeks(T, P, slug, col):
    H = SD.honours(T, P)
    roll = H['roll']
    S = SD.story(T, P)
    seed = {(r['player'], r['day']): r['seed'] for r in T['daily'] if r['played']}
    order = sorted(P, key=lambda p: (-H['titles'][p], -H['runner_up'][p], P.index(p)))
    chips = (f'<button type="button" class="hx-f" data-hx="" aria-pressed="true"><b>Everyone</b><small>{len(roll)} finals</small></button>'
             + ''.join(f'<button type="button" class="hx-f" data-hx="{escape(p)}" aria-pressed="false" style="--pc:{col(p)}" '
                       f'aria-label="Show {escape(p)}’s finals: {H["titles"][p]} won, {H["runner_up"][p]} lost">{_av(p, col)}'
                       f'<b>{escape(p)}</b><small>{H["titles"][p]} won</small></button>' for p in order))
    cards = []
    for i, s in enumerate(reversed(S)):
        rows = [r for r in roll if r['week'] == s['week']]
        n = len(rows)
        won = {p: sum(p in r['champs'] for r in rows) for p in P}
        most = max(won.values())
        kings = [p for p in P if won[p] == most]
        how = 'both' if most == n == 2 else f'all {n}' if most == n else f'{most} of {n}'
        head = (f'<span class="hx-king">{"".join(_av(p, col) for p in kings)}<span><b>{" and ".join(escape(p) for p in kings)}</b> won {how}</span></span>'
                if n > 1 and most > 1 and len(kings) < 3 else '')
        li = ''.join(
            f'<li class="hx-r{" latest" if r is roll[-1] else ""}" data-w="{escape("|".join(r["champs"]))}" data-l="{escape("|".join(r["runners"]))}">'
            f'<span class="hx-d">{_day(r["day"])}</span>{_pair(r["champs"], col)}'
            f'<span class="hx-n"><b>{_names(r["champs"])}</b><small>beat {_names(r["runners"])}</small>'
            + (f'<small class="hx-note">{escape(r["note"])}</small>' if r['note'] else '')
            + f'</span><span class="hx-s"><b>{escape(r["score"])}</b><em hidden></em></span></li>' for r in reversed(rows))
        facts = ''.join(f'<li>{ic(a)}<span><small class="hx-k">{b}</small><span>{c}</span></span></li>' for a, b, c in _facts(s, P, seed))
        cards.append(
            f'<li class="hx-w{" latest" if i == 0 else ""}"><details{" open" if i < OPEN_WEEKS else ""}>'
            f'<summary><span class="hx-wk">Week {s["week"]}</span><span class="hx-c">{n} final{"s" if n != 1 else ""}</span>'
            f'{"<em class=hx-new>Latest</em>" if i == 0 else ""}{head}{ic("down", "hx-chev")}</summary>'
            f'<div class="hx-b"><ol class="hx-rows">{li}</ol>' + (f'<ul class="hx-facts" aria-label="Also in week {s["week"]}">{facts}</ul>' if facts else '')
            + '</div></details></li>')
    return (f'<div class="ar-block" id="hs-weeks"><div class="ar-head"><h2 class="ar-h" id="hs-weeks-h">Week by week</h2></div>'
            f'<p class="ar-story">Every final of the season, newest first. Pick a player to see only their finals.</p>'
            f'<div class="hx-fs" role="group" aria-label="Show finals of">{chips}</div>'
            f'<div class="hx-bar"><p class="hx-sum" id="hx-sum" aria-live="polite">{len(S)} weeks, {len(roll)} finals</p>'
            f'<button type="button" class="hx-all" id="hx-all">Open all weeks</button></div>'
            f'<ol class="hx-list">{"".join(cards)}</ol></div>')


# ================================================================== records book
def _where(m):
    return f'{escape(SD.day_name(m["day"]))} · {escape(m["label"])}'


def _records(T, P, slug, col):
    R = SD.records(T, P)
    tiles = []

    def tile(icn, title, value, unit, who, where):
        tiles.append(f'<li class="rb-t ar-reveal"><p class="rb-k">{ic(icn)}{title}</p><p class="rb-v"><b>{value}</b>{unit}</p>'
                     f'<p class="rb-who">{who}</p><p class="rb-w">{where}</p></li>')

    def people(xs):
        return ''.join(f'<span>{_av(x, col)}{escape(x)}</span>' for x in xs)

    def more(items):
        return f' · equalled in {len(items) - 1} other match{"es" if len(items) > 2 else ""}' if len(items) > 1 else ''

    m = R['margin']['items'][0]
    tile('bolt', 'Biggest win', f'{m["ws"]}–{m["ls"]}', '', f'<span>{_pair(m["win"], col)}{_names(m["win"])}</span>',
         f'beat {_names(m["lose"])} · {_where(m)}{more(R["margin"]["items"])}')
    if 'deuce' in R:
        m = R['deuce']['items'][0]
        tile('clock', 'Longest game', f'{m["ws"]}–{m["ls"]}', '', f'<span>{_pair(m["win"], col)}{_names(m["win"])}</span>',
             f'beat {_names(m["lose"])} · {_where(m)}{more(R["deuce"]["items"])}')
    st = R['streak']
    tile('fire', 'Winning streak', st['value'], 'matches in a row', people([x['player'] for x in st['items']]),
         '; '.join(f'{escape(x["start"])} to {escape(x["end"])}' if x['start'] != x['end'] else escape(x['start']) for x in st['items']))
    for key, icn, title, unit in (('day_points', 'target', 'Most points in a day', 'points'), ('day_wins', 'star', 'Most wins in a day', 'wins')):
        x = R[key]
        ds = list(dict.fromkeys(escape(SD.day_name(i['day'])) for i in x['items']))
        tile(icn, title, x['value'], unit, people(list(dict.fromkeys(i['player'] for i in x['items']))),
             '; '.join(ds) if len(ds) <= 3 else f'done {len(x["items"])} times')
    c = SD.rivalries(T, P)['closest'][0]
    tile('swords', 'Closest rivalry', f'{c["W"]}–{c["L"]}', f'in {c["P"]} matches', people([c['a'], c['b']]),
         f'The most even record between two opponents who have met {SD.OPP_MIN} times or more')
    return (f'<div class="ar-block rb" id="hs-records"><div class="ar-head"><h2 class="ar-h" id="hs-records-h">Season records</h2></div>'
            f'<ul class="rb-grid">{"".join(tiles)}</ul></div>')


# ================================================================== how a match day works (the numbers themselves are explained in plain.py)
def _how():
    band = RF.BAND
    q = [
        ('flag', 'How the final is decided',
         'After the qualifier rounds players are seeded by points difference, ties split by points scored. In the usual format seeds 1 and 2 go straight to '
         'the final; the next seeds play the eliminator, its points are added to their qualifier totals, and the best of them join the final. '
         'The organiser can choose another format; Match Day shows the rule for each day.'),
        ('trophy', 'What counts as a title',
         'A title is winning the day’s final, and both players of the winning pair get one. Match dates are not recorded, so finals are listed by week and day.'),
        ('star', 'How the 1–5 rating is set',
         f'Every match margin is shared out between the four players on court to find how many points a game each is above or below the group average. Recent days '
         f'count most: a day’s weight halves every {RF.HALF_LIFE:g} match days. Within {band / 2:.2f} points of the average is a 3; every further {band:.2f} points is '
         f'one level up or down. A rating moves at most one step a day.'),
    ]
    items = ''.join(f'<details class="hw-i"><summary>{ic(n)}<b>{t}</b></summary><p>{x}</p></details>' for n, t, x in q)
    return (f'<div class="ar-block hw" id="hs-how"><div class="ar-head"><h2 class="ar-h" id="hs-how-h">How a match day works</h2></div>'
            f'<div class="hw-list">{items}</div></div>')


# ================================================================== player bios
def _bios(P, slug, col):
    """Only players whose bio is filled in (player-bios.json); no section at all until there is one."""
    B = SD.bios(P)
    cards = []
    for p in P:
        b = B[p]
        if not any(b.values()):
            continue
        nick = f'<span class="bo-nick">“{escape(b["nickname"])}”</span>' if b['nickname'] else ''
        rows = ''.join(f'<li><small>{lab}</small><span>{escape(b[k])}</span></li>' for k, lab in SD.BIO_FIELDS if b[k] and k not in ('nickname', 'intro'))
        intro = f'<p class="bo-in">{escape(b["intro"])}</p>' if b['intro'] else ''
        cards.append(f'<button type="button" class="bo-card ar-reveal" data-goto-player="{slug[p]}" style="--pc:{col(p)}">'
                     f'<img class="bo-ph" data-ph-portrait="{escape(p)}" alt=""><span class="bo-b"><b class="bo-n">{escape(p)}</b>{nick}<ul>{rows}</ul>{intro}</span></button>')
    if not cards:
        return ''
    return (f'<div class="ar-block bo" id="hs-bios"><div class="ar-head"><h2 class="ar-h" id="hs-bios-h">Meet the players</h2></div>'
            f'<div class="bo-grid">{"".join(cards)}</div></div>')


# ================================================================== the History page
# Each fact appears once here. Title and pair tables live on the home page (Final streaks), best partner and toughest
# opponent in the profiles, what the numbers mean in the leaderboard's guide; the section menu is navux.py's page bar.
def history_html(T, P, slug, col):
    return ('<section class="bx-sec hs" id="history" data-panel="history" hidden>\n<h2>Season history</h2>\n'
            + _weeks(T, P, slug, col) + _records(T, P, slug, col) + IN.reached_html(T, P, slug, col) + _how() + _bios(P, slug, col) + '</section>\n')


HS_JS = r"""
(() => {
  // History page: show one player's finals, and open or close every week
  const root = document.getElementById('hs-weeks'); if (!root) return;
  const $$ = (s, el = root) => [...el.querySelectorAll(s)];
  const weeks = $$('.hx-w'), det = (w) => w.querySelector('details'), all = document.getElementById('hx-all'), sum = document.getElementById('hx-sum');
  const start = weeks.map((w) => det(w).open), total = sum.textContent;
  let before = start;
  const label = () => { const s = weeks.filter((w) => !w.hidden); all.textContent = s.every((w) => det(w).open) ? 'Close all weeks' : 'Open all weeks'; };
  const show = (p) => {
    const was = root.classList.contains('one');
    if (p && !was) before = weeks.map((w) => det(w).open);
    root.classList.toggle('one', !!p);
    let won = 0, lost = 0;
    weeks.forEach((w, i) => {
      let n = 0;
      $$('.hx-r', w).forEach((r) => {
        const a = r.dataset.w.split('|').includes(p), b = r.dataset.l.split('|').includes(p), em = r.querySelector('em');
        r.hidden = !!p && !a && !b; em.hidden = !p; em.textContent = a ? 'Won' : 'Lost';
        r.classList.toggle('is-w', !!p && a); r.classList.toggle('is-l', !!p && b);
        if (!r.hidden) n++; if (p && a) won++; if (p && b) lost++;
      });
      w.hidden = !n; w.querySelector('.hx-c').textContent = n + (n === 1 ? ' final' : ' finals');
      if (p) det(w).open = true; else if (was) det(w).open = before[i];
    });
    sum.textContent = p ? `${p}: ${won + lost} finals, ${won} won, ${lost} lost` : total;
    label();
  };
  root.addEventListener('click', (e) => {
    const f = e.target.closest('.hx-f');
    if (f) {
      const p = f.getAttribute('aria-pressed') === 'true' ? '' : f.dataset.hx;     // a second tap goes back to everyone
      $$('.hx-f').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.hx === p)));
      show(p); return;
    }
    if (e.target.closest('#hx-all')) { const s = weeks.filter((w) => !w.hidden), open = !s.every((w) => det(w).open); s.forEach((w) => { det(w).open = open; }); }
  });
  weeks.forEach((w) => det(w).addEventListener('toggle', label));
})();
"""


# ================================================================== profile strip
def profile_html(T, P, p, col):
    R = SD.rivalries(T, P)['per'][p]
    H = SD.honours(T, P)
    b = SD.bios(P)[p]
    bits = []
    if R['best']:
        bits.append(f'<span class="pf-r g">{ic("handshake")}<small>Best partner</small><b>{escape(R["best"]["partner"])}</b><em>{R["best"]["record"]}</em></span>')
    if R['nemesis']:
        bits.append(f'<span class="pf-r r">{ic("skull")}<small>Toughest opponent</small><b>{escape(R["nemesis"]["opponent"])}</b><em>{R["nemesis"]["record"]}</em></span>')
    if R['favourite']:
        bits.append(f'<span class="pf-r f">{ic("target")}<small>Best record against</small><b>{escape(R["favourite"]["opponent"])}</b><em>{R["favourite"]["record"]}</em></span>')
    if R['bogey']:
        bits.append(f'<span class="pf-r b">{ic("ghost")}<small>Bogey opponent</small><b>{escape(R["bogey"]["opponent"])}</b>'
                    f'<em>{_sg(R["bogey"]["vs_exp"], 1)} wins against what was expected</em></span>')
    bits.append(f'<span class="pf-r c">{ic("trophy")}<small>Titles · runner-up</small><b>{H["titles"][p]} · {H["runner_up"][p]}</b>'
                f'<em>{"first title " + escape(H["first"][p]) if p in H["first"] else "no title yet"}</em></span>')
    bio = ''
    if any(b.values()):
        rows = ''.join(f'<span><small>{lab}</small>{escape(b[k])}</span>' for k, lab in SD.BIO_FIELDS if b[k] and k != 'intro')
        intro = f'<p>{escape(b["intro"])}</p>' if b['intro'] else ''
        bio = f'<div class="pf-bio">{rows}{intro}</div>'
    return f'<div class="pf-strip">{"".join(bits)}</div>{bio}'


# ================================================================== styles
SEASON_CSS = r"""
/* ================= season history: milestones, week by week, records, how-to, bios ================= */
.ss-ic { width: 16px; height: 16px; flex: none; }
.ss-av { width: 30px; height: 30px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); flex: none; }
.ss-pair { display: inline-flex; flex: none; }
.ss-pair .ss-av + .ss-av { margin-left: -9px; }
.hs .ar-block { scroll-margin-top: 90px; }
.hs .ar-block + .ar-block { margin-top: 46px; }
.hs h3 { margin: 0; }

/* milestones */
.ms-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(255px, 1fr)); gap: 14px; }
/* one card per player: an even grid with no hole (7 players = a wide first card + 6) */
.ms-grid.ms-all { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.ms-grid.ms-all > .ms-card:first-child:nth-last-child(odd) { grid-column: span 2; }
@media (max-width: 1100px) { .ms-grid.ms-all { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .ms-grid.ms-all { grid-template-columns: 1fr; } .ms-grid.ms-all > .ms-card:first-child:nth-last-child(odd) { grid-column: auto; } }
.ms-card { position: relative; display: grid; gap: 12px; padding: 16px 16px 14px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer; overflow: hidden;
  border-radius: 20px; background: radial-gradient(120% 90% at 100% 0%, color-mix(in srgb, var(--pc) 16%, transparent), transparent 62%), var(--ar-glass);
  border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); transition: transform .2s ease, border-color .2s ease; }
.ms-card:hover, .ms-card:focus-visible { transform: translateY(-2px); border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.ms-card.soon { border-color: color-mix(in srgb, var(--ar-lime) 45%, transparent); }
.ms-card.soon::after { content: "SOON"; position: absolute; top: 0; right: 0; padding: 5px 10px 5px 14px; font: 900 9.5px/1 var(--ar-h); letter-spacing: .16em;
  color: #0a0f00; background: var(--ar-lime); clip-path: polygon(8px 0, 100% 0, 100% 100%, 0 100%); }
.ms-top { display: flex; align-items: center; gap: 10px; }
.ms-av { width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); background: #0D121B; box-shadow: 0 0 14px color-mix(in srgb, var(--pc) 40%, transparent); flex: none; }
.ms-who { display: grid; gap: 3px; min-width: 0; }
.ms-who b { font: 800 15px/1.1 var(--ar-h); letter-spacing: .04em; }
.ms-who small { font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.ms-goal { margin-left: auto; display: grid; justify-items: end; gap: 2px; padding-right: 4px; }
.ms-card.soon .ms-goal { padding-right: 40px; }
.ms-goal small { font-size: 10px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.ms-goal b { font: 900 18px/1 var(--ar-h); color: var(--ar-gold); }
.ms-num { display: flex; align-items: baseline; gap: 10px; }
.ms-num b { font: 900 clamp(30px, 3vw, 38px)/1 var(--ar-h); color: var(--pc); text-shadow: 0 0 18px color-mix(in srgb, var(--pc) 45%, transparent); font-variant-numeric: tabular-nums; }
.ms-num span { font-size: 13.5px; font-weight: 700; color: var(--ar-fg); }
.ms-bar { position: relative; height: 9px; border-radius: 99px; background: rgba(255, 255, 255, .07); overflow: hidden; }
.ms-bar i { position: absolute; inset: 0 auto 0 0; width: var(--w); border-radius: 99px; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 55%, transparent), var(--pc));
  box-shadow: 0 0 12px var(--pc); animation: ms-grow 1.1s var(--ar-ease) backwards; }
@keyframes ms-grow { from { width: 0; } }
.ms-eta { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ar-mut); }
.ms-eta .ss-ic { width: 14px; height: 14px; }

/* history: week by week */
#hs-weeks { gap: 16px; }
.hx-fs { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 8px; }
.hx-f { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 1px 9px; text-align: left; min-height: 48px; padding: 6px 12px 6px 8px; border-radius: 14px; border: 1px solid var(--ar-line2); background: rgba(255, 255, 255, .03);
  color: var(--ar-fg); font: inherit; cursor: pointer; white-space: nowrap; transition: border-color .2s ease, background-color .2s ease; }
.hx-f:first-child { grid-template-columns: minmax(0, 1fr); padding-left: 14px; --pc: var(--ar-lime); }
.hx-f .ss-av { grid-row: 1 / 3; }
.hx-f b { font-size: 14px; font-weight: 700; line-height: 1.2; align-self: end; }
.hx-f small { font-size: 12.5px; line-height: 1.2; align-self: start; color: var(--ar-mut); font-variant-numeric: tabular-nums; }
.hx-f:hover { border-color: var(--pc); }
.hx-f[aria-pressed="true"] { border-color: var(--pc); background: color-mix(in srgb, var(--pc) 16%, transparent); box-shadow: inset 0 0 0 1px var(--pc); }
.hx-f[aria-pressed="true"] small { color: var(--ar-fg); }
.hx-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 0 0 -8px; }
.hx-sum { margin: 0; font-size: 14px; color: var(--ar-mut); }
#hs-weeks.one .hx-sum { color: var(--ar-fg); font-weight: 700; }
.hx-all { flex: none; min-height: 40px; padding: 0 4px; border: 0; background: none; color: var(--ar-cyan); font: 700 13.5px/1 inherit; font-family: inherit; cursor: pointer; }
.hx-all:hover { text-decoration: underline; text-underline-offset: 4px; }
.hx-list, .hx-rows, .hx-facts { margin: 0; padding: 0; list-style: none; }
.hx-list { display: grid; gap: 10px; }
.hx-w { min-width: 0; border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.hx-w[hidden], .hx-r[hidden], .hx-s em[hidden] { display: none; }
.hx-w.latest { border-color: rgba(198, 255, 0, .4); }
.hx-w summary { display: flex; align-items: center; gap: 4px 14px; min-height: 56px; padding: 8px 16px; cursor: pointer; list-style: none; border-radius: 16px; }
.hx-w summary::-webkit-details-marker { display: none; }
.hx-w summary:hover .hx-chev { color: var(--ar-fg); }
.hx-wk { font: 900 16px/1 var(--ar-h); letter-spacing: .04em; white-space: nowrap; }
.hx-c { font-size: 13.5px; color: var(--ar-mut); white-space: nowrap; }
.hx-new { padding: 4px 8px; border-radius: 6px; background: var(--ar-lime); color: #0a0f00; font-size: 11.5px; font-weight: 800; font-style: normal; line-height: 1; }
.hx-king { display: flex; align-items: center; gap: 8px; min-width: 0; margin-left: auto; font-size: 14px; color: var(--ar-mut); }
.hx-king b { color: var(--ar-fg); }
.hx-king .ss-av { width: 26px; height: 26px; }
.hx-king .ss-av + .ss-av { margin-left: -14px; }
.hx-chev { width: 20px; height: 20px; flex: none; color: var(--ar-mut); transition: transform .2s ease; }
.hx-w summary > .hx-chev { margin-left: auto; }
.hx-w summary > .hx-king + .hx-chev { margin-left: 0; }
.hx-w details[open] .hx-chev { transform: rotate(180deg); }
.hx-b { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 8px 28px; padding: 0 16px 14px; }
.hx-r { display: grid; grid-template-columns: 48px auto minmax(0, 1fr) auto; align-items: center; gap: 4px 12px; padding: 10px 0; border-top: 1px solid var(--ar-line); }
.hx-d { font-size: 13px; font-weight: 700; color: var(--ar-mut); white-space: nowrap; }
.hx-n { display: grid; gap: 2px; min-width: 0; }
.hx-n b { font-size: 15px; line-height: 1.25; }
.hx-n small { font-size: 13px; line-height: 1.35; color: var(--ar-mut); }
.hx-n .hx-note { color: #FFB020; }
.hx-s { display: grid; justify-items: end; gap: 5px; }
.hx-s b { font: 900 16px/1 var(--ar-h); color: var(--ar-gold); font-variant-numeric: tabular-nums; white-space: nowrap; }
.hx-s em { font-size: 12.5px; font-weight: 800; font-style: normal; line-height: 1; }
.hx-r.is-w .hx-s em { color: var(--ar-lime); }
.hx-r.is-l .hx-s em { color: #FF8A8A; }
.hx-facts { display: grid; gap: 12px; align-content: start; padding: 12px 0 0; border-top: 1px solid var(--ar-line); }
.hx-facts li { display: grid; grid-template-columns: 18px minmax(0, 1fr); gap: 10px; font-size: 14px; line-height: 1.45; color: #C9D1DD; }
.hx-facts li > span { display: grid; align-content: start; gap: 1px; min-width: 0; }
.hx-facts .ss-ic { width: 18px; height: 18px; margin-top: 1px; color: var(--ar-cyan); }
.hx-facts b { color: var(--ar-fg); }
.hx-facts small { color: var(--ar-mut); font-size: 13px; }
#hs-weeks.one .hx-facts, #hs-weeks.one .hx-king { display: none; }
#hs-weeks.one .hx-w summary > .hx-king + .hx-chev { margin-left: auto; }
#hs-weeks.one .hx-b { grid-template-columns: minmax(0, 1fr); }
.hx-f:focus-visible, .hx-all:focus-visible, .hx-w summary:focus-visible, .hw-i summary:focus-visible { outline: 2px solid var(--ar-cyan); outline-offset: 2px; }

/* records */
.rb-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 0; padding: 0; list-style: none; }
.rb-t { display: grid; gap: 8px; align-content: start; padding: 16px; border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.rb-k { display: flex; align-items: center; gap: 8px; margin: 0; font-size: 14px; font-weight: 700; line-height: 1.2; color: #C9D1DD; }
.rb-k .ss-ic { color: var(--ar-cyan); }
.rb-v { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 8px; margin: 0; font-size: 14px; color: var(--ar-mut); }
.rb-v b { font: 900 32px/1.05 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; }
.rb-who { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; margin: 0; font-weight: 700; font-size: 14.5px; }
.rb-who > span { display: inline-flex; align-items: center; gap: 7px; }
.rb-who .ss-av { width: 26px; height: 26px; }
.rb-w { margin: 0; font-size: 13px; color: var(--ar-mut); line-height: 1.45; }

/* how a match day works */
.hw-list { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; align-items: start; }
.hw-i { border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.hw-i summary { display: flex; align-items: center; gap: 10px; min-height: 52px; padding: 10px 16px; cursor: pointer; list-style: none; border-radius: 16px; font-size: 14.5px; line-height: 1.3; }
.hw-i summary::-webkit-details-marker { display: none; }
.hw-i summary::after { content: "+"; margin-left: auto; font: 900 18px/1 var(--ar-h); color: var(--ar-cyan); transition: transform .2s ease; }
.hw-i[open] summary::after { transform: rotate(45deg); }
.hw-i summary .ss-ic { color: var(--ar-cyan); width: 18px; height: 18px; }
.hw-i p { margin: 0; padding: 0 16px 16px; font-size: 14px; line-height: 1.6; color: #C9D1DD; }

/* bios */
.bo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
.bo-card { display: grid; grid-template-columns: 86px minmax(0, 1fr); gap: 14px; padding: 12px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer;
  border-radius: 18px; background: var(--ar-glass); border: 1px solid var(--ar-line); transition: border-color .2s ease; }
.bo-card:hover, .bo-card:focus-visible { border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.bo-ph { width: 86px; aspect-ratio: 3 / 4; height: auto; border-radius: 12px; object-fit: cover; background: #0D121B; border: 1px solid color-mix(in srgb, var(--pc) 50%, transparent); }
.bo-b { display: grid; gap: 6px; align-content: start; min-width: 0; }
.bo-n { font: 800 16px/1.1 var(--ar-h); letter-spacing: .04em; }
.bo-nick { font: 700 13px/1.2 var(--ar-h); color: var(--pc); }
.bo-b ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }
.bo-b li { display: grid; gap: 1px; font-size: 13px; }
.bo-b li small { font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.bo-in { margin: 0; font-size: 13px; line-height: 1.5; color: #C9D1DD; }

/* profile strip */
.pf-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px; margin: 12px 0 4px; }
.pf-r { display: grid; grid-template-columns: 18px minmax(0, 1fr); grid-template-areas: "i k" "i b" "i e"; column-gap: 8px; align-items: center; padding: 9px 11px; border-radius: 12px;
  background: rgba(255, 255, 255, .03); border: 1px solid var(--ar-line); }
.pf-r .ss-ic { grid-area: i; }
.pf-r small { grid-area: k; font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.pf-r b { grid-area: b; font-size: 14.5px; }
.pf-r em { grid-area: e; font-style: normal; font-size: 12px; color: var(--ar-mut); }
.pf-r.g .ss-ic { color: var(--ar-lime); } .pf-r.r .ss-ic { color: #FF6B6B; } .pf-r.c .ss-ic { color: var(--ar-gold); } .pf-r.f .ss-ic { color: var(--ar-cyan); } .pf-r.b .ss-ic { color: #FFB020; }
.pf-bio { display: flex; flex-wrap: wrap; gap: 8px 18px; margin: 8px 0 4px; padding: 10px 12px; border-radius: 12px; border: 1px dashed var(--ar-line2); font-size: 13.5px; }
.pf-bio span { display: grid; gap: 1px; }
.pf-bio small { font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.pf-bio p { flex-basis: 100%; margin: 0; color: #C9D1DD; }

@media (max-width: 1000px) {
  .rb-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hw-list { grid-template-columns: 1fr; }
  .hx-fs { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .hx-b { grid-template-columns: minmax(0, 1fr); }
  .hx-facts { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px 20px; }
}
@media (max-width: 640px) {
  .hs .ar-block + .ar-block { margin-top: 34px; }
  /* players in one row that slides sideways, to the screen edge */
  .hx-fs { display: flex; overflow-x: auto; scrollbar-width: none; margin-inline: -16px; padding: 2px 16px; scroll-padding-inline: 16px; }
  .hx-fs::-webkit-scrollbar { display: none; }
  .hx-f { flex: none; }
  .hx-w summary { padding: 8px 12px; gap: 4px 10px; flex-wrap: wrap; }
  .hx-w summary > .hx-chev, .hx-w summary > .hx-king + .hx-chev { order: 2; margin-left: auto; }
  .hx-king { order: 3; flex-basis: 100%; margin-left: 0; padding-bottom: 2px; font-size: 13.5px; }
  .hx-king .ss-av { width: 22px; height: 22px; }
  .hx-b { padding: 0 12px 12px; }
  .hx-r { grid-template-columns: auto minmax(0, 1fr) auto; gap: 4px 10px; }
  .hx-r > .ss-pair { grid-column: 1; grid-row: 1 / 3; }
  .hx-n { grid-column: 2; grid-row: 1 / 3; }
  .hx-d { grid-column: 3; grid-row: 1; justify-self: end; align-self: end; font-size: 12.5px; font-weight: 600; }
  .hx-s { grid-column: 3; grid-row: 2; align-self: start; }
  .hx-facts { grid-template-columns: 1fr; }
  /* records as a list: what and who on the left, the figure on the right */
  .rb-grid { grid-template-columns: 1fr; gap: 0; border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
  .rb-t { grid-template-columns: minmax(0, 1fr) auto; gap: 6px 12px; padding: 14px 12px; border: 0; border-radius: 0; background: none; }
  .rb-t + .rb-t { border-top: 1px solid var(--ar-line); }
  .rb-v { grid-column: 2; grid-row: 1 / 3; display: grid; justify-items: end; align-content: start; max-width: 110px; text-align: right; font-size: 12.5px; }
  .rb-v b { font-size: 22px; }
  .rb-w { grid-column: 1 / -1; }
}
@media (max-width: 420px) { .ms-grid, .bo-grid { grid-template-columns: 1fr; } }
@media (prefers-reduced-motion: reduce) { .ms-bar i { animation: none; } .hx-chev, .hw-i summary::after { transition: none; } }
"""
