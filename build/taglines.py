<<<<<<< HEAD
"""Player taglines for the Arena home page: one line per player, written from the latest session day.

Everything comes from the match records of that day (tables.json): seed, qualifier record, knockout
results and the day before. Rebuilt with the site, so the lines change with every new day.
"""
from html import escape


def _team(s):
    return [x.strip() for x in s.split('+')]


def _sg(x):
    return (f'+{x}' if x > 0 else str(x)).replace('-', '−')


def _sc(a, b):
    return f'{a}–{b}'


def _rows(T, last):
    """Each player's row for the latest day and for the last day they played before it."""
    D = {r['player']: r for r in T['daily'] if r['day'] == last}
    li = next(iter(D.values()))['day_index']
    prev = {}
    for r in sorted(T['daily'], key=lambda r: r['day_index']):
        if r['day_index'] < li and r['played']:
            prev[r['player']] = r
    return D, prev


def _games(DM, p):
    """[(stage, won, partner, 'for–against')] for p on the day, in order."""
    out = []
    for m in DM:
        a, b = _team(m['team_a']), _team(m['team_b'])
        if p not in a and p not in b:
            continue
        mine, f, ag = (a, m['score_a'], m['score_b']) if p in a else (b, m['score_b'], m['score_a'])
        out.append((m['stage'], f > ag, next(q for q in mine if q != p), f, ag))
    return out


def _ord(n):
    return f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'


def tagline(p, r, pr, games, titles, top_adj):
    """(headline, supporting line, tone) for player p on the day; tone is gold / cyan / lime / red / mute."""
    if not r or not r['played']:
        return 'Sat this one out', 'Did not play this session; the next draw brings a fresh start.', 'mute'
    q = [g for g in games if g[0] == 'Qualifier']
    qw = sum(g[1] for g in q); ql = len(q) - qw; qd = sum(g[3] - g[4] for g in q)
    fin = next((g for g in games if g[0] == 'Final'), None)
    eli = [g for g in games if g[0] == 'Eliminator']
    seed, field = r['seed'], r['field']

    bits = [f'seed {seed} of {field} after a {qw}–{ql} qualifier ({_sg(qd)})' if seed else f'{qw}–{ql} in the qualifier ({_sg(qd)})']
    for st, won, mate, f, a in eli:
        bits.append(f'{"won" if won else "lost"} the eliminator with {mate} {_sc(f, a)}'
                    + (' but went through on the recount' if not won and fin and len(eli) == 1 else '')
                    + (' but missed the final on the recount' if won and not fin and len(eli) == 1 else ''))
    if fin:
        st, won, mate, f, a = fin
        bits.append(f'{"won" if won else "lost"} the final with {mate} {_sc(f, a)}' + (f' for a {_ord(titles)} title' if won else ''))
    elif not eli:
        bits.append('no knockout this time')
    line = '; '.join(bits)
    line = line[0].upper() + line[1:] + '.'

    prev_title = bool(pr and pr['title']); prev_final = bool(pr and pr['final'])
    in_row = bool(pr and pr['day_index'] == r['day_index'] - 1)   # the last day played was the session just before
    if fin and fin[1]:
        tone = 'gold'
        if prev_title:
            head = 'Back-to-back champion' if in_row else 'Champion again'
            line += f' Also won {pr["day"]}, the last day played.' if not in_row else ''
        elif seed == 1:
            head = 'Top seed, top of the podium'
        elif seed == 2:
            head = 'Seeded second, finished first'
        else:
            head = f'From seed {seed} to champion'
    elif fin:
        tone = 'cyan'
        if prev_final and not prev_title:
            head = 'Final again, short again'
        elif fin[4] - fin[3] <= 2:
            head = 'A whisker from the title'
        elif seed == 1:
            head = 'Topped the table, fell in the final'
        else:
            head = 'One win from the trophy'
    elif eli and any(g[1] for g in eli):
        tone = 'lime'
        head = 'Won the eliminator, missed the final'
    elif eli:
        tone = 'lime' if qw > ql else 'mute'
        head = 'Strong qualifier, stopped in the eliminator' if qw > ql else 'Fought through, stopped in the eliminator'
    elif qw == 0:
        tone = 'red'
        head = f'From the trophy to 0–{ql}' if prev_title else 'A day to forget'
    elif qw > ql:
        tone = 'lime'
        head = 'Winning day, no final'
    elif r['adj'] > 0:
        tone = 'lime'
        head = 'Better than the table says'
    else:
        tone = 'red'
        head = 'Tough day at the office'
    if r['adj'] == top_adj and tone != 'gold':
        line += ' Player of the day once partners and opponents are allowed for.'
    return head, line, tone


def taglines_html(T, P, slug, col, icon, next_r=None):
    M = T['matches']
    last = M[-1]['day']
    DM = [m for m in M if m['day'] == last]
    D, prev = _rows(T, last)
    PL = {x['player']: x for x in T['players']}
    played = [p for p in P if D.get(p) and D[p]['played']]
    top_adj = max(D[p]['adj'] for p in played) if played else None
    AW = awards(DM, D, P, PL)

    def rank(p):
        r = D.get(p)
        if not r or not r['played']:
            return (9, 99)
        return (0 if r['title'] else 1 if r['final'] else 2, r['seed'] or 99)

    cards = []
    for p in sorted(P, key=rank):
        r = D.get(p)
        games = _games(DM, p)
        head, line, tone = tagline(p, r, prev.get(p), games, PL[p]['titles'], top_adj)
        chips = []
        if r and r['played']:
            chips.append(f'<span>{r["W"]}–{r["L"]} · {_sg(r["diff"])}</span>')
            dots = ''.join(f'<i class="{"w" if g[1] else "l"}{" k" if g[0] != "Qualifier" else ""}" title="{escape(g[0])} with {escape(g[2])}: {_sc(g[3], g[4])}"></i>' for g in games)
            chips.append(f'<span class="tg-dots" aria-label="Results in order">{dots}</span>')
        rt, nr = (r or {}).get('wb_rating'), (next_r or {}).get(p)
        if rt and nr:
            arrow = '↑' if nr > rt else '↓' if nr < rt else '='
            chips.append(f'<span class="tg-rt {"up" if nr > rt else "dn" if nr < rt else ""}" title="Workbook rating used today and for the next day">Rating {rt} → {nr} {arrow}</span>')
        elif rt:
            chips.append(f'<span class="tg-rt" title="Rating in the Excel for this day">Rating {rt}</span>')
        name, ic, why, atone = AW[p]
        cards.append(
            f'<button type="button" class="tg-card ar-reveal t-{atone}" data-goto-player="{slug[p]}" style="--pc:{col(p)}" '
            f'title="{escape(head)}: {escape(line)}" aria-label="{escape(p)}: {escape(name)}. {escape(why)} Open profile">'
            f'<span class="tg-top"><img class="tg-av" data-ph-avatar="{escape(p)}" alt=""><span class="tg-n">{escape(p)}</span></span>'
            f'<span class="tg-aw"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ic}</svg>{escape(name)}</span>'
            f'<span class="tg-l">{escape(why)}</span>'
            f'<span class="tg-chips">{"".join(chips)}</span></button>')
    return (f'<section class="ar-block tg" id="taglines"><div class="ar-head"><p class="ar-eyebrow">Last day awards · {escape(last)}</p>'
            f'<h2 class="ar-h">Player tags</h2></div>'
            f'<p class="ar-story">One award for every player, from the last session only. They change after every match day.</p>'
            f'<div class="tg-grid">{"".join(cards)}</div></section>')


_IC = {
    'star': '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.8l6.1-.9z"/>',
    'crown': '<path d="M3 18h18l-1.5-9-4.5 4-3-7-3 7-4.5-4z"/><path d="M4 21h16"/>',
    'exit': '<path d="M14 4h5v16h-5"/><path d="M3 12h11"/><path d="m10 8 4 4-4 4"/>',
    'list': '<path d="M4 6h16M4 12h11M4 18h6"/>',
    'target': '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>',
    'fire': '<path d="M12 3c1 4 5 5.5 5 10a5 5 0 0 1-10 0c0-2.5 1.5-4 2.5-5 .3 2 1.5 3 2.5 3-1-3 0-6 0-8z"/>',
    'bolt': '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    'medal': '<circle cx="12" cy="15" r="5"/><path d="M8 3h8l-2 7h-4z"/>',
    'shield': '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
    'trend': '<path d="m3 17 6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
    'fist': '<path d="M7 11V7a2 2 0 0 1 4 0v4"/><path d="M11 9a2 2 0 0 1 4 0v2"/><path d="M15 10a2 2 0 0 1 4 0v4a7 7 0 0 1-7 7h-1a6 6 0 0 1-6-6v-2a2 2 0 0 1 4 0"/>',
    'down': '<path d="m3 7 6 6 4-4 8 8"/><path d="M14 17h7v-7"/>',
    'moon': '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
}


def awards(DM, D, P, PL):
    """{player: (award, icon path, one-line reason, tone)}: one award each for the last day.

    Awards are handed out in order; the single-holder ones (MVP, Table topper, Giant killer, Big hitter,
    Iron wall) go only to the player who earned them outright, and a player keeps the first award they get."""
    out = {}
    played = [p for p in P if D.get(p) and D[p]['played']]
    G = {p: _games(DM, p) for p in played}

    def give(p, name, ic, why, tone):
        if p in played and p not in out:
            out[p] = (name, _IC[ic], why, tone)

    def win_view(m):
        a, b = m['score_a'], m['score_b']
        return (m['team_a'], m['team_b'], f'{a}–{b}') if m['winner'] == m['team_a'] else (m['team_b'], m['team_a'], f'{b}–{a}')

    if played:
        mvp = max(played, key=lambda p: (D[p]['adj'], D[p]['diff']))
        give(mvp, 'MVP', 'star', f'Best on court: {_sg(D[mvp]["adj"])} a match once partners and opponents are counted, {D[mvp]["W"]}–{D[mvp]["L"]}'
             + (', and the title.' if D[mvp]['title'] else '.'), 'gold')
    for p in played:
        fin = next((g for g in G[p] if g[0] == 'Final'), None)
        lost_eli = any(g[0] == 'Eliminator' and not g[1] for g in G[p])
        if fin and lost_eli:
            give(p, 'Escape artist' if fin[1] else 'Second chance', 'exit',
                 f'Lost the eliminator, through on the recount, then {"won the title" if fin[1] else "reached the final"} with {fin[2]} {_sc(fin[3], fin[4])}.',
                 'gold' if fin[1] else 'cyan')
    for p in played:
        fin = next((g for g in G[p] if g[0] == 'Final' and g[1]), None)
        if fin:
            give(p, 'Champion', 'crown', f'Won the final with {fin[2]} {_sc(fin[3], fin[4])}: title number {PL[p]["titles"]}.', 'gold')
    s1 = [p for p in played if D[p]['seed'] == 1]
    for p in s1:
        q = [g for g in G[p] if g[0] == 'Qualifier']
        give(p, 'Table topper', 'list', f'Top of the qualifier, {sum(g[1] for g in q)}–{sum(not g[1] for g in q)} at {_sg(sum(g[3] - g[4] for g in q))}.', 'lime')
    ups = [(-m['pred_margin'] if m['winner'] == m['team_a'] else m['pred_margin'], m) for m in DM if m.get('pred_margin') is not None]
    if ups:
        u, m = max(ups, key=lambda x: x[0])
        if u >= 2:
            w, l, sc = win_view(m)
            for p in sorted(_team(w), key=lambda q: D[q]['wb_rating'] or 3):
                if p not in out:
                    give(p, 'Giant killer', 'target', f'Beat {l} {sc} with {next(q for q in _team(w) if q != p)}, when they were tipped to win by {u:.1f}.', 'lime')
                    break
    big = max(DM, key=lambda m: (m['margin'], -DM.index(m))) if DM else None
    if big:
        w, l, sc = win_view(big)
        for p in _team(w):
            if p not in out:
                give(p, 'Big hitter', 'fire', f'The biggest win of the day: {sc} over {l}.', 'lime')
                break
    for p in played:
        if any(g[0] == 'Eliminator' and g[1] for g in G[p]) and not any(g[0] == 'Final' for g in G[p]):
            g = next(g for g in G[p] if g[0] == 'Eliminator')
            give(p, 'Eliminator hero', 'bolt', f'Won the eliminator with {g[2]} {_sc(g[3], g[4])}, missed the final only on the recount.', 'lime')
    for p in played:
        g = next((g for g in G[p] if g[0] == 'Final' and not g[1]), None)
        if g:
            give(p, 'Runner-up', 'medal', f'Reached the final, lost {_sc(g[3], g[4])} with {g[2]}.', 'cyan')
    wall = min(played, key=lambda p: sum(g[4] for g in G[p]) / max(1, len(G[p]))) if played else None
    if wall and len(G[wall]) >= 3:
        give(wall, 'Iron wall', 'shield', f'Fewest points let in: {sum(g[4] for g in G[wall]) / len(G[wall]):.1f} a match.', 'lime')
    for p in played:
        r = D[p]
        if r['W'] == 0:
            give(p, 'Off day', 'down', f'0–{r["L"]} at {_sg(r["diff"])}; the next day can only be better.', 'red')
        elif r['W'] > r['L']:
            give(p, 'Winning day', 'trend', f'{r["W"]}–{r["L"]} on the day at {_sg(r["diff"])}.', 'lime')
        elif r['W'] == r['L']:
            give(p, 'All square', 'trend', f'{r["W"]}–{r["L"]} on the day at {_sg(r["diff"])}.', 'mute')
        else:
            give(p, 'Battler', 'fist', f'Kept fighting: {r["W"]}–{r["L"]} at {_sg(r["diff"])}.', 'mute')
    for p in P:
        if p not in out:
            out[p] = ('Rest day', _IC['moon'], 'Did not play this session.', 'mute')
    return out


TAG_CSS = r"""
/* ---------------- player taglines (latest day) ---------------- */
.tg-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px; }
.tg-card { position: relative; display: flex; flex-direction: column; gap: 9px; text-align: left; padding: 16px 16px 14px 19px; border-radius: 20px; overflow: hidden;
  background: var(--ar-glass); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); color: var(--ar-fg); font: inherit; cursor: pointer;
  -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px); transition: transform .2s ease, border-color .2s ease; --tc: var(--ar-mut); }
.tg-card::before { content: ""; position: absolute; left: 0; top: 14px; bottom: 14px; width: 3px; border-radius: 0 3px 3px 0; background: var(--pc); box-shadow: 0 0 10px var(--pc); }
.tg-card:hover, .tg-card:focus-visible { transform: translateY(-2px); border-color: color-mix(in srgb, var(--tc) 55%, transparent); }
.tg-card.t-gold { --tc: var(--ar-gold); background: radial-gradient(120% 80% at 100% 0%, rgba(255, 210, 63, .14), transparent 60%), var(--ar-glass); border-color: rgba(255, 210, 63, .32); }
.tg-card.t-cyan { --tc: var(--ar-cyan); }
.tg-card.t-lime { --tc: var(--ar-lime); }
.tg-card.t-red { --tc: #FF6B6B; }
.tg-top { display: flex; align-items: center; gap: 10px; }
.tg-top .ar-ic { width: 18px; height: 18px; margin-left: auto; color: var(--ar-gold); }
.tg-av { width: 38px; height: 38px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc, var(--ar-line2)); background: #0D121B; flex: none; }
.tg-n { font: 700 15px/1.1 var(--ar-h, var(--m-display)); letter-spacing: .03em; }
.tg-h { font: 800 clamp(17px, 1.6vw, 20px)/1.2 var(--ar-h, var(--m-display)); color: var(--tc); letter-spacing: .01em; }
.tg-card.t-mute .tg-h { color: var(--ar-fg); }
.tg-aw { display: inline-flex; align-items: center; gap: 8px; align-self: flex-start; padding: 7px 13px 7px 10px; border-radius: 999px;
  font: 800 clamp(15px, 1.4vw, 17px)/1 var(--ar-h, var(--m-display)); letter-spacing: .06em; text-transform: uppercase; color: var(--tc);
  background: color-mix(in srgb, var(--tc) 12%, transparent); border: 1px solid color-mix(in srgb, var(--tc) 40%, transparent);
  box-shadow: 0 0 18px color-mix(in srgb, var(--tc) 18%, transparent); }
.tg-aw svg { width: 18px; height: 18px; flex: none; }
.tg-card.t-mute .tg-aw { color: var(--ar-fg); }
.tg-l { font-size: 13px; line-height: 1.45; color: var(--ar-mut); }
.tg-chips { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: auto; padding-top: 2px; }
.tg-chips > span { font-size: 11.5px; font-variant-numeric: tabular-nums; padding: 4px 8px; border-radius: 999px; background: rgba(255, 255, 255, .05); border: 1px solid var(--ar-line); white-space: nowrap; }
.tg-rt.up { color: var(--ar-lime); border-color: rgba(198, 255, 0, .3) !important; }
.tg-rt.dn { color: #FF8A8A; border-color: rgba(255, 107, 107, .3) !important; }
.tg-dots { display: inline-flex !important; gap: 4px; }
.tg-dots i { width: 9px; height: 9px; border-radius: 50%; background: #FF6B6B; }
.tg-dots i.w { background: var(--ar-lime); }
.tg-dots i.k { box-shadow: 0 0 0 2px rgba(255, 210, 63, .7); }
@media (max-width: 560px) { .tg-grid { grid-template-columns: 1fr; } }
"""
=======
"""Player taglines for the Arena home page: one line per player, written from the latest session day.

Everything comes from the match records of that day (tables.json): seed, qualifier record, knockout
results and the day before. Rebuilt with the site, so the lines change with every new day.
"""
from html import escape


def _team(s):
    return [x.strip() for x in s.split('+')]


def _sg(x):
    return (f'+{x}' if x > 0 else str(x)).replace('-', '−')


def _sc(a, b):
    return f'{a}–{b}'


def _rows(T, last):
    """Each player's row for the latest day and for the last day they played before it."""
    D = {r['player']: r for r in T['daily'] if r['day'] == last}
    li = next(iter(D.values()))['day_index']
    prev = {}
    for r in sorted(T['daily'], key=lambda r: r['day_index']):
        if r['day_index'] < li and r['played']:
            prev[r['player']] = r
    return D, prev


def _games(DM, p):
    """[(stage, won, partner, 'for–against')] for p on the day, in order."""
    out = []
    for m in DM:
        a, b = _team(m['team_a']), _team(m['team_b'])
        if p not in a and p not in b:
            continue
        mine, f, ag = (a, m['score_a'], m['score_b']) if p in a else (b, m['score_b'], m['score_a'])
        out.append((m['stage'], f > ag, next(q for q in mine if q != p), f, ag))
    return out


def _ord(n):
    return f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'


def tagline(p, r, pr, games, titles, top_adj):
    """(headline, supporting line, tone) for player p on the day; tone is gold / cyan / lime / red / mute."""
    if not r or not r['played']:
        return 'Sat this one out', 'Did not play this session; the next draw brings a fresh start.', 'mute'
    q = [g for g in games if g[0] == 'Qualifier']
    qw = sum(g[1] for g in q); ql = len(q) - qw; qd = sum(g[3] - g[4] for g in q)
    fin = next((g for g in games if g[0] == 'Final'), None)
    eli = [g for g in games if g[0] == 'Eliminator']
    seed, field = r['seed'], r['field']

    bits = [f'seed {seed} of {field} after a {qw}–{ql} qualifier ({_sg(qd)})' if seed else f'{qw}–{ql} in the qualifier ({_sg(qd)})']
    for st, won, mate, f, a in eli:
        bits.append(f'{"won" if won else "lost"} the eliminator with {mate} {_sc(f, a)}'
                    + (' but went through on the recount' if not won and fin and len(eli) == 1 else '')
                    + (' but missed the final on the recount' if won and not fin and len(eli) == 1 else ''))
    if fin:
        st, won, mate, f, a = fin
        bits.append(f'{"won" if won else "lost"} the final with {mate} {_sc(f, a)}' + (f' for a {_ord(titles)} title' if won else ''))
    elif not eli:
        bits.append('no knockout this time')
    line = '; '.join(bits)
    line = line[0].upper() + line[1:] + '.'

    prev_title = bool(pr and pr['title']); prev_final = bool(pr and pr['final'])
    in_row = bool(pr and pr['day_index'] == r['day_index'] - 1)   # the last day played was the session just before
    if fin and fin[1]:
        tone = 'gold'
        if prev_title:
            head = 'Back-to-back champion' if in_row else 'Champion again'
            line += f' Also won {pr["day"]}, the last day played.' if not in_row else ''
        elif seed == 1:
            head = 'Top seed, top of the podium'
        elif seed == 2:
            head = 'Seeded second, finished first'
        else:
            head = f'From seed {seed} to champion'
    elif fin:
        tone = 'cyan'
        if prev_final and not prev_title:
            head = 'Final again, short again'
        elif fin[4] - fin[3] <= 2:
            head = 'A whisker from the title'
        elif seed == 1:
            head = 'Topped the table, fell in the final'
        else:
            head = 'One win from the trophy'
    elif eli and any(g[1] for g in eli):
        tone = 'lime'
        head = 'Won the eliminator, missed the final'
    elif eli:
        tone = 'lime' if qw > ql else 'mute'
        head = 'Strong qualifier, stopped in the eliminator' if qw > ql else 'Fought through, stopped in the eliminator'
    elif qw == 0:
        tone = 'red'
        head = f'From the trophy to 0–{ql}' if prev_title else 'A day to forget'
    elif qw > ql:
        tone = 'lime'
        head = 'Winning day, no final'
    elif r['adj'] > 0:
        tone = 'lime'
        head = 'Better than the table says'
    else:
        tone = 'red'
        head = 'Tough day at the office'
    if r['adj'] == top_adj and tone != 'gold':
        line += ' Player of the day once partners and opponents are allowed for.'
    return head, line, tone


def taglines_html(T, P, slug, col, icon, next_r=None):
    M = T['matches']
    last = M[-1]['day']
    DM = [m for m in M if m['day'] == last]
    D, prev = _rows(T, last)
    PL = {x['player']: x for x in T['players']}
    played = [p for p in P if D.get(p) and D[p]['played']]
    top_adj = max(D[p]['adj'] for p in played) if played else None
    AW = awards(DM, D, P, PL)

    def rank(p):
        r = D.get(p)
        if not r or not r['played']:
            return (9, 99)
        return (0 if r['title'] else 1 if r['final'] else 2, r['seed'] or 99)

    cards = []
    for p in sorted(P, key=rank):
        r = D.get(p)
        games = _games(DM, p)
        head, line, tone = tagline(p, r, prev.get(p), games, PL[p]['titles'], top_adj)
        chips = []
        if r and r['played']:
            chips.append(f'<span>{r["W"]}–{r["L"]} · {_sg(r["diff"])}</span>')
            dots = ''.join(f'<i class="{"w" if g[1] else "l"}{" k" if g[0] != "Qualifier" else ""}" title="{escape(g[0])} with {escape(g[2])}: {_sc(g[3], g[4])}"></i>' for g in games)
            chips.append(f'<span class="tg-dots" aria-label="Results in order">{dots}</span>')
        rt, nr = (r or {}).get('wb_rating'), (next_r or {}).get(p)
        if rt and nr:
            arrow = '↑' if nr > rt else '↓' if nr < rt else '='
            chips.append(f'<span class="tg-rt {"up" if nr > rt else "dn" if nr < rt else ""}" title="Workbook rating used today and for the next day">Rating {rt} → {nr} {arrow}</span>')
        elif rt:
            chips.append(f'<span class="tg-rt" title="Rating in the Excel for this day">Rating {rt}</span>')
        name, ic, why, atone = AW[p]
        cards.append(
            f'<button type="button" class="tg-card ar-reveal t-{atone}" data-goto-player="{slug[p]}" style="--pc:{col(p)}" '
            f'title="{escape(head)}: {escape(line)}" aria-label="{escape(p)}: {escape(name)}. {escape(why)} Open profile">'
            f'<span class="tg-top"><img class="tg-av" data-ph-avatar="{escape(p)}" alt=""><span class="tg-n">{escape(p)}</span></span>'
            f'<span class="tg-aw"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ic}</svg>{escape(name)}</span>'
            f'<span class="tg-l">{escape(why)}</span>'
            f'<span class="tg-chips">{"".join(chips)}</span></button>')
    return (f'<section class="ar-block tg" id="taglines"><div class="ar-head"><p class="ar-eyebrow">Last day awards · {escape(last)}</p>'
            f'<h2 class="ar-h">Player tags</h2></div>'
            f'<p class="ar-story">One award for every player, from the last session only. They change after every match day.</p>'
            f'<div class="tg-grid">{"".join(cards)}</div></section>')


_IC = {
    'star': '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.8l6.1-.9z"/>',
    'crown': '<path d="M3 18h18l-1.5-9-4.5 4-3-7-3 7-4.5-4z"/><path d="M4 21h16"/>',
    'exit': '<path d="M14 4h5v16h-5"/><path d="M3 12h11"/><path d="m10 8 4 4-4 4"/>',
    'list': '<path d="M4 6h16M4 12h11M4 18h6"/>',
    'target': '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>',
    'fire': '<path d="M12 3c1 4 5 5.5 5 10a5 5 0 0 1-10 0c0-2.5 1.5-4 2.5-5 .3 2 1.5 3 2.5 3-1-3 0-6 0-8z"/>',
    'bolt': '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    'medal': '<circle cx="12" cy="15" r="5"/><path d="M8 3h8l-2 7h-4z"/>',
    'shield': '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
    'trend': '<path d="m3 17 6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
    'fist': '<path d="M7 11V7a2 2 0 0 1 4 0v4"/><path d="M11 9a2 2 0 0 1 4 0v2"/><path d="M15 10a2 2 0 0 1 4 0v4a7 7 0 0 1-7 7h-1a6 6 0 0 1-6-6v-2a2 2 0 0 1 4 0"/>',
    'down': '<path d="m3 7 6 6 4-4 8 8"/><path d="M14 17h7v-7"/>',
    'moon': '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
}


def awards(DM, D, P, PL):
    """{player: (award, icon path, one-line reason, tone)}: one award each for the last day.

    Awards are handed out in order; the single-holder ones (MVP, Table topper, Giant killer, Big hitter,
    Iron wall) go only to the player who earned them outright, and a player keeps the first award they get."""
    out = {}
    played = [p for p in P if D.get(p) and D[p]['played']]
    G = {p: _games(DM, p) for p in played}

    def give(p, name, ic, why, tone):
        if p in played and p not in out:
            out[p] = (name, _IC[ic], why, tone)

    def win_view(m):
        a, b = m['score_a'], m['score_b']
        return (m['team_a'], m['team_b'], f'{a}–{b}') if m['winner'] == m['team_a'] else (m['team_b'], m['team_a'], f'{b}–{a}')

    if played:
        mvp = max(played, key=lambda p: (D[p]['adj'], D[p]['diff']))
        give(mvp, 'MVP', 'star', f'Best on court: {_sg(D[mvp]["adj"])} a match once partners and opponents are counted, {D[mvp]["W"]}–{D[mvp]["L"]}'
             + (', and the title.' if D[mvp]['title'] else '.'), 'gold')
    for p in played:
        fin = next((g for g in G[p] if g[0] == 'Final'), None)
        lost_eli = any(g[0] == 'Eliminator' and not g[1] for g in G[p])
        if fin and lost_eli:
            give(p, 'Escape artist' if fin[1] else 'Second chance', 'exit',
                 f'Lost the eliminator, through on the recount, then {"won the title" if fin[1] else "reached the final"} with {fin[2]} {_sc(fin[3], fin[4])}.',
                 'gold' if fin[1] else 'cyan')
    for p in played:
        fin = next((g for g in G[p] if g[0] == 'Final' and g[1]), None)
        if fin:
            give(p, 'Champion', 'crown', f'Won the final with {fin[2]} {_sc(fin[3], fin[4])}: title number {PL[p]["titles"]}.', 'gold')
    s1 = [p for p in played if D[p]['seed'] == 1]
    for p in s1:
        q = [g for g in G[p] if g[0] == 'Qualifier']
        give(p, 'Table topper', 'list', f'Top of the qualifier, {sum(g[1] for g in q)}–{sum(not g[1] for g in q)} at {_sg(sum(g[3] - g[4] for g in q))}.', 'lime')
    ups = [(-m['pred_margin'] if m['winner'] == m['team_a'] else m['pred_margin'], m) for m in DM if m.get('pred_margin') is not None]
    if ups:
        u, m = max(ups, key=lambda x: x[0])
        if u >= 2:
            w, l, sc = win_view(m)
            for p in sorted(_team(w), key=lambda q: D[q]['wb_rating'] or 3):
                if p not in out:
                    give(p, 'Giant killer', 'target', f'Beat {l} {sc} with {next(q for q in _team(w) if q != p)}, when they were tipped to win by {u:.1f}.', 'lime')
                    break
    big = max(DM, key=lambda m: (m['margin'], -DM.index(m))) if DM else None
    if big:
        w, l, sc = win_view(big)
        for p in _team(w):
            if p not in out:
                give(p, 'Big hitter', 'fire', f'The biggest win of the day: {sc} over {l}.', 'lime')
                break
    for p in played:
        if any(g[0] == 'Eliminator' and g[1] for g in G[p]) and not any(g[0] == 'Final' for g in G[p]):
            g = next(g for g in G[p] if g[0] == 'Eliminator')
            give(p, 'Eliminator hero', 'bolt', f'Won the eliminator with {g[2]} {_sc(g[3], g[4])}, missed the final only on the recount.', 'lime')
    for p in played:
        g = next((g for g in G[p] if g[0] == 'Final' and not g[1]), None)
        if g:
            give(p, 'Runner-up', 'medal', f'Reached the final, lost {_sc(g[3], g[4])} with {g[2]}.', 'cyan')
    wall = min(played, key=lambda p: sum(g[4] for g in G[p]) / max(1, len(G[p]))) if played else None
    if wall and len(G[wall]) >= 3:
        give(wall, 'Iron wall', 'shield', f'Fewest points let in: {sum(g[4] for g in G[wall]) / len(G[wall]):.1f} a match.', 'lime')
    for p in played:
        r = D[p]
        if r['W'] == 0:
            give(p, 'Off day', 'down', f'0–{r["L"]} at {_sg(r["diff"])}; the next day can only be better.', 'red')
        elif r['W'] > r['L']:
            give(p, 'Winning day', 'trend', f'{r["W"]}–{r["L"]} on the day at {_sg(r["diff"])}.', 'lime')
        elif r['W'] == r['L']:
            give(p, 'All square', 'trend', f'{r["W"]}–{r["L"]} on the day at {_sg(r["diff"])}.', 'mute')
        else:
            give(p, 'Battler', 'fist', f'Kept fighting: {r["W"]}–{r["L"]} at {_sg(r["diff"])}.', 'mute')
    for p in P:
        if p not in out:
            out[p] = ('Rest day', _IC['moon'], 'Did not play this session.', 'mute')
    return out


TAG_CSS = r"""
/* ---------------- player taglines (latest day) ---------------- */
.tg-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px; }
.tg-card { position: relative; display: flex; flex-direction: column; gap: 9px; text-align: left; padding: 16px 16px 14px 19px; border-radius: 20px; overflow: hidden;
  background: var(--ar-glass); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); color: var(--ar-fg); font: inherit; cursor: pointer;
  -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px); transition: transform .2s ease, border-color .2s ease; --tc: var(--ar-mut); }
.tg-card::before { content: ""; position: absolute; left: 0; top: 14px; bottom: 14px; width: 3px; border-radius: 0 3px 3px 0; background: var(--pc); box-shadow: 0 0 10px var(--pc); }
.tg-card:hover, .tg-card:focus-visible { transform: translateY(-2px); border-color: color-mix(in srgb, var(--tc) 55%, transparent); }
.tg-card.t-gold { --tc: var(--ar-gold); background: radial-gradient(120% 80% at 100% 0%, rgba(255, 210, 63, .14), transparent 60%), var(--ar-glass); border-color: rgba(255, 210, 63, .32); }
.tg-card.t-cyan { --tc: var(--ar-cyan); }
.tg-card.t-lime { --tc: var(--ar-lime); }
.tg-card.t-red { --tc: #FF6B6B; }
.tg-top { display: flex; align-items: center; gap: 10px; }
.tg-top .ar-ic { width: 18px; height: 18px; margin-left: auto; color: var(--ar-gold); }
.tg-av { width: 38px; height: 38px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc, var(--ar-line2)); background: #0D121B; flex: none; }
.tg-n { font: 700 15px/1.1 var(--ar-h, var(--m-display)); letter-spacing: .03em; }
.tg-h { font: 800 clamp(17px, 1.6vw, 20px)/1.2 var(--ar-h, var(--m-display)); color: var(--tc); letter-spacing: .01em; }
.tg-card.t-mute .tg-h { color: var(--ar-fg); }
.tg-aw { display: inline-flex; align-items: center; gap: 8px; align-self: flex-start; padding: 7px 13px 7px 10px; border-radius: 999px;
  font: 800 clamp(15px, 1.4vw, 17px)/1 var(--ar-h, var(--m-display)); letter-spacing: .06em; text-transform: uppercase; color: var(--tc);
  background: color-mix(in srgb, var(--tc) 12%, transparent); border: 1px solid color-mix(in srgb, var(--tc) 40%, transparent);
  box-shadow: 0 0 18px color-mix(in srgb, var(--tc) 18%, transparent); }
.tg-aw svg { width: 18px; height: 18px; flex: none; }
.tg-card.t-mute .tg-aw { color: var(--ar-fg); }
.tg-l { font-size: 13px; line-height: 1.45; color: var(--ar-mut); }
.tg-chips { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: auto; padding-top: 2px; }
.tg-chips > span { font-size: 11.5px; font-variant-numeric: tabular-nums; padding: 4px 8px; border-radius: 999px; background: rgba(255, 255, 255, .05); border: 1px solid var(--ar-line); white-space: nowrap; }
.tg-rt.up { color: var(--ar-lime); border-color: rgba(198, 255, 0, .3) !important; }
.tg-rt.dn { color: #FF8A8A; border-color: rgba(255, 107, 107, .3) !important; }
.tg-dots { display: inline-flex !important; gap: 4px; }
.tg-dots i { width: 9px; height: 9px; border-radius: 50%; background: #FF6B6B; }
.tg-dots i.w { background: var(--ar-lime); }
.tg-dots i.k { box-shadow: 0 0 0 2px rgba(255, 210, 63, .7); }
@media (max-width: 560px) { .tg-grid { grid-template-columns: 1fr; } }
"""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
