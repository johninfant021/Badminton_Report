"""Latest-session recap for the Arena overview.

Built only from tables.json (matches and the per-player daily rows), so it rewrites itself
whenever a new day is added: champions, the day table with Elo and rating moves, the day's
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
        el = [p for p in champs if any(m['stage'] == 'Eliminator' and p in _team(m['team_a']) + _team(m['team_b']) for m in DM)]
        if len(el) == 2:
            story.append('Both champions had to play the eliminator first.')
        elif el:
            story.append(f'{escape(el[0])} had to play the eliminator first.')
        if best and best['player'] in champs:
            story.append(f'<b>{escape(best["player"])}</b> won {best["W"]} of {best["W"] + best["L"]} games, the best record of the day.')

    # ---------------- what the day changed: title counts and the biggest Elo moves
    DR0 = {r['player'] for r in D}
    elo = [(r['elo'] - prev[r['player']]['elo'], r) for r in D if r['player'] in prev]

    def imp(p, big, lab, sub, cls=''):
        return (f'<button type="button" class="rc-im ar-reveal {cls}" data-goto-player="{slug[p]}" style="--pc:{col(p)}"><img class="rc-im-ph" data-ph-portrait="{escape(p)}" alt="">'
                f'<span class="rc-im-t"><small>{escape(p)}</small><b>{big}</b><strong>{lab}</strong><em>{sub}</em></span></button>')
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
    impact_html = f'<div class="rc-ims">{"".join(ims)}</div>' if ims else ''

    # ---------------- champions card
    DR = {r['player']: r for r in D}

    def _path(ps):
        # each champion's road to the title: qualifier seed and the day's record
        out = []
        for p in ps:
            r = DR.get(p)
            if not r:
                continue
            out.append(f'<span class="rc-pi" style="--pc:{col(p)}"><small>Seed {r["seed"] or "–"}</small><b>{escape(p)}</b>'
                       f'<em>{r["W"]}–{r["L"]} today · {_sg(r["diff"]) if r["diff"] else "0"}</em></span>')
        return f'<span class="rc-path" aria-label="Road to the title">{"".join(out)}</span>' if out else ''

    champ_html = ''
    if fin:
        champ_html = (f'<div class="rc-champ ar-reveal" style="--pc:{col(champs[0])}">'
                      f'<span class="rc-champ-k">{icon("crown")}Champions · {escape(last)}</span>'
                      f'<span class="rc-champ-ph">{"".join(port(p) for p in champs)}</span>'
                      f'<span class="rc-champ-n">{escape(" + ".join(champs))}</span>'
                      f'<span class="rc-champ-s"><b>{fscore}</b> in the final against {escape(" + ".join(runners))}</span>'
                      + _path(champs)
                      + (f'<span class="rc-mvp">{av(mvp["player"])}<span><small>Player of the day</small><b>{escape(mvp["player"])}</b>'
                         f'<em>{mvp["W"]}–{mvp["L"]} · {_sg(mvp["diff"])} points · {escape(MV.why(last)) if MV.why(last) else _sg(mvp["adj"], 2) + " a game above average"}</em></span></span>' if mvp else '')
                      + (f'<span class="rc-mvp alt">{av(alt["player"])}<span><small>{"Best adjusted" if alt is not best else "Best record"}</small><b>{escape(alt["player"])}</b>'
                         f'<em>{alt["W"]}–{alt["L"]} · {_sg(alt["diff"])} points · {_sg(alt["adj"], 2)} a game</em></span></span>' if alt and mvp and alt['player'] != mvp['player'] else '')
                      + '</div>')

    # ---------------- day table
    rows = []
    top = max([abs(r['diff']) for r in D] or [1]) or 1
    for r in D:
        p = r['player']
        de = r['elo'] - prev[p]['elo'] if p in prev else 0
        r0 = hist.get(p); r1 = r['wb_rating']
        mv = '' if r0 is None or r1 is None or r0 == r1 else (f'<i class="up">▲{r1 - r0}</i>' if r1 > r0 else f'<i class="dn">▼{r0 - r1}</i>')
        res = ('<span class="rc-res t">Champion</span>' if r['title'] else
               ('<span class="rc-res f">Final</span>' if r['final'] else '<span class="rc-res o">Out</span>'))
        rows.append(f'<tr style="--pc:{col(p)}"><td class="rc-seed">{r["seed"] or "–"}</td>'
                    f'<td class="rc-pl"><button type="button" data-goto-player="{slug[p]}">{av(p)}<span>{escape(p)}</span></button></td>'
                    f'<td>{r["W"]}–{r["L"]}</td><td class="{"pos" if r["diff"] > 0 else ("neg" if r["diff"] < 0 else "")}">{_sg(r["diff"]) if r["diff"] else "0"}'
                    f'<span class="rc-db" aria-hidden="true"><i class="{"p" if r["diff"] >= 0 else "n"}" style="width:{50 * abs(r["diff"]) / top:.0f}%"></i></span></td>'
                    f'<td class="rc-h1">{_sg(r["adj"], 2)}</td>'
                    f'<td class="{"pos" if de > 0 else ("neg" if de < 0 else "")}">{_sg(de) if round(de) else "0"}</td>'
                    f'<td class="rc-h2">{r1 if r1 is not None else "–"}{mv}</td><td>{res}</td></tr>')
    absent = [p for p in P if p not in {r['player'] for r in D}]
    table_html = (f'<div class="rc-table ar-reveal"><div class="rc-cap"><h3>Day table</h3><span>Seeded by qualifier · all {len(DM)} matches counted</span></div>'
                  f'<div class="rc-scroll"><table class="rc-t"><thead><tr><th>Seed</th><th>Player</th><th>W–L</th><th>Diff</th><th class="rc-h1">Adjusted</th>'
                  f'<th title="Elo rating change over the day: up for wins, down for losses, more for beating stronger pairs">Elo ±</th><th class="rc-h2" title="1–5 rating used for the draw, with the change from the player’s previous day">Rating</th><th>Result</th></tr></thead>'
                  f'<tbody>{"".join(rows)}</tbody></table></div>'
                  + (f'<p class="rc-foot">Did not play: {escape(", ".join(absent))}.</p>' if absent else '')
                  + '</div>')

    # ---------------- highlight tiles
    def tile(k, lab, val, sub, accent='lime'):
        return (f'<div class="rc-hl-i ar-reveal rc-{accent}"><span class="rc-hl-ic">{icon(k)}</span><small>{lab}</small>'
                f'<b>{val}</b><span>{sub}</span></div>')
    s1, w1, l1 = wscore(big); s2, w2, l2 = wscore(close)
    tiles = [tile('fire', 'Biggest win', s1, f'{escape(w1)} over {escape(l1)} · {escape(big["label"])}'),
             tile('bolt', 'Closest game', s2, f'{escape(w2)} over {escape(l2)} · {escape(close["label"])}' + (' · past 21' if max(close['score_a'], close['score_b']) > 21 else ''), 'cyan')]
    if upset and upset[0] >= 1.5:
        s3, w3, l3 = wscore(upset[1])
        tiles.append(tile('trend', 'Upset of the day', s3, f'{escape(w3)} beat {escape(l3)}, predicted to lose by {upset[0]:.1f}'))
    else:
        tiles.append(tile('trend', 'Upsets', 'None', 'Every winner was the predicted side or within 1.5 points'))
    tiles.append(tile('shuttle', 'Day in numbers', f'{len(DM)} matches', f'{nq} qualifier · {nk} knockout · {pts:,} points · avg margin {avg:.1f}'
                      + (f' · {deuce} past 21' if deuce else ''), 'cyan'))

    # ---------------- every match of the day
    ml = []
    for m in DM:
        s, w, l = wscore(m)
        stage = 'q' if m['stage'] == 'Qualifier' else ('f' if m['stage'] == 'Final' else 'e')
        tag = next((t for x, t in ((big, 'Biggest win'), (close, 'Closest'), (upset[1] if upset and upset[0] >= 1.5 else None, 'Upset')) if x is m), '')
        hi, lo = max(m['score_a'], m['score_b']), min(m['score_a'], m['score_b'])
        ml.append(f'<li class="rc-m s-{stage}"><span class="rc-m-l">{escape(m["label"])}{f"<i>{tag}</i>" if tag else ""}</span>'
                  f'<span class="rc-m-w">{escape(w)}</span><span class="rc-m-s">{s}</span><span class="rc-m-x">{escape(l)}</span>'
                  f'<span class="rc-m-b" aria-hidden="true"><i style="width:{100 * lo / hi:.0f}%"></i></span></li>')
    matches_html = (f'<div class="rc-matches ar-reveal"><div class="rc-cap"><h3>Every match</h3><span>Winners first · the bar is how close the losing pair got</span></div>'
                    f'<ol class="rc-ml">{"".join(ml)}</ol></div>')

    wb_head, wb_summ = _wb_notes(last, M)
    wb_html = (f'<div class="rc-matches rc-wb ar-reveal"><div class="rc-cap"><h3>From the workbook</h3></div>'
               f'<p class="rc-wb-p">{escape(wb_summ)}</p></div>') if wb_summ else ''
    who = f'<p class="rc-who">{escape(wb_head[:1].upper() + wb_head[1:])}</p>' if wb_head else ''

    return (f'<section class="ar-block rc" id="latest"><div class="ar-head"><p class="ar-eyebrow">Match day report · {_day_title(last)}</p>'
            f'<h2 class="ar-h">Latest session</h2></div>'
            + (f'<p class="rc-head">{head}</p>' if head else '')
            + f'<p class="ar-story rc-story">{" ".join(story)}</p>{who}{impact_html}'
            f'<div class="rc-grid">{champ_html}{table_html}</div>'
            f'<div class="rc-hl">{"".join(tiles)}</div>{matches_html}{wb_html}</section>')


RECAP_CSS = r"""
/* ---------------- latest-session recap ---------------- */
.rc-head { margin: 0 0 10px; max-width: 24ch; font: 800 clamp(24px, 4.2vw, 46px)/1.1 var(--ar-h, var(--m-display)); color: var(--ar-fg); text-wrap: balance; }
.rc-head b { font-weight: 900; color: var(--ar-gold); }
.rc .rc-story { margin-bottom: 6px; } .rc-who { margin: 0 0 18px; font-size: 13px; color: var(--ar-mut); }
/* what the day changed */
.rc-ims { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin: 0 0 16px; }
.rc-im { --k: var(--ar-gold); position: relative; overflow: hidden; min-height: 168px; display: flex; align-items: flex-end; padding: 16px; border-radius: 22px; text-align: left; cursor: pointer; color: var(--ar-fg); font-family: inherit;
  background: #0D121B; border: 1px solid color-mix(in srgb, var(--k) 38%, transparent); }
.rc-im.up { --k: var(--ar-lime); } .rc-im.down { --k: var(--ar-red); }
.rc-im-ph { position: absolute; right: 0; top: 0; width: 62%; height: 100%; object-fit: cover; object-position: 50% 18%; -webkit-mask: linear-gradient(90deg, transparent, #000 60%); mask: linear-gradient(90deg, transparent, #000 60%); opacity: .8; }
.rc-im-t { position: relative; display: grid; gap: 3px; max-width: 78%; text-shadow: 0 1px 8px #0D121B, 0 0 3px #0D121B; }
.rc-im small { font-size: 13px; font-weight: 700; }
.rc-im b { font: 900 clamp(30px, 3.2vw, 42px)/1 var(--ar-h, var(--m-display)); color: var(--k); font-variant-numeric: tabular-nums; }
.rc-im strong { font-size: 13px; font-weight: 700; } .rc-im em { font-style: normal; font-size: 12.5px; line-height: 1.35; color: #C3CBD8; }
.rc-im:hover { border-color: var(--k); } .rc-im:focus-visible { outline: 2px solid var(--k); outline-offset: 2px; }
.rc-champ-ph { position: relative; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; width: 100%; }
.rc-champ-ph img { width: 100%; aspect-ratio: 4 / 5; object-fit: cover; object-position: 50% 15%; border-radius: 16px; border: 2px solid var(--ar-gold); background: #0D121B; }
/* points difference as a bar from the middle */
.rc-db { position: relative; display: block; width: 64px; height: 4px; margin-top: 4px; border-radius: 4px; background: rgba(255, 255, 255, .08); }
.rc-t .rc-db i { position: absolute; top: 0; bottom: 0; margin: 0; border-radius: 4px; } .rc-db i.p { left: 50%; background: var(--ar-lime); } .rc-db i.n { right: 50%; background: var(--ar-red); }
.rc-m-b { grid-area: b; height: 3px; margin-top: 6px; border-radius: 3px; overflow: hidden; background: rgba(255, 255, 255, .08); }
.rc-m-b i { display: block; height: 100%; border-radius: 3px; background: var(--ar-mut); } .rc-m.s-e .rc-m-b i { background: var(--ar-cyan); } .rc-m.s-f .rc-m-b i { background: var(--ar-gold); }
.rc-m-l i { margin-left: 8px; padding: 2px 7px; border-radius: 999px; font-style: normal; font-size: 10px; letter-spacing: .04em; text-transform: none; color: var(--ar-lime); background: rgba(198, 255, 0, .1); }
.rc .ar-story { margin-bottom: 18px; }
.rc-grid { display: grid; grid-template-columns: minmax(0, 360px) minmax(0, 1fr); gap: 16px; align-items: stretch; }
.rc-champ, .rc-table, .rc-hl-i, .rc-matches { border-radius: 22px; background: var(--ar-glass); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow);
  -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px); color: var(--ar-fg); }
.rc-champ { position: relative; overflow: hidden; display: flex; flex-direction: column; align-items: center; text-align: center; gap: 10px; padding: 24px 20px 18px;
  background: radial-gradient(120% 70% at 50% 0%, rgba(255, 210, 63, .18), transparent 60%), var(--ar-glass); border-color: rgba(255, 210, 63, .35); }
.rc-champ::before { content: ""; position: absolute; inset: -40% -20% auto; height: 70%; background: conic-gradient(from 180deg, transparent, rgba(255, 210, 63, .18), transparent 30%); filter: blur(20px); pointer-events: none; }
.rc-champ-k { display: inline-flex; align-items: center; gap: 6px; font: 700 11px/1 var(--ar-h, var(--m-display)); letter-spacing: .2em; text-transform: uppercase; color: var(--ar-gold); }
.rc-champ-k .ar-ic { width: 16px; height: 16px; }
.rc-champ-av { display: flex; justify-content: center; margin: 4px 0 2px; }
.rc-av { width: 32px; height: 32px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc, var(--ar-line2)); background: #0D121B; flex: none; }
.rc-av.lg { width: 92px; height: 92px; border-width: 3px; box-shadow: 0 0 0 4px rgba(8, 11, 18, .9), 0 0 30px color-mix(in srgb, var(--pc) 60%, transparent); }
.rc-av.lg + .rc-av.lg { margin-left: -18px; }
.rc-champ-n { font: 800 clamp(20px, 2.4vw, 26px)/1.1 var(--ar-h, var(--m-display)); letter-spacing: .02em; }
.rc-champ-s { color: var(--ar-mut); font-size: 13.5px; }
.rc-champ-s b { color: var(--ar-gold); font-family: var(--ar-h, var(--m-display)); font-size: 18px; margin-right: 4px; text-shadow: 0 0 16px rgba(255, 210, 63, .5); }
.rc-mvp { margin-top: auto; width: 100%; display: flex; align-items: center; gap: 12px; text-align: left; padding: 12px 14px; border-radius: 16px; background: rgba(198, 255, 0, .07); border: 1px solid rgba(198, 255, 0, .22); }
.rc-mvp > span { display: grid; gap: 1px; }
.rc-mvp small { font-size: 10.5px; letter-spacing: .16em; text-transform: uppercase; color: var(--ar-lime); font-weight: 700; }
.rc-mvp b { font-size: 15px; }
.rc-mvp + .rc-mvp { margin-top: 0; }
.rc-mvp.alt { background: rgba(0, 217, 255, .06); border-color: rgba(0, 217, 255, .22); }
.rc-mvp.alt small { color: var(--ar-cyan); }
.rc-mvp em { font-style: normal; color: var(--ar-mut); font-size: 12.5px; }
/* road to the title: each champion's seed and record on the day */
.rc-path { position: relative; width: 100%; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin: 8px 0 4px; }
.rc-pi { position: relative; display: grid; gap: 3px; padding: 11px 12px 11px 15px; border-radius: 14px; text-align: left; overflow: hidden;
  background: linear-gradient(135deg, color-mix(in srgb, var(--pc) 14%, transparent), rgba(255, 255, 255, .02) 70%); border: 1px solid color-mix(in srgb, var(--pc) 40%, transparent); }
.rc-pi::before { content: ""; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 0 3px 3px 0; background: var(--pc); box-shadow: 0 0 10px var(--pc); }
.rc-pi small { font: 700 10px/1 var(--ar-h, var(--m-display)); letter-spacing: .16em; text-transform: uppercase; color: var(--pc); }
.rc-pi b { font-size: 15px; line-height: 1.2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rc-pi em { font-style: normal; font-size: 12px; color: var(--ar-mut); font-variant-numeric: tabular-nums; }
.rc-table, .rc-matches { padding: 18px 18px 14px; min-width: 0; }
.rc-cap { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }
.rc-cap h3 { margin: 0; font: 700 16px var(--ar-h, var(--m-display)); letter-spacing: .04em; }
.rc-cap span { color: var(--ar-mut); font-size: 12px; }
.rc-scroll { overflow-x: auto; }
.rc-t { width: 100%; border-collapse: collapse; font-size: 13.5px; font-variant-numeric: tabular-nums; }
.rc-t th { text-align: left; font-size: 10.5px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); padding: 6px 8px; border-bottom: 1px solid var(--ar-line2); white-space: nowrap; }
.rc-t td { padding: 7px 8px; border-bottom: 1px solid var(--ar-line); white-space: nowrap; }
.rc-t tr:last-child td { border-bottom: 0; }
.rc-t tbody tr { transition: background .2s ease; }
.rc-t tbody tr:hover { background: color-mix(in srgb, var(--pc) 9%, transparent); }
.rc-t .pos { color: var(--ar-lime); } .rc-t .neg { color: var(--ar-red); }
.rc-seed { font: 800 15px var(--ar-h, var(--m-display)); color: var(--ar-mut); width: 1%; }
.rc-t tbody tr:first-child .rc-seed { color: var(--ar-lime); text-shadow: 0 0 12px rgba(198, 255, 0, .6); }
.rc-pl button { display: inline-flex; align-items: center; gap: 9px; padding: 0; border: 0; background: none; color: var(--ar-fg); font: 600 14px var(--m-body); cursor: pointer; }
.rc-pl button:hover span { color: var(--pc); }
.rc-t i { font-style: normal; font-size: 11px; margin-left: 5px; font-weight: 700; }
.rc-t i.up { color: var(--ar-lime); } .rc-t i.dn { color: var(--ar-red); }
.rc-res { display: inline-block; padding: 3px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; border: 1px solid var(--ar-line2); color: var(--ar-mut); }
.rc-res.t { color: #0B0F17; background: var(--ar-gold); border-color: var(--ar-gold); box-shadow: 0 0 14px rgba(255, 210, 63, .5); }
.rc-res.f { color: var(--ar-cyan); border-color: rgba(0, 217, 255, .45); }
.rc-foot { margin: 10px 0 0; color: var(--ar-mut); font-size: 12px; }
.rc-hl { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-top: 16px; }
.rc-hl-i { position: relative; overflow: hidden; display: grid; gap: 4px; padding: 16px 18px; }
.rc-hl-i small { font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.rc-hl-i b { font: 800 26px/1.1 var(--ar-h, var(--m-display)); color: var(--ar-lime); text-shadow: 0 0 18px rgba(198, 255, 0, .35); }
.rc-hl-i.rc-cyan b { color: var(--ar-cyan); text-shadow: 0 0 18px rgba(0, 217, 255, .35); }
.rc-hl-i > span:nth-last-child(1 of :not(sr-fx)) { color: var(--ar-mut); font-size: 12.5px; line-height: 1.4; }
.rc-hl-ic { position: absolute; right: 14px; top: 14px; opacity: .35; }
.rc-hl-ic .ar-ic { width: 22px; height: 22px; }
.rc-matches { margin-top: 16px; }
.rc-wb .rc-cap span { color: var(--ar-mut); font-size: 13px; }
.rc-wb-p { margin: 0; font-size: 14.5px; line-height: 1.6; color: var(--ar-fg); max-width: 92ch; }
.rc-ml { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 8px; }
.rc-m { display: grid; grid-template-columns: auto 1fr auto; grid-template-areas: "l l l" "w s s" "x x x" "b b b"; gap: 2px 10px; padding: 10px 12px; border-radius: 14px; background: rgba(255, 255, 255, .025); border: 1px solid var(--ar-line); border-left: 3px solid var(--ar-line2); }
.rc-m.s-e { border-left-color: var(--ar-cyan); } .rc-m.s-f { border-left-color: var(--ar-gold); background: rgba(255, 210, 63, .05); }
.rc-m-l { grid-area: l; font-size: 10.5px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.rc-m-w { grid-area: w; font-weight: 700; font-size: 13.5px; }
.rc-m-s { grid-area: s; justify-self: end; font: 800 15px var(--ar-h, var(--m-display)); color: var(--ar-lime); }
.rc-m.s-f .rc-m-s { color: var(--ar-gold); }
.rc-m-x { grid-area: x; color: var(--ar-mut); font-size: 12.5px; }
@media (max-width: 359px) { #latest .rc-t td img, #latest .rc-t td .rc-av { display: none; } html body #latest .rc-db { width: 24px; } html body #latest .rc-t td, html body #latest .rc-t th { padding-left: 2px; padding-right: 2px; } html body #latest .rc-res { font-size: 9.5px !important; padding: 2px 4px; } }
/* beside the champions card the table's rows share the full height */
@media (min-width: 981px) { .rc-table { display: flex; flex-direction: column; } .rc-scroll { flex: 1; display: grid; } .rc-t { height: 100%; } .rc-t thead tr { height: 30px; } }
@media (max-width: 980px) { .rc-ims { grid-template-columns: repeat(2, minmax(0, 1fr)); } .rc-grid { grid-template-columns: minmax(0, 1fr); } .rc-hl { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .rc-ims { gap: 10px; } .rc-im { min-height: 176px; padding: 12px; border-radius: 18px; } .rc-im-ph { width: 100%; opacity: .5; } .rc-im-t { max-width: 100%; } #latest .rc-db { width: 32px; } #latest .rc-hl-i b { font-size: clamp(15px, 4.7vw, 21px); } #latest .rc-t td, #latest .rc-t th { padding-left: 3px; padding-right: 3px; } #latest .rc-res { padding: 2px 5px; letter-spacing: 0; } #latest .rc-t th { letter-spacing: .02em; }
  #latest .rc-m { grid-template-areas: "l" "s" "w" "x" "b"; } #latest .rc-m-l i { display: inline-block; margin-left: 5px; padding: 2px 5px; font-size: 9.5px; letter-spacing: 0; white-space: nowrap; } #latest .rc-m-l { letter-spacing: .04em; white-space: nowrap; }
  .rc-h1, .rc-h2 { display: none; } .rc-hl { grid-template-columns: 1fr; } .rc-t { font-size: 12.5px; } .rc-t td, .rc-t th { padding: 6px 4px; }
  .rc-table { padding: 14px 10px 10px; } .rc-t th { font-size: 9.5px; letter-spacing: .06em; } .rc-pl button { gap: 6px; font-size: 13px; } .rc-pl .rc-av { width: 24px; height: 24px; }
  .rc-res { padding: 2px 6px; font-size: 9px; letter-spacing: .03em; } }
"""
