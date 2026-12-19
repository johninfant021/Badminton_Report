"""Latest-session recap for the Arena overview.

Built only from tables.json (matches and the per-player daily rows), so it rewrites itself
whenever a new day is added: champions, the qualifier, eliminator and overall tables, the day's
highlights (biggest win, closest game, upset, MVP) and every match of the day.
"""
import json
import re
from html import escape

MINUS = '−'


def _wb_clean(t):
    """A note as parse.py keeps it ('r57: Nine matches ...'): drop the row tag, use typographic dashes for scores and minus signs."""
    t = re.sub(r'^r\d+:\s*', '', t)
    t = re.sub(r'\b(\d{1,2})-(\d{1,2})\b', r'\1–\2', t)
    t = re.sub(r'(?<![\w+])-(\d)', MINUS + r'\1', t)
    return re.sub(r'\s+', ' ', t).strip()


_PRON = re.compile(r'\b(he|him|his|she|her|hers)\b', re.I)


def _neutral(t, names):
    """The site never calls a player he or she: each he/him/his in a workbook note becomes the player it points at
    (the nearest name before it) or, when that player is the subject of the sentence, their/them.
    Returns None when a pronoun has no name before it, so the note is left out rather than guessed at."""
    if not _PRON.search(t):
        return t
    rx = re.compile('|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True)))
    out, pos = [], 0
    for m in _PRON.finditer(t):
        before = t[:m.start()]
        hits = list(rx.finditer(before))
        if not hits:
            return None
        who = hits[-1].group(0)
        start = max(before.rfind('. '), before.rfind('? '), before.rfind('! '))
        sent = before[start + 2 if start >= 0 else 0:].lstrip()
        subject = sent.startswith(who)
        w = m.group(1).lower()
        nxt = t[m.end():m.end() + 2]
        if w in ('he', 'she'):
            rep = who
        elif w in ('his', 'hers') or (w == 'her' and re.match(r' [a-z]', nxt)):
            rep = 'their' if subject else f'{who}’s'
        else:   # him / her as an object
            rep = 'them' if subject else who
        if w != 'hers' and m.group(1)[0].isupper() and not rep[0].isupper():
            rep = rep[0].upper() + rep[1:]
        out.append(t[pos:m.start()] + rep); pos = m.end()
    t = ''.join(out) + t[pos:]
    return re.sub(r'\bthe (man|woman|guy) (who|that)\b', r'the player \2', t)


def _wb_notes(last, M):
    """The workbook's own words on the day: who played and arrived late (first note) and the organiser's summary (last note)."""
    try:
        N = json.load(open('parsed.json', encoding='utf-8'))['notes']
    except (OSError, KeyError, ValueError):
        return '', ''
    try:
        w, d = last.split(); wk, dy = int(w[1:]), int(d[1:])
    except ValueError:
        return '', ''
    ns = [_wb_clean(x) for x in (N.get(f'W{wk} Day {dy}') or (N.get(f'Day {dy}') if wk == 1 else None) or [])]
    if not ns:
        return '', ''
    head = re.sub(r'^(Week \d+, )?Day \d+\s*[—–·-]\s*', '', ns[0])
    head = re.sub(r'\s*[—–·]\s*(played|fixture)\s*$', '', head, flags=re.I)
    summ = ns[-1] if len(ns) > 1 and re.match(r'^[A-Z][a-z]+ matches\b', ns[-1]) else ''
    names = {p for x in M for side in ('team_a', 'team_b') for p in x[side].split(' + ')}
    summ = _neutral(summ, names) if summ else ''
    summ = summ or ''   # a pronoun with no name to point at: the note is left out
    # check the one kind of record claim the notes make against the matches themselves
    m = re.search(r'at \+(\d+), the biggest qualifier margin of the season', summ)
    if m:
        q = {}
        for x in M:
            if x['stage'] != 'Qualifier':
                continue
            for side, f, a in (('team_a', x['score_a'], x['score_b']), ('team_b', x['score_b'], x['score_a'])):
                for pl in x[side].split(' + '):
                    q[(x['day'], pl)] = q.get((x['day'], pl), 0) + f - a
        v = int(m.group(1)); top = max(q.values())
        same = [k for k, t in q.items() if t == v and k[0] != last]
        if top > v:
            summ = summ.replace(', the biggest qualifier margin of the season', '')
        elif same:
            summ = summ.replace(', the biggest qualifier margin of the season',
                                f', level with the biggest qualifier margin of the season ({same[0][1]} on {same[0][0]})')
    return head, summ


def _sg(x, d=0):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def _day_title(d):
    # 'W8 D2' -> 'Week 8, Day 2'
    try:
        w, k = d.split()
        return f'Week {int(w[1:])}, Day {int(k[1:])}'
    except Exception:
        return d


def _team(s):
    return s.split(' + ')


def _ord(n):
    return f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'


def _titles(M, p):
    """(titles won, titles in a row up to the last day played, partners in that run, the title before the last day)."""
    days = list(dict.fromkeys(m['day'] for m in M if p in _team(m['team_a']) + _team(m['team_b'])))
    won = {m['day']: next(q for q in _team(m['winner']) if q != p) for m in M if m['stage'] == 'Final' and p in _team(m['winner'])}
    run = []
    for d in reversed(days):
        if d not in won:
            break
        run.append(won[d])
    before = [d for d in days[:-1] if d in won]
    return len(won), len(run), len(set(run)), (before[-1] if before else None)


def day_tables(T, day):
    """The day's three tables, counted from its matches: the qualifier, the eliminator recount (qualifier plus eliminator,
    the workbook's own rule) and every match of the day. Ranked as the workbook ranks: points difference, then points scored.
    Who went through is read from who played the final, so it holds for every knockout format."""
    DM = [m for m in T['matches'] if m['day'] == day]
    seed = {r['player']: r['seed'] for r in T['daily'] if r['day'] == day and r['played']}

    def count(stages):
        t = {}
        for m in DM:
            if m['stage'] not in stages:
                continue
            for side, f, a in (('team_a', m['score_a'], m['score_b']), ('team_b', m['score_b'], m['score_a'])):
                for p in _team(m[side]):
                    r = t.setdefault(p, {'player': p, 'P': 0, 'W': 0, 'L': 0, 'For': 0, 'Against': 0, 'diff': 0})
                    r['P'] += 1; r['W'] += f > a; r['L'] += f < a; r['For'] += f; r['Against'] += a; r['diff'] += f - a
        return t
    inn = lambda st: {p for m in DM if m['stage'] == st for p in _team(m['team_a']) + _team(m['team_b'])}
    elim, final = inn('Eliminator'), inn('Final')
    order = lambda t: sorted(t.values(), key=lambda r: (-r['diff'], -r['For'], seed.get(r['player']) or 99))
    q, e, both = count({'Qualifier'}), count({'Eliminator'}), count({'Qualifier', 'Eliminator'})
    qual = order(q)
    for r in qual:
        r['next'] = 'elim' if r['player'] in elim else ('final' if r['player'] in final else 'out')
    rec = [dict(r, qdiff=q.get(r['player'], {}).get('diff', 0), ediff=e[r['player']]['diff'], through=r['player'] in final)
           for r in order({p: r for p, r in both.items() if p in elim})]
    return {'qualifier': qual, 'eliminator': rec, 'overall': order(count({'Qualifier', 'Eliminator', 'Final'})),
            'elim_matches': [m for m in DM if m['stage'] == 'Eliminator'], 'direct': [r['player'] for r in qual if r['next'] == 'final'],
            'out': [r['player'] for r in qual if r['next'] == 'out'], 'seed': seed}


def recap_html(T, P, slug, col, icon):
    M = T['matches']
    last = M[-1]['day']
    DM = [m for m in M if m['day'] == last]
    D = [r for r in T['daily'] if r['day'] == last and r['played']]
    li = D[0]['day_index'] if D else 0
    prev = {r['player']: r for r in T['daily'] if r['day_index'] == li - 1}
    hist = {}
    for r in sorted(T['daily'], key=lambda r: r['day_index']):
        if r['day_index'] < li and r['wb_rating'] is not None and r['played']:
            hist[r['player']] = r['wb_rating']
    D.sort(key=lambda r: (r['seed'] or 99))

    fin = next((m for m in DM if m['stage'] == 'Final'), None)
    champs = _team(fin['winner']) if fin else []
    runners = (_team(fin['team_b']) if fin['winner'] == fin['team_a'] else _team(fin['team_a'])) if fin else []
    fscore = (f'{max(fin["score_a"], fin["score_b"])}–{min(fin["score_a"], fin["score_b"])}') if fin else ''
    seed1 = D[0]['player'] if D else None
    import mvp as MV   # the rule, or the organiser's pick for this day (mvp.PICKS)
    _mv = MV.day_mvp(last, D)
    mvp = next((r for r in D if r['player'] == _mv), None)
    best = max(D, key=lambda r: (r['W'] - r['L'], r['diff'])) if D else None
    top_adj = max(D, key=lambda r: (r['adj'], r['diff'], r['W'])) if D else None
    # the second tile: the best record, or (when the organiser picked the MVP) the best adjusted score instead
    alt = top_adj if (MV.why(last) and top_adj and mvp and top_adj['player'] != mvp['player']) else best
    big = max(DM, key=lambda m: (m['margin'], -DM.index(m)))
    close = min(DM, key=lambda m: (m['margin'], -max(m['score_a'], m['score_b']), m['stage'] != 'Final'))
    ups = []
    for m in DM:
        if m.get('pred_margin') is None:
            continue
        u = -m['pred_margin'] if m['winner'] == m['team_a'] else m['pred_margin']
        ups.append((u, m))
    upset = max(ups, key=lambda x: x[0]) if ups else None
    pts = sum(m['score_a'] + m['score_b'] for m in DM)
    deuce = sum(max(m['score_a'], m['score_b']) > 21 for m in DM)
    avg = sum(m['margin'] for m in DM) / len(DM)
    nq = sum(m['stage'] == 'Qualifier' for m in DM); nk = len(DM) - nq

    def wscore(m):
        a, b = m['score_a'], m['score_b']
        return (f'{a}–{b}', m['team_a'], m['team_b']) if m['winner'] == m['team_a'] else (f'{b}–{a}', m['team_b'], m['team_a'])

    def av(p, cls='rc-av'):
        return f'<img class="{cls}" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'

    def port(p):
        return f'<img data-ph-portrait="{escape(p)}" alt="{escape(p)}">'

    # ---------------- headline and the two or three facts that explain the day
    NUM = {1: 'one', 2: 'two', 3: 'three'}
    both = lambda ps: escape(' + '.join(ps))
    head, story = '', []
    if fin:
        by = f'by {NUM[fin["margin"]]}' if fin['margin'] in NUM else fscore
        if seed1 in runners:
            head = f'<b>{both(champs)}</b> beat top seed {escape(seed1)} {by}'
        elif seed1 in champs:
            head = f'Top seed <b>{escape(seed1)}</b> wins it with <b>{both([p for p in champs if p != seed1])}</b>, {fscore}'
        else:
            head = f'<b>{both(champs)}</b> take the title {by if fin["margin"] in NUM else fscore}'
    if seed1:
        qd = sum((m['score_a'] - m['score_b']) * (1 if seed1 in _team(m['team_a']) else -1)
                 for m in DM if m['stage'] == 'Qualifier' and seed1 in _team(m['team_a']) + _team(m['team_b']))
        story.append(f'<b>{escape(seed1)}</b> led the qualifier with a points difference of {_sg(qd) if qd else "0"}.')
    if fin:
        _elim_word = 'eliminators' if sum(m['stage'] == 'Eliminator' for m in DM) > 1 else 'eliminator'
        el = [p for p in champs if any(m['stage'] == 'Eliminator' and p in _team(m['team_a']) + _team(m['team_b']) for m in DM)]
        if len(el) == 2:
            story.append(f'Both champions had to play the {_elim_word} first.')
        elif el:
            story.append(f'{escape(el[0])} had to play the {_elim_word} first.')
        if best and best['player'] in champs:
            # a player level on wins and losses shares the best record; the points difference decides who is named (W13 D5: Anto and Pratap both 5-2)
            _lvl = [r['player'] for r in D if r is not best and (r['W'], r['L']) == (best['W'], best['L'])]
            story.append(f'<b>{escape(best["player"])}</b> won {best["W"]} of {best["W"] + best["L"]} games, '
                         + (f'the best record of the day, level with {escape(" and ".join(_lvl))} but ahead on points difference ({_sg(best["diff"])}).' if _lvl else 'the best record of the day.'))

    def group(title, sub, body):
        """One block of the report: the same heading line and the same spacing every time."""
        return (f'<div class="ls-grp"><div class="ls-gh"><h3>{title}</h3>' + (f'<span>{sub}</span>' if sub else '') + f'</div>{body}</div>')

    # ---------------- what the day changed: title counts and the biggest Elo moves
    DR0 = {r['player'] for r in D}
    elo = [(r['elo'] - prev[r['player']]['elo'], r) for r in D if r['player'] in prev]

    def imp(p, big, lab, sub, cls=''):
        return (f'<button type="button" class="ls-im ls-cut ar-reveal {cls}" data-goto-player="{slug[p]}"><span class="ls-im-ph"><img data-ph-portrait="{escape(p)}" alt=""></span>'
                f'<span class="ls-im-t"><small>{escape(p)}</small><b>{big}</b><strong>{lab}</strong><em>{sub}</em></span></button>')
    ims = []
    for p in champs:
        n, run, mates, before = _titles(M, p)
        sub = (f'{run} in a row' + (f', with {mates} different partners' if mates > 1 else '') if run > 1 else
               (f'First since {escape(before)}' if before else 'A first title this season'))
        ims.append(imp(p, _ord(n), 'title this season', sub, 'gold'))
    if elo:
        (u, ru), (d, rd) = max(elo, key=lambda x: x[0]), min(elo, key=lambda x: x[0])
        # a place gained in the overall ranking says more than the Elo points behind it
        ER = {e['player']: e for e in T['estimates']}
        ups_ = [p for p in ER if (ER[p].get('rank_move') or 0) > 0 and p in DR0]
        if ups_:
            c = min(ups_, key=lambda p: (-ER[p]['rank_move'], ER[p]['overall_rank'])); k = ER[c]['overall_rank']; was = k + ER[c]['rank_move']
            past = [p for p in ER if k < ER[p]['overall_rank'] <= was and (ER[p].get('rank_move') or 0) < 0]
            de = next((x for x, r in elo if r['player'] == c), 0)
            ims.append(imp(c, f'#{k}', f'overall, up from #{was}', (f'Passed {escape(" and ".join(past))} · ' if past else '') + f'{_sg(de)} Elo' + (', the most of the day' if c == ru['player'] else ''), 'up'))
        elif round(u) > 0:
            ims.append(imp(ru['player'], _sg(u), 'biggest Elo gain', f'Now {ru["elo"]:,.0f} · {ru["W"]}–{ru["L"]} on the day', 'up'))
        if round(d) < 0:
            ims.append(imp(rd['player'], _sg(d), 'biggest Elo drop', f'Now {rd["elo"]:,.0f} · {rd["W"]}–{rd["L"]} on the day', 'down'))
    impact_html = group('What changed', 'Titles and Elo after the day', f'<div class="ls-ims n{len(ims)}">{"".join(ims)}</div>') if ims else ''

    # ---------------- the final: champions against runners-up, then the player of the day
    DR = {r['player']: r for r in D}

    def fighter(p):
        r = DR.get(p)
        return (f'<figure class="ls-f" style="--pc:{col(p)}"><img data-ph-portrait="{escape(p)}" alt="{escape(p)}"><figcaption>'
                + (f'<small>Seed {r["seed"] or "–"}</small>' if r else '') + f'<b>{escape(p)}</b>'
                + (f'<em>{r["W"]}–{r["L"]} · {_sg(r["diff"]) if r["diff"] else "0"}</em>' if r else '') + '</figcaption></figure>')

    def honour(r, lab, cls=''):
        why = MV.why(last) if r is mvp and MV.why(last) else ''
        return (f'<div class="ls-hon {cls}">{av(r["player"])}<p><small>{lab}</small><b>{escape(r["player"])}</b>' + (f'<em>{escape(why)}</em>' if why else '') + '</p>'
                f'<dl><div><dt>Record</dt><dd>{r["W"]}–{r["L"]}</dd></div><div><dt>Points</dt><dd>{_sg(r["diff"]) if r["diff"] else "0"}</dd></div>'
                f'<div><dt title="Points a match above average, with partners and opponents taken into account">Adjusted</dt><dd>{_sg(r["adj"], 2)}</dd></div></dl></div>')

    stage_html = ''
    if fin:
        hi, lo = max(fin['score_a'], fin['score_b']), min(fin['score_a'], fin['score_b'])
        hons = (honour(mvp, 'Player of the day') if mvp else '') + (
            honour(alt, 'Best adjusted' if alt is not best else 'Best record', 'alt') if alt and mvp and alt['player'] != mvp['player'] else '')
        stage_html = (f'<div class="ls-stage ls-cut ar-reveal"><div class="ls-vs">'
                      f'<div class="ls-side win"><p class="ls-tag">{icon("crown")}Champions</p><div class="ls-fs">{"".join(fighter(p) for p in champs)}</div></div>'
                      f'<div class="ls-mid"><span>Final</span><p class="ls-score" aria-label="{escape(" + ".join(champs))} won {hi}–{lo}"><b>{hi}</b><i aria-hidden="true"></i><b>{lo}</b></p>'
                      f'<em>Won by {hi - lo}</em></div>'
                      f'<div class="ls-side lose"><p class="ls-tag">Runners-up</p><div class="ls-fs">{"".join(fighter(p) for p in runners)}</div></div></div>'
                      + (f'<div class="ls-hons">{hons}</div>' if hons else '') + '</div>')

    # ---------------- the three tables: qualifier, eliminator recount, whole day
    DT = day_tables(T, last)
    sgn = lambda v: 'pos' if v > 0 else ('neg' if v < 0 else '')
    num = lambda v: _sg(v) if v else '0'
    names = lambda ps: escape(ps[0] if len(ps) == 1 else ', '.join(ps[:-1]) + ' and ' + ps[-1])

    def who_td(p):
        return f'<td class="rc-pl"><button type="button" data-goto-player="{slug[p]}">{av(p)}<span>{escape(p)}</span></button></td>'

    def table(cls, title, sub, head, rows, foot='', pre=''):
        return (f'<div class="rc-table ls-cut {cls} ar-reveal"><div class="rc-cap"><h4>{title}</h4><span>{sub}</span></div>{pre}'
                + (f'<div class="rc-scroll"><table class="rc-t"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>' if rows else '')
                + (f'<p class="rc-foot">{foot}</p>' if foot else '') + '</div>')

    NEXT = {'final': '<span class="rc-res f">Final</span>', 'elim': '<span class="rc-res e"><span class="rc-l">Eliminator</span><span class="rc-s">Elim</span></span>', 'out': '<span class="rc-res o">Out</span>'}
    q_rows = [f'<tr style="--pc:{col(r["player"])}"><td class="rc-seed"><i>{DT["seed"].get(r["player"]) or i}</i></td>{who_td(r["player"])}<td>{r["W"]}–{r["L"]}</td>'
              f'<td>{r["For"]}</td><td>{r["Against"]}</td><td class="{sgn(r["diff"])}">{num(r["diff"])}</td><td>{NEXT[r["next"]]}</td></tr>'
              for i, r in enumerate(DT['qualifier'], 1)]
    qual_html = table('rc-tq', 'Qualifier table', f'{nq} rounds · points difference decides the seed',
                      '<th><span class="rc-l">Seed</span><span class="rc-s">#</span></th><th>Player</th><th>W–L</th><th title="Points scored">For</th><th title="Points conceded">Agst</th><th>Diff</th><th title="Where the qualifier sent the player">Next</th>', q_rows)

    EM = DT['elim_matches']
    el_m = ''.join('<p class="rc-em"><b>{1}</b><strong>{0}</strong><span>{2}</span></p>'.format(*(escape(x) for x in wscore(m))) for m in EM)
    e_rows = [f'<tr style="--pc:{col(r["player"])}"><td class="rc-seed"><i>{i}</i></td>{who_td(r["player"])}<td class="{sgn(r["qdiff"])}">{num(r["qdiff"])}</td>'
              f'<td class="{sgn(r["ediff"])}">{num(r["ediff"])}</td><td class="rc-tot {sgn(r["diff"])}">{num(r["diff"])}</td>'
              f'<td>{NEXT["final" if r["through"] else "out"]}</td></tr>' for i, r in enumerate(DT['eliminator'], 1)]
    e_sub = f'{names(DT["direct"])} went straight to the final' if DT['direct'] else 'Qualifier plus eliminator decides who goes through'
    elim_html = table('rc-te', 'Eliminator table', e_sub if EM else 'Not played on this day',
                      '<th>#</th><th>Player</th><th title="Points difference in the qualifier"><span class="rc-l">Qualifier</span><span class="rc-s">Qual</span></th>'
                      '<th title="Points difference in the eliminator"><span class="rc-l">Eliminator</span><span class="rc-s">Elim</span></th><th>Total</th><th>Next</th>',
                      e_rows, '' if EM else f'{names(DT["direct"])} went straight to the final.', el_m)

    rows = []
    top = max([abs(r['diff']) for r in DT['overall']] or [1]) or 1
    for i, o in enumerate(DT['overall'], 1):
        p = o['player']; r = DR[p]
        de = r['elo'] - prev[p]['elo'] if p in prev else 0
        r0 = hist.get(p); r1 = r['wb_rating']
        mv = '' if r0 is None or r1 is None or r0 == r1 else (f'<i class="up">▲{r1 - r0}</i>' if r1 > r0 else f'<i class="dn">▼{r0 - r1}</i>')
        res = ('<span class="rc-res t">Champion</span>' if r['title'] else
               ('<span class="rc-res f">Runner-up</span>' if r['final'] else '<span class="rc-res o">Out</span>'))
        rows.append(f'<tr style="--pc:{col(p)}"><td class="rc-seed"><i>{i}</i></td>{who_td(p)}'
                    f'<td>{o["W"]}–{o["L"]}</td><td class="rc-h1">{o["For"]}</td><td class="rc-h1">{o["Against"]}</td><td class="{sgn(o["diff"])}">{num(o["diff"])}'
                    f'<span class="rc-db" aria-hidden="true"><i class="{"p" if o["diff"] >= 0 else "n"}" style="width:{50 * abs(o["diff"]) / top:.0f}%"></i></span></td>'
                    f'<td class="rc-h1">{_sg(r["adj"], 2)}</td>'
                    f'<td class="{sgn(round(de))}">{_sg(de) if round(de) else "0"}</td>'
                    f'<td class="rc-h2">{r1 if r1 is not None else "–"}{mv}</td><td>{res}</td></tr>')
    absent = [p for p in P if p not in {r['player'] for r in D}]
    table_html = table('rc-to', 'Overall table', f'All {len(DM)} matches, final included',
                       '<th>#</th><th>Player</th><th>W–L</th><th class="rc-h1" title="Points scored">For</th><th class="rc-h1" title="Points conceded">Agst</th><th>Diff</th>'
                       '<th class="rc-h1" title="Points a match above average, with partners and opponents taken into account">Adjusted</th>'
                       '<th title="Elo rating change over the day: up for wins, down for losses, more for beating stronger pairs">Elo ±</th><th class="rc-h2" title="1–5 rating used for the draw, with the change from the player’s previous day">Rating</th><th>Result</th>',
                       rows, f'Did not play: {escape(", ".join(absent))}.' if absent else '')

    # ---------------- one scoreboard, used for the key games and for every match
    def board(m):
        sc, w, l = wscore(m); a, b = sc.split('–')
        return (f'<span class="ls-bd"><span class="w"><span>{escape(w)}</span><b>{a}</b></span><span class="l"><span>{escape(l)}</span><b>{b}</b></span></span>')

    def key(k, lab, m, note, cls=''):
        return (f'<div class="ls-key ls-cut ar-reveal {cls}"><p class="ls-kh">{icon(k)}<b>{lab}</b>' + (f'<span>{escape(m["label"])}</span>' if m else '') + '</p>'
                + (board(m) if m else '') + f'<p class="ls-kn">{note}</p></div>')
    deep = max(close['score_a'], close['score_b']) > 21
    is_up = bool(upset and upset[0] >= 1.5)
    keys = (key('fire', 'Biggest win', big, f'Won by {big["margin"]} points')
            + key('bolt', 'Closest game', close, f'Won by {close["margin"]}' + (', past 21' if deep else ''), 'cy')
            + (key('trend', 'Upset of the day', upset[1], f'The winners were predicted to lose by {upset[0]:.1f}', 'rd') if is_up
               else key('trend', 'No upsets', None, 'Every winner was the predicted side or within 1.5 points', 'rd')))
    keys_html = group('Key games', '', f'<div class="ls-keys">{keys}</div>')

    # ---------------- every match of the day; the last card is stretched so no row ends with a hole
    ml = []
    for m in DM:
        stage = 'q' if m['stage'] == 'Qualifier' else ('f' if m['stage'] == 'Final' else 'e')
        tag = next((t for x, t in ((big, 'Biggest win'), (close, 'Closest'), (upset[1] if is_up else None, 'Upset')) if x is m), '')
        ml.append(f'<li class="ls-m s-{stage}"><span class="ls-ml"><b>{escape(m["label"])}</b>{f"<i>{tag}</i>" if tag else ""}</span>{board(m)}</li>')
    fill = lambda c: (c - len(DM) % c) % c + 1
    matches_html = group('Every match', 'Winners on top', f'<ol class="ls-ms ar-reveal" style="--s4:{fill(4)};--s2:{fill(2)}">{"".join(ml)}</ol>')

    wb_head, wb_summ = _wb_notes(last, M)
    wb_html = group('From the workbook', '', f'<div class="ls-wb ls-cut ar-reveal"><p>{escape(wb_summ)}</p></div>') if wb_summ else ''
    who = f'<p class="rc-who">{escape(wb_head[:1].upper() + wb_head[1:])}</p>' if wb_head else ''

    nums = [(f'{len(DM)}', 'Matches', f'{nq} qualifier, {nk} knockout'), (f'{pts:,}', 'Points', 'scored by both sides'),
            (f'{avg:.1f}', 'Average margin', 'points a match'), (f'{deuce}', 'Past 21', 'extended games')]
    nums_html = '<dl class="ls-nums ls-cut ar-reveal">' + ''.join(f'<div><dt>{b}</dt><dd><b>{a}</b><span>{c}</span></dd></div>' for a, b, c in nums) + '</dl>'
    tables_html = group('Road to the title', 'Ranked by points difference, then points scored', f'<div class="ls-tabs">{qual_html}{elim_html}{table_html}</div>')

    return (f'<section class="ar-block rc ls" id="latest"><div class="ls-top"><div class="ls-intro"><div class="ar-head"><p class="ar-eyebrow">Match day report · {_day_title(last)}</p>'
            f'<h2 class="ar-h">Latest session</h2></div>'
            + (f'<p class="rc-head">{head}</p>' if head else '')
            + f'<p class="ar-story rc-story">{" ".join(story)}</p>{who}</div>{nums_html}</div>'
            f'{stage_html}{impact_html}{tables_html}{keys_html}{matches_html}{wb_html}</section>')


RECAP_CSS = r"""
/* ---------------- latest session: match report ----------------
   one spacing scale: --g between cards, --gg between blocks, --pad inside a card */
#latest.ls { --g: 18px; --gg: 48px; --pad: 22px; gap: var(--gg); }
/* panel with two cut corners; --e is its edge, --bg its fill. Drawn on pseudo-elements so nothing inside is clipped */
.ls-cut { --c: 18px; --e: rgba(137, 147, 164, .26); --bg: linear-gradient(180deg, #141C2A, #0E141F); position: relative; isolation: isolate; border: 0; border-radius: 0; background: none; color: var(--ar-fg); }
.ls-cut::before, .ls-cut::after { content: ""; position: absolute; pointer-events: none;
  clip-path: polygon(0 0, calc(100% - var(--c)) 0, 100% var(--c), 100% 100%, var(--c) 100%, 0 calc(100% - var(--c))); }
.ls-cut::before { inset: 0; z-index: -2; background: var(--e); transition: background .2s ease; }
.ls-cut::after { inset: 1px; z-index: -1; background: var(--bg); }

/* headline on the left, the day in four numbers on the right */
.ls-top { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 440px); gap: var(--g) 40px; align-items: end; }
.ls-intro { min-width: 0; display: grid; gap: 14px; }
.rc-head { margin: 0; max-width: 22ch; font: 800 clamp(25px, 3.5vw, 46px)/1.12 var(--ar-h, var(--m-display)); color: var(--ar-fg); text-wrap: balance; }
.rc-head b { font-weight: 900; color: var(--ar-gold); }
.ls .rc-story { margin: 0; max-width: 68ch; } .rc-who { margin: 0; font-size: 13.5px; color: var(--ar-mut); }
.ls-nums { margin: 0; display: grid; grid-template-columns: 1fr 1fr; }
.ls-nums > div { padding: 18px var(--pad); } .ls-nums > div:nth-of-type(even) { border-left: 1px solid var(--ar-line2); } .ls-nums > div:nth-of-type(n + 3) { border-top: 1px solid var(--ar-line2); }
.ls-nums dt { font-size: 12.5px; font-weight: 600; color: var(--ar-mut); }
.ls-nums dd { margin: 6px 0 0; display: grid; gap: 5px; } .ls-nums dd b { font: 800 30px/1 var(--ar-h, var(--m-display)); color: var(--ar-fg); font-variant-numeric: tabular-nums; }
.ls-nums > div:first-of-type dd b { color: var(--ar-lime); } .ls-nums dd span { font-size: 12.5px; color: var(--ar-mut); }

/* block heading: a slanted marker, the title, and a line that runs to the note on the right */
.ls-grp { min-width: 0; display: grid; gap: var(--g); }
.ls-gh { display: flex; align-items: center; gap: 14px; }
.ls-gh::before { content: ""; flex: none; width: 18px; height: 18px; transform: skewX(-18deg); background: linear-gradient(90deg, var(--ar-lime) 0 8px, transparent 8px 12px, var(--ar-lime) 12px 15px, transparent 15px); }
.ls-gh h3 { margin: 0; font: 800 20px/1.2 var(--ar-h, var(--m-display)); letter-spacing: .03em; color: var(--ar-fg); }
.ls-gh::after { content: ""; order: 1; flex: 1; min-width: 12px; height: 1px; background: linear-gradient(90deg, rgba(198, 255, 0, .45), var(--ar-line2) 40%); }
.ls-gh span { order: 2; font-size: 13px; color: var(--ar-mut); }

/* the final */
.ls-stage { --c: 30px; --e: linear-gradient(90deg, rgba(255, 210, 63, .75), rgba(255, 210, 63, .2) 45%, rgba(0, 217, 255, .4));
  --bg: radial-gradient(60% 120% at 12% 0%, rgba(255, 210, 63, .2), transparent 70%), radial-gradient(50% 120% at 96% 0%, rgba(0, 217, 255, .12), transparent 70%), linear-gradient(180deg, #131A27, #0B1019); }
.ls-vs { display: grid; grid-template-columns: minmax(0, 1fr) minmax(220px, 280px) minmax(0, 1fr); align-items: stretch; gap: 24px; padding: 24px 28px; }
.ls-side { min-width: 0; display: grid; grid-template-rows: auto 1fr; gap: 14px; }
.ls-tag { margin: 0; display: flex; align-items: center; gap: 8px; min-height: 20px; font: 700 14px/1 var(--ar-h, var(--m-display)); color: var(--ar-gold); } .ls-tag .ar-ic { width: 18px; height: 18px; }
.ls-side.lose .ls-tag { justify-content: flex-end; color: var(--ar-cyan); }
.ls-fs { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.ls-f { position: relative; margin: 0; overflow: hidden; height: 340px; background: #0D121B; clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 16px, 100% 100%, 16px 100%, 0 calc(100% - 16px)); }
.ls-f img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: 50% 12%; }
.ls-side.lose .ls-f img { filter: saturate(.55) brightness(.78); }
.ls-f figcaption { position: absolute; inset: auto 0 0; display: grid; gap: 4px; padding: 64px 14px 14px 18px; background: linear-gradient(0deg, rgba(8, 11, 18, .96) 30%, transparent); border-bottom: 3px solid var(--pc); }
.ls-f small { font-size: 12.5px; font-weight: 600; color: #C3CBD8; } .ls-f b { font: 800 19px/1.1 var(--ar-h, var(--m-display)); } .ls-f em { font-style: normal; font-size: 13px; color: #C3CBD8; font-variant-numeric: tabular-nums; }
.ls-mid { display: grid; align-content: center; justify-items: center; gap: 16px; text-align: center; }
.ls-mid > span { padding: 7px 20px; transform: skewX(-14deg); font: 800 14px/1 var(--ar-h, var(--m-display)); color: #0B0F17; background: var(--ar-gold); }
.ls-score { margin: 0; display: flex; align-items: center; gap: 14px; font: 900 clamp(48px, 4.9vw, 68px)/1 var(--ar-h, var(--m-display)); font-variant-numeric: tabular-nums; }
.ls-score b { font-weight: 900; color: #7E8899; } .ls-score b:first-child { color: var(--ar-gold); text-shadow: 0 0 34px rgba(255, 210, 63, .45); }
.ls-score i { width: 5px; height: .72em; transform: skewX(-18deg); background: rgba(137, 147, 164, .5); }
.ls-mid em { font-style: normal; font-size: 15px; font-weight: 600; color: #C3CBD8; }
.ls-hons { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); border-top: 1px solid var(--ar-line2); }
.ls-hon { display: flex; align-items: center; gap: 14px; padding: 16px 28px 18px; } .ls-hon + .ls-hon { border-left: 1px solid var(--ar-line2); }
.ls-hon .rc-av { width: 46px; height: 46px; }
.ls-hon p { margin: 0; min-width: 0; display: grid; gap: 4px; } .ls-hon small { font-size: 12.5px; font-weight: 700; color: var(--ar-lime); } .ls-hon.alt small { color: var(--ar-cyan); }
.ls-hon p b { font-size: 17px; line-height: 1.1; } .ls-hon p em { font-style: normal; font-size: 12.5px; color: var(--ar-mut); }
.ls-hon dl { margin: 0 0 0 auto; display: flex; gap: 28px; text-align: right; } .ls-hon dt { font-size: 12px; color: var(--ar-mut); }
.ls-hon dd { margin: 4px 0 0; font: 800 17px/1 var(--ar-h, var(--m-display)); font-variant-numeric: tabular-nums; }

/* what changed */
.ls-ims { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--g); } .ls-ims.n3 { grid-template-columns: repeat(3, minmax(0, 1fr)); } .ls-ims.n2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.ls-im { --k: var(--ar-gold); --e: color-mix(in srgb, var(--k) 42%, transparent); display: flex; min-height: 176px; padding: 18px var(--pad); text-align: left; cursor: pointer; font-family: inherit; }
.ls-im.up { --k: var(--ar-lime); } .ls-im.down { --k: var(--ar-red); } .ls-im:hover { --e: var(--k); } .ls-im:focus-visible { outline: 2px solid var(--k); outline-offset: 3px; }
.ls-im-ph { position: absolute; inset: 1px 1px 1px auto; width: 58%; overflow: hidden; clip-path: polygon(0 0, calc(100% - 17px) 0, 100% 17px, 100% 100%, 0 100%); }
.ls-im-ph img { width: 100%; height: 100%; object-fit: cover; object-position: 50% 14%; -webkit-mask: linear-gradient(90deg, transparent 4%, #000 70%); mask: linear-gradient(90deg, transparent 4%, #000 70%); opacity: .85; transition: transform .35s var(--ar-ease); }
.ls-im:hover .ls-im-ph img { transform: scale(1.05); }
.ls-im-t { position: relative; max-width: 72%; display: grid; grid-template-rows: 1fr auto auto auto; gap: 6px; text-shadow: 0 1px 8px #0D121B, 0 0 3px #0D121B; }
.ls-im small { font-size: 14px; font-weight: 700; } .ls-im b { font: 900 clamp(30px, 2.9vw, 40px)/1 var(--ar-h, var(--m-display)); color: var(--k); font-variant-numeric: tabular-nums; }
.ls-im strong { font-size: 14px; font-weight: 700; } .ls-im em { min-height: 2.7em; font-style: normal; font-size: 13px; line-height: 1.35; color: #C3CBD8; }

/* the three tables */
.ls-tabs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--g); } .ls-tabs .rc-to { grid-column: 1 / -1; }
.rc-table { min-width: 0; display: flex; flex-direction: column; padding: 20px var(--pad) 14px; }
.rc-tq { --e: rgba(198, 255, 0, .3); } .rc-te { --e: rgba(0, 217, 255, .34); } .rc-to { --e: rgba(255, 210, 63, .36); }
.rc-cap { display: flex; align-items: baseline; justify-content: space-between; gap: 4px 16px; flex-wrap: wrap; margin-bottom: 14px; }
.rc-cap h4 { margin: 0; font: 700 17px/1.2 var(--ar-h, var(--m-display)); color: var(--ar-fg); } .rc-cap span { font-size: 13px; color: var(--ar-mut); }
.rc-scroll { flex: 1; display: grid; overflow-x: auto; }
.rc-t { width: 100%; height: 100%; border-collapse: collapse; font-size: 14.5px; font-variant-numeric: tabular-nums; }
/* every column is right-aligned under its heading, except the place and the player */
.rc-t th, .rc-t td { padding: 0 10px; text-align: right; white-space: nowrap; }
.rc-t th { height: 34px; font-size: 12px; font-weight: 700; color: var(--ar-mut); border-bottom: 1px solid var(--ar-line2); }
.rc-t td { height: 48px; border-bottom: 1px solid var(--ar-line); } .rc-t tr:last-child td { border-bottom: 0; }
.rc-t th:nth-child(-n + 2), .rc-t td:nth-child(-n + 2) { text-align: left; } .rc-t tr > :first-child { width: 1%; padding-left: 0; } .rc-t tr > :last-child { padding-right: 0; }
.rc-t tbody tr { transition: background .2s ease; } .rc-t tbody tr:hover { background: color-mix(in srgb, var(--pc) 12%, transparent); }
.rc-t .pos { color: var(--ar-lime); } .rc-t .neg { color: var(--ar-red); } .rc-tot { font-weight: 800; }
.rc-seed i { display: grid; place-items: center; width: 30px; height: 26px; transform: skewX(-12deg); font: 800 13px/1 var(--ar-h, var(--m-display)); color: #C3CBD8; background: rgba(137, 147, 164, .14); }
.rc-t tbody tr:first-child .rc-seed i { color: #0B0F17; background: var(--ar-lime); } .rc-te tbody tr:first-child .rc-seed i { background: var(--ar-cyan); } .rc-to tbody tr:first-child .rc-seed i { background: var(--ar-gold); }
.rc-av { width: 32px; height: 32px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc, var(--ar-line2)); background: #0D121B; flex: none; }
.rc-pl button { display: inline-flex; align-items: center; gap: 10px; padding: 0; border: 0; background: none; color: var(--ar-fg); font: 600 15px var(--m-body); cursor: pointer; } .rc-pl button:hover span { color: var(--pc); }
.rc-db { position: relative; display: block; width: 64px; height: 4px; margin: 4px 0 0 auto; background: rgba(255, 255, 255, .08); }
.rc-db i { position: absolute; top: 0; bottom: 0; } .rc-db i.p { left: 50%; background: var(--ar-lime); } .rc-db i.n { right: 50%; background: var(--ar-red); }
.rc-h2 i { margin-left: 5px; font-style: normal; font-size: 12px; font-weight: 700; } .rc-h2 i.up { color: var(--ar-lime); } .rc-h2 i.dn { color: var(--ar-red); }
.rc-res { display: inline-block; min-width: 74px; padding: 5px 9px; text-align: center; font-size: 12px; font-weight: 700; line-height: 1.2; color: var(--ar-mut); background: rgba(137, 147, 164, .1); clip-path: polygon(6px 0, 100% 0, calc(100% - 6px) 100%, 0 100%); }
.rc-res.t { color: #0B0F17; background: var(--ar-gold); } .rc-res.f { color: var(--ar-cyan); background: rgba(0, 217, 255, .14); } .rc-res.e { color: var(--ar-fg); background: rgba(137, 147, 164, .2); }
.rc-foot { margin: 12px 0 4px; color: var(--ar-mut); font-size: 13px; } .rc-s { display: none; }
/* the eliminator's score takes exactly one table row, so the rows of both tables line up */
.rc-em { flex: none; height: 48px; margin: 0; display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 14px; font-size: 14.5px; background: rgba(0, 217, 255, .08); }
.rc-em + .rc-em { margin-top: 4px; } .rc-em b { text-align: right; } .rc-em strong { font: 800 18px var(--ar-h, var(--m-display)); color: var(--ar-cyan); white-space: nowrap; } .rc-em span { color: var(--ar-mut); }

/* scoreboard: winner's line over loser's line, scores in one column */
.ls-bd { display: grid; gap: 7px; } .ls-bd > span { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; font-size: 14.5px; line-height: 1.25; }
.ls-bd b { font: 800 18px/1 var(--ar-h, var(--m-display)); font-variant-numeric: tabular-nums; } .ls-bd .w { font-weight: 700; } .ls-bd .l, .ls-bd .l b { color: var(--ar-mut); }
.ls-keys { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--g); }
.ls-key { --k: var(--ar-lime); --e: color-mix(in srgb, var(--k) 34%, transparent); min-width: 0; display: grid; align-content: start; gap: 16px; padding: 18px var(--pad) 18px; } .ls-key.cy { --k: var(--ar-cyan); } .ls-key.rd { --k: var(--ar-red); }
.ls-kh { margin: 0; display: flex; align-items: center; gap: 9px; padding-right: 6px; } .ls-kh .ar-ic { width: 19px; height: 19px; color: var(--k); } .ls-kh b { font: 700 15px/1.2 var(--ar-h, var(--m-display)); } .ls-kh span { margin-left: auto; font-size: 13px; color: var(--ar-mut); }
.ls-key .ls-bd b { font-size: 28px; } .ls-key .ls-bd > span { align-items: center; font-size: 15px; } .ls-key .w b { color: var(--k); }
.ls-kn { margin: 0; padding-top: 12px; border-top: 1px solid var(--ar-line2); font-size: 13.5px; color: #C3CBD8; }
.ls-ms { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.ls-m { --k: #8993A4; min-width: 0; display: grid; align-content: start; gap: 11px; padding: 14px 16px 15px; background: rgba(137, 147, 164, .07); border-top: 2px solid color-mix(in srgb, var(--k) 45%, transparent); }
.ls-m.s-e { --k: var(--ar-cyan); background: rgba(0, 217, 255, .06); } .ls-m.s-f { --k: var(--ar-gold); background: rgba(255, 210, 63, .08); } .ls-m:last-of-type { grid-column: span var(--s4); }
.ls-ml { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 20px; font-size: 13px; color: var(--ar-mut); } .ls-ml b { font-weight: 600; } .s-e .ls-ml b, .s-f .ls-ml b { color: var(--k); }
.ls-ml i { padding: 3px 8px; font-style: normal; font-size: 12px; font-weight: 600; line-height: 1.15; white-space: nowrap; color: var(--ar-lime); background: rgba(198, 255, 0, .1); } .ls-m.s-f .w b { color: var(--ar-gold); }
.ls-wb { padding: var(--pad); } .ls-wb p { margin: 0; columns: 2 420px; column-gap: 44px; font-size: 15px; line-height: 1.65; color: #C9D1DD; }

@media (max-width: 1180px) { .ls-tabs { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 980px) {
  #latest.ls { --g: 16px; --gg: 42px; --pad: 18px; }
  .ls-top { grid-template-columns: minmax(0, 1fr); gap: 24px; } .ls-nums { grid-template-columns: repeat(4, 1fr); } .ls-nums > div { padding: 16px; border-top: 0 !important; } .ls-nums > div + div { border-left: 1px solid var(--ar-line2); }
  .ls-ims, .ls-ims.n3 { grid-template-columns: repeat(2, minmax(0, 1fr)); } .ls-ims.n3 .ls-im:last-of-type { grid-column: 1 / -1; }
  .ls-vs { grid-template-columns: minmax(0, 1fr) 170px minmax(0, 1fr); gap: 16px; padding: 20px; } .ls-fs { gap: 10px; } .ls-f { height: 250px; } .ls-f b { font-size: 15px; } .ls-f figcaption { padding: 56px 8px 12px 14px; } .ls-score { font-size: 44px; gap: 9px; }
  .ls-hon { padding: 14px 20px 16px; } .ls-hon dl { gap: 18px; }
  .ls-ms { grid-template-columns: repeat(2, minmax(0, 1fr)); } .ls-m:last-of-type { grid-column: span var(--s2); }
}
@media (max-width: 760px) {
  .ls-keys { grid-template-columns: minmax(0, 1fr); } .rc-h1 { display: none; }
  /* the final, stacked: champions, score, runners-up */
  .ls-vs { grid-template-columns: minmax(0, 1fr); gap: 18px; } .ls-f { height: 230px; } .ls-side.lose .ls-f { height: 180px; } .ls-side.lose .ls-tag { justify-content: flex-start; }
  .ls-mid { grid-template-columns: 1fr auto 1fr; align-items: center; gap: 12px; padding: 2px 0; } .ls-mid > span { justify-self: start; margin-left: 3px; padding: 7px 14px; } .ls-mid em { justify-self: end; font-size: 14px; }
  .ls-hons { grid-auto-flow: row; } .ls-hon + .ls-hon { border-left: 0; border-top: 1px solid var(--ar-line2); }
}
@media (max-width: 560px) {
  #latest.ls { --g: 14px; --gg: 36px; --pad: 16px; }
  .ls-cut { --c: 14px; } .ls-stage { --c: 20px; } .ls-vs { padding: 16px; }
  .ls-nums { grid-template-columns: 1fr 1fr; } .ls-nums > div:nth-of-type(3) { border-left: 0; } .ls-nums > div:nth-of-type(n + 3) { border-top: 1px solid var(--ar-line2) !important; } .ls-nums dd b { font-size: 26px; }
  .ls-gh { gap: 10px; flex-wrap: wrap; } .ls-gh h3 { font-size: 18px; } .ls-gh span { order: 3; flex-basis: 100%; }
  .ls-ims, .ls-ims.n3, .ls-ims.n2 { gap: 10px; } .ls-im { min-height: 186px; padding: 14px; } .ls-im-ph { width: 100%; } .ls-im-ph img { opacity: .75; -webkit-mask: none; mask: none; } .ls-im-ph::after { content: ""; position: absolute; inset: 0; background: linear-gradient(0deg, rgba(13, 18, 27, .96) 36%, rgba(13, 18, 27, .25) 85%); } .ls-im-t { max-width: 100%; } .ls-im b { font-size: 29px; } .ls-im em { min-height: 4em; }
  .ls-hon { flex-wrap: wrap; gap: 12px; padding: 14px 16px 16px; } .ls-hon dl { flex-basis: 100%; margin: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 0; text-align: left; }
  .rc-table { padding: 16px 12px 8px; } .rc-l, .rc-h1, .rc-h2 { display: none; } .rc-s { display: inline; }
  .rc-t { font-size: 13.5px; } .rc-t th, .rc-t td { padding: 0 4px; } .rc-seed i { width: 22px; height: 22px; font-size: 12px; } .rc-pl button { gap: 6px; font-size: 13.5px; } .rc-pl .rc-av { width: 24px; height: 24px; } .rc-db { width: 34px; }
  .rc-res { min-width: 0; padding: 4px 8px; } .rc-em { gap: 10px; font-size: 13px; } .rc-em strong { font-size: 16px; }
  /* every match as a compact list: round on the left, scoreboard on the right */
  .ls-ms { grid-template-columns: minmax(0, 1fr); gap: 8px; } .ls-m, .ls-m:last-of-type { grid-column: auto; grid-template-columns: 84px minmax(0, 1fr); align-items: center; gap: 12px; padding: 11px 14px; border-top: 0; }
  .ls-ml { flex-direction: column; align-items: flex-start; justify-content: center; gap: 5px; } .ls-ml i { padding: 3px 6px; font-size: 11px; } .ls-bd > span { font-size: 14px; }
}
@media (max-width: 374px) { .rc-t th, .rc-t td { padding: 0 3px; } .rc-pl button { font-size: 13px; gap: 5px; } .rc-res { padding: 4px 5px; } .rc-db { width: 28px; } }
@media (max-width: 359px) { .rc-pl .rc-av { display: none; } .rc-t { font-size: 12.5px; } .rc-t th, .rc-t td { padding: 0 2px; } .rc-pl button { font-size: 12.5px; } .rc-db { width: 24px; } .rc-res { padding: 4px 5px; } .ls-f b { font-size: 14px; } .ls-score { font-size: 38px; } }
@media (prefers-reduced-motion: reduce) { .ls-cut::before, .ls-im-ph img { transition: none; } }
"""
