"""Trends, rivalries, season parts, milestones reached and the data-check list.

Nothing is modelled here: every figure is a count from the match list, or a value another module already worked out
(Elo by day from tables.json 'daily', weekly records from 'weekly', head-to-heads from 'opponents').

    form_guide_html   dashboard: each player's Elo line, latest results and win rate now against the season
    rivalry_html      Opponents: every pair of opponents, most played or closest first; a card opens Versus on that pair
    parts_html        Analytics: the season in three parts (the workbook holds one season, so there is no earlier one to set it against)
    reached_html      History: who reached each round number, and when
    checks_html       Data checks: what checks.py tested on this rebuild
    runs              Versus: every meeting in order, as a short string
"""
import json, os
from html import escape
from itertools import combinations

import season_data as SD
from insights_css import INSIGHTS_CSS, INSIGHTS_JS   # noqa: F401  (build_web_2026 takes them from here)

HERE = os.path.dirname(os.path.abspath(__file__))
MINUS = '−'
FORM_DAYS = 5    # the player's own latest match days behind the Elo change
LAST_N = 20      # matches behind the 'now' win rate (the same 20 the rest of the site calls recent)


def sg(x, d=0):
    return f'{x:+,.{d}f}'.replace('-', MINUS) if round(x, d) else f'{0:.{d}f}'


def av(p, col, cls='in-av'):
    return f'<img class="{cls}" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'


def trend(v):
    return 'up' if v > 0 else 'dn' if v < 0 else 'eq'


# ================================================================== trends
def results(T, p):
    """[True/False] for every match p played, in order."""
    return [p in m['win'] for m in SD.matches(T) if p in m['A'] or p in m['B']]


def form_guide(T, P):
    PL = {r['player']: r for r in T['players']}
    rows = []
    for p in P:
        d = sorted((r for r in T['daily'] if r['player'] == p), key=lambda r: r['day_index'])
        on = [r['day_index'] for r in d if r['played']]
        elo = [r['elo'] for r in d]
        k = on[-FORM_DAYS] if len(on) >= FORM_DAYS else on[0]
        res = results(T, p); late = res[-LAST_N:]
        assert (sum(res), len(res)) == (PL[p]['W'], PL[p]['P']) and f'{sum(late)}–{len(late) - sum(late)}' == PL[p]['recent_record'], p
        rows.append(dict(p=p, elo=elo, now=elo[-1], chg=elo[-1] - (elo[k - 1] if k else 1500), l10=res[-10:], wr=sum(late) / len(late), season=PL[p]['win_pct']))
    return sorted(rows, key=lambda r: -r['chg'])


def form_guide_html(T, P, slug, col):
    rows = form_guide(T, P)
    out = []
    for r in rows:
        p, n = r['p'], len(r['elo'])
        # each line on its own scale (at least 200 points tall, so a quiet season looks quiet): it shows the direction, the number beside it the level
        mid, half = (min(r['elo']) + max(r['elo'])) / 2, max(100, (max(r['elo']) - min(r['elo'])) / 2)
        y = lambda v: 18 - (v - mid) / half * 16
        pts = ' '.join(f'{i / (n - 1) * 100:.1f},{y(v):.1f}' for i, v in enumerate(r['elo']))
        dif = round(r['wr'] * 100) - round(r['season'] * 100)
        dots = ''.join(f'<i class="{"w" if w else "l"}">{"W" if w else "L"}</i>' for w in r['l10'])
        out.append(
            f'<li><button type="button" class="fg-r" data-goto-player="{slug[p]}" style="--pc:{col(p)}" aria-label="{escape(p)}: Elo {r["now"]:,}, {sg(r["chg"])} over the last {FORM_DAYS} days played. '
            f'Won {sum(r["l10"])} of the last {len(r["l10"])}. Win rate {r["wr"]:.0%} over the last {LAST_N} matches, {r["season"]:.0%} for the season. Open profile">'
            f'<span class="fg-p">{av(p, col)}<b>{escape(p)}</b></span>'
            f'<span class="fg-s"><svg viewBox="0 0 100 36" preserveAspectRatio="none" aria-hidden="true"><polyline points="{pts}"/></svg>'
            f'<i style="top:{y(r["elo"][-1]) / 36 * 100:.1f}%"></i></span>'
            f'<span class="fg-e"><b>{r["now"]:,}</b><em class="{trend(r["chg"])}">{sg(r["chg"])}</em></span>'
            f'<span class="fg-d">{dots}</span>'
            f'<span class="fg-w"><b>{r["wr"]:.0%}</b><em class="{trend(dif)}">{"same as" if not dif else sg(dif) + " on"} season</em></span></button></li>')
    up, dn = rows[0], rows[-1]
    say = f'<b>{escape(up["p"])}</b> has gained the most Elo over the last {FORM_DAYS} days played ({sg(up["chg"])})' if up['chg'] > 0 else 'Nobody has gained Elo lately'
    say += f'; <b>{escape(dn["p"])}</b> has lost the most ({sg(dn["chg"])}).' if dn['chg'] < 0 else '.'
    return (f'<div class="fg" id="form-guide"><div class="fg-top"><h3>Form guide</h3><p>{say}</p></div>'
            f'<div class="fg-h" aria-hidden="true"><span>Player</span><span>Elo this season</span><span>Elo, last {FORM_DAYS} days</span><span>Last 10 matches</span><span>Last {LAST_N} win rate</span></div>'
            f'<ul class="fg-l">{"".join(out)}</ul></div>')


# ================================================================== head-to-head history
def runs(T, P):
    """{'A|B': [against, together]}: one 3-character piece per match, day number (2 digits) + result for A:
    W/L, or w/l when it was a final. Versus draws the running lead from it."""
    ds = {d: i for i, d in enumerate(SD.days(T))}
    out = {f'{a}|{b}': ['', ''] for a, b in combinations(P, 2)}
    for m in SD.matches(T):
        four = m['A'] + m['B']
        for a, b in combinations([p for p in P if p in four], 2):
            same = (a in m['A']) == (b in m['A'])
            c = 'W' if a in m['win'] else 'L'
            out[f'{a}|{b}'][same] += f'{ds[m["day"]]:02d}{c.lower() if m["stage"] == "Final" else c}'
    return out


def rivalries(T, P):
    """Every pair of opponents, most meetings first, and the one with the closest record."""
    O = {(r['player'], r['opponent']): r for r in T['opponents']}
    R, rows = runs(T, P), []
    for a, b in combinations(P, 2):
        s = R[f'{a}|{b}'][0]
        seq = [s[i + 2] for i in range(0, len(s), 3)]
        if not seq:
            continue
        w = [c in 'Ww' for c in seq]
        assert (sum(w), len(w)) == (O[a, b]['W'], O[a, b]['P']), (a, b)
        if sum(w) * 2 < len(w):          # the player in front goes first
            a, b, w = b, a, [not x for x in w]
        run = 1
        while run < len(w) and w[-run - 1] == w[-1]:
            run += 1
        f = [x for x, c in zip(w, seq) if c in 'wl']
        rows.append(dict(a=a, b=b, P=len(w), W=sum(w), L=len(w) - sum(w), fw=sum(f), fl=len(f) - sum(f), last=w[-5:], run=run, runner=a if w[-1] else b,
                         gap=abs(2 * sum(w) - len(w)) / len(w)))
    rows.sort(key=lambda r: (-r['P'], r['gap']))
    near = sorted(rows, key=lambda r: (r['gap'], -r['P']))
    for i, r in enumerate(near):
        r['near'] = i
    return rows, near[0]


FIRST = 6


def rivalry_html(T, P, slug, col):
    rows, near = rivalries(T, P)
    top = rows[0]
    cards = []
    for i, r in enumerate(rows):
        a, b = r['a'], r['b']
        tag = 'Most played' if i == 0 else 'Closest' if r is near else ''
        dots = ''.join(f'<i style="--c:{col(a if w else b)}" title="{escape(a if w else b)} won"></i>' for w in r['last'])
        fin = f'Finals {r["fw"]}–{r["fl"]}' if r['fw'] + r['fl'] else 'Never met in a final'
        now = f'{escape(r["runner"])} won the last {r["run"] if r["run"] > 1 else "one"}'
        cards.append(
            f'<li data-n="{i}" data-near="{r["near"]}"{" hidden" if i >= FIRST else ""}><button type="button" class="ri-c" data-vs="{escape(a)}|{escape(b)}" style="--pa:{col(a)};--pb:{col(b)}" '
            f'aria-label="{escape(a)} against {escape(b)}: {r["W"]}–{r["L"]} in {r["P"]} meetings. {fin}. {now}. Open in Versus">'
            f'<span class="ri-t">{f"<em>{tag}</em>" if tag else ""}<small>{r["P"]} meetings</small></span>'
            f'<span class="ri-v"><span class="ri-p">{av(a, col)}<b>{escape(a)}</b></span><span class="ri-s"><b>{r["W"]}</b><i>–</i><b>{r["L"]}</b></span><span class="ri-p b">{av(b, col)}<b>{escape(b)}</b></span></span>'
            f'<span class="ri-b" aria-hidden="true"><i style="flex-grow:{r["W"]}"></i><i style="flex-grow:{r["L"]}"></i></span>'
            f'<span class="ri-f"><span>{fin}</span><span>{now}</span></span>'
            f'<span class="ri-l"><small>Last {len(r["last"])} winners</small>{dots}</span></button></li>')
    lead = (f'<b>{escape(top["a"])}</b> and <b>{escape(top["b"])}</b> have faced each other the most, {top["P"]} times. The closest record belongs to '
            f'<b>{escape(near["a"])}</b> and <b>{escape(near["b"])}</b>: {near["W"]}–{near["L"]}. Tap a pair for the full comparison.')
    return (f'<div class="ar-block ri" id="rivalries"><div class="ar-head"><h2 class="ar-h">Rivalry tracker</h2></div><p class="ar-story">{lead}</p>'
            f'<div class="ar-seg-ctl ri-k" role="group" aria-label="Order of the rivalries"><button type="button" data-ri="n" aria-pressed="true">Most played</button><button type="button" data-ri="near" aria-pressed="false">Closest</button></div>'
            f'<ul class="ri-g">{"".join(cards)}</ul>'
            + (f'<button type="button" class="in-more" data-ri-all aria-expanded="false">Show all {len(rows)} pairs</button>' if len(rows) > FIRST else '') + '</div>')


# ================================================================== the season in parts
def parts(T, k=3):
    """Whole weeks split into k runs with as even a number of match days as possible: [(first week, last week, days)]."""
    n = {}
    for d in SD.days(T):
        w = int(d.split()[0][1:]); n[w] = n.get(w, 0) + 1
    wk = sorted(n)
    if len(wk) < k:
        return []
    spans = lambda c: list(zip((0,) + c, c + (len(wk),)))
    cut = min(combinations(range(1, len(wk)), k - 1), key=lambda c: sum(sum(n[w] for w in wk[i:j]) ** 2 for i, j in spans(c)))
    return [(wk[i], wk[j - 1], sum(n[w] for w in wk[i:j])) for i, j in spans(cut)]


def part_rows(T, P):
    E = {r['player']: r for r in T['estimates']}
    H = SD.honours(T, P)['roll']
    S, rows = parts(T), []
    for p in sorted(P, key=lambda p: E[p]['overall_rank']):
        cells = []
        for a, b, _ in S:
            w = [r for r in T['weekly'] if r['player'] == p and a <= r['week'] <= b]
            n, won = sum(r['P'] for r in w), sum(r['W'] for r in w)
            cells.append(dict(P=n, W=won, L=n - won, adj=round(sum(r['adj'] * r['P'] for r in w) / n, 2), titles=sum(p in h['champs'] for h in H if a <= h['week'] <= b)) if n else None)
        rows.append((p, cells))
    return S, rows


def parts_html(T, P, col):
    S, rows = part_rows(T, P)
    if not S:
        return ''
    body = ''
    for p, cs in rows:
        best = max((c for c in cs if c), key=lambda c: c['adj'])
        tds = ''.join(
            (f'<td class="{"best" if c is best else ""}"><b>{c["W"] / c["P"]:.0%}</b><span>{c["W"]}–{c["L"]} · {c["titles"]} title{"" if c["titles"] == 1 else "s"}</span><span>{sg(c["adj"], 2)} adjusted</span></td>' if c
             else '<td><span>Did not play</span></td>') for c in cs)
        ch = cs[-1]['adj'] - cs[0]['adj'] if cs[0] and cs[-1] else None
        body += (f'<tr style="--pc:{col(p)}"><th scope="row"><span>{av(p, col)}{escape(p)}</span></th>{tds}'
                 f'<td class="chg {trend(round(ch or 0, 2))}"><b>{sg(ch, 2) if ch is not None else "—"}</b></td></tr>')
    head = ''.join(f'<th scope="col">{f"Weeks {a}–{b}" if a != b else f"Week {a}"}<small>{n} match days</small></th>' for a, b, n in S)
    return (f'<div class="bx-card bx-wide" id="season-parts"><div class="bx-card-head"><h3>Season in three parts</h3><span class="bx-tag bx-tag-e">Estimate</span></div>'
            f'<p class="bx-note">The workbook holds one season, so there is no earlier season to compare with; this sets its parts side by side. Whole weeks, split as evenly as the {len(SD.days(T))} match days allow. '
            f'Win rate and titles are counts. Adjusted is points a match with partners and opponents taken out, the fairest figure to compare. Each player’s best part is outlined.</p>'
            f'<div class="sp-w" tabindex="0" role="region" aria-label="Season in three parts, scrolls sideways"><table class="sp"><thead><tr><th scope="col">Player</th>{head}'
            f'<th scope="col">Change<small>adjusted, first to last</small></th></tr></thead><tbody>{body}</tbody></table></div></div>')


# ================================================================== milestones already reached
GROUPS = (('W', 'Wins', 50), ('titles', 'Titles', 5), ('P', 'Matches', 50))


def reached(T, P):
    """{key: [(round number, [(player, day) in the order they got there])]}, on the same ladders as the next milestones."""
    c = {p: dict(P=0, W=0, titles=0) for p in P}
    tgt = {(p, k): start for p in P for k, _, start in GROUPS}
    out = {k: {} for k, _, _ in GROUPS}
    for m in SD.matches(T):
        for p in m['A'] + m['B']:
            c[p]['P'] += 1; c[p]['W'] += p in m['win']; c[p]['titles'] += m['stage'] == 'Final' and p in m['win']
        for p in P:
            for k in out:
                if c[p][k] >= tgt[p, k]:
                    out[k].setdefault(tgt[p, k], []).append((p, m['day'])); tgt[p, k] = SD.LADDERS[k][3](tgt[p, k])
    C = SD.career(T, P)
    for p in P:      # the walk above must end on the career totals
        assert c[p] == {k: C[p].get(k, 0) for k in c[p]}, p
    return {k: sorted(v.items(), reverse=True) for k, v in out.items()}


def reached_html(T, P, slug, col):
    R = reached(T, P)
    last = SD.days(T)[-1]
    cols = ''
    for k, label, _ in GROUPS:
        rows = ''.join(
            f'<li><b class="mr-n">{n}</b><span class="mr-w">' + ''.join(
                f'<span class="mr-p{" new" if d == last else ""}">{av(p, col)}<b>{escape(p)}</b><small>{escape(d)}</small></span>' for p, d in who) + '</span></li>' for n, who in R[k])
        cols += f'<section class="mr-c"><h3>{label}</h3><ol>{rows}</ol></section>'
    return (f'<div class="ar-block mr" id="hs-reached"><div class="ar-head"><h2 class="ar-h" id="hs-reached-h">Milestones reached</h2></div>'
            f'<p class="ar-story">Who got to each round number, in the order they got there, with the day it happened. The next ones are on the Overview page.</p><div class="mr-g">{cols}</div></div>')


# ================================================================== data checks
def checks_html():
    rows = json.load(open(os.path.join(HERE, 'datachecks.json'), encoding='utf-8'))
    notes = sum(r['status'] != 'pass' for r in rows)
    li = ''.join(f'<li class="{r["status"]}"><em>{"Passed" if r["status"] == "pass" else "Note"}</em><span><b>{escape(r["name"])}</b>{escape(r["text"])}</span></li>' for r in rows)
    return (f'<div class="bx-card bx-wide" id="auto-checks"><div class="bx-card-head"><h3>Automatic checks</h3><span class="bx-tag bx-tag-m">Measured</span></div>'
            f'<p class="bx-note">On every update the workbook is read a second time on its own and compared with what the site shows. {len(rows) - notes} of {len(rows)} checks passed'
            + (f'; {notes} note{"s" if notes > 1 else ""} on something recorded oddly that changes no total' if notes else '') + '. A failed check stops the update.</p>'
            f'<ul class="ck">{li}</ul></div>')


# ================================================================== into the page
def insert(page, T, P, slug, col):
    """The blocks that live inside the report's own sections."""
    i = page.index('id="opponents"'); j = page.index('</p>', i) + 4
    page = page[:j] + '\n' + rivalry_html(T, P, slug, col) + page[j:]
    i = page.index('id="data" data-panel'); j = page.index('</p>', i) + 4
    page = page[:j] + '\n' + checks_html() + page[j:]
    i = page.index('id="weekly"'); j = page.index('<h3>Best and worst week</h3>', i); j = page.rindex('<div class="bx-grid">', i, j)
    return page[:j] + parts_html(T, P, col) + '\n' + page[j:]
