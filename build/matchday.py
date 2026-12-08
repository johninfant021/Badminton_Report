<<<<<<< HEAD
"""Match Day: a phone-friendly page for running one session day, built next to the report as matchday.html.

1. Setup: who is available (and from which round), matches per player, eliminator matches, game length.
2. Schedule: one court, doubles rounds. A randomised search picks the fairest draw it can find:
   everyone gets their number of matches, partners differ, nobody plays three in a row if it can be
   helped, rests are spread, and (optionally) teams are matched on 1-5 ratings (the workbook's Rating
   history: each player's rating on the last day they played). The day's draw is exact (exactDraw):
   no partner pair twice, then the closest teams the ratings allow, then the rests.
3. Scores: typed in per game and kept in this browser (localStorage), standings update live.
4. Knockout, following the formats used in the workbook:
   0 eliminators  - final straight away: seeds 1 + 4 against seeds 2 + 3.
   1 eliminator, 6+ players - seeds 1 and 2 go to the final; seeds 3-6 play one eliminator (3 + 6 v 4 + 5);
                    its points are added to the qualifier, the four are re-ranked, and the top two join:
                    seed 1 takes the lower of the two, seed 2 the higher.
   1 eliminator, 5 players  - seed 1 goes to the final; seeds 2-5 play one eliminator (2 + 5 v 3 + 4);
                    re-ranked, the top three join: the first two pair up, the third partners seed 1.
   2-3 eliminators - seed 1 goes to the final; up to six of the next seeds play the eliminators with
                    changing partners; re-ranked, the top three join as above.
   Qualifier ranking: points difference, then points scored, then wins (as in the workbook).
5. When the final is in: a PDF of the whole day downloads from the page (no library: a small PDF
   writer is built in). Match Day never changes the season report: the PDF is the day's record.
6. Starting a day: 'Live on site' sends the day to watching phones; 'PDF only' keeps it on this phone.
"""
import json, re, os, secrets, base64, hashlib
from html import escape
from urllib.parse import quote

MD_NAV_CSS = r"""
/* Match Day link in the Arena nav */
.ar-mdlink { flex: none; display: inline-flex; align-items: center; gap: 7px; height: 36px; padding: 0 14px; border-radius: 10px; text-decoration: none;
  font: 800 12px/1 var(--ar-h, "Orbitron", sans-serif); letter-spacing: .12em; text-transform: uppercase; color: #0a0f00; background: var(--ar-lime, #C6FF00);
  box-shadow: 0 0 18px rgba(198, 255, 0, .35); transition: transform .15s ease, box-shadow .15s ease; }
/* the nav has no room left for the 'Through W.. D..' badge once Match Day is in; the hero shows the latest day */
.ar-nav-in > .ar-live { display: none !important; }
.ar-mdlink .ar-mddot { display: none; width: 8px; height: 8px; border-radius: 50%; background: #fff; flex: none; }
.ar-mdlink.is-live { background: #FF3B5C; color: #fff; box-shadow: 0 0 22px rgba(255, 59, 92, .55); }
.ar-mdlink.is-live svg { display: none; }
.ar-mdlink.is-live .ar-mddot { display: inline-block; animation: ar-mdpulse 1.4s ease-out infinite; }
.ar-mdlink.is-done { background: var(--ar-cyan, #00D9FF); color: #001318; }
.ar-mdlink.is-mine .ar-mddot { display: inline-block; background: #FF3B5C; }
@keyframes ar-mdpulse { 0% { box-shadow: 0 0 0 0 rgba(255, 255, 255, .8); } 70% { box-shadow: 0 0 0 8px rgba(255, 255, 255, 0); } 100% { box-shadow: 0 0 0 0 rgba(255, 255, 255, 0); } }
@media (max-width: 420px) { .ar-nav-in > .ar-mdlink.is-live, .ar-nav-in > .ar-mdlink.is-done { width: auto; padding: 0 10px; } .ar-nav-in > .ar-mdlink.is-live span, .ar-nav-in > .ar-mdlink.is-done span { display: inline; } }
.ar-mdlink:hover { transform: translateY(-1px); box-shadow: 0 0 26px rgba(198, 255, 0, .55); }
.ar-mdlink svg { width: 15px; height: 15px; }
.ar-menu .ar-mdlink { height: 48px; justify-content: center; font-size: 14px; border-radius: 12px; }
@media (max-width: 1219px) { .ar-nav-in > .ar-mdlink { height: 34px; padding: 0 11px; font-size: 11px; margin-left: auto; } }
@media (max-width: 420px) { .ar-nav-in > .ar-mdlink span { display: none; } .ar-nav-in > .ar-mdlink { width: 38px; padding: 0; justify-content: center; } }
"""

MD_ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
           '<rect x="3" y="4.5" width="18" height="16" rx="3"/><path d="M3 9.5h18M8 2.5v4M16 2.5v4M8 14l2.5 2.5L16 12"/></svg>')


def nav_link(menu=False):
    return f'<a class="ar-mdlink" href="matchday.html">{MD_ICON}<i class="ar-mddot" aria-hidden="true"></i><span>Match Day</span></a>'


SITE_URL = 'https://johninfant021.github.io/Badminton_Report/'


def channel():
    """The site's own live channel, kept in build/live-channel.json so every build and every phone agrees:
    relay topic, AES key (scrambles updates; it is in the site, so it is not a secret), the PUBLIC half of the
    scorer's signing key, and the private half locked with the organiser passcode ("lock"). The passcode is set
    and changed with build/set_passcode.py, which also makes a new key (so every old scorer link stops working)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'live-channel.json')
    ch = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
    changed = False
    if not ch.get('t'):
        abc = 'abcdefghijkmnpqrstuvwxyz23456789'
        ch['t'] = 'bxa-' + ''.join(secrets.choice(abc) for _ in range(18))
        ch['k'] = base64.urlsafe_b64encode(secrets.token_bytes(16)).decode().rstrip('=')
        changed = True
    if changed:
        json.dump(ch, open(path, 'w', encoding='utf-8'), indent=1)
    if not ch.get('pub'):
        print('==> Match Day has no organiser passcode yet: run  python build/set_passcode.py  (scoring stays off until then)')
    return ch



def finals_list():
    """Every day's final, newest first: [{day, champs, score}] for the organiser's pop-up day picker."""
    try:
        T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.json'), encoding='utf-8'))
    except Exception:
        return []
    out = []
    for m in T['matches']:
        if m.get('stage') == 'Final' and m.get('winner'):
            out.append(dict(day=m['day'], champs=m['winner'], score=f"{max(m['score_a'], m['score_b'])}-{min(m['score_a'], m['score_b'])}"))
    return out[::-1]


def popup_setting():
    """The organiser's newest pop-up setting (a signed relay message), baked into the build so it outlives the
    relay's 12 hours. Kept in live-channel.json "pop"; refreshed from the relay when it has a newer one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'live-channel.json')
    ch = channel()
    pub = ch.get('pub') or {}
    best = ch.get('pop') or ''
    if not pub.get('x'):
        return best
    try:
        import urllib.request
        from cryptography.hazmat.primitives.asymmetric import ec, utils
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        dec = lambda s: base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))
        key = ec.EllipticCurvePublicNumbers(int.from_bytes(dec(pub['x']), 'big'), int.from_bytes(dec(pub['y']), 'big'), ec.SECP256R1()).public_key()

        def ts_of(msg):
            i = msg.rfind('.')
            if i < 1: return None
            sig = dec(msg[i + 1:])
            key.verify(utils.encode_dss_signature(int.from_bytes(sig[:32], 'big'), int.from_bytes(sig[32:], 'big')), msg[:i].encode(), ec.ECDSA(hashes.SHA256()))
            u = dec(msg[:i]); o = json.loads(AESGCM(dec(ch['k'])).decrypt(u[:12], u[12:], None))
            return o.get('ts') if o.get('kind') == 'pop' else None

        best_ts = None
        if best:
            try: best_ts = ts_of(best)
            except Exception: best, best_ts = '', None
        raw = urllib.request.urlopen(f"https://ntfy.sh/{ch['t']}-pop/json?poll=1&since=12h", timeout=8).read().decode()
        for line in raw.strip().splitlines():
            try:
                m = json.loads(line)
                if m.get('event') != 'message': continue
                t = ts_of(m['message'])
                if t and (best_ts is None or t > best_ts): best, best_ts = m['message'], t
            except Exception:
                continue
        if best and best != ch.get('pop'):
            ch['pop'] = best
            json.dump(ch, open(path, 'w', encoding='utf-8'), indent=1)
    except Exception:
        pass   # offline: keep what was baked last time
    return best

def nav_js():
    """On the Arena page:
    - the Match Day button turns into LIVE NOW while a day is being played (or TODAY'S RESULT for a few hours
      after the final); a phone that holds the scorer link keeps the Match Day button, which opens scoring;
    - when a live Match Day has finished (its final is in) and that day is not on the site yet, its result is
      handed to the champions pop-up (window.bxLiveResult for the first look, then a 'bx-live-result' event).
    Only updates signed with the scorer key count."""
    ch = channel()
    pub = ch.get('pub') or {}
    try:
        _M = json.load(open('tables.json', encoding='utf-8'))['matches']
        site_last = _M[-1]['day']
        # the site's last final: a live day with the same champions and score is that day under another name
        # (the workbook may rename a day after it was scored live), so it is not shown as a new result
        _f = next((m for m in reversed(_M) if m['stage'] == 'Final' and m['winner']), None)
        site_fin = dict(c=sorted(_f['winner'].split(' + ')), w=max(_f['score_a'], _f['score_b']), l=min(_f['score_a'], _f['score_b'])) if _f else None
    except Exception:
        site_last, site_fin = '', None
    roster = ['Anto', 'Jothi Sai', 'John', 'Pawan', 'Dinesh', 'Pratap', 'Bhanu']
    try:
        from photos import FILES
        roster = list(FILES)
    except Exception:
        pass
    cfg = json.dumps(dict(t=ch['t'], k=ch.get('k', ''), x=pub.get('x', ''), y=pub.get('y', ''), hb=ch.get('hide_before', 0), roster=roster, sl=site_last, sf=site_fin, pop0=popup_setting()))
    return "(() => {\nconst CH = " + cfg + r""";
let resolveFirst = null;
window.bxLiveResult = new Promise((r) => { resolveFirst = r; });
window.bxPopSetting = Promise.resolve(null);
const first = (v) => { if (resolveFirst) { resolveFirst(v); resolveFirst = null; } };
const links = [...document.querySelectorAll('.ar-mdlink')];
let scorer = '', mine = null;
try { scorer = localStorage.getItem('bx-md-scorer') || ''; mine = JSON.parse(localStorage.getItem('bx-matchday-v1')); } catch (e) { /* none */ }
if (scorer) links.forEach((a) => a.classList.toggle('is-mine', !!(mine && mine.stage === 'play' && mine.live)));
else links.forEach((a) => { a.href = 'matchday.html?watch=1'; });
if (!CH.x || !(window.crypto && crypto.subtle && window.isSecureContext)) { first(null); return; }
const set = (st) => { if (scorer) return; links.forEach((a) => {
  a.classList.toggle('is-live', st === 'live'); a.classList.toggle('is-done', st === 'done');
  a.querySelector('span').textContent = st === 'live' ? 'Live now' : st === 'done' ? "Today's result" : 'Match Day';
  a.setAttribute('aria-label', st === 'live' ? 'Live scores: watch the match day now' : st === 'done' ? "Today's match day result" : 'Match Day');
}); };
const dec = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0));
let key = null, aes = null;
const ok = async (msg) => {
  const i = String(msg).lastIndexOf('.'); if (i < 1) return false;
  key = key || await crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CH.x, y: CH.y, ext: true }, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['verify']);
  try { return await crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, key, dec(msg.slice(i + 1)), new TextEncoder().encode(msg.slice(0, i))); } catch (e) { return false; }
};
const read = async (msg) => {
  aes = aes || await crypto.subtle.importKey('raw', dec(CH.k), 'AES-GCM', false, ['decrypt']);
  const u = dec(msg.slice(0, msg.lastIndexOf('.')));
  return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: u.slice(0, 12) }, aes, u.slice(12))));
};
// the organiser's pop-up setting (latest / a chosen day / off): newest signed one of the relay's and the baked copy;
// re-posted once it is 6 hours old so the relay's 12-hour memory never runs out while people visit
window.bxPopSetting = (async () => {
  const cand = CH.pop0 ? [{ message: CH.pop0, time: 0, baked: true }] : [];
  const pull = async (since) => {
    const r = await fetch('https://ntfy.sh/' + CH.t + '-pop/json?poll=1&since=' + since);
    return (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((m) => m && m.event === 'message');
  };
  try {
    let got = await pull('latest');
    // junk posted after the organiser's setting must not hide it: then read the 12-hour history too
    if (got.length && !(await ok(got[got.length - 1].message))) got = await pull('12h');
    cand.push(...got);
  } catch (e) { /* offline: the baked copy still counts */ }
  let best = null;
  for (const m of cand) {
    if (!(await ok(m.message))) continue;
    let o = null; try { o = await read(m.message); } catch (e) { continue; }
    if (!o || o.kind !== 'pop') continue;
    if (!best || o.ts > best.o.ts) best = { o, m };
  }
  if (!best) return null;
  const fresh = cand.some((c) => !c.baked && c.message === best.m.message && Date.now() / 1000 - c.time < 6 * 3600);
  if (!fresh) fetch('https://ntfy.sh/' + CH.t + '-pop', { method: 'POST', body: best.m.message }).catch(() => {});
  return best.o;
})().catch(() => null);
// a finished live day (final scored) turned into what the champions pop-up needs
const done = (r, T) => r && r[4] >= 0 && r[5] >= 0 && r[4] !== r[5] && Math.max(r[4], r[5]) >= T;
const resultOf = (o) => {
  if (!o || o.v !== 1 || o.off || !o.k || !done(o.k.f, o.t)) return null;
  // players outside the squad list (guests added on Match Day) come after it, named in o.g
  const N = (i) => CH.roster[i] ?? ((o.g || [])[i - CH.roster.length] || [])[0], f = o.k.f;
  const A = [N(f[0]), N(f[1])], B = [N(f[2]), N(f[3])], aWon = f[4] > f[5];
  const rec = {};
  for (const r of [...(o.q || []), ...(o.k.el || []), f]) {
    if (!done(r, o.t)) continue;
    const a = [N(r[0]), N(r[1])], b = [N(r[2]), N(r[3])], w = r[4] > r[5];
    for (const [side, won, diff] of [[a, w, r[4] - r[5]], [b, !w, r[5] - r[4]]]) for (const n of side) { const x = rec[n] = rec[n] || { W: 0, L: 0, D: 0 }; won ? x.W++ : x.L++; x.D += diff; }
  }
  const champs = aWon ? A : B, runners = aWon ? B : A;
  // MVP of the day: best points difference of everyone who played, then most wins, then a champion (as on Match Day)
  const mvp = Object.keys(rec).sort((p, q) => rec[q].D - rec[p].D || rec[q].W - rec[p].W || champs.includes(q) - champs.includes(p))[0];
  return { day: `W${o.w} D${o.d}`, w: o.w, d: o.d, champs, runners, ws: Math.max(f[4], f[5]), ls: Math.min(f[4], f[5]), rec, mvp, ts: o.ts };
};
// newest message first (one small request); the 12-hour history only if the newest is not the scorer's
const get = async (since) => {
  const r = await fetch('https://ntfy.sh/' + CH.t + '/json?poll=1&since=' + since); if (!r.ok) throw new Error(r.status);
  return (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((x) => x && x.event === 'message');
};
// newest scorer-signed update that is not "live ended", if it is a finished day
const findResult = async (ms) => {
  for (let i = ms.length - 1; i >= 0; i--) {
    if (!(await ok(ms[i].message))) continue;
    if (ms[i].time * 1000 < CH.hb) break;
    const tg = ms[i].tags || [];
    if (tg.includes('off')) continue;
    if (!tg.includes('done')) return null;
    try { return resultOf(await read(ms[i].message)); } catch (e) { return null; }
  }
  return null;
};
let lastId = '';
const check = async () => {
  try {
    let ms = await get('latest');
    if (ms.length && !(await ok(ms[ms.length - 1].message))) ms = await get('12h');
    let state = '', top = null;
    for (let i = ms.length - 1; i >= 0; i--) {
      if (!(await ok(ms[i].message))) continue;
      if (ms[i].time * 1000 < CH.hb) break;
      top = ms[i];
      if (Date.now() / 1000 - ms[i].time <= 5 * 3600) { const tg = ms[i].tags || []; state = tg.includes('off') ? '' : tg.includes('done') ? 'done' : 'live'; }
      break;
    }
    set(state);
    if (!top) { first(null); return; }
    if (top.id === lastId) { first(null); return; }
    lastId = top.id;
    const tg = top.tags || [];
    let res = null;
    if (tg.includes('done')) res = await findResult([top]);
    else if (tg.includes('off')) res = await findResult(await get('12h'));   // live was ended after the final: the result is just before
    const onSite = (x) => x.day === CH.sl || (CH.sf && x.champs.slice().sort().join('+') === CH.sf.c.join('+') && x.ws === CH.sf.w && x.ls === CH.sf.l);
    if (res && !onSite(res)) { first(res); dispatchEvent(new CustomEvent('bx-live-result', { detail: res })); }
    else first(null);
  } catch (e) { first(null); /* offline: leave things as they are */ }
};
check(); setInterval(() => { if (!document.hidden) check(); }, 120000);
})();"""


MD_CSS = r"""
:root { --bg: #080B12; --card: #111722; --card2: #161e2c; --line: rgba(255, 255, 255, .08); --fg: #EEF2F7; --mut: #8993A4;
  --lime: #C6FF00; --cyan: #00D9FF; --red: #FF4D6A; --amber: #FFB020; --h: "Orbitron", "Inter", sans-serif; --b: "Inter", ui-sans-serif, system-ui, sans-serif; color-scheme: dark; }
* { box-sizing: border-box; }
html { background: var(--bg); -webkit-text-size-adjust: 100%; }
body { margin: 0; min-height: 100vh; background: radial-gradient(70% 40% at 85% -5%, rgba(0, 217, 255, .12), transparent 70%), radial-gradient(60% 35% at 0% 10%, rgba(198, 255, 0, .07), transparent 70%), var(--bg);
  color: var(--fg); font: 15px/1.45 var(--b); font-feature-settings: "tnum"; padding-bottom: 90px; }
button, input, select { font: inherit; color: inherit; }
button { cursor: pointer; }
.md-top { position: sticky; top: 0; z-index: 20; background: #080b12; border-bottom: 1px solid var(--line); }
html { scroll-padding-top: 72px; }
.md-top-in { max-width: 980px; margin: 0 auto; height: 60px; padding: 0 16px; display: flex; align-items: center; gap: 12px; }
.md-back { display: inline-flex; align-items: center; gap: 8px; color: var(--mut); text-decoration: none; font-weight: 600; font-size: 14px; }
.md-back:hover { color: var(--fg); }
.md-back b { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 10px; background: var(--lime); color: #0a0f00; }
.md-back b svg { width: 20px; height: 20px; }
.md-brand { font: 900 15px/1 var(--h); letter-spacing: .14em; color: var(--fg); }
.md-brand i { font-style: normal; color: var(--lime); }
.md-top .md-sp { flex: 1; }
.md-prog[hidden], .md-live[hidden] { display: none !important; }
.md-live { display: inline-flex; align-items: center; gap: 7px; padding: 6px 10px; border-radius: 999px; background: rgba(255, 59, 92, .12); border: 1px solid rgba(255, 59, 92, .45); font: 800 11px/1 var(--h); letter-spacing: .14em; color: #ff8fa3; }
.md-live small { font: 600 11px/1 var(--b); letter-spacing: 0; color: var(--mut); }
.md-live i, .md-dot { position: relative; width: 8px; height: 8px; border-radius: 50%; background: #ff3b5c; flex: none; display: inline-block; }
/* the pulse is a ring that scales and fades (no repaint every frame) */
.md-live i::after, .md-dot::after { content: ""; position: absolute; inset: 0; border-radius: 50%; background: inherit; animation: md-ping 1.6s ease-out infinite; }
.md-btn .md-dot::after, .md-live.off i::after, .md-watch.done .md-dot::after { display: none; }
@keyframes md-ping { to { transform: scale(2.8); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .md-live i::after, .md-dot::after { animation: none; display: none; } }
.md-live.idle { background: rgba(255, 255, 255, .05); border-color: var(--line); color: var(--mut); }
.md-live.idle i { background: var(--mut); animation: none; }
.md-live.idle i::after { display: none; }
.md-live.off { background: rgba(255, 176, 32, .1); border-color: rgba(255, 176, 32, .4); color: var(--amber); }
.md-live.off i { background: var(--amber); animation: none; }
@keyframes md-pulse { 70% { box-shadow: 0 0 0 9px rgba(255, 59, 92, 0); } 100% { box-shadow: 0 0 0 0 rgba(255, 59, 92, 0); } }
.md-liveline { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 10px; font-size: 14px; }
.md-liveline b { font: 800 12px/1 var(--h); letter-spacing: .16em; color: #ff8fa3; }
.md-liveline span:nth-last-child(1 of :not(sr-fx)) { color: var(--mut); }
.md-lc.on { border-color: rgba(255, 59, 92, .35); background: linear-gradient(180deg, rgba(255, 59, 92, .07), transparent 50%), var(--card); }
.md-btn .md-dot { background: #0a0f00; animation: none; }
.md-watch { display: flex; align-items: center; gap: 10px; padding: 14px 16px; border-radius: 16px; text-decoration: none; color: var(--fg);
  background: linear-gradient(90deg, rgba(255, 59, 92, .2), rgba(255, 59, 92, .05)); border: 1px solid rgba(255, 59, 92, .5); }
.md-watch b { font: 800 12px/1 var(--h); letter-spacing: .16em; color: #ff8fa3; }
.md-watch span:not(.md-dot) { flex: 1; color: var(--mut); font-size: 14px; }
.md-popopts { display: grid; gap: 8px; }
.md-popo { display: flex; gap: 12px; align-items: flex-start; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--line); background: var(--card2); cursor: pointer; }
.md-popo input { margin-top: 3px; width: 18px; height: 18px; accent-color: var(--lime); flex: none; }
.md-popo span { display: grid; gap: 4px; min-width: 0; }
.md-popo b { font: 800 13px/1.2 var(--h); letter-spacing: .08em; text-transform: uppercase; }
.md-popo em { font-style: normal; font-size: 13px; color: var(--mut); }
.md-popo select { margin-top: 4px; height: 40px; max-width: 100%; padding: 0 10px; border-radius: 10px; border: 1px solid var(--line); background: #0d121b; color: var(--fg); font-size: 13.5px; }
.md-popo:has(input:checked) { border-color: rgba(198, 255, 0, .55); background: linear-gradient(180deg, rgba(198, 255, 0, .06), transparent), var(--card2); }
.md-watchrow { display: flex; flex-wrap: wrap; gap: 10px; align-items: stretch; }
.md-watchrow .md-watch { flex: 1 1 280px; }
.md-watchrow .md-btn { height: auto; min-height: 52px; }
.md-watch em { font-style: normal; font-size: 22px; color: #ff8fa3; }
.md-watch.done { background: linear-gradient(90deg, rgba(198, 255, 0, .16), rgba(198, 255, 0, .04)); border-color: rgba(198, 255, 0, .45); }
.md-watch.done b, .md-watch.done em { color: var(--lime); }
.md-watch.done .md-dot { background: var(--lime); animation: none; }
a.md-btn { color: inherit; }
.md-sc.ro b { display: grid; place-items: center; min-width: 58px; height: 52px; padding: 0 8px; border-radius: 12px; border: 1.5px solid var(--line); background: #0d121b; font: 800 22px/1 var(--h); }
.md-m.done .md-sc.ro b { border-color: rgba(198, 255, 0, .3); }
@media (max-width: 560px) { .md-live small { display: none; } }
/* phones: the top bar must fit the screen, or the whole page (and every pop-up on it) gets wider than the phone and is cut on the right */
body { overflow-x: hidden; }
@supports (overflow: clip) { body { overflow-x: clip; } }
.md-top-in > * { min-width: 0; flex-shrink: 0; } .md-top .md-sp { flex-shrink: 1; }
@media (max-width: 560px) { .md-top-in { gap: 8px; padding: 0 12px; } .md-brand { font-size: 12px; letter-spacing: .1em; } .md-prog { gap: 6px; } }
@media (max-width: 430px) { .md-prog-bar { display: none; } }
@media (max-width: 340px) { .md-brand { display: none; } }

.md-prog { display: flex; align-items: center; gap: 10px; font: 700 12px/1 var(--h); letter-spacing: .08em; color: var(--mut); }
.md-prog-bar { width: 90px; height: 6px; border-radius: 3px; background: rgba(255, 255, 255, .08); overflow: hidden; }
.md-prog-bar i { display: block; height: 100%; background: linear-gradient(90deg, var(--cyan), var(--lime)); border-radius: 3px; }
main { max-width: 980px; margin: 0 auto; padding: 18px 16px 0; display: grid; gap: 18px; }
.md-hero h1 { margin: 6px 0 4px; font: 900 clamp(26px, 6vw, 40px)/1.05 var(--h); letter-spacing: .04em; text-transform: uppercase; }
.md-hero h1 span { color: var(--lime); }
.md-hero p { margin: 0; color: var(--mut); }
.md-kick { font: 700 11px/1 var(--h); letter-spacing: .22em; color: var(--cyan); text-transform: uppercase; }
.md-card { background: linear-gradient(180deg, rgba(255, 255, 255, .025), transparent 40%), var(--card); border: 1px solid var(--line); border-radius: 20px; padding: 18px; }
.md-card > h2 { margin: 0 0 14px; display: flex; align-items: center; gap: 10px; font: 800 15px/1.2 var(--h); letter-spacing: .1em; text-transform: uppercase; }
.md-card > h2::before { content: ""; width: 5px; height: 18px; border-radius: 3px; background: linear-gradient(180deg, var(--lime), var(--cyan)); }
.md-card > h2 small { margin-left: auto; font: 600 12px/1 var(--b); letter-spacing: 0; text-transform: none; color: var(--mut); }
.md-note { margin: 10px 0 0; color: var(--mut); font-size: 13.5px; }
.md-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; }
.md-f { display: grid; gap: 6px; min-width: 0; }
.md-f > span { font: 700 10.5px/1 var(--h); letter-spacing: .16em; text-transform: uppercase; color: var(--mut); }
.md-in { height: 46px; padding: 0 12px; border-radius: 12px; border: 1px solid var(--line); background: var(--card2); min-width: 0; }
.md-in:focus { outline: 2px solid var(--cyan); outline-offset: 1px; }
.md-in.sm { width: 86px; }
/* players */
.md-pl { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 10px; }
.md-p { position: relative; display: grid; justify-items: center; gap: 6px; padding: 14px 8px 10px; border-radius: 16px; border: 1.5px solid var(--line); background: var(--card2); text-align: center; transition: border-color .15s ease, opacity .15s ease, background .15s ease; }
.md-p > button.md-tog { position: absolute; inset: 0; border: 0; background: transparent; border-radius: inherit; }
.md-p .md-av { width: 64px; height: 64px; }
.md-p b { font-size: 14.5px; }
.md-p em { font-style: normal; font-size: 12px; color: var(--mut); }
.md-p .md-rt { display: grid; justify-items: center; gap: 2px; min-height: 30px; }
.md-star { color: #FFD23F; letter-spacing: 1px; font-size: 13px; }
.md-star s { text-decoration: none; color: rgba(255, 255, 255, .15); }
.md-rt i { font-style: normal; font-size: 11px; font-weight: 700; }
.md-rt i.up { color: var(--lime); } .md-rt i.dn { color: var(--red); } .md-rt i.ov { color: var(--cyan); }
.md-p .md-chk { position: absolute; top: 8px; right: 8px; width: 22px; height: 22px; border-radius: 7px; border: 1.5px solid var(--mut); display: grid; place-items: center; color: #0a0f00; font-weight: 900; font-size: 13px; }
.md-p.on { border-color: rgba(198, 255, 0, .7); background: linear-gradient(180deg, rgba(198, 255, 0, .08), transparent 60%), var(--card2); }
.md-p.on .md-chk { background: var(--lime); border-color: var(--lime); }
.md-p:not(.on) { opacity: .55; }
.md-p:not(.on) .md-av { filter: grayscale(1); }
.md-p select { position: relative; z-index: 2; height: 32px; padding: 0 6px; border-radius: 9px; border: 1px solid var(--line); background: #0d121b; font-size: 12.5px; }
.md-p:not(.on) select { visibility: hidden; }
.md-p .md-gx { position: absolute; top: 6px; left: 6px; z-index: 2; width: 26px; height: 26px; border-radius: 8px; border: 1px solid var(--line); background: #0d121b; color: var(--mut); font-size: 17px; line-height: 1; display: grid; place-items: center; cursor: pointer; }
.md-p .md-gx:hover { color: var(--red); border-color: var(--red); }
.md-p select.md-grt, .md-add select.md-grt { color: #FFD23F; letter-spacing: 1px; }
.md-addt { cursor: pointer; border-style: dashed; color: var(--mut); font: inherit; opacity: 1 !important; align-content: center; min-height: 150px; }
.md-addt:hover, .md-addt:focus-visible { border-color: var(--cyan); color: var(--fg); }
.md-addt .md-plus { width: 52px; height: 52px; border-radius: 50%; border: 2px dashed currentColor; display: grid; place-items: center; font-size: 28px; font-weight: 300; color: var(--cyan); }
.md-add { opacity: 1 !important; gap: 8px; border-color: rgba(0, 217, 255, .6) !important; background: var(--card2) !important; }
.md-add .md-in { height: 38px; width: 100%; text-align: center; }
.md-add select { visibility: visible !important; width: 100%; }
.md-p:not(.on) select.md-grt { visibility: visible; }
.md-addb { display: flex; gap: 6px; width: 100%; }
.md-addb .md-btn { flex: 1; min-width: 0; padding: 0 8px; height: 36px; }
.md-av { display: block; border-radius: 50%; object-fit: cover; background: #1c2433; border: 2px solid rgba(255, 255, 255, .12); flex: none; }
/* steppers / segmented */
.md-step { display: inline-flex; align-items: center; border: 1px solid var(--line); border-radius: 12px; background: var(--card2); overflow: hidden; height: 46px; }
.md-step button { width: 46px; height: 100%; border: 0; background: transparent; font-size: 22px; font-weight: 700; }
.md-step button:hover { background: rgba(255, 255, 255, .06); }
.md-step output { min-width: 40px; text-align: center; font: 800 20px/1 var(--h); }
.md-seg { display: inline-flex; padding: 4px; gap: 4px; border-radius: 12px; border: 1px solid var(--line); background: var(--card2); }
.md-seg button { min-width: 44px; height: 38px; border: 0; border-radius: 9px; background: transparent; font: 800 15px/1 var(--h); }
.md-seg button[aria-pressed="true"] { background: var(--lime); color: #0a0f00; }
.md-seg button:disabled { opacity: .25; cursor: not-allowed; }
.md-chkline { display: flex; align-items: center; gap: 10px; min-height: 46px; font-size: 14px; }
.md-chkline input { width: 20px; height: 20px; accent-color: var(--lime); }
.md-sum { margin-top: 14px; padding: 12px 14px; border-radius: 14px; background: rgba(0, 217, 255, .07); border: 1px solid rgba(0, 217, 255, .25); font-size: 14px; }
.md-sum b { color: var(--cyan); }
.md-err { margin-top: 12px; padding: 12px 14px; border-radius: 14px; background: rgba(255, 77, 106, .1); border: 1px solid rgba(255, 77, 106, .4); color: #ffc2cc; font-size: 14px; }
/* buttons */
.md-btns { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }
.md-btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; height: 48px; padding: 0 18px; border-radius: 13px; border: 1px solid var(--line); background: var(--card2);
  font: 800 13px/1 var(--h); letter-spacing: .1em; text-transform: uppercase; text-decoration: none; }
.md-btn:hover { border-color: rgba(255, 255, 255, .25); }
.md-btn.go { background: var(--lime); border-color: var(--lime); color: #0a0f00; box-shadow: 0 0 22px rgba(198, 255, 0, .3); }
.md-btn.cy { background: var(--cyan); border-color: var(--cyan); color: #001318; }
.md-btn.warn { color: #ffb3c0; border-color: rgba(255, 77, 106, .35); }
.md-btn svg { width: 18px; height: 18px; }
.md-btn:disabled { opacity: .4; cursor: not-allowed; }
/* stats chips */
.md-stats { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.md-stat { padding: 7px 11px; border-radius: 10px; background: var(--card2); border: 1px solid var(--line); font-size: 12.5px; color: var(--mut); }
.md-stat b { color: var(--fg); font-family: var(--h); }
.md-stat.ok b { color: var(--lime); }
.md-stat.bad b { color: var(--amber); }
/* matches */
.md-ms { display: grid; gap: 10px; }
.md-m { border: 1px solid var(--line); border-radius: 16px; background: var(--card2); padding: 12px; display: grid; gap: 10px; }
.md-m-h { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--mut); }
.md-m-h b { font: 800 12px/1 var(--h); letter-spacing: .14em; color: var(--fg); text-transform: uppercase; }
.md-m-h .md-sp { flex: 1; }
.md-m-h .md-tag { padding: 4px 8px; border-radius: 7px; background: rgba(255, 255, 255, .06); }
.md-m-b { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 10px; }
.md-t { display: flex; align-items: center; gap: 10px; min-width: 0; padding: 8px; border-radius: 12px; border: 1px solid transparent; }
.md-t.r { flex-direction: row-reverse; text-align: right; }
.md-t .md-avs { display: flex; flex: none; }
.md-t .md-avs .md-av { width: 38px; height: 38px; }
.md-t .md-avs .md-av + .md-av { margin-left: -12px; }
.md-t .md-nm { display: grid; min-width: 0; font-weight: 700; font-size: 14px; line-height: 1.25; }
.md-t .md-nm span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.md-t.win { border-color: rgba(198, 255, 0, .55); background: rgba(198, 255, 0, .07); }
.md-t.win .md-nm { color: var(--lime); }
.md-t.lose { opacity: .6; }
.md-sc { display: flex; align-items: center; gap: 6px; }
.md-sc input { width: 58px; height: 52px; text-align: center; border-radius: 12px; border: 1.5px solid var(--line); background: #0d121b; font: 800 22px/1 var(--h); -moz-appearance: textfield; }
.md-sc input::-webkit-outer-spin-button, .md-sc input::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.md-sc input:focus { outline: none; border-color: var(--cyan); box-shadow: 0 0 0 3px rgba(0, 217, 255, .25); }
.md-sc i { color: var(--mut); font-style: normal; }
.md-m.done { border-color: rgba(198, 255, 0, .25); }
.md-m-f { font-size: 12.5px; color: var(--mut); display: flex; flex-wrap: wrap; gap: 4px 12px; }
.md-m-f .w { color: var(--amber); }
.md-pv .md-m-b { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); }
.md-vs { font: 900 13px/1 var(--h); color: var(--mut); letter-spacing: .1em; }
/* tables */
.md-tbl { width: 100%; border-collapse: separate; border-spacing: 0 4px; font-size: 14px; }
.md-tbl th { padding: 6px 8px; text-align: right; font: 700 10.5px/1 var(--h); letter-spacing: .12em; text-transform: uppercase; color: var(--mut); }
.md-tbl th:nth-child(2), .md-tbl td:nth-child(2) { text-align: left; }
.md-tbl td { padding: 8px; text-align: right; background: var(--card2); }
.md-tbl td:first-child { border-radius: 10px 0 0 10px; text-align: center; font: 800 13px/1 var(--h); color: var(--mut); width: 40px; }
.md-tbl td:last-child { border-radius: 0 10px 10px 0; }
.md-tbl td.p { display: flex; align-items: center; gap: 9px; font-weight: 700; }
.md-tbl td.p .md-av { width: 28px; height: 28px; }
.md-tbl .pos { color: var(--lime); font-weight: 700; }
.md-tbl .neg { color: var(--red); font-weight: 700; }
.md-tbl tr.top td:first-child { color: var(--lime); }
.md-tbl tr.out td { opacity: .5; }
.md-tbl-wrap { overflow-x: auto; }
/* champions */
.md-champ { position: relative; overflow: hidden; text-align: center; padding: 26px 18px; border-radius: 22px; border: 1px solid rgba(198, 255, 0, .5);
  background: radial-gradient(80% 90% at 50% 0%, rgba(198, 255, 0, .22), transparent 70%), var(--card); }
.md-champ .md-kick { color: var(--lime); }
.md-champ h2 { margin: 10px 0 6px; font: 900 clamp(22px, 5.5vw, 34px)/1.1 var(--h); text-transform: uppercase; letter-spacing: .04em; }
.md-champ .md-avs { display: flex; justify-content: center; margin: 14px 0 6px; }
.md-champ .md-av { width: 84px; height: 84px; border: 3px solid var(--lime); box-shadow: 0 0 26px rgba(198, 255, 0, .45); }
.md-champ .md-av + .md-av { margin-left: -14px; }
.md-champ p { margin: 0; color: var(--mut); }
.md-champ .md-btns { justify-content: center; }
.md-hist { display: grid; gap: 8px; }
.md-hist-i { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 12px; background: var(--card2); border: 1px solid var(--line); font-size: 13.5px; }
.md-hist-i b { font-family: var(--h); font-size: 12.5px; letter-spacing: .06em; }
.md-hist-i span { flex: 1; color: var(--mut); min-width: 0; }
.md-hist-i button { height: 34px; padding: 0 12px; border-radius: 9px; border: 1px solid var(--line); background: #0d121b; font: 800 11px/1 var(--h); letter-spacing: .1em; }
.md-foot { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; padding: 8px 0 20px; }
.md-toast { position: fixed; left: 50%; bottom: 22px; z-index: 50; transform: translateX(-50%); padding: 12px 16px; border-radius: 12px; background: #1b2434; border: 1px solid var(--line);
  box-shadow: 0 12px 40px rgba(0, 0, 0, .5); font-size: 14px; animation: md-t .25s ease-out both; }
@keyframes md-t { from { opacity: 0; transform: translate(-50%, 10px); } }
@media (max-width: 560px) {
  .md-card { padding: 14px; border-radius: 18px; }
  /* one row on phones too: team A | score | team B, avatars above the names */
  .md-m-b, .md-pv .md-m-b { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); gap: 6px; }
  .md-t, .md-t.r { flex-direction: column; justify-content: center; text-align: center; gap: 6px; padding: 8px 4px; align-self: stretch; }
  .md-t .md-avs .md-av { width: 36px; height: 36px; }
  .md-t .md-nm { font-size: 13px; justify-items: center; width: 100%; }
  .md-sc { justify-content: center; gap: 4px; }
  .md-sc input, .md-sc.ro b { width: 46px; min-width: 46px; height: 48px; font-size: 20px; padding: 0; border-radius: 11px; }
  .md-pl { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .md-prog-bar { width: 54px; }
  .md-tbl { font-size: 13px; }
  .md-tbl td, .md-tbl th { padding: 7px 5px; }
}
/* on court now: the match being played, its live score, who is next */
.md-now { position: relative; overflow: hidden; padding: 16px; border-radius: 20px; border: 1px solid rgba(0, 217, 255, .35);
  background: radial-gradient(90% 120% at 50% -20%, rgba(0, 217, 255, .16), transparent 60%), var(--card); }
.md-now.play { border-color: rgba(255, 59, 92, .5); background: radial-gradient(90% 120% at 50% -20%, rgba(255, 59, 92, .16), transparent 60%), var(--card); }
.md-now-h { display: flex; align-items: center; gap: 8px; font: 800 11px/1.2 var(--h); letter-spacing: .18em; text-transform: uppercase; color: var(--cyan); }
.md-now.play .md-now-h { color: #ff8fa3; }
.md-now-h .md-sp { flex: 1; }
.md-now-h small { font: 600 12px/1.3 var(--b); letter-spacing: 0; text-transform: none; color: var(--mut); text-align: right; }
.md-board { display: grid; gap: 8px; margin-top: 14px; }
.md-tm { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 16px; background: rgba(8, 11, 18, .45); border: 1px solid var(--line); }
.md-tm.lead { border-color: rgba(198, 255, 0, .45); background: rgba(198, 255, 0, .06); }
.md-tm .md-avs { display: flex; }
.md-tm .md-av { width: 46px; height: 46px; }
.md-tm .md-av + .md-av { margin-left: -14px; }
.md-tm .nm { display: grid; min-width: 0; font-weight: 800; font-size: 15px; line-height: 1.25; }
.md-tm .nm span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.md-tm.lead .nm { color: var(--lime); }
.md-tm .sc { min-width: 1.6em; text-align: right; font: 900 44px/1 var(--h); }
.md-tm.lead .sc { color: var(--lime); }
.md-tm .sc.bump { animation: md-bump .5s ease-out; }
@keyframes md-bump { 30% { transform: scale(1.25); } }
.md-tm.has-pts { grid-template-columns: auto minmax(0, 1fr) auto auto; }
.md-pts { display: flex; gap: 6px; }
.md-pt { height: 52px; min-width: 60px; border-radius: 14px; border: 1px solid rgba(198, 255, 0, .5); background: rgba(198, 255, 0, .12); color: var(--lime); font: 900 18px/1 var(--h); touch-action: manipulation; }
.md-pt.minus { min-width: 42px; border-color: var(--line); background: var(--card2); color: var(--mut); font-size: 15px; }
.md-pt:active { transform: scale(.96); }
.md-next { margin-top: 14px; display: grid; gap: 6px; font-size: 13.5px; color: var(--mut); }
/* stages of the day */
.md-steps { display: flex; align-items: center; gap: 6px; margin: 4px 0 14px; overflow-x: auto; scrollbar-width: none; }
.md-steps::-webkit-scrollbar { display: none; }
.md-steps { overflow: visible; min-width: 0; max-width: 100%; }
.md-st-row { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; overflow-x: auto; scrollbar-width: none; }
.md-st-row::-webkit-scrollbar { display: none; }
.md-st-row > b { flex: 1 1 10px; min-width: 10px; height: 2px; border-radius: 2px; background: var(--line); }
@media (max-width: 600px) { .md-st-row { gap: 4px; } .md-st-row > b { min-width: 4px; } }
.md-stepback { flex: none; display: inline-flex; align-items: center; gap: 6px; height: 34px; padding: 0 14px 0 10px; margin-right: 4px; cursor: pointer; color: var(--fg);
  font: 800 11px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; border: 1px solid rgba(255, 176, 32, .55); background: linear-gradient(90deg, rgba(255, 176, 32, .18), rgba(255, 176, 32, .05));
  clip-path: polygon(10px 0, 100% 0, 100% 100%, 10px 100%, 0 50%); padding-left: 16px; }
.md-stepback span { font: 900 18px/1 var(--b); color: var(--amber); margin-top: -2px; }
.md-stepback em { font-style: normal; }
.md-stepback:hover { background: rgba(255, 176, 32, .28); }
.md-backbar { display: flex; justify-content: center; padding: 10px 0 2px; }
.md-backbar .md-stepback { height: 50px; padding: 0 28px 0 32px; margin: 0; font-size: 13px; text-decoration: none; }
.md-backbar .md-stepback span { font-size: 22px; }
@media (max-width: 600px) { .md-backbar .md-stepback { height: 48px; width: 100%; justify-content: center; font-size: 12px; letter-spacing: .12em; padding: 0 20px 0 26px; } }
.md-stepback:focus-visible { outline: 2px solid var(--amber); outline-offset: 2px; }
@media (max-width: 600px) { .md-stepback { height: 30px; padding: 0 10px 0 14px; font-size: 9.5px; letter-spacing: .08em; } .md-stepback span { font-size: 16px; } }
.md-steps > b { flex: 1 1 10px; min-width: 10px; height: 2px; border-radius: 2px; background: var(--line); }
.md-st { display: inline-flex; align-items: center; gap: 7px; flex: none; padding: 7px 12px 7px 7px; border-radius: 999px; border: 1px solid var(--line); background: var(--card2);
  font: 700 11px/1 var(--h); letter-spacing: .12em; text-transform: uppercase; color: var(--mut); }
.md-st i { display: grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; font-style: normal; font-size: 11px; background: rgba(255, 255, 255, .08); color: var(--fg); }
.md-st.done { color: var(--lime); border-color: rgba(198, 255, 0, .35); }
.md-st.done i { background: var(--lime); color: #0a0f00; }
.md-st.now { color: var(--fg); border-color: var(--cyan); box-shadow: 0 0 16px rgba(0, 217, 255, .25); }
.md-st.now i { background: var(--cyan); color: #001318; }
@media (max-width: 600px) { .md-steps { gap: 4px; } .md-steps > b { min-width: 4px; } .md-st { gap: 5px; padding: 5px 8px 5px 5px; font-size: 9.5px; letter-spacing: .05em; } .md-st i { width: 17px; height: 17px; font-size: 10px; } }
/* correcting a score */
.md-edit { display: inline-flex; align-items: center; gap: 5px; margin-left: auto; height: 30px; padding: 0 11px; border-radius: 9px; border: 1px solid var(--line); background: rgba(255, 255, 255, .04);
  color: var(--fg); font: 700 12px/1 var(--b); cursor: pointer; }
.md-edit:hover { border-color: var(--cyan); color: var(--cyan); }
.md-edit svg, .md-btn svg.ed { width: 14px; height: 14px; }
.md-m-f { align-items: center; }
.md-last { margin-top: 12px; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; align-items: center; gap: 10px; font-size: 13.5px; color: var(--mut); }
.md-last b { color: var(--fg); }
.md-last em { font: 700 10.5px/1 var(--h); font-style: normal; letter-spacing: .16em; text-transform: uppercase; color: var(--cyan); margin-right: 8px; }
.md-now.fix { border-color: rgba(255, 176, 32, .6); background: radial-gradient(90% 120% at 50% -20%, rgba(255, 176, 32, .14), transparent 60%), var(--card); }
.md-now.fix .md-now-h { color: var(--amber); }
.md-fix { margin-top: 14px; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.md-fix p { margin: 0; flex: 1 1 200px; color: var(--mut); font-size: 13.5px; }
.md-now.gold { border-color: rgba(255, 210, 63, .55); background: radial-gradient(90% 120% at 50% -20%, rgba(255, 210, 63, .14), transparent 60%), var(--card); }
.md-now.gold .md-now-h { color: #FFD23F; }
/* moving on to the next stage */
.md-step-cta { margin-top: 14px; padding: 14px; border-radius: 16px; border: 1px solid rgba(198, 255, 0, .35); background: rgba(198, 255, 0, .06); }
.md-step-cta p { margin: 0 0 4px; font-size: 14px; color: var(--fg); }
.md-step-cta .md-btn { margin-top: 10px; }
.md-step-cta .md-btns .md-btn { margin-top: 0; }
.md-step-cta.gold { border-color: rgba(255, 210, 63, .45); background: rgba(255, 210, 63, .07); }
.md-next b { color: var(--fg); font-weight: 700; }
.md-next em { font: 700 10.5px/1 var(--h); font-style: normal; letter-spacing: .16em; text-transform: uppercase; color: var(--cyan); margin-right: 8px; }
.md-now .md-note { margin-top: 10px; }
.md-m.inplay { border-color: rgba(255, 59, 92, .45); }
.md-m-f .p { color: #ff8fa3; font-weight: 700; }
.md-m.flash { animation: md-flash 1.8s ease-out; }
@keyframes md-flash { 0%, 35% { box-shadow: 0 0 0 2px var(--lime), 0 0 30px rgba(198, 255, 0, .4); } }
@media (max-width: 560px) {
  .md-tm { gap: 10px; padding: 9px 10px; }
  .md-tm .md-av { width: 38px; height: 38px; }
  .md-tm .md-av + .md-av { margin-left: -12px; }
  .md-tm .nm { font-size: 13.5px; }
  .md-tm .sc { font-size: 36px; }
  .md-tm.has-pts { grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: "av nm sc" "pt pt pt"; }
  .md-tm.has-pts .md-avs { grid-area: av; } .md-tm.has-pts .nm { grid-area: nm; } .md-tm.has-pts .sc { grid-area: sc; }
  .md-tm.has-pts .md-pts { grid-area: pt; }
  .md-tm.has-pts .md-pt { flex: 1; }
  .md-tm.has-pts .md-pt.minus { flex: 0 0 64px; }
}
@media (prefers-reduced-motion: reduce) { .md-tm .sc.bump, .md-m.flash { animation: none; } }
.md-login { display: grid; gap: 12px; max-width: 420px; }
.md-toplogin { margin-top: 14px; }
.md-adopt { flex-wrap: wrap; }
.md-adopt .md-watch { flex: 1 1 260px; cursor: default; }
.md-login .md-in { width: 100%; }
.md-login .md-err { margin: 0; }
.md-by { display: inline-block; margin-top: 6px; font-size: 13px; color: var(--mut); }
.md-by b { color: var(--fg); }
/* =====================================================================
   HOLO PLAYER CARDS — angled frame, light running round the edge, sheen across the photo
   ===================================================================== */
.pk { --cut: 13px; --tc: #00D9FF; --tc2: #C6FF00; position: relative; width: 100%; aspect-ratio: 5 / 7.2; isolation: isolate; overflow: hidden;
  clip-path: polygon(var(--cut) 0, 100% 0, 100% calc(100% - var(--cut)), calc(100% - var(--cut)) 100%, 0 100%, 0 var(--cut));
  background: linear-gradient(160deg, var(--tc), rgba(255, 255, 255, .1) 42%, rgba(255, 255, 255, .04) 58%, var(--tc2)); }
.pk-ring { position: absolute; left: 50%; top: 50%; width: 190%; aspect-ratio: 1; margin: -95% 0 0 -95%; z-index: 0;
  background: conic-gradient(from 0deg, transparent 0 58%, var(--tc) 70%, #fff 75%, var(--tc2) 80%, transparent 92%); animation: pk-spin 4.6s linear infinite var(--d, 0ms); }
.pk-in { position: absolute; inset: 2px; z-index: 1; overflow: hidden; background: #0b1018;
  clip-path: polygon(calc(var(--cut) - 1px) 0, 100% 0, 100% calc(100% - var(--cut) + 1px), calc(100% - var(--cut) + 1px) 100%, 0 100%, 0 calc(var(--cut) - 1px)); }
.pk-in img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: 50% 30%; }
.pk-sheen { position: absolute; top: -10%; bottom: -10%; left: -20%; width: 60%; background: linear-gradient(100deg, transparent, rgba(255, 255, 255, .22) 45%, rgba(255, 255, 255, .05) 55%, transparent);
  transform: translateX(-130%) skewX(-12deg); animation: pk-sheen 5.2s ease-in-out infinite var(--d, 0ms); pointer-events: none; }
.pk-plate { position: absolute; left: 0; right: 0; bottom: 0; display: grid; gap: 2px; padding: 22px 8px 9px;
  background: linear-gradient(180deg, transparent, rgba(5, 8, 14, .78) 38%, rgba(5, 8, 14, .95)); }
.pk-plate::after { content: ""; position: absolute; left: 8px; bottom: 4px; width: 46%; height: 2px; border-radius: 2px; background: linear-gradient(90deg, var(--tc), var(--tc2)); }
.pk-nm { font: 900 clamp(9.5px, 2.6vw, 13px)/1.08 var(--h); letter-spacing: .05em; text-transform: uppercase; overflow-wrap: anywhere; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.pk-sub { font: 700 10px/1.15 var(--b); color: #b7c0cf; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pk-badge { position: absolute; top: 5px; right: 5px; z-index: 2; padding: 4px 6px 3px; border-radius: 6px; font: 900 9.5px/1 var(--h); letter-spacing: .08em; color: #05080e; background: linear-gradient(135deg, var(--tc), var(--tc2)); }
.pk.ta { --tc: #00D9FF; --tc2: #C6FF00; }
.pk.tb { --tc: #FF3B7F; --tc2: #FFB020; }
.pk.gold { --tc: #FFE27A; --tc2: #FF9F1C; }
.pk.mvp { --tc: #C6FF00; --tc2: #FFE27A; }
@keyframes pk-spin { to { transform: rotate(360deg); } }
@keyframes pk-sheen { 0%, 55% { transform: translateX(-130%) skewX(-12deg); } 80%, 100% { transform: translateX(260%) skewX(-12deg); } }

/* on court now: two card pairs, a big score each, VS between */
.md-board { display: grid; gap: 0; margin-top: 14px; }
.md-tm { display: grid; grid-template-columns: minmax(0, 190px) minmax(0, 1fr); align-items: center; gap: 14px; padding: 10px; border-radius: 18px; background: rgba(8, 11, 18, .45); border: 1px solid var(--line); transition: border-color .3s ease, background-color .3s ease; }
.md-tm.lead { border-color: rgba(198, 255, 0, .5); background: rgba(198, 255, 0, .06); }
.md-tm-c { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.md-tm-r { display: grid; justify-items: center; align-content: center; gap: 10px; }
.md-tm .sc { font: 900 clamp(44px, 13vw, 64px)/1 var(--h); letter-spacing: .02em; }
.md-tm.lead .sc { color: var(--lime); }
.md-tm .sc { text-align: center; min-width: 0; }
.md-tm .sc.bump { animation: md-bump .5s ease-out; }
.md-tm .md-pts { display: flex; gap: 6px; width: 100%; max-width: 220px; }
.md-tm .md-pt { flex: 1; } .md-tm .md-pt.minus { flex: 0 0 46px; }
.md-vsbar { position: relative; display: grid; place-items: center; height: 26px; margin: 2px 0; }
.md-vsbar::before { content: ""; position: absolute; left: 10%; right: 10%; top: 50%; height: 1px; background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .22), transparent); }
.md-vsbar b { position: relative; padding: 4px 12px; border-radius: 999px; font: 900 11px/1 var(--h); letter-spacing: .2em; color: #05080e; background: linear-gradient(90deg, var(--cyan), #FF3B7F); }
@media (max-width: 560px) {
  .md-tm { grid-template-columns: minmax(0, 168px) minmax(0, 1fr); gap: 10px; padding: 8px; }
  .md-tm .md-pt { min-width: 0; height: 48px; }
}

/* on court now, one row: team A | score box | team B */
.md-board.md-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr) minmax(0, 1fr); align-items: stretch; gap: 10px; margin-top: 14px; }
.md-side { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; align-content: center; padding: 8px; border-radius: 18px; background: rgba(8, 11, 18, .45); border: 1px solid var(--line); transition: border-color .3s ease, background-color .3s ease; }
.md-side.a { border-color: rgba(0, 217, 255, .28); } .md-side.b { border-color: rgba(255, 59, 127, .28); }
.md-side.lead { border-color: rgba(198, 255, 0, .55); background: rgba(198, 255, 0, .06); }
.md-scbox { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; align-content: center; gap: 8px 18px; padding: 12px 10px; border-radius: 18px;
  background: linear-gradient(180deg, rgba(255, 255, 255, .05), rgba(8, 11, 18, .55)); border: 1px solid rgba(255, 255, 255, .14); box-shadow: inset 0 1px 0 rgba(255, 255, 255, .06); }
.md-sc-k { position: relative; display: grid; justify-items: stretch; gap: 8px; min-width: 0; }
.md-sc-k.b::before { content: ""; position: absolute; left: -10px; top: 4px; height: 1.1em; width: 2px; font-size: clamp(40px, 7vw, 72px); border-radius: 2px; background: rgba(255, 255, 255, .22); }
.md-sc-k .sc { display: block; text-align: center; font: 900 clamp(40px, 7vw, 72px)/1 var(--h); letter-spacing: .02em; padding: 4px 0 2px; }
.md-sc-k.a .sc { color: #7fecff; } .md-sc-k.b .sc { color: #ff8fb6; }
.md-sc-k.lead .sc { color: var(--lime); text-shadow: 0 0 22px rgba(198, 255, 0, .35); }
.md-sc-k .sc.bump { animation: md-bump .5s ease-out; }
.md-sc-k .md-pt { width: 100%; min-width: 0; height: 52px; }
.md-sc-k .md-pt.minus { height: 38px; }
.md-sc-vs { grid-column: 1 / -1; order: -1; display: grid; justify-items: center; }
.md-sc-vs b { padding: 4px 8px; border-radius: 999px; font: 900 10px/1 var(--h); letter-spacing: .16em; color: #05080e; background: linear-gradient(90deg, var(--cyan), #FF3B7F); }
@media (max-width: 720px) {
  .md-board.md-row { grid-template-columns: minmax(0, .78fr) minmax(0, 1.1fr) minmax(0, .78fr); gap: 6px; }
  .md-side { grid-template-columns: 1fr; gap: 5px; padding: 5px; border-radius: 14px; }
  .md-scbox { padding: 10px 6px; gap: 6px 14px; border-radius: 14px; }
  .md-sc-k.b::before { left: -8px; font-size: clamp(32px, 10vw, 48px); }
  .md-sc-k { gap: 6px; }
  .md-sc-k .sc { font-size: clamp(32px, 10vw, 48px); }
  .md-sc-k .md-pt { height: 50px; font-size: 17px; border-radius: 12px; }
  .md-sc-k .md-pt.minus { height: 36px; font-size: 13px; }
  .md-sc-vs b { padding: 3px 5px; font-size: 8.5px; letter-spacing: .1em; }
  .md-side .pk-sub { font-size: 9px; }
}
/* phones: the score box gets the width it needs, so two-digit scores and the +1/−1 buttons stay inside it */
.md-sc-k { grid-template-columns: minmax(0, 1fr); container-type: inline-size; }
.md-sc-k .sc { font-size: min(clamp(40px, 7vw, 72px), 58cqi); white-space: nowrap; }
.md-sc-k.b::before { font-size: min(clamp(40px, 7vw, 72px), 58cqi); }
@media (max-width: 720px) {
  .md-board.md-row { grid-template-columns: minmax(0, .72fr) minmax(0, 1.25fr) minmax(0, .72fr); gap: 6px; }
  .md-scbox { gap: 6px 12px; padding: 10px 7px; }
  .md-sc-k .sc { font-size: min(46px, 58cqi); }
  .md-sc-k.b::before { left: -7px; font-size: min(46px, 58cqi); }
  .md-sc-k .md-pt { height: 46px; font-size: 16px; }
  .md-sc-k .md-pt.minus { height: 34px; }
}
@media (max-width: 380px) {
  .md-now { padding: 12px; }
  .md-board.md-row { gap: 5px; }
}

/* champions section on the page (stays after the show) */
.md-champ .md-cards { display: flex; justify-content: center; gap: 10px; margin: 16px auto 8px; }
.md-champ .md-cards .pk { width: min(150px, 38vw); }
.md-mvp { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 14px; align-items: center; max-width: 360px; margin: 18px auto 4px; padding: 12px; border-radius: 16px; text-align: left;
  background: linear-gradient(90deg, rgba(198, 255, 0, .1), rgba(255, 226, 122, .05)); border: 1px solid rgba(198, 255, 0, .35); }
.md-mvp .md-kick { color: var(--lime); }
.md-mvp > div > b { display: block; margin: 6px 0 2px; font: 900 18px/1.1 var(--h); text-transform: uppercase; }
.md-mvp > div > span { color: var(--mut); font-size: 13px; }

/* =====================================================================
   REVEALS — knockout, final, champions + MVP (full screen, tap to close)
   ===================================================================== */
.rv { position: fixed; inset: 0; z-index: 80; display: flex; flex-direction: column; padding: 18px; overflow-y: auto; overflow-x: hidden; -webkit-overflow-scrolling: touch; animation: rv-in .35s ease-out both; }
.rv-bg { position: fixed; inset: 0; background: radial-gradient(90% 70% at 50% 38%, #142038, #070a12 62%, #04060b); }
.rv.gone { animation: rv-out .3s ease-in both; }
.rv-in { position: relative; margin: auto; width: min(760px, 100%); text-align: center; perspective: 1100px; padding: 8px 0 20px; }
.rv-kick { font: 800 12px/1 var(--h); letter-spacing: .34em; color: var(--cyan); text-transform: uppercase; animation: rv-up .6s ease-out .1s both; }
.rv-t { margin: 10px 0 18px; font: 900 clamp(34px, 10vw, 72px)/.95 var(--h); letter-spacing: .04em; text-transform: uppercase;
  background: linear-gradient(90deg, #fff, var(--cyan) 45%, var(--lime)); -webkit-background-clip: text; background-clip: text; color: transparent; animation: rv-slam .7s cubic-bezier(.2, .9, .25, 1.15) .2s both; }
.rv-m { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 12px; margin: 0 auto 14px; max-width: 640px; }
.rv-m + .rv-m { margin-top: 18px; }
.rv-team { display: grid; gap: 8px; }
.rv-team .rv-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.rv-team .rv-cards .pk { animation: rv-deal .85s cubic-bezier(.2, .9, .25, 1.15) var(--d, 0ms) both; }
.rv-team > span { font: 800 11px/1.2 var(--h); letter-spacing: .14em; text-transform: uppercase; color: var(--mut); animation: rv-up .5s ease-out var(--d2, 900ms) both; }
.rv-vs { font: 900 clamp(22px, 6vw, 40px)/1 var(--h); color: #fff; animation: rv-pop .6s cubic-bezier(.2, .9, .25, 1.5) var(--dv, 1000ms) both; }
.rv-vs i { font-style: normal; background: linear-gradient(180deg, var(--cyan), #FF3B7F); -webkit-background-clip: text; background-clip: text; color: transparent; }
.rv-sub { margin: 8px auto 0; max-width: 520px; color: #c2cad8; font-size: 14px; animation: rv-up .5s ease-out 1.3s both; }
.rv-x { margin-top: 20px; height: 46px; padding: 0 22px; border-radius: 13px; border: 1px solid rgba(255, 255, 255, .2); background: rgba(255, 255, 255, .06); font: 800 12px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; animation: rv-up .5s ease-out 1.5s both; }
.rv-final .rv-t { background-image: linear-gradient(90deg, #fff, #FFE27A 45%, #FF9F1C); }
.rv-final .rv-kick { color: #FFE27A; }
/* champions */
.rv-champ .rv-kick { color: #FFE27A; }
.rv-champ .rv-t { background-image: linear-gradient(90deg, #FFF5CC, #FFE27A 40%, #FF9F1C); }
.rv-rays { position: absolute; left: 50%; top: 34%; width: 900px; height: 900px; margin: -450px 0 0 -450px; border-radius: 50%; pointer-events: none;
  background: repeating-conic-gradient(rgba(255, 226, 122, .13) 0 8deg, transparent 8deg 22deg); animation: rv-rays 24s linear infinite, rv-in 1s ease-out both;
  -webkit-mask: radial-gradient(closest-side, #000 25%, transparent); mask: radial-gradient(closest-side, #000 25%, transparent); }
.rv-crown { display: block; width: 46px; height: 46px; margin: 0 auto 6px; color: #FFE27A; animation: rv-pop .6s cubic-bezier(.2, .9, .25, 1.5) .3s both; }
.rv-pair { display: flex; justify-content: center; gap: 12px; }
.rv-pair .pk { width: min(200px, 40vw); animation: rv-rise 1s cubic-bezier(.2, .9, .25, 1.12) var(--d, 0ms) both; }
.rv-score { margin: 16px 0 0; font: 900 clamp(26px, 7vw, 40px)/1 var(--h); color: #FFE27A; animation: rv-up .5s ease-out 1.2s both; }
.rv-score small { display: block; margin-top: 8px; font: 600 14px/1.3 var(--b); color: #c2cad8; }
.rv-mvp { display: grid; grid-template-columns: minmax(0, 130px) minmax(0, 1fr); align-items: center; gap: 16px; max-width: 420px; margin: 24px auto 0; padding: 14px; border-radius: 18px; text-align: left;
  background: linear-gradient(100deg, rgba(198, 255, 0, .14), rgba(255, 226, 122, .06)); border: 1px solid rgba(198, 255, 0, .45); animation: rv-slide .8s cubic-bezier(.2, .9, .25, 1.1) 2.4s both; }
.rv-mvp .pk { animation: rv-deal .85s cubic-bezier(.2, .9, .25, 1.15) 2.6s both; }
.rv-mvp em { display: block; font: 900 12px/1 var(--h); font-style: normal; letter-spacing: .26em; color: var(--lime); }
.rv-mvp > div > b { display: block; margin: 8px 0 4px; font: 900 clamp(20px, 5.5vw, 28px)/1.05 var(--h); text-transform: uppercase; }
.rv-mvp > div > span { color: #c2cad8; font-size: 13.5px; line-height: 1.4; }
.rv-conf { position: fixed; inset: 0; pointer-events: none; overflow: hidden; }
.rv-conf i { position: absolute; top: -20px; width: 8px; height: 14px; border-radius: 2px; background: var(--c); animation: rv-fall var(--t, 3.2s) linear var(--d, 0ms) both; }
.rv-btns { display: flex; justify-content: center; flex-wrap: wrap; gap: 10px; margin-top: 18px; animation: rv-up .5s ease-out 3s both; }
.rv-btns .md-btn { min-width: 150px; }
.rv-btns .rv-x { margin-top: 0; height: 48px; }
@keyframes rv-in { from { opacity: 0; } }
@keyframes rv-out { to { opacity: 0; } }
@keyframes rv-up { from { opacity: 0; transform: translateY(14px); } }
@keyframes rv-slam { from { opacity: 0; transform: scale(1.6); } }
@keyframes rv-pop { from { opacity: 0; transform: scale(.2); } }
@keyframes rv-deal { from { opacity: 0; transform: translateY(70px) rotateY(95deg) scale(.82); } 60% { opacity: 1; } }
@keyframes rv-rise { from { opacity: 0; transform: translateY(120px) scale(.7); } 70% { transform: translateY(-8px) scale(1.03); } }
@keyframes rv-slide { from { opacity: 0; transform: translateY(40px); } }
@keyframes rv-rays { to { transform: rotate(360deg); } }
@keyframes rv-fall { from { transform: translate3d(0, 0, 0) rotate(0); } to { transform: translate3d(var(--x, 0), 110vh, 0) rotate(var(--r, 540deg)); } }
@media (max-width: 560px) {
  .rv { padding: 14px 10px; }
  .rv-m { gap: 8px; }
  .rv-team .rv-cards { gap: 4px; }
  .rv-mvp { grid-template-columns: 104px minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
  .pk-ring, .pk-sheen, .rv-rays, .rv-conf { animation: none !important; }
  .rv *, .rv { animation-duration: .01ms !important; animation-delay: 0ms !important; }
  .rv-conf { display: none; }
}
@media print { .md-top, .md-btns, .md-foot, .md-now, .rv { display: none; } }

/* ===== gaming skin for the section panels and round cards (looks only: no markup or data change) ===== */
.md-card { position: relative; border-radius: 0; border: 1px solid rgba(0, 217, 255, .16);
  clip-path: polygon(0 0, calc(100% - 22px) 0, 100% 22px, 100% 100%, 22px 100%, 0 calc(100% - 22px));
  background: linear-gradient(135deg, rgba(0, 217, 255, .06), transparent 30%), repeating-linear-gradient(0deg, rgba(255, 255, 255, .012) 0 1px, transparent 1px 3px), var(--card); }
.md-card::after { content: ""; position: absolute; top: 0; right: 0; width: 32px; height: 32px; background: linear-gradient(225deg, var(--cyan) 0 50%, transparent 50%); opacity: .55; pointer-events: none; }
.md-card > h2 { font-size: 16px; letter-spacing: .16em; text-shadow: 0 0 18px rgba(0, 217, 255, .35); }
.md-card > h2::before { width: 8px; height: 20px; border-radius: 0; transform: skewX(-18deg); box-shadow: 0 0 12px rgba(198, 255, 0, .6); }
.md-card > h2 small { font: 700 10.5px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; color: var(--cyan); padding: 5px 9px; border: 1px solid rgba(0, 217, 255, .3); background: rgba(0, 217, 255, .06); transform: skewX(-12deg); }

.md-m { position: relative; border-radius: 0; padding: 0 0 12px; gap: 12px; overflow: hidden; border: 1px solid transparent;
  clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 16px, 100% 100%, 16px 100%, 0 calc(100% - 16px));
  background: linear-gradient(180deg, #151d2b, #0e141f) padding-box, linear-gradient(120deg, rgba(0, 217, 255, .45), rgba(255, 255, 255, .06) 45%, rgba(255, 59, 127, .45)) border-box; }
.md-m::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 3px; background: linear-gradient(180deg, var(--cyan), transparent); }
.md-m::after { content: ""; position: absolute; inset: 0 0 0 auto; width: 3px; background: linear-gradient(0deg, #FF3B7F, transparent); }
.md-m.done { background: linear-gradient(180deg, #151d2b, #0e141f) padding-box, linear-gradient(120deg, rgba(198, 255, 0, .6), rgba(255, 255, 255, .06) 50%, rgba(198, 255, 0, .35)) border-box; }
.md-m.inplay { background: radial-gradient(80% 90% at 50% 0, rgba(255, 59, 92, .14), transparent 70%), linear-gradient(180deg, #151d2b, #0e141f) padding-box, linear-gradient(120deg, #FF3B5C, rgba(255, 255, 255, .08) 50%, #FF3B5C) border-box; }
.md-m-h { padding: 0 14px 0 0; background: linear-gradient(90deg, rgba(0, 217, 255, .1), transparent 70%); border-bottom: 1px solid rgba(255, 255, 255, .06); min-height: 34px; }
.md-m-h b { align-self: stretch; display: grid; place-items: center; padding: 0 18px 0 14px; font-size: 11.5px; letter-spacing: .18em; color: #001318;
  background: linear-gradient(90deg, var(--cyan), #6ff0ff); clip-path: polygon(0 0, 100% 0, calc(100% - 12px) 100%, 0 100%); }
.md-m.done .md-m-h b { background: linear-gradient(90deg, var(--lime), #e4ff7a); color: #0a0f00; }
.md-m.inplay .md-m-h b { background: linear-gradient(90deg, #FF3B5C, #ff8fa3); color: #1a0006; }
.md-m-h > span:not(.md-sp) { font: 600 11.5px/1.2 var(--b); color: #93a0b4; }
.md-m-b { padding: 0 14px; }
.md-m-f { padding: 10px 14px 0; border-top: 1px dashed rgba(255, 255, 255, .07); font: 600 12px/1.3 var(--b); }

.md-t { position: relative; border-radius: 0; padding: 10px 8px; background: rgba(255, 255, 255, .025);
  clip-path: polygon(10px 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%, 0 10px); }
.md-t .md-nm { font: 800 12.5px/1.3 var(--h); letter-spacing: .06em; text-transform: uppercase; }
.md-t .md-avs .md-av { box-shadow: 0 0 0 2px #0e141f, 0 0 0 3.5px rgba(0, 217, 255, .55); }
.md-t.r .md-avs .md-av { box-shadow: 0 0 0 2px #0e141f, 0 0 0 3.5px rgba(255, 59, 127, .55); }
.md-t.win { border-color: transparent; background: linear-gradient(180deg, rgba(198, 255, 0, .16), rgba(198, 255, 0, .04)); box-shadow: inset 0 0 0 1px rgba(198, 255, 0, .6), inset 0 -14px 24px -14px rgba(198, 255, 0, .35); }
.md-t.win .md-nm { color: var(--lime); text-shadow: 0 0 12px rgba(198, 255, 0, .45); }
.md-t.win .md-avs .md-av { box-shadow: 0 0 0 2px #0e141f, 0 0 0 3.5px var(--lime), 0 0 14px rgba(198, 255, 0, .5); }
.md-t.win::after { content: "WIN"; position: absolute; top: 0; right: 0; padding: 3px 7px 3px 9px; font: 900 8.5px/1 var(--h); letter-spacing: .14em; color: #0a0f00; background: var(--lime);
  clip-path: polygon(6px 0, 100% 0, 100% 100%, 0 100%); }
.md-t.r.win::after { right: auto; left: 0; padding: 3px 9px 3px 7px; clip-path: polygon(0 0, 100% 0, calc(100% - 6px) 100%, 0 100%); }
.md-t.lose { opacity: .5; filter: grayscale(.7); }

.md-sc input, .md-sc.ro b { border-radius: 0; border: 1px solid rgba(0, 217, 255, .35); color: #eafcff;
  background: linear-gradient(180deg, #0a1220, #05080e); box-shadow: inset 0 0 14px rgba(0, 217, 255, .12), 0 0 0 1px rgba(0, 0, 0, .5);
  clip-path: polygon(8px 0, 100% 0, 100% calc(100% - 8px), calc(100% - 8px) 100%, 0 100%, 0 8px); font-family: var(--h); font-weight: 900; text-shadow: 0 0 10px rgba(0, 217, 255, .5); }
.md-sc input[data-s="b"], .md-sc.ro b:last-of-type { border-color: rgba(255, 59, 127, .4); box-shadow: inset 0 0 14px rgba(255, 59, 127, .12), 0 0 0 1px rgba(0, 0, 0, .5); text-shadow: 0 0 10px rgba(255, 59, 127, .5); }
.md-sc input:focus { border-color: var(--lime); box-shadow: inset 0 0 16px rgba(198, 255, 0, .25); }
.md-m.done .md-sc input, .md-m.done .md-sc.ro b { color: #fff; }
.md-sc i { font-size: 0; }
.md-sc i::after { content: "VS"; display: inline-block; padding: 3px 5px; font: 900 9px/1 var(--h); letter-spacing: .12em; color: #05080e; background: linear-gradient(90deg, var(--cyan), #FF3B7F); transform: skewX(-12deg); }

.md-edit { border-radius: 0; height: 30px; padding: 0 14px; font: 800 10.5px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; color: var(--cyan);
  border: 1px solid rgba(0, 217, 255, .45); background: rgba(0, 217, 255, .07); clip-path: polygon(8px 0, 100% 0, calc(100% - 8px) 100%, 0 100%); }
.md-edit:hover { background: rgba(0, 217, 255, .18); color: #fff; }
@media (max-width: 560px) {
  .md-card { clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 16px, 100% 100%, 16px 100%, 0 calc(100% - 16px)); }
  .md-m-b { padding: 0 10px; }
  .md-m-h { padding-right: 10px; }
  .md-m-h b { padding: 0 14px 0 10px; font-size: 10.5px; }
  .md-m-h > span:not(.md-sp) { font-size: 10.5px; text-align: right; }
  .md-m-f { padding: 10px 10px 0; }
  .md-t { padding: 12px 4px 8px; }
  .md-t .md-nm { font-size: 11px; letter-spacing: .04em; }
  .md-sc i::after { padding: 2px 3px; font-size: 7.5px; letter-spacing: .06em; }
}
"""

MD_JS = r"""
(() => {
const CFG = JSON.parse(document.getElementById('md-cfg').textContent);
const KEY = 'bx-matchday-v1', HKEY = 'bx-matchday-history-v1';
const ORDER = CFG.players.map((p) => p.n);
// guest players: new people added on Match Day who are not in the workbook yet. Kept in the day as
// S.guests = [{ n: name, r: rating 1-5 }]; they play, score and show live like everyone else, but the site's
// stats only count them once they are added to the workbook.
const squad = (s = S) => (s && s.guests && s.guests.length ? ORDER.concat(s.guests.map((g) => g.n)) : ORDER);
const guestOf = (n, s = S) => ((s && s.guests) || []).find((g) => g.n === n);
// pairing strength: the 1-5 rating from the workbook's Rating history (the last day each player played)
const BASE_RATE = Object.fromEntries(CFG.players.map((p) => [p.n, p.r]));
const RATE = (n) => BASE_RATE[n] || (guestOf(n) || {}).r || 3;   // see matchday.next_ratings
const GUEST_MAX = 20;
let addOpen = false;   // the "Add player" form is open
const app = document.getElementById('md-app');
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sum = (a) => a.reduce((x, y) => x + y, 0);
const pk = (x, y) => (x < y ? x + '|' + y : y + '|' + x);
const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
// a player with no photo yet (a guest): their initials on a coloured disc
const INI = {};
function initialsPic(n) {
  if (INI[n]) return INI[n];
  const w = String(n).trim().split(/\s+/).filter(Boolean);
  const t = ((w[0] || '?')[0] + (w.length > 1 ? w[w.length - 1][0] : (w[0] || '').slice(1, 2))).toUpperCase();
  let h = 0; for (const c of String(n)) h = (h * 31 + c.charCodeAt(0)) % 360;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl(${h},55%,34%)"/><stop offset="1" stop-color="hsl(${(h + 40) % 360},60%,18%)"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/><text x="50" y="50" dy=".36em" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-weight="800" font-size="38" fill="#fff">${esc(t)}</text></svg>`;
  return (INI[n] = 'data:image/svg+xml,' + encodeURIComponent(svg));
}
const PIC = (n) => CFG.photos[n] || initialsPic(n);
const av = (n) => `<img class="md-av" src="${PIC(n)}" alt="">`;
const avs = (t) => `<span class="md-avs">${t.map(av).join('')}</span>`;
const tname = (t) => t.join(' + ');
// holo player card: frame with a light running round it, the player's card photo, name plate
const CARDIMG = (n) => (CFG.cards && CFG.cards[n]) || PIC(n);
const pcard = (n, o = {}) => `<div class="pk ${o.cls || ''}" style="${o.d != null ? `--d:${o.d}ms` : ''}"><div class="pk-ring"></div><div class="pk-in"><img src="${CARDIMG(n)}" alt="${esc(n)}" decoding="async"><i class="pk-sheen"></i>${o.badge ? `<b class="pk-badge">${o.badge}</b>` : ''}<div class="pk-plate"><span class="pk-nm">${esc(n)}</span>${o.sub ? `<span class="pk-sub">${o.sub}</span>` : ''}</div></div></div>`;
// today's record for one player, over every finished match of the day
function dayRec(n) { let W = 0, L = 0, D = 0; for (const m of allMatches()) { if (!scored(m)) continue; const a = m.a.includes(n), b = m.b.includes(n); if (!a && !b) continue; const f = a ? m.sa : m.sb, g = a ? m.sb : m.sa; W += f > g; L += f < g; D += f - g; } return { W, L, D }; }
const recTxt = (n) => { const r = dayRec(n); return r.W + r.L ? `${r.W}–${r.L} · ${sg(r.D)}` : '0–0 today'; };
// MVP of the day: best points difference over every match of the day, then most wins, then the champions
function dayMVP() {
  const ch = champion() || [];
  return squad().filter((n) => S.avail[n] && S.avail[n].on).map((n) => ({ n, ...dayRec(n) }))
    .sort((x, y) => y.D - x.D || y.W - x.W || ch.includes(y.n) - ch.includes(x.n))[0];
}
const str = (t) => sum(t.map((n) => RATE(n)));
const evenTxt = (a, b) => { const x = str(a), y = str(b); return x === y ? `Even on ratings (${x} v ${y})` : `Ratings ${x} v ${y}: ${tname(x > y ? a : b)} slightly stronger`; };
const sg = (v, d = 0) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
const todayISO = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const ICON = {
  pdf: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>',
  shuffle: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/></svg>',
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15l13-7.5z"/></svg>',
  edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
  trophy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8"/></svg>',
};

/* ------------------------------------------------------------------ state */
const blank = () => ({ v: 1, stage: 'setup', week: CFG.next.week, dayNo: CFG.next.day, date: todayISO(), target: 21, per: 4, elims: 1, balance: true,
  avail: Object.fromEntries(ORDER.map((n) => [n, { on: true, from: 1 }])), guests: [], draft: null, qual: [], ko: null });
// keep guests (and tick them) when a fresh day starts from this one
const withGuests = (s, gs) => { s.guests = (gs || []).map((g) => ({ n: g.n, r: g.r })); for (const g of s.guests) s.avail[g.n] = s.avail[g.n] || { on: true, from: 1 }; return s; };
const load = () => { try { const s = JSON.parse(localStorage.getItem(KEY)); if (s && s.v === 1) { for (const n of ORDER) s.avail[n] = s.avail[n] || { on: false, from: 1 }; withGuests(s, Array.isArray(s.guests) ? s.guests : []);
  // a setup saved before newer days reached the site would offer a day that is already played
  if (s.stage === 'setup' && (+s.week < CFG.next.week || (+s.week === CFG.next.week && +s.dayNo < CFG.next.day))) { s.week = CFG.next.week; s.dayNo = CFG.next.day; s.date = todayISO(); s.draft = null; }
  return s; } } catch (e) { /* fresh */ } return blank(); };
// today's fixed fixture (CFG.preset, from build/today-fixture.json): on its date the organiser's setup opens with
// exactly these players, format and rounds, ready to start. Applied once per phone, and never over a day in play.
function applyPreset() {
  const p = CFG.preset;
  if (RO || !p || p.date !== todayISO() || S.stage !== 'setup' || S.preset === p.id) return;
  if (!p.players.every((n) => squad().includes(n))) return;
  for (const n of squad()) S.avail[n] = { on: p.players.includes(n), from: 1 };
  Object.assign(S, { per: p.per, elims: p.elims, balance: true, date: p.date, preset: p.id });
  if (p.week && p.day) { S.week = p.week; S.dayNo = p.day; }
  const sh = shape(), rounds = p.rounds.map((r) => ({ a: [r[0], r[1]], b: [r[2], r[3]] }));
  const tgt = Object.fromEntries(sh.ps.map((n) => [n, 0])); rounds.forEach((r) => r.a.concat(r.b).forEach((n) => { tgt[n]++; }));
  S.draft = { rounds, ev: evaluate(rounds, sh.ps, sh.from, true), tgt, ps: sh.ps, from: sh.from, base: sh.base, balance: true, preset: true };
  save();
}
const LIVE_HOST = 'https://ntfy.sh';
// ---- instant lane: free public MQTT brokers over a WebSocket (HiveMQ and EMQX). They carry exactly the same
// scrambled, signed text as ntfy.sh but have no daily cap, so the organiser's phone sends every point at once.
// ntfy.sh stays the record of the day (late joiners, the site's LIVE button, takeovers) and the fallback if
// both brokers are down. Anything on these topics without the organiser's signature is ignored.
const FAST_URLS = ['wss://broker.hivemq.com:8884/mqtt', 'wss://broker.emqx.io:8084/mqtt'];
const fastTopic = (t) => 'bxa/' + t;
// minimal MQTT 3.1.1 client: CONNECT, SUBSCRIBE (QoS 0), PUBLISH (QoS 0, retained), PINGREQ; reconnects by itself
function mqttLink(url, topic, onMsg, onState) {
  const te = new TextEncoder(), td = new TextDecoder();
  const cat = (...parts) => { const n = parts.reduce((a, x) => a + x.length, 0), o = new Uint8Array(n); let i = 0; for (const x of parts) { o.set(x, i); i += x.length; } return o; };
  const str = (v) => { const b = te.encode(v); return cat(new Uint8Array([b.length >> 8, b.length & 255]), b); };
  const vlen = (n) => { const o = []; do { let d = n % 128; n = Math.floor(n / 128); if (n) d |= 128; o.push(d); } while (n); return new Uint8Array(o); };
  const pkt = (h, body) => cat(new Uint8Array([h]), vlen(body.length), body);
  let ws = null, up = false, buf = new Uint8Array(0), ping = 0, retry = 0, stopped = false, pending = null, timer = 0;
  const set = (v) => { if (up !== v) { up = v; if (onState) onState(v); } };
  const send = (b) => { try { ws.send(b); return true; } catch (e) { return false; } };
  const pub = (text) => send(pkt(0x31, cat(str(topic), te.encode(text))));
  function drop() {
    set(false); clearInterval(ping); buf = new Uint8Array(0);
    if (stopped) return;
    clearTimeout(timer); timer = setTimeout(open, Math.min(30000, 1000 * 2 ** retry++));
  }
  function read(data) {
    buf = cat(buf, new Uint8Array(data));
    for (;;) {
      if (buf.length < 2) return;
      let n = 0, mul = 1, i = 1, d;
      do { if (i >= buf.length) return; d = buf[i++]; n += (d & 127) * mul; mul *= 128; } while (d & 128);
      if (buf.length < i + n) return;
      const h = buf[0], body = buf.subarray(i, i + n); buf = buf.slice(i + n);
      const type = h >> 4;
      if (type === 2) {   // CONNACK
        if (body[1] !== 0) { try { ws.close(); } catch (e) { /* closed */ } return; }
        retry = 0; set(true);
        clearInterval(ping); ping = setInterval(() => send(new Uint8Array([0xC0, 0])), 30000);
        if (onMsg) send(pkt(0x82, cat(new Uint8Array([0, 1]), str(topic), new Uint8Array([0]))));
        if (pending) { pub(pending); pending = null; }
      } else if (type === 3 && onMsg) {   // PUBLISH
        const tl = (body[0] << 8) | body[1], off = 2 + tl + (((h >> 1) & 3) ? 2 : 0);
        try { onMsg(td.decode(body.subarray(off))); } catch (e) { /* not ours */ }
      }
    }
  }
  function open() {
    if (stopped || (ws && ws.readyState < 2)) return;
    try { ws = new WebSocket(url, ['mqtt']); } catch (e) { drop(); return; }
    ws.binaryType = 'arraybuffer';
    ws.onopen = () => send(pkt(0x10, cat(str('MQTT'), new Uint8Array([4, 2, 0, 60]), str('bx' + Math.random().toString(36).slice(2, 12)))));
    ws.onmessage = (ev) => read(ev.data);
    ws.onclose = drop;
    ws.onerror = () => { try { ws.close(); } catch (e) { /* closed */ } };
  }
  open();
  return {
    get up() { return up; },
    publish(text) { if (up && pub(text)) return; pending = text; open(); },
    kick() { if (!up) { retry = 0; clearTimeout(timer); open(); } },
    close() { stopped = true; clearTimeout(timer); clearInterval(ping); set(false); try { ws.close(); } catch (e) { /* closed */ } },
  };
}
const QS = new URLSearchParams(location.search);
// Scoring rights. The organiser types the passcode once on a phone ("Organiser login"): it unlocks the
// scorer key, which the site carries only in locked form (CFG.live.lock, made by build/set_passcode.py),
// and the phone remembers the key until "Logout". The key signs every live update; a phone
// without it can only watch, and every phone ignores updates that are not signed with it.
// (An old-style scorer link, matchday.html#scorer=<key>, still works while its key is the current one.)
const SKEY = 'bx-md-scorer', NKEY = 'bx-md-name';
const PHONE = (() => { try { return localStorage.getItem(NKEY) || ''; } catch (e) { return ''; } })();
const SCORER = (() => {
  const m = location.hash.match(/scorer=([A-Za-z0-9_-]{40,})/);
  if (m) { try { localStorage.setItem(SKEY, m[1]); } catch (e) { /* private window: works for this visit */ } window.history.replaceState(null, '', location.pathname + location.search); window.__newScorer = true; }
  try { return localStorage.getItem(SKEY) || (m ? m[1] : ''); } catch (e) { return m ? m[1] : ''; }
})();
const WATCH = QS.has('watch') || !SCORER || !CFG.live.pub;
const LIVE_T = CFG.live.t, LIVE_K = CFG.live.k;
const RO = WATCH;
let S = RO ? Object.assign(blank(), { stage: 'wait' }) : load();
// a random id for this phone, so a scorer can tell its own updates from another phone's
const DEV = (() => { try { let d = localStorage.getItem('bx-md-dev'); if (!d) { d = Math.random().toString(36).slice(2, 10); localStorage.setItem('bx-md-dev', d); } return d; } catch (e) { return 'tmp' + Math.random().toString(36).slice(2, 8); } })();
const goLiveState = () => ({ t: CFG.live.t, k: CFG.live.k, since: Date.now() });
const save = () => { if (RO) return; if (!S.live && fol && S.stage === 'play') takeOver(); try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* private mode: keeps working for this visit */ } schedulePublish(); };
const history = () => { try { return JSON.parse(localStorage.getItem(HKEY)) || []; } catch (e) { return []; } };
const dayLabel = (s = S) => `W${s.week} Day ${s.dayNo}`;
const toast = (msg) => { document.querySelector('.md-toast')?.remove(); const t = document.createElement('div'); t.className = 'md-toast'; t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), 2600); };

/* ------------------------------------------------------------------ live sharing
   The scorer's phone sends the day, encrypted, to a free public relay (ntfy.sh) after each change.
   Other phones open the share link and get every update within a second or two. The key travels
   only in the link's #fragment, which browsers never send to any server, so the relay sees ciphertext. */
const ROSTER = CFG.roster;
const b64u = {
  enc: (u8) => { let s = ''; u8.forEach((b) => { s += String.fromCharCode(b); }); return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); },
  dec: (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0)),
};
const canLive = () => !!(window.crypto && crypto.subtle && window.isSecureContext);
const aes = (raw) => crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['encrypt', 'decrypt']);
async function seal(obj, k) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, await aes(b64u.dec(k)), new TextEncoder().encode(JSON.stringify(obj))));
  const out = new Uint8Array(12 + ct.length); out.set(iv); out.set(ct, 12); return b64u.enc(out);
}
async function unseal(str, k) {
  const u = b64u.dec(str);
  const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: u.slice(0, 12) }, await aes(b64u.dec(k)), u.slice(12));
  return JSON.parse(new TextDecoder().decode(pt));
}
// compact form: players as their place in the fixed squad list, matches as [a1, a2, b1, b2, scoreA, scoreB]
// Players outside that list (guests) follow it in order, and their names and ratings travel in 'g'.
function pack(s) {
  const extra = squad(s).filter((n) => !ROSTER.includes(n));
  const L = ROSTER.concat(extra), RI = (n) => L.indexOf(n);
  const pm = (m) => [...m.a.map(RI), ...m.b.map(RI), m.sa ?? -1, m.sb ?? -1];
  return { v: 1, ts: Date.now(), src: DEV, nm: PHONE, st: s.stage, w: s.week, d: s.dayNo, dt: s.date, t: s.target, e: s.elims,
    p: L.map((n) => (s.avail[n] && s.avail[n].on ? (s.avail[n].from || 1) : 0)), r: L.map((n) => (s.rate && s.rate[n]) || BASE_RATE[n] || (guestOf(n, s) || {}).r || 3), q: s.qual.map(pm),
    g: extra.length ? extra.map((n) => [n, (guestOf(n, s) || {}).r || BASE_RATE[n] || 3]) : undefined,
    k: s.ko ? { E: s.ko.E, s: s.ko.seeds.map(RI), dr: s.ko.direct.map(RI), pl: s.ko.pool.map(RI), j: s.ko.join, el: s.ko.elim.map(pm), f: s.ko.final ? pm(s.ko.final) : null, x: s.ko.finalStale ? 1 : 0, fg: s.ko.fGo === false ? 0 : 1, cg: s.ko.cGo === false ? 0 : 1 } : null };
}
function unpack(o) {
  const s = blank();
  Object.assign(s, { week: o.w, dayNo: o.d, date: o.dt, target: o.t, elims: o.e, stage: o.st === 'play' && o.q.length ? 'play' : 'wait' });
  const G = (Array.isArray(o.g) ? o.g : []).map(([n, r]) => ({ n: String(n).slice(0, GUEST_MAX), r: Math.max(1, Math.min(5, +r || 3)) }));
  const L = ROSTER.concat(G.map((g) => g.n)), RN = (i) => L[i];
  const um = (r) => ({ a: [RN(r[0]), RN(r[1])], b: [RN(r[2]), RN(r[3])], sa: r[4] < 0 ? null : r[4], sb: r[5] < 0 ? null : r[5] });
  s.avail = Object.fromEntries(L.map((n, i) => [n, { on: o.p[i] > 0, from: o.p[i] || 1 }]));
  // guests are the extra names that are not on this site's player list
  s.guests = G.filter((g) => !ORDER.includes(g.n));
  s.qual = o.q.map(um);
  if (o.r) s.rate = Object.fromEntries(L.map((n, i) => [n, o.r[i]]));
  if (o.k) {
    const seeds = o.k.s.map(RN);
    s.ko = { E: o.k.E, seeds, direct: o.k.dr.map(RN), pool: o.k.pl.map(RN), join: o.k.j, elim: o.k.el.map(um), final: o.k.f ? um(o.k.f) : null, finalStale: !!o.k.x, fGo: o.k.fg !== 0, cGo: o.k.cg !== 0, text: koPlan(seeds, o.k.E, true).text };
  }
  return s;
}


// The relay allows each connection about one request every 5 seconds and 200 MB a day, and phones at the
// court share one Wi-Fi address, so reads ask for the newest message only; the 12-hour history is fetched
// only when the newest one is not the scorer's (someone else wrote to the channel).
async function liveMessages(since = '12h') {
  const r = await fetch(`${LIVE_HOST}/${CFG.live.t}/json?poll=1&since=${since}`);
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((x) => x && x.event === 'message');
}
// newest update that carries a valid scorer signature (anything else on the channel is ignored)
async function latestLive() {
  let ms = await liveMessages('latest');
  if (!ms.length) return null;
  if (!(await readMsg(ms[ms.length - 1].message))) ms = await liveMessages('12h');
  for (let i = ms.length - 1; i >= 0; i--) {
    const o = await readMsg(ms[i].message);
    if (o && o.v === 1) return hidden(o) ? null : { o, time: ms[i].time, done: (ms[i].tags || []).includes('done'), off: !!o.off };
  }
  return null;
}
const clock = (ms) => new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

// ---- more than one organiser device. One device sends the live scores at a time; the others FOLLOW them
// (their copy of the day updates as scores come in). Entering a score on a following device makes it the
// sender: its new scores go on top of the latest live ones, so nothing entered on the other device is lost.
// S.synced = each match as last sent or received, so a device can tell which scores are its own new ones.
let fol = null;          // following: { es, ts, nm, take }
let tsFloor = 0;         // newest update time seen: this device's updates are always stamped after it,
const noteTs = (t) => { if (t > tsFloor) tsFloor = t; };   // so phones whose clocks differ never look older
const DAYF = ['week', 'dayNo', 'date', 'target', 'elims', 'avail', 'guests', 'qual', 'ko', 'rate'];
const dayFrom = (dst, src) => { DAYF.forEach((f) => { if (f in src) dst[f] = src[f]; }); return dst; };
function matchIds(s) {
  const o = {};
  (s.qual || []).forEach((m, i) => { o['q' + i] = m; });
  if (s.ko) { (s.ko.elim || []).forEach((m, i) => { o['e' + i] = m; }); if (s.ko.final) o.f = s.ko.final; }
  return o;
}
const scoreKey = (m) => `${m.a.join('+')}|${m.b.join('+')}|${m.sa ?? ''}-${m.sb ?? ''}`;
const snap = (s) => Object.fromEntries(Object.entries(matchIds(s)).map(([k, m]) => [k, scoreKey(m)]));
// this device's own scores not yet sent (a day saved before this was tracked: only scores the live day lacks)
function edits(s, live) {
  const L = matchIds(s);
  if (s.synced) return Object.keys(L).filter((k) => s.synced[k] !== scoreKey(L[k]));
  const R = live ? matchIds(live) : {};
  return Object.keys(L).filter((k) => (L[k].sa != null || L[k].sb != null) && R[k] && R[k].sa == null && R[k].sb == null);
}
// the live day with this device's unsent scores on top
function mergeInto(live, local) {
  const ids = edits(local, live);
  if (!ids.length) return live;
  if (!live.ko && local.ko) live.ko = JSON.parse(JSON.stringify(local.ko));
  const L = matchIds(local), R = matchIds(live);
  for (const k of ids) {
    const a = L[k], b = R[k];
    if (a && b && a.a.join() === b.a.join() && a.b.join() === b.b.join()) { b.sa = a.sa; b.sb = a.sb; }
  }
  return live;
}
const keepLocal = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* private mode */ } };
function stopFollow() {
  if (fol && fol.es) { try { fol.es.close(); } catch (e) { /* closed */ } }
  if (fol && fol.fast) fol.fast.forEach((l) => l.close());
  fol = null;
}
// a score entered here while following: this device sends from now on
function takeOver() {
  const nm = fol && fol.nm;
  stopFollow();
  S.live = Object.assign(goLiveState(), { since: tsFloor || Date.now() });
  takenMsg = ''; takenOff = false;
  toast(`This ${/Mobi|Android/i.test(navigator.userAgent) ? 'phone' : 'device'} is sending the live scores now${nm ? ` (was ${nm})` : ''}.`);
}
function follow() {
  if (RO || fol || S.live || S.stage !== 'play' || !SCORER || !canLive()) return;
  const f = fol = { es: null, ts: 0, nm: '' };
  f.take = (o) => {
    if (fol !== f || !o || o.v !== 1 || o.src === DEV || o.ts <= f.ts || hidden(o)) return;
    f.ts = o.ts; noteTs(o.ts);
    if (o.off) { stopFollow(); liveUI(); return; }
    const st = unpack(o);
    if (st.stage !== 'play' || st.week !== S.week || st.dayNo !== S.dayNo || S.live) return;
    f.nm = o.nm || '';
    // keep the cursor where it was if a score is being typed when the update comes in
    const a = document.activeElement, at = a && a.dataset && a.dataset.m ? [a.dataset.m, a.dataset.s] : null;
    const y = scrollY;
    dayFrom(S, mergeInto(st, S)); S.synced = snap(st);
    keepLocal(); render(); scrollTo(0, y);
    if (at) app.querySelector(`input[data-m="${at[0]}"][data-s="${at[1]}"]`)?.focus({ preventScroll: true });
    if (edits(S).length) save();   // scores entered here that the live day lacks: send them
  };
  latestLive().then((l) => { if (l) f.take(l.o); }).catch(() => { /* offline */ });
  const connect = () => {
    if (fol !== f) return;
    try { if (f.es) f.es.close(); } catch (e) { /* closed */ }
    f.es = new EventSource(`${LIVE_HOST}/${LIVE_T}/sse`);
    f.es.onmessage = (ev) => { try { const m = JSON.parse(ev.data); if (m.event === 'message') readMsg(m.message).then((o) => f.take(o)).catch(() => {}); } catch (e) { /* keepalive */ } };
  };
  connect();
  f.fast = FAST_URLS.map((u) => mqttLink(u, fastTopic(LIVE_T), (msg) => { readMsg(msg).then((o) => f.take(o)).catch(() => {}); }, null));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden || fol !== f) return;
    latestLive().then((l) => { if (l) f.take(l.o); }).catch(() => {});
    if (!f.es || f.es.readyState === 2) connect();
    f.fast.forEach((l) => l.kick());
  });
  liveUI();
}

// ---- scorer side: if another phone has taken over the live scores, stop sending so the two never fight
let takenMsg = '';
let takenOff = false;
async function guard(seen) {
  if (RO || !S.live || S.live.t !== CFG.live.t || !canLive()) return true;
  try {
    const l = seen || await latestLive();
    if (l) noteTs(l.o.ts);
    if (l && l.o.src && l.o.src !== DEV && l.o.ts > (S.live.since || 0)) {
      const st = l.o.off ? null : unpack(l.o);
      const same = st && st.stage === 'play' && st.week === S.week && st.dayNo === S.dayNo;
      if (same && edits(S, st).length) {
        // another device sent after this one, but this one has scores it hasn't: carry on from its latest with ours on top
        const y = scrollY;
        dayFrom(S, mergeInto(st, S)); S.synced = snap(st); S.live.since = l.o.ts;
        keepLocal(); render(); scrollTo(0, y);
        return true;
      }
      S.live = null; keepLocal(); clearTimeout(pubT); fastClose();
      takenOff = !!l.o.off;
      takenMsg = l.o.off
        ? `Live was ended for everyone${l.o.nm ? ` on ${l.o.nm}` : ' from another phone'} at ${clock(l.o.ts)}. This phone has stopped sending; its scores are still here.`
        : same ? '' : `${l.o.nm || 'Another phone'} took over the live scores at ${clock(l.o.ts)} (W${l.o.w} Day ${l.o.d}). This phone has stopped sending, so it won't overwrite them.`;
      if (same) { follow(); fol && fol.take(l.o); toast(`${l.o.nm || 'Another device'} is sending the live scores. This one follows them: enter a score here to carry on from here.`); }
      else toast(l.o.off ? 'Live was ended for everyone.' : 'Another phone is keeping the live score now.');
      liveUI();
      return false;
    }
  } catch (e) { /* offline: carry on */ }
  return true;
}
let pubT = 0, pubBusy = false, pubAgain = false, lastSent = 0, liveErr = '';
// The relay takes 250 messages a day from one phone (checked: ntfy.sh/v1/account, basis "ip"). So:
//  - urgent updates go out within a second: a finished result, a stage change, and the big moments of a
//    game in play (first point, the interval at 11, game point);
//  - other points share what is left of today's allowance: the gap is today's remaining play time divided by
//    the messages left after keeping room for every remaining result and moment (between 10 and 45 seconds);
//  - once DAY_SOFT messages have gone, only finished results are sent.
// Every point also goes out at once on the instant lane (FAST_URLS), which has no daily cap.
const LIVE_GAP_MIN = 10000, LIVE_GAP_MAX = 45000, DAY_SOFT = 230, MATCH_MS = 11 * 60000;
let sentRes = '', sentMom = '';
const resultSig = () => S.stage + '|' + order().filter(([, m]) => final_(m)).map(([id, m]) => id + ':' + m.sa + '-' + m.sb).join(',');
// moments reached by each game in play: 1 first point, 2 the interval (11 in a game to 21), 3 game point
const momentSig = () => order().filter(([, m]) => inPlay(m)).map(([id, m]) => {
  const hi = Math.max(m.sa ?? 0, m.sb ?? 0);
  return id + ':' + (1 + (hi >= Math.ceil(S.target / 2) ? 1 : 0) + (hi >= S.target - 1 ? 1 : 0));
}).join(',');
function liveGap() {
  const left = order().filter(([, m]) => !final_(m)).length + (S.stage === 'play' && !S.ko ? 2 : 0);
  const spare = DAY_SOFT - sentToday() - left * 4 - 6;   // keep room for each remaining result and its moments
  if (spare <= 0) return Infinity;
  return Math.min(LIVE_GAP_MAX, Math.max(LIVE_GAP_MIN, Math.max(1, left) * MATCH_MS / spare));
}
// every update from this device is stamped after anything seen, so phones whose clocks differ never look older
const stamp = (o) => { o.ts = Math.max(o.ts, tsFloor + 1, ((S.live && S.live.since) || 0) + 1); noteTs(o.ts); return o; };
const sentToday = () => { try { const o = JSON.parse(localStorage.getItem('bx-md-sent')); return o && o.d === todayISO() ? o.n : 0; } catch (e) { return 0; } };
const countSent = () => { try { localStorage.setItem('bx-md-sent', JSON.stringify({ d: todayISO(), n: sentToday() + 1 })); } catch (e) { /* private mode */ } };
const midGame = () => S.stage === 'play' && allMatches().some((m) => started(m) && !final_(m));
// instant lane, organiser side: every change goes out at once. The links also listen, so if another
// organiser device starts sending, this one hears it within a second and steps back (see guard).
let fastPub = null, fastPubT = '', fastT = 0;
const fastUp = () => !!(fastPub && fastPub.some((l) => l.up));
function fastLinks(t) {
  if (fastPub && fastPubT === t) return fastPub;
  if (fastPub) fastPub.forEach((l) => l.close());
  fastPubT = t;
  const heard = (msg) => readMsg(msg).then((o) => {
    if (!o || o.v !== 1 || !o.src || o.src === DEV || hidden(o) || !S.live || S.live.t !== t || o.ts <= (S.live.since || 0)) return;
    guard({ o }).then((ok) => { if (ok && S.live) schedulePublish(300); });
  }).catch(() => { /* not ours */ });
  return (fastPub = FAST_URLS.map((u) => mqttLink(u, fastTopic(t), heard, () => liveUI())));
}
function fastClose() { clearTimeout(fastT); if (fastPub) fastPub.forEach((l) => l.close()); fastPub = null; fastPubT = ''; }
function fastSend(body, t) { if (canLive()) fastLinks(t).forEach((l) => l.publish(body)); }
function scheduleFast() {
  clearTimeout(fastT);
  fastT = setTimeout(async () => {
    if (RO || !S.live || !canLive() || !SCORER) return;
    try { fastSend(await signed(await seal(stamp(pack(S)), CFG.live.k)), S.live.t); } catch (e) { /* the ntfy update still goes */ }
  }, 150);
}
function schedulePublish(delay = 900) {
  if (RO) return;
  if (!S.live) { fastClose(); return; }
  scheduleFast();
  clearTimeout(pubT);
  const result = resultSig() !== sentRes, moment = momentSig() !== sentMom && sentToday() < DAY_SOFT;
  if (result || moment) delay = Math.min(delay, 500);
  else if (midGame()) {
    const gap = sentToday() >= DAY_SOFT ? Infinity : liveGap();
    if (!isFinite(gap)) { liveUI(); return; }
    delay = Math.max(delay, lastSent + gap - Date.now());
  }
  pubT = setTimeout(publish, delay); liveUI();
}
async function publish() {
  if (RO || !S.live) return;
  if (pubBusy) { pubAgain = true; return; }
  pubBusy = true;
  if (S.live.t === CFG.live.t && !(await guard())) { pubBusy = false; return; }
  try {
    const o = stamp(pack(S)), sent = snap(S), res = resultSig(), mom = momentSig();
    const body = await signed(await seal(o, CFG.live.k));
    // the tag is the one thing the site's LIVE button can read without the key: playing, or finished
    const r = await fetch(`${LIVE_HOST}/${S.live.t}?tags=${champion() ? 'done' : 'playing'}`, { method: 'POST', body });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    lastSent = Date.now(); liveErr = ''; countSent(); sentRes = res; sentMom = mom;
    S.synced = sent; keepLocal();
  } catch (e) {
    liveErr = 'The last update did not go out (no connection?). Trying again…';
    clearTimeout(pubT); pubT = setTimeout(publish, 8000);
  } finally {
    pubBusy = false; liveUI();
    if (pubAgain) { pubAgain = false; schedulePublish(300); }
  }
}
// tell every watcher the live day is over (signed like any update, tagged 'off' for the Arena button)
async function publishOff() {
  if (RO || !S.live || !canLive()) return true;
  return endLive(S.live.t);
}
async function endLive(topic = CFG.live.t) {
  if (!SCORER || !canLive()) return false;
  clearTimeout(pubT);
  try {
    const ts = Math.max(Date.now(), tsFloor + 1); noteTs(ts);
    const body = await signed(await seal({ v: 1, ts, src: DEV, nm: PHONE, off: 1 }, CFG.live.k));
    clearTimeout(fastT); fastSend(body, topic);   // watchers see ENDED at once; the retained copy tells late joiners too
    const r = await fetch(`${LIVE_HOST}/${topic}?tags=off`, { method: 'POST', body });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    countSent(); return true;
  } catch (e) { toast('Could not reach the relay to end live for everyone (no connection?). Try End live again.'); return false; }
}
const liveURL = () => `${location.origin}${location.pathname}?watch=1`;
async function shareLive(copyOnly) {
  if (!S.live) return;
  const url = liveURL();
  if (!copyOnly && navigator.share) {
    try { await navigator.share({ title: 'Badminton Arena · live scores', text: `Live schedule and scores, ${dayLabel()}`, url }); return; } catch (e) { if (e && e.name === 'AbortError') return; }
  }
  try { await navigator.clipboard.writeText(url); toast('Link copied: paste it in the group chat.'); } catch (e) { window.prompt('Copy this link and send it to the group', url); }
}
async function goLive() {
  if (!canLive()) { toast('Live scores work when the site is opened from its web address (https), not from a file.'); return; }
  S.live = goLiveState(); takenMsg = ''; takenOff = false;
  save(); liveUI(); await publish();
}
function liveUI() {
  const box = document.getElementById('md-live'); if (!box || RO) return;
  const when = lastSent ? new Date(lastSent).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '';
  box.innerHTML = !S.live && fol
    ? `<section class="md-card md-lc"><h2>Live for everyone</h2><div class="md-liveline"><span class="md-dot"></span><b>FOLLOWING</b><span>Scores entered on <b style="color:inherit;letter-spacing:0;font:inherit;font-weight:700">${esc(fol.nm || 'the other device')}</b> show here as they come in. Enter a score here and this ${/Mobi|Android/i.test(navigator.userAgent) ? 'phone' : 'device'} sends the live scores from then on.</span></div></section>`
    : !S.live
    ? (takenMsg
      ? `<section class="md-card md-lc"><h2>Live for everyone</h2><div class="md-err" style="margin-top:0">${esc(takenMsg)}</div>
         <p class="md-note">${takenOff ? 'To show this day again, go live: everyone sees this phone\'s scores.' : 'If that was a mistake, take it back: this phone\'s scores become the live ones again.'}</p>
         <div class="md-btns"><button type="button" class="md-btn go" data-act="golive"><span class="md-dot"></span> ${takenOff ? 'Go live again' : 'Take it back'}</button></div></section>`
      : `<section class="md-card md-lc"><h2>Live for everyone</h2><p class="md-note" style="margin-top:0">PDF only: this day's scores stay on this phone. Download the PDF when it ends. To let everyone follow it on the site instead, go live.</p>
       <div class="md-btns"><button type="button" class="md-btn go" data-act="golive"><span class="md-dot"></span> Go live</button></div></section>`)
    : `<section class="md-card md-lc on"><h2>Live for everyone <small>${liveErr ? '' : when ? 'last update ' + when : 'connecting…'}</small></h2>
       <div class="md-liveline"><span class="md-dot"></span><b>LIVE</b><span>On the site now: anyone who taps <b style="color:inherit;letter-spacing:0;font:inherit;font-weight:700">LIVE</b> sees this day, updating as you enter scores.</span></div>
       ${liveErr ? `<div class="md-err">${esc(liveErr)}</div>` : ''}
       <p class="md-note">${fastUp() ? '<b style="color:var(--lime)">Instant:</b> every point reaches watchers within a second or two.'
         : 'Instant relay connecting… until it is up, watchers get ' + (sentToday() >= DAY_SOFT ? 'each finished result (today\'s backup allowance is nearly used up).'
           : (midGame() ? `points about every ${Math.round(Math.min(LIVE_GAP_MAX, liveGap()) / 1000)} seconds and ` : '') + 'every finished result at once.')}</p>
       <div class="md-btns"><button type="button" class="md-btn" data-act="share">Share watch link</button><button type="button" class="md-btn" data-act="rename">Phone name</button><button type="button" class="md-btn warn" data-act="stoplive">End live</button></div>
       <p class="md-note">Watchers see the scores as entered on <b>${esc(PHONE || 'this phone')}</b>. Updates go in scrambled, signed form through free relays: ntfy.sh (kept 12 hours) and, for instant points, the public HiveMQ and EMQX brokers.</p></section>`;
}

// ---- viewer side
let lastTs = 0, seenAt = 0, liveState = 'connecting', scorerName = '', endedAt = 0, fastSub = [];
const liveOK = () => liveState === 'live' || fastSub.some((l) => l.up);
function badge() {
  const b = document.querySelector('.md-live'); if (!b) return;
  b.hidden = false;
  const ago = lastTs ? Math.max(0, Math.round((Date.now() - lastTs) / 1000)) : null;
  // the badge says what is happening: LIVE only while a day is being played
  const playing = S.stage === 'play' && !endedAt;
  const label = !liveOK() ? 'OFFLINE' : endedAt ? 'ENDED' : playing ? 'LIVE' : lastTs ? 'SETTING UP' : 'NO GAME';
  b.querySelector('b').textContent = label;
  b.querySelector('small').textContent = !liveOK() ? 'reconnecting…'
    : endedAt ? `at ${clock(endedAt)}`
    : !playing ? (lastTs ? 'starting soon' : 'waiting')
    : ago < 5 ? 'just now' : ago < 60 ? `${ago}s ago` : ago < 5400 ? `${Math.round(ago / 60)}m ago` : `${Math.round(ago / 3600)}h ago`;
  b.classList.toggle('off', !liveOK() || (playing && ago != null && ago > 1800));
  b.classList.toggle('idle', liveOK() && !playing);
  b.setAttribute('aria-label', label === 'LIVE' ? 'Live now' : label.toLowerCase());
}

// live_channel.json "hide_before": days sent before it were cleared from the site and are not shown again
const hidden = (o) => !!(CFG.live.hide_before && o.ts < CFG.live.hide_before);
async function applyObj(o) {
  if (!o || o.v !== 1 || o.ts <= lastTs || hidden(o)) return;   // the same update can arrive on both lanes
  if (o.off) { lastTs = o.ts; seenAt = Date.now(); endedAt = o.ts; scorerName = o.nm || ''; S = Object.assign(blank(), { stage: 'wait' }); render(); badge(); return; }
  endedAt = 0;
  const first = !lastTs; lastTs = o.ts; seenAt = Date.now();
  const before = first || S.stage !== 'play' ? null : doneIds();
  const y = scrollY; scorerName = o.nm || '';
  S = unpack(o); render(); scrollTo(0, y); badge();
  if (!before || S.stage !== 'play') return;
  // results that came in with this update: light the card and say who won
  const fresh = order().filter(([id, m]) => final_(m) && !before.has(id + ':' + m.sa + '-' + m.sb));
  fresh.forEach(([id]) => app.querySelector(`[data-card="${id}"]`)?.classList.add('flash'));
  const last = fresh[fresh.length - 1];
  if (last) { const m = last[1], w = winner(m); toast(champion() ? `${tname(w)} are the champions!` : `${last[2]}: ${tname(w)} win ${Math.max(m.sa, m.sb)}-${Math.min(m.sa, m.sb)}`); }
}
const doneIds = () => new Set(order().filter(([, m]) => final_(m)).map(([id, m]) => id + ':' + m.sa + '-' + m.sb));
async function applyMsg(msg) {
  try { await applyObj(await readMsg(msg)); } catch (e) { /* not signed by the scorer, or not ours */ }
}
async function pollLatest() {
  try { const l = await latestLive(); if (l) { await applyObj(l.o); return true; } } catch (e) { /* offline */ }
  return false;
}
// ---- signatures (ECDSA P-256): the site holds only the public half
const ECDSA = { name: 'ECDSA', namedCurve: 'P-256' }, SIG = { name: 'ECDSA', hash: 'SHA-256' };
let pubP = null, privP = null;
const pubKey = () => (pubP = pubP || crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CFG.live.pub.x, y: CFG.live.pub.y, ext: true }, ECDSA, false, ['verify']));
const privKey = () => (privP = privP || crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CFG.live.pub.x, y: CFG.live.pub.y, d: SCORER, ext: true }, ECDSA, false, ['sign']));
async function signed(body) {
  const sig = new Uint8Array(await crypto.subtle.sign(SIG, await privKey(), new TextEncoder().encode(body)));
  return body + '.' + b64u.enc(sig);
}
async function readMsg(msg) {
  const i = String(msg).lastIndexOf('.'); if (i < 1) return null;
  const body = msg.slice(0, i);
  let ok = false;
  try { ok = await crypto.subtle.verify(SIG, await pubKey(), b64u.dec(msg.slice(i + 1)), new TextEncoder().encode(body)); } catch (e) { ok = false; }
  return ok ? unseal(body, CFG.live.k) : null;
}
async function scorerKeyWorks() {
  try { const t = new TextEncoder().encode('scorer-check'); const sg = await crypto.subtle.sign(SIG, await privKey(), t); return await crypto.subtle.verify(SIG, await pubKey(), sg, t); } catch (e) { return false; }
}
function watch() {
  if (!canLive()) { app.innerHTML = '<section class="md-card"><h2>Live scores</h2><p class="md-note">Open this link in an up-to-date browser, from the site\'s https address.</p></section>'; return; }
  pollLatest().then((got) => { if (!got && S.stage === 'wait') render(); });
  let es = null;
  const connect = () => {
    try { if (es) es.close(); } catch (e) { /* closed */ }
    es = new EventSource(`${LIVE_HOST}/${LIVE_T}/sse`);
    es.onopen = () => { const back = liveState === 'down'; liveState = 'live'; badge(); if (back) pollLatest(); };
    es.onmessage = (ev) => { try { const m = JSON.parse(ev.data); if (m.event === 'message') applyMsg(m.message); } catch (e) { /* keepalive */ } };
    es.onerror = () => { liveState = 'down'; badge(); };
  };
  connect();
  fastSub = FAST_URLS.map((u) => mqttLink(u, fastTopic(LIVE_T), (msg) => applyMsg(msg), () => badge()));
  setInterval(badge, 5000);
  // the live connection brings every update; while it is down, catch up every 20 s (and straight away when the phone wakes the page)
  setInterval(() => { if (liveState !== 'live' && !document.hidden) pollLatest(); }, 20000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { pollLatest(); if (!es || es.readyState === 2) connect(); fastSub.forEach((l) => l.kick()); } });
}
// organiser login: the passcode unlocks the scorer key on this phone (wrong passcode: nothing unlocks)
const loginBtn = () => (CFG.live.lock && !SCORER ? '<button type="button" class="md-btn" data-act="login">Organiser login</button>' : '');
// watchers' pages: the organiser's way in, at the top of the page
const topLogin = () => (CFG.live.lock && !SCORER ? '<div class="md-btns md-toplogin"><button type="button" class="md-btn cy" data-act="login">Organiser login</button></div>' : '');
async function unlockKey(pass) {
  const L = CFG.live.lock;
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pass), 'PBKDF2', false, ['deriveKey']);
  const k = await crypto.subtle.deriveKey({ name: 'PBKDF2', salt: b64u.dec(L.salt), iterations: L.iter, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
  try { return new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64u.dec(L.iv) }, k, b64u.dec(L.ct))); } catch (e) { return ''; }
}
function showLogin() {
  const box = document.getElementById('md-login'); if (!box) return;
  box.innerHTML = `<section class="md-card"><h2>Organiser login</h2>
    <form class="md-login" data-login>
      <label class="md-f"><span>Passcode</span><input class="md-in" type="password" name="pw" autocomplete="current-password" required></label>
      <label class="md-f"><span>Name for this phone</span><input class="md-in" name="nm" maxlength="24" required placeholder="e.g. Anto's phone" value="${esc(PHONE)}"></label>
      <p class="md-note" style="margin:0">Watchers see this name next to the scores. This phone stays logged in until you log out.</p>
      <div class="md-err" hidden></div>
      <div class="md-btns" style="margin-top:4px"><button type="submit" class="md-btn go">Unlock scoring</button></div></form></section>`;
  app.querySelectorAll('[data-act="login"]').forEach((x) => { x.style.display = 'none'; });
  box.querySelector('input[name="pw"]').focus(); box.scrollIntoView({ behavior: 'smooth', block: 'center' });
}
app.addEventListener('submit', async (e) => {
  const f = e.target.closest('[data-login]'); if (!f) return;
  e.preventDefault();
  const btn = f.querySelector('button[type="submit"]'), err = f.querySelector('.md-err');
  if (!canLive()) { err.hidden = false; err.textContent = 'Open Match Day from the site\'s web address (https) to log in.'; return; }
  btn.disabled = true; btn.textContent = 'Checking…'; err.hidden = true;
  const d = await unlockKey(f.pw.value);
  let ok = false;
  if (d) { try { const t = new TextEncoder().encode('login-check'); const pk = await crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CFG.live.pub.x, y: CFG.live.pub.y, d, ext: true }, ECDSA, false, ['sign']); ok = await crypto.subtle.verify(SIG, await pubKey(), await crypto.subtle.sign(SIG, pk, t), t); } catch (x) { ok = false; } }
  if (!ok) { btn.disabled = false; btn.textContent = 'Unlock scoring'; err.hidden = false; err.textContent = 'That passcode is not right.'; f.pw.select(); return; }
  try { localStorage.setItem(SKEY, d); localStorage.setItem(NKEY, f.nm.value.trim().slice(0, 24)); } catch (x) { err.hidden = false; err.textContent = 'This browser cannot save (private mode?). Use a normal window.'; btn.disabled = false; btn.textContent = 'Unlock scoring'; return; }
  // a day already live from another device (made on the laptop, say): open it here, ready for scores
  btn.textContent = 'Opening the live day…';
  const l = await liveElsewhere();
  if (l) { try { adoptLive(l.o); } catch (x) { /* could not save: open this phone's own day */ } }
  window.location.href = 'matchday.html';
});

function renderWait() {
  app.innerHTML = `<section class="md-hero"><div class="md-kick">Live scores</div><h1>Match <span>Day</span></h1>
    <p>${endedAt ? `The live day was ended at ${clock(endedAt)}${scorerName ? ` on ${esc(scorerName)}` : ''}. The next one appears here by itself when the organiser starts it.` : lastTs ? 'The scorer is setting up the day. The schedule appears here as soon as it starts.' : 'No match day is live right now. When the scorer starts one, it appears here by itself: no need to refresh.'}</p>${topLogin()}</section>
    <div id="md-login"></div>
    <section class="md-card"><div class="md-liveline"><span class="md-dot"></span><b>WATCHING</b><span>${endedAt ? 'Nothing is live now. This page wakes up by itself for the next day.' : 'Connected and waiting for the scorer.'}</span></div>
    <div class="md-btns"><a class="md-btn" href="index.html">Back to the Arena</a>${SCORER ? '<a class="md-btn" href="matchday.html">Open scoring</a>' : ''}</div>
    ${SCORER ? '' : '<p class="md-note">Only the organiser can schedule a day and keep score. Everyone else watches here.</p>'}</section>`;
}

/* ------------------------------------------------------------------ rules */
// rally scoring to the target (21): win by two from deuce, capped at target + 9 (30)
const scoreProblem = (a, b, T) => {
  if (a == null || b == null) return null;
  if (a === b) return 'The scores are level: a game needs a winner.';
  const hi = Math.max(a, b), lo = Math.min(a, b), cap = T + 9;
  if (hi < T) return `Nobody has reached ${T} yet.`;
  if (hi === T) return lo <= T - 2 ? null : `${hi}-${lo}: past ${T - 1}-all a game needs a two-point lead.`;
  if (hi < cap) return hi - lo === 2 ? null : `${hi}-${lo}: past ${T} a game ends on a two-point lead.`;
  if (hi === cap) return lo >= cap - 2 ? null : `${hi}-${lo} is not a possible finish.`;
  return `${hi} is past the ${cap}-point cap.`;
};
// finished: both scores in, someone reached the target, and the game is not still going (21-20 is not over)
const scored = (m) => !!m && m.sa != null && m.sb != null && m.sa !== m.sb && Math.max(m.sa, m.sb) >= S.target && !inPlay(m);
const started = (m) => !!m && (m.sa != null || m.sb != null);
// in play: started and nobody has won yet (below the target, or within a point past 20-all: 21-20 is not over).
// An irregular score typed on purpose (23-20) counts as finished, with its warning on the card.
const inPlay = (m) => { if (!started(m)) return false; const x = m.sa ?? 0, y = m.sb ?? 0, hi = Math.max(x, y); return hi < S.target || (Math.abs(x - y) < 2 && hi < S.target + 9); };
const final_ = scored;
const winner = (m) => (scored(m) ? (m.sa > m.sb ? m.a : m.b) : null);

// qualifier table: points difference, then points scored, then wins, then season ranking (as in the workbook)
function table(ms, players) {
  const t = Object.fromEntries(players.map((n) => [n, { n, P: 0, W: 0, F: 0, A: 0 }]));
  for (const m of ms) {
    if (!scored(m)) continue;
    for (const [side, f, a] of [[m.a, m.sa, m.sb], [m.b, m.sb, m.sa]]) for (const n of side) { const r = t[n]; if (!r) continue; r.P++; r.W += f > a; r.F += f; r.A += a; }
  }
  return Object.values(t).map((r) => ({ ...r, D: r.F - r.A }))
    .sort((x, y) => y.D - x.D || y.F - x.F || y.W - x.W || squad().indexOf(x.n) - squad().indexOf(y.n));
}

/* ------------------------------------------------------------------ scheduling */
function shape(s = S) {
  const ps = squad(s).filter((n) => s.avail[n].on);
  const from = Object.fromEntries(ps.map((n) => [n, Math.max(1, s.avail[n].from || 1)]));
  if (ps.length < 4) return { ps, err: 'Pick at least four players.' };
  let R = Math.ceil(ps.length * s.per / 4);
  for (let k = 0; k < 6; k++) {
    const tot = sum(ps.map((n) => Math.min(s.per, Math.max(0, R - from[n] + 1))));
    const R2 = Math.max(1, Math.ceil(tot / 4));
    if (R2 === R) break; R = R2;
  }
  // no partner pair twice in the qualifier: every round uses two pairs and n players make only n(n-1)/2,
  // so the day stops at that many rounds and the matches are shared out (some play one more than others)
  const pairs = ps.length * (ps.length - 1) / 2, Rmax = Math.floor(pairs / 2);
  const capped = R > Rmax;
  if (capped) R = Rmax;
  const per = capped ? Math.floor(4 * R / ps.length) : s.per;
  const cap = Object.fromEntries(ps.map((n) => [n, Math.max(0, R - from[n] + 1)]));
  const base = Object.fromEntries(ps.map((n) => [n, Math.min(per, cap[n])]));
  const extra = 4 * R - sum(Object.values(base));
  const roomy = ps.filter((n) => base[n] < cap[n]).length;
  let err = null;
  for (let r = 1; r <= R && !err; r++) { const k = ps.filter((n) => from[n] <= r).length; if (k < 4) err = `Only ${k} players are there in round ${r}: move a late start earlier.`; }
  if (!err && extra > roomy) err = 'The late starts leave too few matches to share out: move a late start earlier or lower the matches each.';
  return { ps, from, R, cap, base, extra, err, per, capped, pairs };
}

function evaluate(rounds, ps, from, balance) {
  const part = new Map(), opp = new Map();
  let gaps = 0, worst = 0, run3 = 0, longRest = 0, maxRun = 0, runPen = 0, restPen = 0, b2b = 0, b2bTop = 0, same4 = 0, sameNext = 0;
  const quad = new Map(); let prevQ = '';
  for (const r of rounds) {
    const q = [...r.a, ...r.b].sort().join('|');
    if (quad.has(q)) same4++; if (q === prevQ) sameNext++; quad.set(q, 1); prevQ = q;
    part.set(pk(...r.a), (part.get(pk(...r.a)) || 0) + 1); part.set(pk(...r.b), (part.get(pk(...r.b)) || 0) + 1);
    for (const x of r.a) for (const y of r.b) opp.set(pk(x, y), (opp.get(pk(x, y)) || 0) + 1);
    const g = Math.abs(str(r.a) - str(r.b)); gaps += g; worst = Math.max(worst, g);
  }
  for (const n of ps) {
    let run = 0, rest = 0, played = 0;
    const total = rounds.filter((r) => r.a.includes(n) || r.b.includes(n)).length;
    let wait = 0, mine = 0;
    rounds.forEach((r, i) => {
      if (i + 1 < from[n]) return;
      if (r.a.includes(n) || r.b.includes(n)) { run++; played++; maxRun = Math.max(maxRun, run); if (run >= 2) mine++; if (run >= 3) { run3++; runPen += run - 2; } rest = 0; }
      else {
        run = 0;
        if (played > 0 && played < total) { rest++; if (rest >= 2) { longRest++; restPen += rest - 1; } }
        else if (!played) { wait++; if (wait >= 2) restPen += wait - 1; }   // a long wait before the first match counts too
      }
    });
    b2b += mine; b2bTop = Math.max(b2bTop, mine);
  }
  let rep = 0; part.forEach((c) => { rep += Math.max(0, c - 1); });
  let oppOver = 0; opp.forEach((c) => { oppOver += Math.max(0, c - 2); });
  // longer runs and longer waits cost more and more: one six-in-a-row is far worse than two threes
  // back-to-back matches: a rest after every match is the aim, so each one costs, and nobody should get many
  const cost = 1000 * rep + 400 * sameNext + 200 * runPen + 45 * b2b + 25 * b2bTop + 40 * same4 + 14 * restPen + 12 * oppOver + (balance ? 3 * gaps + 6 * worst : 0);
  return { cost, rep, run3, maxRun, longRest, oppOver, runPen, restPen, b2b, b2bTop, same4, meanGap: rounds.length ? gaps / rounds.length : 0, worst };
}

function attempt(ps, R, from, tgt, balance) {
  const left = { ...tgt }, run = {}, rest = {}, part = new Map(), opp = new Map();
  ps.forEach((n) => { run[n] = 0; rest[n] = 0; });
  const rounds = [];
  for (let r = 1; r <= R; r++) {
    const here = ps.filter((n) => from[n] <= r && left[n] > 0);
    if (here.length < 4) return null;
    const togo = R - r + 1;
    const four = here.map((n) => {
      const must = left[n] >= togo ? 1000 : 0;
      const tired = run[n] >= 2 ? -7 : run[n] === 1 ? -3 : 0;
      return [n, must + 4 * left[n] / togo + tired + 0.9 * rest[n] + Math.random() * 1.3];
    }).sort((x, y) => y[1] - x[1]).slice(0, 4).map((x) => x[0]);
    const [p, q, u, v] = four;
    let best = null, bc = Infinity;
    for (const [a, b] of [[[p, q], [u, v]], [[p, u], [q, v]], [[p, v], [q, u]]]) {
      let c = 70 * ((part.get(pk(...a)) || 0) + (part.get(pk(...b)) || 0));
      for (const x of a) for (const y of b) { const o = opp.get(pk(x, y)) || 0; c += o >= 2 ? 12 * (o - 1) : o; }
      if (balance) c += 3.5 * Math.abs(str(a) - str(b));
      c += Math.random() * 0.6;
      if (c < bc) { bc = c; best = Math.random() < 0.5 ? [a, b] : [b, a]; }
    }
    const [a, b] = best;
    rounds.push({ a, b });
    part.set(pk(...a), (part.get(pk(...a)) || 0) + 1); part.set(pk(...b), (part.get(pk(...b)) || 0) + 1);
    for (const x of a) for (const y of b) opp.set(pk(x, y), (opp.get(pk(x, y)) || 0) + 1);
    for (const n of ps) {
      if (from[n] > r) continue;
      if (four.includes(n)) { left[n]--; run[n]++; rest[n] = 0; } else { run[n] = 0; rest[n]++; }
    }
  }
  if (ps.some((n) => left[n] !== 0)) return null;
  return rounds;
}

function search(ps, R, from, base, cap, extra, balance, ms = 380) {
  let best = null;
  const t0 = performance.now();
  for (let it = 0; it < 20000 && (it < 400 || performance.now() - t0 < ms); it++) {
    const tgt = { ...base };
    shuffle(ps.filter((n) => base[n] < cap[n])).slice(0, extra).forEach((n) => { tgt[n]++; });
    const rounds = attempt(ps, R, from, tgt, balance);
    if (!rounds) continue;
    const ev = evaluate(rounds, ps, from, balance);
    if (!best || ev.cost < best.ev.cost) best = { rounds, ev, tgt };
  }
  return best;
}

// Exact draw, used for the day's schedule. Priorities, in order:
//   1. no partner pair twice (a pair repeats only when there are too few pairs for the matches asked for),
//   2. teams as even as the ratings allow: the smallest widest gap, then the smallest total gap,
//   3. then rests: nobody three in a row if it can be helped, rests spread out (scored by evaluate()).
// It lists every possible match, picks sets of matches that meet the counts by backtracking (closest
// matches first, ties in random order so each draw differs), then puts each set into round order.
function orderRounds(set, ps, R, from) {
  const left = set.slice(), rounds = [], run = {}, rest = {}, rem = {};
  ps.forEach((n) => { run[n] = 0; rest[n] = 0; rem[n] = 0; });
  set.forEach((m) => m.a.concat(m.b).forEach((n) => { rem[n]++; }));
  for (let r = 1; r <= R; r++) {
    const togo = R - r + 1;
    let bi = -1, bs = -Infinity;
    left.forEach((m, i) => {
      const four = m.a.concat(m.b);
      if (four.some((n) => from[n] > r)) return;
      let sc = Math.random() * 1.5;
      for (const n of four) sc += (run[n] >= 2 ? -8 : run[n] === 1 ? -0.8 : 0) + 0.9 * rest[n] + 4 * rem[n] / togo;
      // anyone who must play every round left has to be in this one
      for (const n of ps) if (from[n] <= r && rem[n] >= togo && !four.includes(n)) sc -= 1000;
      if (sc > bs) { bs = sc; bi = i; }
    });
    if (bi < 0) return null;
    const m = left.splice(bi, 1)[0], four = m.a.concat(m.b);
    rounds.push(Math.random() < 0.5 ? { a: m.a, b: m.b } : { a: m.b, b: m.a });
    for (const n of ps) {
      if (from[n] > r) continue;
      if (four.includes(n)) { run[n]++; rest[n] = 0; rem[n]--; } else { run[n] = 0; rest[n]++; }
    }
  }
  return rounds;
}

// Rests: swap rounds while it spreads them better (nobody three in a row, no long waits mid-day), keeping late starts valid.
function polish(rounds, ps, from, balance) {
  const valid = (t) => t.every((r, i) => r.a.concat(r.b).every((n) => from[n] <= i + 1));
  let cur = rounds.slice(), ev = evaluate(cur, ps, from, balance), better = true;
  const tryIt = (t) => { if (!valid(t)) return; const e = evaluate(t, ps, from, balance); if (e.cost < ev.cost) { cur = t; ev = e; better = true; } };
  for (let pass = 0; better && pass < 8; pass++) {
    better = false;
    for (let i = 0; i < cur.length; i++) for (let j = 0; j < cur.length; j++) {
      if (i === j) continue;
      if (i < j) { const t = cur.slice(); [t[i], t[j]] = [t[j], t[i]]; tryIt(t); }   // swap two rounds
      const t = cur.slice(); t.splice(j, 0, t.splice(i, 1)[0]); tryIt(t);            // move one round
    }
  }
  return { rounds: cur, ev };
}

function exactDraw(ps, R, from, base, cap, balance, ms = 1200) {
  const t0 = performance.now();
  // exactly the matches asked for; one more only for the few the court total forces (players x matches not a multiple of 4)
  const extra = 4 * R - sum(ps.map((n) => base[n]));
  const up = Object.fromEntries(ps.map((n) => [n, extra > 0 && base[n] < cap[n] ? base[n] + 1 : base[n]]));
  const pairs = [];
  for (let i = 0; i < ps.length; i++) for (let j = i + 1; j < ps.length; j++) pairs.push([ps[i], ps[j]]);
  const all = [];
  for (let i = 0; i < pairs.length; i++) for (let j = i + 1; j < pairs.length; j++) {
    const a = pairs[i], b = pairs[j];
    if (a.some((x) => b.includes(x))) continue;
    all.push({ a, b, g: Math.abs(str(a) - str(b)), ka: pk(...a), kb: pk(...b) });
  }
  const gaps = balance ? [...new Set(all.map((m) => m.g))].sort((x, y) => x - y) : [Infinity];
  const LIMIT = 30000, npairs = pairs.length;
  // repeats allowed: none, unless there are fewer different pairs than the matches need; then as few as possible
  const minRep = Math.max(0, 2 * R - npairs);
  let held = null, wider = 0;
  // the fewest back-to-backs one court allows: two rounds of four from k players share at least 8 - k of them
  let lowB2b = 0;
  for (let r = 2; r <= R; r++) lowB2b += Math.max(0, 8 - ps.filter((n) => from[n] <= r).length);
  const rested = (ev) => !ev.runPen && !ev.restPen && (lowB2b === 0 || ev.b2b <= lowB2b) && ev.b2bTop <= Math.max(1, Math.ceil(lowB2b / ps.length));
  for (let budget = minRep; budget <= minRep + 4; budget++) {
    const maxUse = budget ? (2 * npairs >= 2 * R ? 2 : 3) : 1;
    // when every pair has to play, the gap can't be smaller than the closest match the hardest pair can get
    const lb = 2 * R - budget >= npairs ? Math.max(...pairs.map((q) => Math.min(...all.filter((m) => m.ka === pk(...q) || m.kb === pk(...q)).map((m) => m.g)))) : 0;
    for (const G of gaps) {
      if (G < lb) continue;
      const cand = all.filter((m) => m.g <= G);
      const sets = [];
      let misses = 0;
      for (let pass = 0; pass < 40 && sets.length < 60 && misses < 3 && performance.now() - t0 < ms; pass++) {
        const order = shuffle(cand.slice()).sort((x, y) => x.g - y.g);   // closest first; the sort keeps the random order of ties
        const cnt = Object.fromEntries(ps.map((n) => [n, 0])), use = new Map(), pick = [], inSet = new Set();
        let nodes = 0, found = 0, reps = 0;
        const again = (m) => ((use.get(m.ka) || 0) > 0) + ((use.get(m.kb) || 0) > 0);
        const fits = (m) => !inSet.has(m) && (use.get(m.ka) || 0) < maxUse && (use.get(m.kb) || 0) < maxUse && reps + again(m) <= budget && !m.a.concat(m.b).some((n) => cnt[n] >= up[n]);
        const go = () => {
          if (++nodes > LIMIT || found >= 3) return;
          if ((nodes & 511) === 0 && performance.now() - t0 > ms) { nodes = LIMIT + 1; return; }
          const togo = R - pick.length;
          if (!togo) { if (ps.every((n) => cnt[n] >= base[n])) { sets.push(pick.slice()); found++; } return; }
          if (sum(ps.map((n) => Math.max(0, base[n] - cnt[n]))) > 4 * togo) return;
          const open = order.filter(fits);
          if (open.length < togo) return;
          // the player who still needs matches and has the fewest ways to get them is placed first
          let who = null, opts = null;
          for (const n of ps) {
            const need = base[n] - cnt[n]; if (need <= 0) continue;
            const o = open.filter((m) => m.a.includes(n) || m.b.includes(n));
            if (o.length < need) return;
            if (!opts || o.length < opts.length) { who = n; opts = o; }
          }
          if (!who) opts = open;   // everyone has their matches: the rest are the extra ones
          for (const m of opts) {
            const four = m.a.concat(m.b), rr = again(m);
            reps += rr; four.forEach((n) => { cnt[n]++; }); use.set(m.ka, (use.get(m.ka) || 0) + 1); use.set(m.kb, (use.get(m.kb) || 0) + 1); pick.push(m); inSet.add(m);
            go();
            reps -= rr; pick.pop(); inSet.delete(m); four.forEach((n) => { cnt[n]--; }); use.set(m.ka, use.get(m.ka) - 1); use.set(m.kb, use.get(m.kb) - 1);
            if (nodes > LIMIT || found >= 3) return;
          }
        };
        go();
        if (!found && nodes <= LIMIT) break;   // searched every set at this gap: none fits, so try a wider gap
        if (!found) misses++;
      }
      // order every set a few ways, then polish the rests of the most promising orders
      const cands = [];
      for (const set of sets) {
        const tops = [];
        for (let k = 0; k < 25; k++) {
          const rounds = orderRounds(set, ps, R, from); if (!rounds) continue;
          tops.push({ rounds, ev: evaluate(rounds, ps, from, balance) });
        }
        tops.sort((x, y) => x.ev.cost - y.ev.cost);
        cands.push(...tops.slice(0, 2));
      }
      cands.sort((x, y) => x.ev.cost - y.ev.cost);
      let best = null;
      for (const c of cands.slice(0, 8)) {
        const pol = polish(c.rounds, ps, from, balance);
        if (!best || pol.ev.cost < best.ev.cost) {
          const tgt = Object.fromEntries(ps.map((n) => [n, 0])); pol.rounds.forEach((r) => r.a.concat(r.b).forEach((n) => { tgt[n]++; }));
          best = { rounds: pol.rounds, ev: pol.ev, tgt };
        }
      }
      // a three-in-a-row, a long wait, more back-to-backs than the court forces, or one player carrying more
      // than their share of them at the closest gap: look a few gaps wider for a draw that rests everyone better
      if (best && (!held || best.ev.cost < held.ev.cost)) held = best;
      if (held && (rested(held.ev) || ++wider > 6)) return held;
      if (performance.now() - t0 >= ms) return held;
    }
    if (held) return held;
  }
  return held;
}

// The day's draw. Rules, in order: (1) every player gets exactly the matches asked for (a few get one more only
// when players x matches is not a multiple of 4), (2) no partner pair twice unless there are too few pairs,
// (3) proper rest: nobody three in a row and no long waits when the numbers allow it, (4) teams as even as
// the ratings (the latest day's, see matchday.next_ratings) allow. Two generators, the better draw wins.
function drawDay(sh, balance) {
  const ex = exactDraw(sh.ps, sh.R, sh.from, sh.base, sh.cap, balance);
  let se = search(sh.ps, sh.R, sh.from, sh.base, sh.cap, sh.extra, balance);
  if (se) { const p = polish(se.rounds, sh.ps, sh.from, balance); se = { rounds: p.rounds, ev: p.ev, tgt: se.tgt }; }
  if (!ex) return se;
  if (!se) return ex;
  return se.ev.cost < ex.ev.cost ? se : ex;
}

/* ------------------------------------------------------------------ knockout */
// The eliminators follow straight on from the last qualifier: put them in the order that gives its four
// players a rest first where they can (fewest back-to-backs, never three in a row if it can be helped).
// Only the order changes; who plays with whom stays as drawn.
function restAfterQual(rounds) {
  const last = S.qual && S.qual[S.qual.length - 1];
  if (!last || rounds.length < 2) return rounds;
  const perms = (a) => (a.length < 2 ? [a] : a.flatMap((x, i) => perms(a.filter((_, j) => j !== i)).map((p) => [x, ...p])));
  const cost = (seq) => {
    const run = {}; let c = 0;
    [last, ...seq].forEach((r) => {
      const four = r.a.concat(r.b);
      Object.keys(run).forEach((n) => { if (!four.includes(n)) run[n] = 0; });
      four.forEach((n) => { run[n] = (run[n] || 0) + 1; if (run[n] >= 2) c += 1; if (run[n] >= 3) c += 10; });
    });
    return c;
  };
  let pick = rounds, pc = cost(rounds);
  for (const p of perms(rounds)) { const c = cost(p); if (c < pc) { pick = p; pc = c; } }
  return pick;
}
function koPlan(seeds, E, textOnly) {
  const N = seeds.length, s = seeds;
  if (E === 0 || N < 5) return { E: 0, direct: s.slice(0, 4), pool: [], join: 0, elim: [], final: { a: [s[0], s[3]], b: [s[1], s[2]], sa: null, sb: null },
    text: 'No eliminator: seeds 1 and 4 take on seeds 2 and 3 in the final.' };
  if (E === 1 && N >= 6) return { E: 1, direct: [s[0], s[1]], pool: s.slice(2, 6), join: 2, elim: [{ a: [s[2], s[5]], b: [s[3], s[4]], sa: null, sb: null }], final: null,
    text: 'Seeds 1 and 2 go straight to the final. Seeds 3-6 play one eliminator; its points are added to their qualifier totals, the four are re-ranked, and the top two join the final: seed 1 takes the lower of the two, seed 2 the higher.' + (N > 6 ? ` Seed${N > 7 ? 's 7-' + N : ' 7'} umpire${N > 7 ? '' : 's'}.` : '') };
  if (E === 1) return { E: 1, direct: [s[0]], pool: s.slice(1, 5), join: 3, elim: [{ a: [s[1], s[4]], b: [s[2], s[3]], sa: null, sb: null }], final: null,
    text: 'Seed 1 goes straight to the final and umpires the eliminator. Seeds 2-5 play one eliminator; its points are added to their qualifier totals, the four are re-ranked, and the top three join: the first two pair up and the third partners seed 1.' };
  const pool = s.slice(1, 7);
  const k = pool.length, slots = 4 * E, b = Math.floor(slots / k);
  const from = Object.fromEntries(pool.map((n) => [n, 1]));
  const base = Object.fromEntries(pool.map((n) => [n, b]));
  const cap = Object.fromEntries(pool.map((n) => [n, E]));
  const best = textOnly ? null : search(pool, E, from, base, cap, slots - b * k, true, 200);
  const elim = restAfterQual(best ? best.rounds : []).map((r) => ({ a: r.a, b: r.b, sa: null, sb: null }));
  return { E, direct: [s[0]], pool, join: 3, elim, final: null,
    text: `Seed 1 goes straight to the final and umpires. Seeds 2-${k + 1} play ${E} eliminators with changing partners; their points are added to the qualifier totals, the ${k} are re-ranked, and the top three join: the first two pair up and the third partners seed 1.` };
}
function recount() {
  if (!S.ko || !S.ko.pool.length) return [];
  const q = table(S.qual, squad().filter((n) => S.avail[n].on));
  const e = table(S.ko.elim, S.ko.pool);
  const byN = Object.fromEntries(e.map((r) => [r.n, r]));
  return q.filter((r) => S.ko.pool.includes(r.n)).map((r) => {
    const x = byN[r.n] || { P: 0, W: 0, F: 0, A: 0 };
    return { n: r.n, P: r.P + x.P, W: r.W + x.W, F: r.F + x.F, A: r.A + x.A, D: r.D + x.F - x.A, inE: x.P, seed: S.ko.seeds.indexOf(r.n) };
  }).sort((x, y) => y.D - x.D || y.F - x.F || y.W - x.W || x.seed - y.seed);
}
function finalTeams() {
  const k = S.ko; if (!k) return null;
  if (k.E === 0) return k.final;
  if (!k.elim.every(scored)) return null;
  const rc = recount();
  if (k.join === 2) return { a: [k.direct[0], rc[1].n], b: [k.direct[1], rc[0].n] };
  return { a: [k.direct[0], rc[2].n], b: [rc[0].n, rc[1].n] };
}
const sameTeams = (f, t) => f && t && pk(...f.a) === pk(...t.a) && pk(...f.b) === pk(...t.b);
function syncFinal() {
  const k = S.ko; if (!k || k.E === 0) return;
  const t = finalTeams();
  if (!t) { if (k.final && k.final.sa == null && k.final.sb == null) { k.final = null; if (k.fGo) k.fGo = false; } return; }
  if (!k.final) { if (k.fGo === false) return; k.final = { a: t.a, b: t.b, sa: null, sb: null }; }
  else if (!sameTeams(k.final, t)) {
    if (k.final.sa == null && k.final.sb == null) k.final = { a: t.a, b: t.b, sa: null, sb: null };
    else k.finalStale = true;
  } else k.finalStale = false;
}

/* ------------------------------------------------------------------ all matches of the day */
function allMatches(s = S) {
  const out = s.qual.map((m, i) => ({ ...m, label: `Round ${i + 1}`, stage: 'q' }));
  if (s.ko) {
    s.ko.elim.forEach((m, i) => out.push({ ...m, label: s.ko.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', stage: 'e' }));
    if (s.ko.final) out.push({ ...s.ko.final, label: 'Final', stage: 'f' });
  }
  return out;
}
const totalPlanned = () => S.qual.length + (S.ko ? S.ko.elim.length + 1 : (S.elims >= 2 ? S.elims : Math.min(S.elims, 1)) + 1);
const champion = () => (S.ko && S.ko.final && S.ko.cGo !== false && scored(S.ko.final) ? winner(S.ko.final) : null);
// the final is scored but the organiser has not confirmed it yet (the champions are revealed on Confirm)
const finalWaiting = () => !!(S.ko && S.ko.final && S.ko.cGo === false && scored(S.ko.final));
// every eliminator is scored but the organiser has not moved on to the final yet
const elimWaiting = () => !!(S.ko && S.ko.elim.length && !S.ko.final && S.ko.fGo === false && S.ko.elim.every(scored));

/* ------------------------------------------------------------------ rendering: setup */
// rating shown on a player's tile: today's rating, and how it moved since the last day they played
function rateTag(p) {
  const r = RATE(p.n), mv = p.last ? p.r - p.last : 0;
  const arrow = mv > 0 ? `<i class="up">▲ from ${p.last}</i>` : mv < 0 ? `<i class="dn">▼ from ${p.last}</i>` : '';
  return `<span class="md-star" title="Rating ${r} of 5 for this day: ${esc(CFG.rateFrom || '')}">${'★'.repeat(r)}<s>${'★'.repeat(5 - r)}</s></span>${arrow}`;
}
// ---- organiser: the site's winner pop-up (latest / a chosen day / off), signed and sent on its own channel ----
const POPKEY = 'bx-md-pop';
const popTopic = () => `${LIVE_HOST}/${CFG.live.t}-pop`;
const popLabel = (o) => (!o || o.mode === 'latest' ? 'latest result' : o.mode === 'off' ? 'off' : `showing ${o.day}`);
async function popCurrent() {
  let best = null;
  const tryMsg = async (msg) => { try { const o = await readMsg(msg); if (o && o.kind === 'pop' && (!best || o.ts > best.o.ts)) best = { o, msg }; } catch (e) { /* not ours */ } };
  try { const r = await fetch(`${popTopic()}/json?poll=1&since=12h`); for (const l of (await r.text()).trim().split('\n').filter(Boolean)) { try { const m = JSON.parse(l); if (m.event === 'message') await tryMsg(m.message); } catch (e) { /* skip */ } } } catch (e) { /* offline */ }
  try { const mine = localStorage.getItem(POPKEY); if (mine) await tryMsg(mine); } catch (e) { /* none */ }
  if (CFG.pop0) await tryMsg(CFG.pop0);
  return best;
}
function popUI() {
  const card = document.getElementById('md-popcard'); if (!card || RO || !SCORER || !canLive()) { if (card && (RO || !SCORER)) card.remove(); return; }
  popCurrent().then((b) => {
    const now = document.getElementById('md-popnow'); if (now) now.textContent = 'now: ' + popLabel(b && b.o);
    if (!b) return;
    const r = card.querySelector(`input[value="${b.o.mode}"]`); if (r) r.checked = true;
    if (b.o.mode === 'day') { const sel = document.getElementById('md-popday'); if (sel) sel.value = b.o.day; }
  });
}
async function popSave(btn) {
  const card = document.getElementById('md-popcard'); if (!card) return;
  const mode = (card.querySelector('input[name="md-pop"]:checked') || {}).value || 'latest';
  const day = mode === 'day' ? document.getElementById('md-popday').value : '';
  if (!confirm(mode === 'off' ? 'Turn the winner popup off for everyone?' : mode === 'day' ? `Show the ${day} champions in the popup for everyone?` : 'Go back to showing the latest result automatically?')) return;
  btn.disabled = true;
  try {
    const body = await signed(await seal({ v: 1, kind: 'pop', mode, day, ts: Date.now(), nm: PHONE }, CFG.live.k));
    const r = await fetch(popTopic(), { method: 'POST', body });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    try { localStorage.setItem(POPKEY, body); } catch (e) { /* private mode */ }
    const now = document.getElementById('md-popnow'); if (now) now.textContent = 'now: ' + popLabel({ mode, day });
    toast(mode === 'off' ? 'Popup turned off for everyone.' : mode === 'day' ? `Popup now shows ${day}.` : 'Popup back to the latest result.');
  } catch (e) { toast('Could not save (no connection?). Try again.'); }
  btn.disabled = false;
}
// the organiser's phone keeps its last setting alive on the relay (it forgets after 12 hours)
async function popKeepAlive() {
  if (RO || !SCORER || !canLive()) return;
  let mine = ''; try { mine = localStorage.getItem(POPKEY) || ''; } catch (e) { return; }
  if (!mine) return;
  try {
    const r = await fetch(`${popTopic()}/json?poll=1&since=latest`);
    const m = (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((x) => x && x.event === 'message').pop();
    const mo = await readMsg(mine); if (!mo) return;
    let lo = null; if (m) { try { lo = await readMsg(m.message); } catch (e) { lo = null; } }
    if (lo && lo.kind === 'pop' && lo.ts > mo.ts) return;                        // someone set a newer one
    if (m && m.message === mine && Date.now() / 1000 - m.time < 6 * 3600) return;  // still fresh
    await fetch(popTopic(), { method: 'POST', body: mine });
  } catch (e) { /* offline */ }
}
function renderSetup() {
  setTimeout(popUI, 0);
  setTimeout(watchBanner, 0);
  const sh = shape();
  const N = sh.ps.length;
  const maxE = maxElims(N);
  if (S.elims > maxE) S.elims = maxE;
  const R = sh.R || 0;
  const counts = sh.err ? '' : (() => {
    const more = sh.extra, late = sh.ps.filter((n) => sh.base[n] < sh.per);
    let t = `<b>${N} players</b> · <b>${R} rounds</b> · `;
    t += more ? `${N - more} play <b>${sh.per}</b>, ${more} play <b>${sh.per + 1}</b> (${4 * R} places don't split evenly)` : `everyone plays <b>${sh.per}</b>`;
    if (sh.capped) t += ` · <b>no partner twice:</b> ${N} players make only ${sh.pairs} different pairs, so ${R} rounds is the most without a repeat (${S.per} each would need ${Math.ceil(N * S.per / 4)})`;
    if (late.length) t += ` · late: ${late.map((n) => `${esc(n)} ${sh.base[n]}`).join(', ')}`;
    const ko = S.elims === 0 || N < 5 ? 1 : (S.elims === 1 ? 2 : S.elims + 1);
    return t + ` · knockout <b>${ko}</b> match${ko > 1 ? 'es' : ''} · <b>${R + ko}</b> matches in all`;
  })();
  const koText = sh.err || N < 4 ? '' : koPlan(sh.ps.slice(), Math.min(S.elims, maxE), true).text;
  const rounds = Math.max(R, 1);
  const hist = history();
  app.innerHTML = `
  <div id="md-watch"></div>
  <section class="md-hero"><div class="md-kick">Session setup</div><h1>Match <span>Day</span></h1>
    <p>Pick who's playing, set the format, and the schedule is drawn for you. Scores save on this phone as you go.</p></section>
  <section class="md-card"><h2>Session</h2>
    <div class="md-row">
      <label class="md-f"><span>Week</span><input class="md-in sm" type="number" min="1" inputmode="numeric" data-k="week" value="${esc(S.week)}"></label>
      <label class="md-f"><span>Day</span><input class="md-in sm" type="number" min="1" inputmode="numeric" data-k="dayNo" value="${esc(S.dayNo)}"></label>
      <label class="md-f"><span>Date</span><input class="md-in" type="date" data-k="date" value="${esc(S.date)}"></label>
      <label class="md-f"><span>Game to</span><select class="md-in" data-k="target">${[21, 15, 11].map((t) => `<option value="${t}"${S.target === t ? ' selected' : ''}>${t} points</option>`).join('')}</select></label>
    </div>
    <p class="md-note">Last day on the site: ${esc(CFG.last)}. Teams are balanced on each player's rating (★), taken from ${esc(CFG.rateFrom || 'the workbook')}. Nobody gets the same partner twice in the qualifier (the number of rounds is kept to what the players allow), and with balancing on every match is as close on ratings as the draw allows.</p></section>
  <section class="md-card"><h2>Who's playing today? <small>${N} of ${squad().length}</small></h2>
    <div class="md-pl">${CFG.players.map((p) => {
      const a = S.avail[p.n];
      return `<div class="md-p${a.on ? ' on' : ''}"><button type="button" class="md-tog" data-tog="${esc(p.n)}" aria-pressed="${a.on}" aria-label="${esc(p.n)} playing"></button>
        <span class="md-chk">${a.on ? '✓' : ''}</span>${av(p.n)}<b>${esc(p.n)}</b>
        <em class="md-rt">${rateTag(p)}</em>
        <select data-from="${esc(p.n)}" aria-label="${esc(p.n)} joins from">${Array.from({ length: Math.max(rounds, a.from) }, (_, i) => `<option value="${i + 1}"${a.from === i + 1 ? ' selected' : ''}>${i ? `Joins round ${i + 1}` : 'From the start'}</option>`).join('')}</select></div>`;
    }).join('')}${(S.guests || []).map((g) => {
      const a = S.avail[g.n];
      return `<div class="md-p md-gp${a.on ? ' on' : ''}"><button type="button" class="md-tog" data-tog="${esc(g.n)}" aria-pressed="${a.on}" aria-label="${esc(g.n)} playing"></button>
        <span class="md-chk">${a.on ? '✓' : ''}</span><button type="button" class="md-gx" data-gdel="${esc(g.n)}" aria-label="Remove ${esc(g.n)}" title="Remove">×</button>${av(g.n)}<b>${esc(g.n)}</b>
        <em class="md-rt"><select class="md-grt" data-grate="${esc(g.n)}" aria-label="${esc(g.n)} rating">${[5, 4, 3, 2, 1].map((r) => `<option value="${r}"${g.r === r ? ' selected' : ''}>${'★'.repeat(r)}${'☆'.repeat(5 - r)}</option>`).join('')}</select><i class="ov">New player</i></em>
        <select data-from="${esc(g.n)}" aria-label="${esc(g.n)} joins from">${Array.from({ length: Math.max(rounds, a.from) }, (_, i) => `<option value="${i + 1}"${a.from === i + 1 ? ' selected' : ''}>${i ? `Joins round ${i + 1}` : 'From the start'}</option>`).join('')}</select></div>`;
    }).join('')}${addOpen ? `<form class="md-p md-add on" data-gform>
        <b>Add a player</b>
        <input class="md-in" id="md-gname" maxlength="${GUEST_MAX}" placeholder="Name" autocomplete="off" enterkeyhint="done" aria-label="New player's name">
        <select class="md-grt" id="md-grate" aria-label="Rating"><option value="" selected disabled>Pick a rating</option>${[5, 4, 3, 2, 1].map((r) => `<option value="${r}">${'★'.repeat(r)}${'☆'.repeat(5 - r)} ${r}</option>`).join('')}</select>
        <span class="md-addb"><button type="submit" class="md-btn go">Add</button><button type="button" class="md-btn" data-act="gcancel">Cancel</button></span></form>`
      : `<button type="button" class="md-p md-addt" data-act="gopen"><span class="md-plus">+</span><b>Add player</b><em>Someone new today</em></button>`}</div>
    ${(S.guests || []).length ? `<p class="md-note">New players play, score and show live like everyone else. Set their rating (★) so the teams stay balanced. They appear in the site's stats once they are added to the workbook.</p>` : ''}</section>
  <section class="md-card"><h2>Format</h2>
    <div class="md-row">
      <div class="md-f"><span>Matches each</span><div class="md-step"><button type="button" data-per="-1" aria-label="Fewer">−</button><output>${S.per}</output><button type="button" data-per="1" aria-label="More">+</button></div></div>
      <div class="md-f"><span>Eliminator matches</span><div class="md-seg">${[0, 1, 2, 3].map((e) => `<button type="button" data-el="${e}" aria-pressed="${S.elims === e}"${e > maxE ? ' disabled' : ''}>${e}</button>`).join('')}</div></div>
      <label class="md-chkline"><input type="checkbox" data-k="balance"${S.balance ? ' checked' : ''}>Balance teams by today's ratings</label>
    </div>
    ${sh.err ? `<div class="md-err">${esc(sh.err)}</div>` : `<div class="md-sum">${counts}</div>`}
    ${koText ? `<p class="md-note"><b>Knockout.</b> ${esc(koText)}</p>` : ''}
    <div class="md-btns"><button type="button" class="md-btn go" data-act="draw"${sh.err ? ' disabled' : ''}>${ICON.shuffle} Make the schedule</button></div>
  </section>
  ${S.draft ? renderDraft() : ''}
  <section class="md-card" id="md-popcard"><h2>Winner popup on the site <small id="md-popnow">checking…</small></h2>
    <div class="md-popopts">
      <label class="md-popo"><input type="radio" name="md-pop" value="latest" checked><span><b>Latest result</b><em>The newest final, or a live Match Day as soon as its final is in (automatic).</em></span></label>
      <label class="md-popo"><input type="radio" name="md-pop" value="day"><span><b>A chosen day</b><em>Always show this day's champions:</em>
        <select id="md-popday" aria-label="Day to show">${(CFG.finals || []).map((f) => `<option value="${esc(f.day)}">${esc(f.day)} · ${esc(f.champs)} · ${esc(f.score)}</option>`).join('')}</select></span></label>
      <label class="md-popo"><input type="radio" name="md-pop" value="off"><span><b>Off</b><em>No popup and no trophy button on the site.</em></span></label>
    </div>
    <div class="md-btns"><button type="button" class="md-btn go" data-act="popsave">Save for everyone</button></div>
    <p class="md-note">Everyone sees the change the next time they open the site.</p></section>
  <section class="md-card"><h2>Scoring access</h2><p class="md-note" style="margin-top:0">This phone is unlocked for scoring${PHONE ? ` as <b>${esc(PHONE)}</b>` : ''}. Everyone else only watches. To let someone else score, give them the passcode; change it any time with build/set_passcode.py.</p>
    <div class="md-btns"><button type="button" class="md-btn" data-act="rename">Phone name</button><button type="button" class="md-btn warn" data-act="dropscore">Logout</button></div></section>
  ${hist.length ? `<section class="md-card"><h2>Past match days <small>on this phone</small></h2><div class="md-hist">${hist.map((h, i) => `<div class="md-hist-i"><b>${esc(dayLabel(h))}</b><span>${esc(h.date)} · ${esc(h.champ ? 'Champions ' + tname(h.champ) : 'not finished')}</span><button type="button" data-hpdf="${i}">PDF</button></div>`).join('')}</div></section>` : ''}${homeBack()}`;
}

// The live day another device is scoring, if one is in play (not ended, not finished, under 5 hours old)
async function liveElsewhere() {
  try {
    const l = await latestLive();
    if (!l || l.off || l.done || l.o.src === DEV || Date.now() / 1000 - l.time >= 5 * 3600) return null;
    return unpack(l.o).stage === 'play' ? l : null;
  } catch (e) { return null; }
}
// put a live day on this phone as its own, ready to score: the other device sees the newer update and stops sending
function adoptLive(o) {
  // 'since' after the update it carries on from, even if the other device's clock runs ahead of this one
  const st = Object.assign(blank(), unpack(o), { stage: 'play', draft: null, live: Object.assign(goLiveState(), { since: o.ts || Date.now() }) });
  st.synced = snap(st);
  localStorage.setItem(KEY, JSON.stringify(st));
  try { sessionStorage.setItem('bx-md-took', JSON.stringify({ w: st.week, d: st.dayNo, nm: o.nm || '' })); } catch (e) { /* private mode */ }
}
// is somebody else's day live right now? (reads only the relay's timestamp and tag, no key needed)
async function liveNow() {
  try { const l = await latestLive(); return l && !l.off && Date.now() / 1000 - l.time < 5 * 3600 ? { done: l.done, time: l.time } : null; } catch (e) { return null; }
}
let elsewhere = null;
function watchBanner() {
  if (RO || !canLive()) return;
  // an organiser phone that is not sending: offer to carry on the live day here, in one tap
  if (SCORER && !S.live && !fol) liveElsewhere().then((l) => {
    const box = document.getElementById('md-watch'); elsewhere = l; if (!box || !l) return;
    if (S.stage === 'play' && l.o.w === S.week && l.o.d === S.dayNo) { follow(); return; }
    const o = l.o;
    box.innerHTML = `<div class="md-watchrow md-adopt"><div class="md-watch"><span class="md-dot"></span><b>LIVE NOW</b><span>W${o.w} Day ${o.d} is being scored${o.nm ? ` on ${esc(o.nm)}` : ''}. Carry on scoring it on this ${/Mobi|Android/i.test(navigator.userAgent) ? 'phone' : 'device'}?</span></div>`
      + '<button type="button" class="md-btn go" data-act="adopt">Continue scoring here</button><a class="md-btn" href="matchday.html?watch=1">Watch</a></div>';
  });
  if (S.stage === 'play') return;
  liveNow().then((l) => {
    const box = document.getElementById('md-watch'); if (!box || !l || S.stage === 'play' || elsewhere || box.querySelector('.md-adopt')) return;
    box.innerHTML = `<div class="md-watchrow"><a class="md-watch${l.done ? ' done' : ''}" href="matchday.html?watch=1"><span class="md-dot"></span><b>${l.done ? "TODAY'S RESULT" : 'LIVE NOW'}</b><span>${l.done ? 'See how the day finished' : 'A match day is being played: watch it, or take over the scoring from there'}</span><em>›</em></a>`
      + `${SCORER ? '<button type="button" class="md-btn warn" data-act="endlive">End live</button>' : ''}</div>`;
  });
}

// Plain words for any rule the numbers made impossible (the draw always gets as close as it can).
function draftWhy(d) {
  const ev = d.ev, out = [];
  const more = d.base ? d.ps.filter((n) => d.tgt[n] > d.base[n]) : [];
  if (more.length) out.push(`${more.join(', ')} ${more.length > 1 ? 'play' : 'plays'} one extra: every match needs four players, so the total has to fill whole matches.`);
  if (ev.rep) out.push(`With ${d.ps.length} players there are not enough different partners for ${d.rounds.length} rounds, so ${ev.rep > 1 ? 'a few pairs team up' : 'one pair teams up'} twice.`);
  if (ev.b2b) out.push(d.ps.length < 8
    ? `One court, four play: with ${d.ps.length} players every round has to bring back someone from the round before, so some back-to-back matches can't be avoided: ${ev.b2b} in all, at most ${ev.b2bTop} for anyone.`
    : `${ev.b2b} back-to-back ${ev.b2b > 1 ? 'matches' : 'match'}, at most ${ev.b2bTop} for anyone: none at all would keep the same two groups of four all day.`);
  if (ev.maxRun > 2) out.push(`With ${d.ps.length} players some three-in-a-rows cannot be avoided: take a short break where needed.`);
  return out.length ? ' ' + out.join(' ') : '';
}

function renderDraft() {
  const d = S.draft;
  const ev = d.ev;
  const rows = d.rounds.map((r, i) => {
    const rest = d.ps.filter((n) => !r.a.includes(n) && !r.b.includes(n) && d.from[n] <= i + 1);
    const g = str(r.a) - str(r.b);
    return `<div class="md-m md-pv"><div class="md-m-h"><b>Round ${i + 1}</b><span class="md-sp"></span>${rest.length ? `<span>Rest: ${esc(rest.join(', '))}</span>` : ''}</div>
      <div class="md-m-b"><div class="md-t">${avs(r.a)}<span class="md-nm">${r.a.map((n) => `<span>${esc(n)}</span>`).join('')}</span></div>
      <span class="md-vs">VS</span><div class="md-t r">${avs(r.b)}<span class="md-nm">${r.b.map((n) => `<span>${esc(n)}</span>`).join('')}</span></div></div>
      <div class="md-m-f"><span>${esc(evenTxt(r.a, r.b))}</span></div></div>`;
  }).join('');
  const counts = d.ps.map((n) => `${esc(n)} ${d.tgt[n]}`).join(' · ');
  return `<section class="md-card" id="md-draft"><h2>Schedule <small>${d.rounds.length} rounds</small></h2>
    <div class="md-stats">
      <span class="md-stat ${ev.rep ? 'bad' : 'ok'}">Partner repeats <b>${ev.rep}</b></span>
      <span class="md-stat ${ev.maxRun > 2 ? 'bad' : 'ok'}">Most in a row <b>${ev.maxRun}</b></span>
      ${ev.b2b != null ? `<span class="md-stat ${ev.b2bTop > 1 ? 'bad' : 'ok'}">Back-to-back <b>${ev.b2b}</b></span>` : ''}
      <span class="md-stat ${ev.longRest ? 'bad' : 'ok'}">Double rests <b>${ev.longRest}</b></span>
      ${d.balance ? `<span class="md-stat ${ev.worst <= 1 ? 'ok' : ''}">Avg rating gap <b>${ev.meanGap.toFixed(1)}</b></span><span class="md-stat ${ev.worst <= 1 ? 'ok' : 'bad'}">Widest gap <b>${ev.worst}</b></span>` : ''}
    </div>
    ${d.preset ? '<p class="md-note"><b>Today&rsquo;s fixture</b>, set on the site. Start it as it is; Shuffle again only if you want a different draw.</p>' : ''}
    <p class="md-note">Matches: ${counts}.${draftWhy(d)}</p>
    <div class="md-ms" style="margin-top:12px">${rows}</div>
    <div class="md-btns"><button type="button" class="md-btn" data-act="draw">${ICON.shuffle} Shuffle again</button>${canLive() && CFG.live.pub ? `<button type="button" class="md-btn go" data-act="start" data-live="1">${ICON.play} Start · live on site</button><button type="button" class="md-btn cy" data-act="start" data-live="0">${ICON.play} Start · PDF only</button>` : `<button type="button" class="md-btn go" data-act="start" data-live="0">${ICON.play} Start the day</button>`}</div>
    <p class="md-note">Live on site: everyone watching follows the scores. PDF only: nothing leaves this phone; download the PDF at the end. Either way the season report does not change.</p></section>`;
}

/* ------------------------------------------------------------------ rendering: the day */
function teamHTML(t, side, m) {
  const w = winner(m);
  const cls = w ? (w === t ? ' win' : ' lose') : '';
  return `<div class="md-t${side ? ' r' : ''}${cls}">${avs(t)}<span class="md-nm">${t.map((n) => `<span>${esc(n)}</span>`).join('')}</span></div>`;
}
function matchHTML(m, id, label, extra = '') {
  const prob = scoreProblem(m.sa, m.sb, S.target);
  const g = str(m.a) - str(m.b);
  return `<div class="md-m${scored(m) ? ' done' : ''}${inPlay(m) ? ' inplay' : ''}" data-card="${id}"><div class="md-m-h"><b>${esc(label)}</b><span class="md-sp"></span>${extra}</div>
    <div class="md-m-b">${teamHTML(m.a, 0, m)}
      ${RO ? `<div class="md-sc ro"><b>${m.sa ?? ''}</b><i>–</i><b>${m.sb ?? ''}</b></div>` : `<div class="md-sc"><input type="number" inputmode="numeric" min="0" max="99" aria-label="${esc(tname(m.a))} score" data-m="${id}" data-s="a" value="${m.sa ?? ''}"><i>–</i><input type="number" inputmode="numeric" min="0" max="99" aria-label="${esc(tname(m.b))} score" data-m="${id}" data-s="b" value="${m.sb ?? ''}"></div>`}
      ${teamHTML(m.b, 1, m)}</div>
    <div class="md-m-f">${footHTML(m, id)}</div></div>`;
}
const editBtn = (id) => (RO ? '' : `<button type="button" class="md-edit" data-edit="${id}" aria-label="Correct this score on the big scoreboard">${ICON.edit}Edit</button>`);
function footHTML(m, id) {
  const prob = scoreProblem(m.sa, m.sb, S.target), g = str(m.a) - str(m.b);
  if (inPlay(m)) return `<span class="p">● In play ${m.sa ?? 0}-${m.sb ?? 0}</span>`;
  if (prob) return `<span class="w">⚠ ${esc(prob)}</span>${id && started(m) ? editBtn(id) : ''}`;
  if (scored(m)) return `<span>${esc(tname(winner(m)))} win ${Math.max(m.sa, m.sb)}-${Math.min(m.sa, m.sb)}</span>${id ? editBtn(id) : ''}`;
  return `<span>${esc(evenTxt(m.a, m.b))}</span>`;
}
const tblHTML = (rows, opts = {}) => `<div class="md-tbl-wrap"><table class="md-tbl"><thead><tr><th>#</th><th>Player</th><th>P</th><th>W</th><th>For</th><th>Agst</th><th>Diff</th>${opts.inE ? '<th>Elim</th>' : ''}</tr></thead><tbody>${rows.map((r, i) =>
  `<tr class="${(opts.top || 0) > i ? 'top' : ''}${opts.out && opts.out(r, i) ? ' out' : ''}"><td>${i + 1}</td><td class="p">${av(r.n)}${esc(r.n)}</td><td>${r.P}</td><td>${r.W}</td><td>${r.F}</td><td>${r.A}</td><td class="${r.D > 0 ? 'pos' : r.D < 0 ? 'neg' : ''}">${sg(r.D)}</td>${opts.inE ? `<td>${r.inE}</td>` : ''}</tr>`).join('')}</tbody></table></div>`;

function restOf(i) { const ps = squad().filter((n) => S.avail[n].on); const m = S.qual[i]; return ps.filter((n) => !m.a.includes(n) && !m.b.includes(n) && (S.avail[n].from || 1) <= i + 1); }

function renderDay() {
  const ps = squad().filter((n) => S.avail[n].on);
  app.innerHTML = `
  <section class="md-hero"><div class="md-kick">${RO ? (lastTs && Date.now() - lastTs > 30 * 60000 ? `Last update ${clock(lastTs)} · ` : 'Live · ') : ''}${esc(S.date)} · game to ${S.target}</div><h1>${esc(`Week ${S.week}`)} <span>Day ${esc(S.dayNo)}</span></h1>
    <p>${ps.length} players: ${esc(ps.join(', '))}.${RO && scorerName ? `<br><span class="md-by">Scores entered on <b>${esc(scorerName)}</b></span>` : ''}</p>${RO && SCORER && !champion() ? '<div class="md-btns"><button type="button" class="md-btn go" data-act="takeover">Continue scoring on this phone</button></div>' : ''}${RO ? topLogin() : ''}</section>
  <nav class="md-steps" id="md-steps" aria-label="Stages of the day"></nav>
  ${RO ? '<div id="md-login"></div>' : ''}
  ${RO ? '' : '<div id="md-watch"></div>'}
  <div id="md-champ"></div>
  <div id="md-now"></div>
  ${RO ? '' : '<div id="md-live"></div>'}
  <section class="md-card"><h2>Qualifier <small>${S.qual.length} rounds</small></h2>
    <div class="md-ms">${S.qual.map((m, i) => { const rest = restOf(i); return matchHTML(m, 'q' + i, `Round ${i + 1}`, rest.length ? `<span>Rest: ${esc(rest.join(', '))}</span>` : ''); }).join('')}</div></section>
  <section class="md-card"><h2>Standings <small>diff, then points for</small></h2><div id="md-table"></div></section>
  <section class="md-card"><h2>Knockout</h2><div id="md-ko"></div></section>
  <div class="md-backbar" id="md-backbar"></div>
  <div class="md-foot"><button type="button" class="md-btn" data-act="pdf">${ICON.pdf} PDF so far</button>${RO && SCORER && !champion() ? '<button type="button" class="md-btn cy" data-act="takeover">Continue scoring on this phone</button>' : ''}${RO ? '' : '<button type="button" class="md-btn" data-act="setup">Back to setup</button><button type="button" class="md-btn warn" data-act="reset">Clear the day</button><button type="button" class="md-btn warn" data-act="dropscore">Logout</button>'}</div>`;
  refresh(true); liveUI();
  if (!RO && !S.live) setTimeout(watchBanner, 0);
}

let koSig = '', finSig = '', editId = null;
// Qualifier > Knockout > Final > Champions: done, current or still to come
function paintSteps() {
  const box = $('#md-steps'); if (!box) return;
  const k = S.ko, qDone = S.qual.every(scored);
  const st = [['Qualifier', qDone]];
  if (!k || k.elim.length) st.push(['Eliminator', !!(k && k.elim.length && k.elim.every(scored) && k.final)]);
  st.push(['Final', !!(k && k.final && scored(k.final))], ['Champions', !!champion()]);
  const cur = st.findIndex((x) => !x[1]);
  paintBack();
  box.innerHTML = '<div class="md-st-row">' + st.map(([t, d], i) => `<span class="md-st${d ? ' done' : i === cur ? ' now' : ''}"><i>${d ? '✓' : i + 1}</i>${t}</span>`).join('<b aria-hidden="true"></b>') + '</div>';
  // narrow screens: Back stays put and the steps slide so the current one is in view
  const row = box.querySelector('.md-st-row'), nw = row.querySelector('.md-st.now') || row.querySelector('.md-st:last-of-type');
  if (nw && row.scrollWidth > row.clientWidth) { const over = nw.getBoundingClientRect().right - row.getBoundingClientRect().right; if (over > 0) row.scrollLeft += over + 6; }
}
// the Back button sits at the end of the page: one step back for the scorer, the Arena home for watchers
const homeBack = () => '<div class="md-backbar"><a class="md-stepback" href="index.html"><span aria-hidden="true">‹</span><em>Back to the Arena</em></a></div>';
function paintBack() {
  const el = $('#md-backbar'); if (!el) return;
  const bk = backInfo();
  el.innerHTML = bk ? `<button type="button" class="md-stepback" data-act="back" aria-label="Go back one step, to the ${bk.to.toLowerCase()}"><span aria-hidden="true">‹</span><em>Back to ${bk.to.toLowerCase()}</em></button>`
    : `<a class="md-stepback" href="index.html"><span aria-hidden="true">‹</span><em>Back to the Arena</em></a>`;
  const su = document.querySelector('.md-foot [data-act="setup"]'); if (su) su.style.display = bk && bk.setup ? 'none' : '';
}
// one step back (scorer only): champions -> final, final -> eliminator, knockout -> qualifier, qualifier -> setup.
// Scores of the step being undone are cleared, so it always asks first.
function backInfo() {
  if (RO || S.stage !== 'play') return null;
  const k = S.ko, has = (m) => m && (m.sa != null || m.sb != null);
  if (champion()) return { to: 'Final', ask: 'Go back to the final? The champions are taken back until you confirm the final again. The final score stays.',
    run: () => { k.cGo = false; rvForget('champ'); } };
  if (finalWaiting() && editId !== 'f') return { to: 'Final', quiet: true, run: () => { editId = 'f'; } };
  if (k && k.final && k.elim.length) return { to: 'Eliminator', ask: `Go back to the eliminator? ${has(k.final) ? `The final score (${k.final.sa ?? 0}-${k.final.sb ?? 0}) is cleared, and the final` : 'The final'} is paired again when you press Go to the final.`,
    run: () => { k.final = null; k.fGo = false; k.cGo = false; k.finalStale = false; rvForget('fin'); rvForget('champ'); } };
  if (k) { const n = [...k.elim, k.final].filter(has).length;
    return { to: 'Qualifier', ask: `Go back to the qualifier? The knockout seeding is undone${n ? ` and ${n} knockout score${n > 1 ? 's are' : ' is'} cleared` : ''}. Seed it again once the qualifier scores are right.`,
      run: () => { S.ko = null; rvForget('ko'); rvForget('fin'); rvForget('champ'); } }; }
  return { to: 'Setup', setup: true };
}
const maxElims = (N) => (N >= 6 ? 3 : N === 5 ? 2 : 0);
function refresh(force) {
  if (S.stage !== 'play') return;
  const ps = squad().filter((n) => S.avail[n].on);
  const q = table(S.qual, ps);
  const qDone = S.qual.every(scored);
  $('#md-table').innerHTML = tblHTML(q, { top: qDone ? (S.ko ? S.ko.direct.length : 0) : 0 }) + (qDone ? '' : `<p class="md-note">${S.qual.filter(scored).length} of ${S.qual.length} qualifier scores in.</p>`);
  // knockout
  const ko = $('#md-ko');
  syncFinal();
  const sigA = JSON.stringify([!!S.ko, S.ko && S.ko.elim.map((m) => [m.a, m.b]), qDone]);
  const sigB = JSON.stringify([S.ko && S.ko.final && [S.ko.final.a, S.ko.final.b], S.ko && S.ko.finalStale, S.ko && S.ko.elim.every(scored), S.ko && S.ko.fGo]);
  if (force || sigA !== koSig) {
    koSig = sigA; finSig = '';
    if (!S.ko) {
      ko.innerHTML = qDone
        ? (RO ? '<p class="md-note" style="margin-top:0">All qualifier scores are in. The knockout appears here once the scorer seeds it.</p>' : `<p class="md-note" style="margin-top:0">All qualifier scores are in. Lock the standings to seed the knockout.</p><div class="md-btns"><button type="button" class="md-btn go" data-act="lock">Seed the knockout</button></div>`)
        : `<p class="md-note" style="margin-top:0">${esc(koPlan(ps.slice(), Math.min(S.elims, maxElims(ps.length)), true).text)} It is seeded once every qualifier score is in.</p>`;
    } else {
      const k = S.ko;
      let h = `<p class="md-note" style="margin-top:0">${esc(k.text)}</p>`;
      h += `<p class="md-note">Seeds: ${k.seeds.map((n, i) => `${i + 1}. ${esc(n)}`).join(' · ')}</p>`;
      if (k.elim.length) h += `<div class="md-ms" style="margin-top:12px">${k.elim.map((m, i) => matchHTML(m, 'e' + i, k.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', `<span>${esc(k.direct.join(' & '))} umpire${k.direct.length > 1 ? '' : 's'}</span>`)).join('')}</div>`;
      if (k.pool.length) h += `<h3 class="md-kick" style="margin:18px 0 6px">Recount: qualifier + eliminator</h3><div id="md-rc"></div>`;
      ko.innerHTML = h + '<div id="md-fin"></div>';
    }
  }
  const fin = $('#md-fin');
  if (fin && (force || sigB !== finSig || !fin.firstChild)) {
    finSig = sigB;
    const k = S.ko;
    if (k.final) fin.innerHTML = `<div class="md-ms" style="margin-top:14px">${matchHTML(k.final, 'f', 'Final')}</div>${k.finalStale ? '<div class="md-err">The recount changed after the final was scored. Check the final teams, or clear its score to re-pair it.</div>' : ''}<div id="md-crown"></div>`;
    else fin.innerHTML = !k.elim.length ? '' : elimWaiting()
      ? (RO ? '<p class="md-note">The eliminator is over. The final appears once the scorer confirms it.</p>'
        : `<div class="md-step-cta"><p>${k.elim.length > 1 ? 'Every eliminator is' : 'The eliminator is'} scored. Check ${k.elim.length > 1 ? 'the scores' : 'the score'} and the recount above, then move on.</p><button type="button" class="md-btn go" data-act="tofinal">${ICON.play} Go to the final</button></div>`)
      : `<p class="md-note">The final is paired once ${k.elim.length > 1 ? 'every eliminator score is' : 'the eliminator score is'} in.</p>`;
  }
  const cr = $('#md-crown');
  if (cr) cr.innerHTML = finalWaiting() ? (RO ? '<p class="md-note">The final is over. The champions are revealed once the scorer confirms the score.</p>'
    : `<div class="md-step-cta gold"><p>Final: <b>${esc(tname(winner(S.ko.final)))}</b> win ${Math.max(S.ko.final.sa, S.ko.final.sb)}-${Math.min(S.ko.final.sa, S.ko.final.sb)}. Is that right?</p><div class="md-btns"><button type="button" class="md-btn go" data-act="crown">${ICON.trophy} Confirm &amp; reveal champions</button>${editBtn('f').replace('md-edit', 'md-btn')}</div></div>`) : '';
  paintSteps();
  const rc = $('#md-rc');
  if (rc && S.ko) { const r = recount(); const any = S.ko.elim.some(scored); rc.innerHTML = tblHTML(r, { inE: true, top: any ? S.ko.join : 0, out: (x, i) => S.ko.elim.every(scored) && i >= S.ko.join }); }
  // progress + champions
  const all = allMatches(), done = all.filter(scored).length, tot = Math.max(totalPlanned(), all.length);
  const pb = $('.md-prog'); if (pb) { pb.hidden = false; pb.querySelector('span').textContent = `${done}/${tot}`; pb.querySelector('i').style.width = (100 * done / tot) + '%'; }
  paintNow();
  const ch = champion(), box = $('#md-champ');
  const mvp = ch ? dayMVP() : null;
  if (box) box.innerHTML = ch ? `<section class="md-champ"><div class="md-kick">Champions · ${esc(dayLabel())}</div><div class="md-cards">${ch.map((n, i) => pcard(n, { cls: 'gold', sub: recTxt(n), badge: mvp && mvp.n === n ? 'MVP' : '', d: i * 600 })).join('')}</div><h2>${esc(tname(ch))}</h2>
    <p>Won the final ${Math.max(S.ko.final.sa, S.ko.final.sb)}-${Math.min(S.ko.final.sa, S.ko.final.sb)} over ${esc(tname(ch === S.ko.final.a ? S.ko.final.b : S.ko.final.a))}.</p>
    ${mvp ? `<div class="md-mvp">${pcard(mvp.n, { cls: 'mvp', badge: 'MVP' })}<div><div class="md-kick">MVP of the day</div><b>${esc(mvp.n)}</b><span>${mvp.W}–${mvp.L} today · ${sg(mvp.D)} points: the best points difference of the day.</span></div></div>` : ''}
    <div class="md-btns"><button type="button" class="md-btn go" data-act="pdf">${ICON.pdf} Download PDF</button>${RO ? '' : '<button type="button" class="md-btn cy" data-act="new">New match day</button>'}${!RO && S.live ? '<button type="button" class="md-btn warn" data-act="stoplive">End live</button>' : ''}${'<button type="button" class="md-btn" data-act="replay">Replay the show</button>'}</div></section>` : '';
  checkReveals();
}

/* ------------------------------------------------------------------ reveals: knockout, final, champions + MVP
   Each plays once per phone per day (sessionStorage), when that stage arrives while the page is open.
   A watcher who opens the page after the final still gets the champions show once. Tap, Esc or Continue closes. */
const RVK = () => `md-rv:${S.week}:${S.dayNo}:${S.date}`;
const rvSeen = () => { try { return JSON.parse(sessionStorage.getItem(RVK())) || []; } catch (e) { return []; } };
const rvMark = (k) => { try { sessionStorage.setItem(RVK(), JSON.stringify([...new Set([...rvSeen(), k])])); } catch (e) { /* private mode */ } };
const rvForget = (k) => { try { sessionStorage.setItem(RVK(), JSON.stringify(rvSeen().filter((x) => x !== k))); } catch (e) { /* private mode */ } };
let rvPrev = null, rvTimer = 0;
function checkReveals() {
  if (S.stage !== 'play') { rvPrev = null; return; }
  const f = { ko: !!(S.ko && S.ko.elim.length), fin: !!(S.ko && S.ko.final), champ: !!champion() }, was = rvPrev; rvPrev = f;
  const seen = rvSeen();
  if (f.champ) { if (!seen.includes('champ') && !(was && was.champ)) showChamp(); return; }
  if (!was) return;
  if (f.fin && !was.fin && !seen.includes('fin')) { showVersus('fin'); return; }
  if (f.ko && !was.ko && !seen.includes('ko')) showVersus('ko');
}
function rvOpen(cls, html, auto) {
  closeReveal(true);
  const el = document.createElement('div'); el.className = 'rv ' + cls; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true');
  el.innerHTML = `<div class="rv-bg"></div>${html}`;
  // the show sits outside the page's own button handling: its PDF button is handled here; anything else closes it
  el.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && b.dataset.act === 'pdf') { downloadPDF(S); return; } closeReveal(); });
  document.body.appendChild(el); el.querySelector('.rv-x, .md-btn')?.focus({ preventScroll: true });
  if (auto) rvTimer = setTimeout(() => closeReveal(), auto);
}
function closeReveal(now) {
  clearTimeout(rvTimer); const el = document.querySelector('.rv'); if (!el) return;
  if (now) { el.remove(); return; }
  el.classList.add('gone'); setTimeout(() => el.remove(), 300);
}
addEventListener('keydown', (e) => { if (e.key === 'Escape') closeReveal(); });
function showVersus(kind) {
  rvMark(kind);
  const k = S.ko, ms = kind === 'fin' ? [k.final] : k.elim;
  const row = (m, i) => { const base = i * 900; return `<div class="rv-m">
      <div class="rv-team"><div class="rv-cards">${m.a.map((n, j) => pcard(n, { cls: kind === 'fin' ? 'gold' : 'ta', badge: '#' + (k.seeds.indexOf(n) + 1), d: base + 300 + j * 180 })).join('')}</div><span style="--d2:${base + 1000}ms">${esc(tname(m.a))}</span></div>
      <div class="rv-vs" style="--dv:${base + 900}ms"><i>VS</i></div>
      <div class="rv-team"><div class="rv-cards">${m.b.map((n, j) => pcard(n, { cls: kind === 'fin' ? 'gold' : 'tb', badge: '#' + (k.seeds.indexOf(n) + 1), d: base + 560 + j * 180 })).join('')}</div><span style="--d2:${base + 1000}ms">${esc(tname(m.b))}</span></div></div>`; };
  const sub = kind === 'fin' ? `Game to ${S.target}. The winners are ${esc(dayLabel())} champions.`
    : `${esc(k.direct.join(' & '))} ${k.direct.length > 1 ? 'wait' : 'waits'} in the final. ${k.elim.length > 1 ? 'The eliminators decide' : 'The eliminator decides'} who joins the final.`;
  rvOpen(kind === 'fin' ? 'rv-final' : 'rv-ko', `<div class="rv-in"><div class="rv-kick">${kind === 'fin' ? esc(dayLabel()) + ' · the decider' : 'Knockout'}</div>
    <h2 class="rv-t">${kind === 'fin' ? 'The Final' : ms.length > 1 ? 'Eliminators' : 'Eliminator'}</h2>${ms.map(row).join('')}
    <p class="rv-sub">${sub}</p><button type="button" class="rv-x">Continue</button></div>`, 9000 + ms.length * 900);
}
function showChamp() {
  rvMark('champ');
  const ch = champion(), f = S.ko.final, other = ch === f.a ? f.b : f.a, mvp = dayMVP();
  const cols = ['#FFE27A', '#C6FF00', '#00D9FF', '#FF3B7F', '#FFB020', '#ffffff'];
  const conf = Array.from({ length: 42 }, (_, i) => `<i style="left:${(i * 37) % 100}%;--c:${cols[i % cols.length]};--d:${(i % 14) * 140}ms;--t:${2.6 + (i % 5) * .35}s;--x:${((i * 53) % 120) - 60}px;--r:${360 + (i % 4) * 180}deg"></i>`).join('');
  rvOpen('rv-champ', `<div class="rv-conf" aria-hidden="true">${conf}</div><div class="rv-rays" aria-hidden="true"></div>
    <div class="rv-in"><svg class="rv-crown" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3 7l4.5 4L12 4l4.5 7L21 7l-2 12H5z"/></svg>
      <div class="rv-kick">Champions · ${esc(dayLabel())}</div><h2 class="rv-t">${esc(tname(ch))}</h2>
      <div class="rv-pair">${ch.map((n, i) => pcard(n, { cls: 'gold', sub: recTxt(n), badge: mvp && mvp.n === n ? 'MVP' : '', d: 400 + i * 260 })).join('')}</div>
      <div class="rv-score">${Math.max(f.sa, f.sb)}–${Math.min(f.sa, f.sb)}<small>won the final over ${esc(tname(other))}</small></div>
      ${mvp ? `<div class="rv-mvp">${pcard(mvp.n, { cls: 'mvp', badge: 'MVP' })}<div><em>MVP of the day</em><b>${esc(mvp.n)}</b><span>${mvp.W}–${mvp.L} today, ${sg(mvp.D)} points: the best points difference of the day.</span></div></div>` : ''}
      <div class="rv-btns"><button type="button" class="md-btn go" data-act="pdf">${ICON.pdf} Download PDF</button><button type="button" class="md-btn rv-x">Close</button></div></div>`, 0);
}

/* ------------------------------------------------------------------ on court now */
// every match of the day in playing order: [id, match, label, { rest, ump }]
function order() {
  const o = S.qual.map((m, i) => ['q' + i, m, `Round ${i + 1}`, { rest: restOf(i), ump: [] }]);
  if (S.ko) {
    S.ko.elim.forEach((m, i) => o.push(['e' + i, m, S.ko.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', { rest: [], ump: S.ko.direct.slice() }]));
    if (S.ko.final) o.push(['f', S.ko.final, 'Final', { rest: [], ump: [] }]);
  }
  return o;
}
let nowWas = null;
function paintNow() {
  const box = $('#md-now'); if (!box) return;
  const all = order(), fixing = !RO && editId ? all.find(([i]) => i === editId) : null;
  if (!fixing) editId = null;
  if (S.stage !== 'play' || (champion() && !fixing)) { box.innerHTML = ''; nowWas = null; return; }
  const open = all.filter(([, m]) => !final_(m));
  const cur = fixing || open.find(([, m]) => started(m)) || open[0];
  const done = all.filter(([, m]) => final_(m)), lastR = done[done.length - 1];
  const lastLine = !RO && lastR && !fixing ? `<div class="md-last"><span><em>Last result</em>${esc(lastR[2])}: <b>${esc(tname(winner(lastR[1])))}</b> win ${Math.max(lastR[1].sa, lastR[1].sb)}-${Math.min(lastR[1].sa, lastR[1].sb)}</span>${editBtn(lastR[0])}</div>` : '';
  if (!cur) {
    const qDone = S.qual.every(scored);
    let msg, cta = '';
    if (finalWaiting()) {
      const f = S.ko.final;
      msg = RO ? 'The final is over. The champions are revealed once the scorer confirms the score.' : `Final over: <b>${esc(tname(winner(f)))}</b> win ${Math.max(f.sa, f.sb)}-${Math.min(f.sa, f.sb)}. Check the score, then reveal the champions.`;
      cta = RO ? '' : `<div class="md-btns"><button type="button" class="md-btn go" data-act="crown">${ICON.trophy} Confirm &amp; reveal champions</button>${editBtn('f').replace('md-edit', 'md-btn')}</div>`;
    } else if (elimWaiting()) {
      msg = RO ? 'The eliminator is over. The final appears once the scorer confirms it.' : `${S.ko.elim.length > 1 ? 'Every eliminator is' : 'The eliminator is'} scored. Check the recount below, then go to the final.`;
      cta = RO ? '' : `<div class="md-btns"><button type="button" class="md-btn go" data-act="tofinal">${ICON.play} Go to the final</button></div>`;
    } else msg = qDone && !S.ko ? (RO ? 'Every qualifier score is in. The knockout starts as soon as the scorer seeds it.' : 'Every qualifier score is in. Check the standings, then seed the knockout.') : 'The final is paired once the eliminator scores are in.';
    if (qDone && !S.ko && !RO) cta = '<div class="md-btns"><button type="button" class="md-btn go" data-act="lock">Seed the knockout</button></div>';
    box.innerHTML = `<section class="md-now${finalWaiting() ? ' gold' : ''}"><div class="md-now-h"><span>${finalWaiting() ? 'Final result' : 'Next step'}</span></div><p class="md-note">${msg}</p>${cta}${finalWaiting() ? '' : lastLine}</section>`;
    nowWas = null; return;
  }
  const [id, m, label, side] = cur, nxt = open.filter((x) => x !== cur)[0];
  const quiet = RO && lastTs && Date.now() - lastTs > 30 * 60000, live = started(m) && !quiet;
  const lead = live && (m.sa ?? 0) !== (m.sb ?? 0) ? ((m.sa ?? 0) > (m.sb ?? 0) ? 'a' : 'b') : '';
  const g = str(m.a) - str(m.b);
  // one row: team A cards | score box (both scores, +1/-1 under each) | team B cards
  const sideH = (t, k) => `<div class="md-side ${k}${lead === k ? ' lead' : ''}">${t.map((n, i) => pcard(n, { cls: k === 'a' ? 'ta' : 'tb', sub: recTxt(n), d: i * 700 + (k === 'b' ? 350 : 0) })).join('')}</div>`;
  const scH = (k) => `<div class="md-sc-k ${k}${lead === k ? ' lead' : ''}"><b class="sc" data-s="${k}" aria-label="${esc(tname(m[k]))}: ${m['s' + k] ?? 0}">${m['s' + k] ?? 0}</b>${RO ? '' : `<button type="button" class="md-pt" data-pt="${k}" data-d="1" aria-label="Point to ${esc(tname(m[k]))}">+1</button><button type="button" class="md-pt minus" data-pt="${k}" data-d="-1" aria-label="Take a point off ${esc(tname(m[k]))}">−1</button>`}</div>`;
  const boxH = `<div class="md-scbox">${scH('a')}<div class="md-sc-vs"><b>VS</b></div>${scH('b')}</div>`;
  const nextLine = nxt ? `<div><em>Up next</em><b>${esc(tname(nxt[1].a))}</b> v <b>${esc(tname(nxt[1].b))}</b> · ${esc(nxt[2])}</div>`
    : `<div><em>Up next</em>${id === 'f' ? 'Nothing: this is the last match of the day.' : S.ko ? 'The final, once it is paired.' : 'The knockout, once every qualifier score is in.'}</div>`;
  box.innerHTML = `<section class="md-now${live && !fixing ? ' play' : ''}${fixing ? ' fix' : ''}" data-now="${id}">
    ${quiet ? `<p class="md-note" style="margin:0 0 12px">No update from the scorer since ${clock(lastTs)}${Date.now() - lastTs > 20 * 3600000 ? ` on ${new Date(lastTs).toLocaleDateString([], { day: 'numeric', month: 'short' })}` : ''}. Play may have stopped, or the rest was not entered.</p>` : ''}
    <div class="md-now-h">${live && !fixing ? '<span class="md-dot"></span>' : ''}<span>${fixing ? 'Correcting' : live ? 'On court now' : quiet ? 'Last known' : 'Up now'} · ${esc(label)}</span><span class="md-sp"></span><small>${g === 0 ? 'Even on ratings' : `${esc(tname(g > 0 ? m.a : m.b))} rated higher`}</small></div>
    <div class="md-board md-row" aria-live="polite">${sideH(m.a, 'a')}${boxH}${sideH(m.b, 'b')}</div>
    ${scoreProblem(m.sa, m.sb, S.target) && !inPlay(m) ? `<p class="md-note">${esc(scoreProblem(m.sa, m.sb, S.target))}</p>` : ''}
    ${fixing ? `<div class="md-fix"><p>Use +1 and −1 to put the score right${id[0] === 'q' && S.ko ? '. If the standings change, the knockout is re-seeded' : id === 'f' ? '. Then confirm the final again' : ''}.</p><button type="button" class="md-btn go" data-act="editdone">✓ Done</button></div>`
      : `<div class="md-next">${side.rest.length ? `<div><em>Resting</em>${esc(side.rest.join(', '))}</div>` : ''}${side.ump.length ? `<div><em>Umpires</em>${esc(side.ump.join(', '))}</div>` : ''}${nextLine}</div>${lastLine}`}</section>`;
  if (nowWas && nowWas.id === id) for (const k of ['a', 'b']) if ((m['s' + k] ?? 0) !== nowWas[k]) box.querySelector(`.md-board .sc[data-s="${k}"]`)?.classList.add('bump');
  nowWas = { id, a: m.sa ?? 0, b: m.sb ?? 0 };
}

function render() {
  const pb = $('.md-prog'); if (pb) pb.hidden = S.stage !== 'play';
  if (RO) {
    const lb = document.getElementById('md-login'), keep = lb && lb.querySelector('form') ? lb : null;
    const foc = keep && keep.contains(document.activeElement) ? document.activeElement : null;
    if (S.stage === 'play') renderDay(); else renderWait();
    if (keep) { document.getElementById('md-login')?.replaceWith(keep); app.querySelectorAll('[data-act="login"]').forEach((x) => { x.style.display = 'none'; }); if (foc) foc.focus({ preventScroll: true }); }
    return;
  }
  if (S.stage === 'play') renderDay(); else renderSetup();
}

/* ------------------------------------------------------------------ events */
const getM = (id) => (id === 'f' ? S.ko.final : id[0] === 'q' ? S.qual[+id.slice(1)] : S.ko.elim[+id.slice(1)]);
function paintCard(id) {
  const m = getM(id), card = app.querySelector(`[data-card="${id}"]`); if (!m || !card) return;
  card.classList.toggle('done', scored(m)); card.classList.toggle('inplay', inPlay(m));
  const w = winner(m), ts = card.querySelectorAll('.md-t');
  ts[0].className = 'md-t' + (w ? (w === m.a ? ' win' : ' lose') : '');
  ts[1].className = 'md-t r' + (w ? (w === m.b ? ' win' : ' lose') : '');
  card.querySelector('.md-m-f').innerHTML = footHTML(m, id);
  if (RO) return;
  for (const k of ['a', 'b']) { const inp = card.querySelector(`input[data-s="${k}"]`), v = m['s' + k]; if (inp && document.activeElement !== inp && inp.value !== String(v ?? '')) inp.value = v ?? ''; }
}
app.addEventListener('input', (e) => {
  const t = e.target;
  if (t.dataset.m) {
    const id = t.dataset.m, m = getM(id); if (!m) return;
    const v = t.value === '' ? null : Math.max(0, Math.min(99, parseInt(t.value, 10)));
    m[t.dataset.s === 'a' ? 'sa' : 'sb'] = Number.isFinite(v) ? v : null;
    save(); paintCard(id); refresh(false);
    if (t.dataset.s === 'a' && t.value.length >= 2) t.parentElement.querySelector('[data-s="b"]')?.focus();
    return;
  }
  if (t.dataset.k) {
    const k = t.dataset.k;
    S[k] = t.type === 'checkbox' ? t.checked : (k === 'target' || k === 'week' || k === 'dayNo') ? (parseInt(t.value, 10) || (k === 'target' ? 21 : 1)) : t.value;
    if (k === 'balance' || k === 'target') { S.draft = null; renderSetup(); }
    save();
  }
});
// add a guest: a name that is new today, and the starting rating the organiser picks for them
// (everyone else's rating comes from the workbook)
app.addEventListener('submit', (e) => {
  const f = e.target.closest('[data-gform]'); if (!f) return;
  e.preventDefault();
  const n = ($('#md-gname', f).value || '').replace(/\s+/g, ' ').trim().slice(0, GUEST_MAX);
  const r = parseInt($('#md-grate', f).value, 10);
  if (!n) { toast('Type the new player\'s name.'); $('#md-gname', f).focus(); return; }
  if (!(r >= 1 && r <= 5)) { toast(`Pick a rating for ${n} (1 to 5).`); $('#md-grate', f).focus(); return; }
  const same = squad().concat(ROSTER).find((x) => x.toLowerCase() === n.toLowerCase());
  if (same) { toast(`${same} is already on the list.`); $('#md-gname', f).select(); return; }
  S.guests = (S.guests || []).concat({ n, r }); S.avail[n] = { on: true, from: 1 };
  S.draft = null; addOpen = false; save(); renderSetup(); toast(`${n} added (rating ${r}).`);
});
app.addEventListener('change', (e) => {
  const t = e.target;
  if (t.dataset.from) { S.avail[t.dataset.from].from = parseInt(t.value, 10) || 1; S.draft = null; save(); renderSetup(); }
  if (t.dataset.grate) { const g = guestOf(t.dataset.grate); if (g) { g.r = Math.max(1, Math.min(5, parseInt(t.value, 10) || 3)); S.draft = null; save(); renderSetup(); } }
  if (t.dataset.m && t.dataset.m[0] === 'q' && S.ko) {
    const ps = squad().filter((n) => S.avail[n].on);
    const seeds = table(S.qual, ps).map((r) => r.n);
    if (seeds.join() === S.ko.seeds.join()) return;
    const koScores = S.ko.elim.some((x) => x.sa != null || x.sb != null) || (S.ko.final && (S.ko.final.sa != null || S.ko.final.sb != null));
    if (koScores && !confirm('That changes the qualifier order. Re-seed the knockout? Its scores will be cleared.')) return;
    S.ko = S.qual.every(scored) ? { ...koPlan(seeds, maxElims(ps.length) < S.elims ? maxElims(ps.length) : S.elims), seeds, cGo: false } : null;
    if (S.ko) S.ko.fGo = S.ko.E === 0;
    save(); refresh(true); toast('Knockout re-seeded from the new standings.');
  }
});
app.addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.tog) { const a = S.avail[b.dataset.tog]; a.on = !a.on; S.draft = null; save(); renderSetup(); return; }
  if (b.dataset.gdel) {
    const n = b.dataset.gdel; if (!confirm(`Remove ${n} from today's players?`)) return;
    S.guests = (S.guests || []).filter((g) => g.n !== n); delete S.avail[n]; S.draft = null; save(); renderSetup(); toast(`${n} removed.`); return;
  }
  if (b.dataset.per) { S.per = Math.max(1, Math.min(10, S.per + +b.dataset.per)); S.draft = null; save(); renderSetup(); return; }
  if (b.dataset.el) { S.elims = +b.dataset.el; save(); renderSetup(); return; }
  if (b.dataset.hpdf) { const h = history()[+b.dataset.hpdf]; if (h) downloadPDF(h); return; }
  if (b.dataset.edit) {
    if (RO) return;
    const id = b.dataset.edit; if (!getM(id)) return;
    if (id === 'f' && champion()) {
      if (!confirm('Correct the final? The champions are taken back until you confirm the final again.')) return;
      S.ko.cGo = false; rvForget('champ'); save();
    }
    editId = id; refresh(true);
    $('#md-now')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return;
  }
  if (b.dataset.pt) {
    if (RO) return;
    const id = b.closest('[data-now]')?.dataset.now, m = id && getM(id); if (!m) return;
    const k = 's' + b.dataset.pt, o = k === 'sa' ? 'sb' : 'sa', was = final_(m);
    m[k] = Math.max(0, (m[k] ?? 0) + +b.dataset.d); if (m[o] == null) m[o] = 0;
    if (!m.sa && !m.sb) { m.sa = null; m.sb = null; }
    save(); paintCard(id); refresh(false);
    if (!was && final_(m)) toast(`${tname(winner(m))} win ${Math.max(m.sa, m.sb)}-${Math.min(m.sa, m.sb)}`);
    // a finished qualifier can change the seeding, as when a score is typed
    if (id[0] === 'q' && S.ko && final_(m)) app.querySelector(`input[data-m="${id}"]`)?.dispatchEvent(new Event('change', { bubbles: true }));
    return;
  }
  const act = b.dataset.act; if (!act) return;
  if (act === 'login') { showLogin(); return; }
  if (act === 'replay') { if (champion()) showChamp(); return; }
  if (RO && act !== 'pdf' && !(act === 'takeover' && SCORER)) return;
  if (act === 'draw') {
    const sh = shape(); if (sh.err) return;
    const best = drawDay(sh, S.balance);
    if (!best) { toast('No schedule fits those settings: try fewer matches or move a late start earlier.'); return; }
    S.draft = { rounds: best.rounds, ev: best.ev, tgt: best.tgt, ps: sh.ps, from: sh.from, base: sh.base, balance: S.balance };
    save(); renderSetup(); $('#md-draft')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return;
  }
  if (act === 'start') {
    if (!S.draft) return;
    (async () => {
      let live = b.dataset.live === '1' && canLive();
      if (live) {
        b.disabled = true;
        let l = null; try { l = await latestLive(); } catch (err) { /* offline */ }
        b.disabled = false;
        if (l && !l.done && !l.off && l.o.src !== DEV && l.o.st === 'play' && Date.now() / 1000 - l.time < 5 * 3600) {
          live = confirm(`W${l.o.w} Day ${l.o.d} is live right now from another phone (last update ${clock(l.o.ts)}).\n\nOK: start yours and make it the live one for everyone.\nCancel: start yours as PDF only (theirs stays live).`);
        }
      }
      S.qual = S.draft.rounds.map((r) => ({ a: r.a, b: r.b, sa: null, sb: null }));
      S.ko = null; S.stage = 'play'; S.live = live ? goLiveState() : null; takenMsg = '';
      save(); scrollTo(0, 0); render();
    })();
    return;
  }
  if (act === 'editdone') {
    const m = editId && getM(editId);
    if (m && started(m) && !final_(m) && !confirm(`${scoreProblem(m.sa, m.sb, S.target) || 'This match is not finished'}. Leave it like this?`)) return;
    editId = null; refresh(true); return;
  }
  if (act === 'tofinal') {
    if (!S.ko || !S.ko.elim.every(scored)) return;
    S.ko.fGo = true; syncFinal(); save(); refresh(true);
    $('#md-now')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return;
  }
  if (act === 'crown') {
    if (!finalWaiting()) return;
    editId = null; S.ko.cGo = true; save(); refresh(true); scrollTo({ top: 0, behavior: 'smooth' }); return;
  }
  if (act === 'lock') {
    const ps = squad().filter((n) => S.avail[n].on);
    const seeds = table(S.qual, ps).map((r) => r.n);
    const E = Math.min(S.elims, maxElims(ps.length));
    S.ko = { ...koPlan(seeds, E), seeds, fGo: E === 0, cGo: false };
    save(); refresh(true); return;
  }
  if (act === 'back') {
    const bk = backInfo(); if (!bk) return;
    if (bk.quiet) { bk.run(); refresh(true); $('#md-now')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
    if (!bk.setup) { if (!confirm(bk.ask)) return; editId = null; bk.run(); save(); refresh(true); toast(`Back to the ${bk.to.toLowerCase()}.`); scrollTo({ top: 0, behavior: 'smooth' }); return; }
  }
  if (act === 'setup' || act === 'back') {
    const any = allMatches().some((m) => m.sa != null || m.sb != null);
    if (any && !confirm('Go back to setup? The scores entered so far stay until you make a new schedule and start it.')) return;
    S.stage = 'setup'; save(); render(); return;
  }
  if (act === 'reset') { if (!confirm(S.live ? 'Clear this match day? Its schedule and scores will be deleted from this phone, and live ends for everyone.' : 'Clear this match day? Its schedule and scores will be deleted from this phone.')) return; if (S.live) publishOff(); const keep = { week: S.week, dayNo: S.dayNo }, gs = S.guests; S = blank(); Object.assign(S, keep); withGuests(S, gs); save(); render(); return; }
  if (act === 'pdf') { downloadPDF(S); return; }
  if (act === 'gopen') { addOpen = true; renderSetup(); $('#md-gname')?.focus(); return; }
  if (act === 'gcancel') { addOpen = false; renderSetup(); return; }
  if (act === 'takeover') {
    let mine = null; try { mine = JSON.parse(localStorage.getItem(KEY)); } catch (err) { /* none */ }
    const extra = mine && mine.stage === 'play' && mine.qual && mine.qual.length && !(mine.week === S.week && mine.dayNo === S.dayNo) ? ` The day already on this phone (W${mine.week} Day ${mine.dayNo}) will be replaced.` : '';
    if (!confirm(`Keep score on this phone from now on? You carry on from exactly where the live scores are, and the other phone stops sending.${extra}`)) return;
    const st = Object.assign(blank(), S, { stage: 'play', draft: null, live: Object.assign(goLiveState(), { since: lastTs || Date.now() }) });
    st.synced = snap(st);
    try { localStorage.setItem(KEY, JSON.stringify(st)); sessionStorage.setItem('bx-md-took', JSON.stringify({ w: st.week, d: st.dayNo, nm: scorerName })); } catch (err) { toast('This browser cannot save (private mode?). Use a normal window.'); return; }
    location.href = 'matchday.html';
    return;
  }
  if (act === 'adopt') {
    if (!SCORER || !elsewhere) return;
    const o = elsewhere.o, mine = S.stage === 'play' && S.qual.length && !(S.week === o.w && S.dayNo === o.d);
    if (mine && !confirm(`Carry on W${o.w} Day ${o.d} here? The day on this device (W${S.week} Day ${S.dayNo}) will be replaced: download its PDF first if you need it.`)) return;
    try { adoptLive(o); } catch (err) { toast('This browser cannot save (private mode?). Use a normal window.'); return; }
    location.href = 'matchday.html'; return;
  }
  if (RO) return;
  if (act === 'golive') { goLive(); return; }
  if (act === 'rename') {
    const n = (prompt('Name for this phone (watchers see it next to the scores)', PHONE) || '').trim().slice(0, 24);
    if (!n) return; try { localStorage.setItem(NKEY, n); } catch (err) { /* private mode */ } location.reload(); return;
  }
  if (act === 'popsave') { popSave(b); return; }
  if (act === 'dropscore') {
    const live = !!(S.live && S.stage === 'play');
    // logging out only turns this phone into a viewer: live stays on for everyone (End live is the way to stop it)
    if (!confirm(`Log out of organiser on this phone? It becomes a viewer.${live ? ' Live stays on for everyone with the scores so far; log in on any device to carry on scoring.' : ''} The day's scores stay saved here.`)) return;
    b.disabled = true;
    (async () => {
      // send the latest scores first, so watchers are not left one update behind
      if (live) { clearTimeout(pubT); await publish(); }
      try { localStorage.removeItem(SKEY); } catch (err) { /* nothing stored */ }
      location.href = live ? 'matchday.html?watch=1' : 'matchday.html';
    })();
    return;
  }
  if (act === 'share') { shareLive(false); return; }
  if (act === 'copy') { shareLive(true); return; }
  if (act === 'endlive') {
    if (!confirm('End live for everyone? Watching phones stop showing the day, and the site\'s button goes back to Match Day. Scores saved on any phone stay there.')) return;
    b.disabled = true;
    endLive().then((ok) => {
      b.disabled = false; if (!ok) return;
      if (S.live) { S.live = null; save(); }
      const box = document.getElementById('md-watch'); if (box) box.innerHTML = '';
      liveUI(); toast('Live ended for everyone.');
    });
    return;
  }
  if (act === 'stoplive') {
    if (!confirm('End live for everyone? Watching phones clear this day straight away, and the site\'s button goes back to Match Day. The scores stay on this phone.')) return;
    b.disabled = true;
    publishOff().then((ok) => { b.disabled = false; if (!ok) return; S.live = null; save(); liveUI(); refresh(true); toast('Live ended for everyone.'); });
    return;
  }
  if (act === 'new') {
    const h = history(); h.unshift(JSON.parse(JSON.stringify({ ...S, champ: champion() }))); try { localStorage.setItem(HKEY, JSON.stringify(h.slice(0, 20))); } catch (err) { /* full */ }
    const next = { week: S.week, dayNo: (parseInt(S.dayNo, 10) || 0) + 1, avail: S.avail, per: S.per, elims: S.elims, target: S.target, balance: S.balance, rate: {} };
    const gs = S.guests; S = blank(); Object.assign(S, next); withGuests(S, gs); applyPreset(); save(); scrollTo(0, 0); render(); return;
  }
});

/* ------------------------------------------------------------------ exports */
function fileBase(s) { return `Badminton-W${s.week}-Day-${s.dayNo}-${s.date}`; }
function save_(blob, name) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
}
/* ---------- a small PDF writer: Helvetica, text, rectangles and lines, A4 pages ---------- */
const HW = [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584];
const HB = [278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584];
const WIN = { '…': 133, '–': 150, '—': 151, '’': 146, '‘': 145, '“': 147, '”': 148, '·': 183, '•': 149, '−': 45, '×': 215, 'é': 233 };
const enc = (s) => Array.from(String(s)).map((c) => { const k = c.charCodeAt(0); if (k >= 32 && k < 127) return c; if (WIN[c] != null) return String.fromCharCode(WIN[c]); return '?'; }).join('');
const tw = (s, size, bold) => { let w = 0; for (const c of enc(s)) { const k = c.charCodeAt(0); w += (k >= 32 && k < 127) ? (bold ? HB : HW)[k - 32] : 556; } return w * size / 1000; };
function PDF() {
  const W = 595.28, H = 841.89, pages = []; let cur;
  const n = (v) => (Math.round(v * 100) / 100).toString();
  const col = (c) => [parseInt(c.slice(1, 3), 16) / 255, parseInt(c.slice(3, 5), 16) / 255, parseInt(c.slice(5, 7), 16) / 255].map((v) => v.toFixed(3)).join(' ');
  const api = {
    W, H,
    page() { cur = []; pages.push(cur); },
    rect(x, y, w, h, c) { cur.push(`${col(c)} rg ${n(x)} ${n(H - y - h)} ${n(w)} ${n(h)} re f`); },
    line(x1, y1, x2, y2, c, w = 0.6) { cur.push(`${col(c)} RG ${n(w)} w ${n(x1)} ${n(H - y1)} m ${n(x2)} ${n(H - y2)} l S`); },
    text(s, x, y, size, o = {}) {
      const e = enc(s).replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');
      const w = tw(s, size, o.bold);
      const xx = o.align === 'right' ? x - w : o.align === 'center' ? x - w / 2 : x;
      cur.push(`BT ${col(o.color || '#111827')} rg /${o.bold ? 'F2' : 'F1'} ${n(size)} Tf ${n(xx)} ${n(H - y)} Td (${e}) Tj ET`);
    },
    bytes() {
      const objs = [];
      const add = (s) => { objs.push(s); return objs.length; };
      add('<< /Type /Catalog /Pages 2 0 R >>');
      add('PAGES');
      add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>');
      add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>');
      const kids = [];
      for (const p of pages) {
        const body = p.join('\n');
        const c = add(`<< /Length ${body.length} >>\nstream\n${body}\nendstream`);
        kids.push(add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${c} 0 R >>`));
      }
      objs[1] = `<< /Type /Pages /Kids [${kids.map((k) => k + ' 0 R').join(' ')}] /Count ${kids.length} >>`;
      let out = '%PDF-1.4\n%\xE2\xE3\xCF\xD3\n'; const offs = [];
      objs.forEach((o, i) => { offs.push(out.length); out += `${i + 1} 0 obj\n${o}\nendobj\n`; });
      const x = out.length;
      out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offs.map((o) => String(o).padStart(10, '0') + ' 00000 n \n').join('');
      out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${x}\n%%EOF`;
      const u = new Uint8Array(out.length); for (let i = 0; i < out.length; i++) u[i] = out.charCodeAt(i) & 255;
      return u;
    },
  };
  return api;
}

function dayPDF(s) { const saved = S; S = s; try { return dayPDF_(s); } finally { S = saved; } }
function dayPDF_(s) {
  const pdf = PDF(); const M = 40, X2 = pdf.W - M, CW = X2 - M;
  const DARK = '#0B0F17', LIME = '#C6FF00', CYAN = '#0891B2', MUT = '#6B7280', ROW = '#F3F5F8', LINE = '#E5E7EB', GREEN = '#3F6212', RED = '#B91C1C';
  const ps = squad(s).filter((n) => s.avail[n].on);
  const matches = allMatches(s);
  const qual = matches.filter((m) => m.stage === 'q');
  const champ = s.ko && s.ko.final && scored(s.ko.final) ? winner(s.ko.final) : null;
  let y = 0, pageNo = 0;
  const stamp = new Date().toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  const foot = () => { pdf.line(M, pdf.H - 34, X2, pdf.H - 34, LINE); pdf.text(`Badminton Arena · Match Day report · generated ${stamp}`, M, pdf.H - 20, 8, { color: MUT }); pdf.text(`Page ${pageNo}`, X2, pdf.H - 20, 8, { color: MUT, align: 'right' }); };
  const newPage = () => { if (pageNo) foot(); pdf.page(); pageNo++; y = M; if (pageNo > 1) { pdf.text(`${dayLabel(s)} · ${s.date}`, M, y + 8, 9, { color: MUT, bold: true }); y += 22; } };
  const need = (h) => { if (y + h > pdf.H - 50) newPage(); };
  const wrap = (txt, size, width, bold) => { const out = []; let line = ''; for (const w of String(txt).split(/\s+/)) { const t = line ? line + ' ' + w : w; if (tw(t, size, bold) > width && line) { out.push(line); line = w; } else line = t; } if (line) out.push(line); return out; };
  const para = (txt, size = 9.5, color = '#374151') => { for (const l of wrap(txt, size, CW)) { need(size + 4); pdf.text(l, M, y + size, size, { color }); y += size + 4; } y += 4; };
  const heading = (t, sub) => { need(40); y += 10; pdf.rect(M, y, 4, 16, LIME); pdf.text(t.toUpperCase(), M + 12, y + 13, 12.5, { bold: true, color: DARK }); if (sub) pdf.text(sub, X2, y + 13, 9, { color: MUT, align: 'right' }); y += 26; };
  // cols: [{t, w, align}] ; rows: arrays of cells {t, bold, color}
  const tableP = (cols, rows) => {
    const rh = 19;
    const head = () => { pdf.rect(M, y, CW, rh, DARK); let x = M; for (const c of cols) { const tx = c.align === 'right' ? x + c.w - 6 : c.align === 'center' ? x + c.w / 2 : x + 6; pdf.text(c.t, tx, y + 13, 8, { bold: true, color: '#FFFFFF', align: c.align }); x += c.w; } y += rh; };
    need(rh * 2 + 4); head();
    rows.forEach((r, i) => {
      if (y + rh > pdf.H - 50) { newPage(); head(); }
      if (i % 2 === 0) pdf.rect(M, y, CW, rh, ROW);
      let x = M;
      r.forEach((cell, j) => {
        const c = cols[j], o = typeof cell === 'object' && cell ? cell : { t: cell };
        let t = String(o.t ?? ''); const size = 9.2;
        while (t.length > 1 && tw(t, size, o.bold) > c.w - 10) t = t.slice(0, -2) + '…';
        const tx = c.align === 'right' ? x + c.w - 6 : c.align === 'center' ? x + c.w / 2 : x + 6;
        pdf.text(t, tx, y + 13, size, { bold: o.bold, color: o.color || '#111827', align: c.align });
        x += c.w;
      });
      y += rh;
    });
    y += 8;
  };
  newPage();
  // header band
  pdf.rect(0, 0, pdf.W, 96, DARK);
  pdf.rect(0, 96, pdf.W, 3, LIME);
  pdf.text('BADMINTON ARENA', M, 40, 22, { bold: true, color: LIME });
  pdf.text('MATCH DAY REPORT', M, 60, 9.5, { bold: true, color: '#7DD3FC' });
  pdf.text(`Week ${s.week} · Day ${s.dayNo}`, X2, 40, 17, { bold: true, color: '#FFFFFF', align: 'right' });
  const dt = (() => { try { return new Date(s.date + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }); } catch (e) { return s.date; } })();
  pdf.text(dt, X2, 58, 9.5, { color: '#CBD5E1', align: 'right' });
  pdf.text(`${ps.length} players · game to ${s.target} · ${qual.length} qualifier rounds · ${s.ko ? s.ko.elim.length : s.elims} eliminator${(s.ko ? s.ko.elim.length : s.elims) === 1 ? '' : 's'} + final`, M, 82, 9, { color: '#CBD5E1' });
  y = 116;
  if (champ) {
    const f = s.ko.final, lo = champ === f.a ? f.b : f.a;
    pdf.rect(M, y, CW, 64, '#F7FEE7'); pdf.rect(M, y, 5, 64, LIME);
    pdf.text('CHAMPIONS', M + 18, y + 20, 9, { bold: true, color: GREEN });
    pdf.text(tname(champ), M + 18, y + 42, 19, { bold: true, color: DARK });
    pdf.text(`Final ${Math.max(f.sa, f.sb)}-${Math.min(f.sa, f.sb)} over ${tname(lo)}`, X2 - 14, y + 42, 10, { color: '#374151', align: 'right' });
    y += 78;
  } else { para(`In progress: ${matches.filter(scored).length} of ${Math.max(totalPlannedFor(s), matches.length)} matches have scores.`, 10, '#92400E'); }
  para(`Players: ${ps.map((n) => n + ((s.avail[n].from || 1) > 1 ? ` (from round ${s.avail[n].from})` : '')).join(', ')}.`);
  // qualifier
  heading('Qualifier', `${qual.filter(scored).length} of ${qual.length} played`);
  const cell = (m, t) => ({ t: tname(t), bold: winner(m) === t, color: winner(m) ? (winner(m) === t ? '#111827' : MUT) : '#111827' });
  tableP([{ t: 'ROUND', w: 62 }, { t: 'TEAM A', w: 150 }, { t: 'SCORE', w: 66, align: 'center' }, { t: 'TEAM B', w: 150 }, { t: 'RESTING', w: CW - 428 }],
    qual.map((m, i) => [`Round ${i + 1}`, cell(m, m.a), { t: m.sa != null && m.sb != null ? `${m.sa} - ${m.sb}` : '–', bold: true }, cell(m, m.b),
      { t: ps.filter((n) => !m.a.includes(n) && !m.b.includes(n) && (s.avail[n].from || 1) <= i + 1).join(', '), color: MUT }]));
  // standings
  const q = table(s.qual, ps);
  heading('Standings', 'points difference, then points scored');
  const stCols = [{ t: '#', w: 34, align: 'center' }, { t: 'PLAYER', w: CW - 34 - 5 * 62 }, { t: 'P', w: 62, align: 'right' }, { t: 'W', w: 62, align: 'right' }, { t: 'FOR', w: 62, align: 'right' }, { t: 'AGAINST', w: 62, align: 'right' }, { t: 'DIFF', w: 62, align: 'right' }];
  const dcell = (d) => ({ t: (d > 0 ? '+' : '') + d, bold: true, color: d > 0 ? GREEN : d < 0 ? RED : '#111827' });
  tableP(stCols, q.map((r, i) => [String(i + 1), { t: r.n, bold: true }, r.P, r.W, r.F, r.A, dcell(r.D)]));
  // knockout
  if (s.ko) {
    const k = s.ko;
    heading('Knockout');
    para(k.text);
    if (k.elim.length) tableP([{ t: 'MATCH', w: 80 }, { t: 'TEAM A', w: 160 }, { t: 'SCORE', w: 66, align: 'center' }, { t: 'TEAM B', w: CW - 306 }],
      k.elim.map((m, i) => [k.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', cell(m, m.a), { t: m.sa != null && m.sb != null ? `${m.sa} - ${m.sb}` : '–', bold: true }, cell(m, m.b)]));
    if (k.pool.length) {
      const rc = recount();
      need(30); pdf.text('RECOUNT · qualifier + eliminator', M, y + 10, 9, { bold: true, color: CYAN }); y += 18;
      tableP(stCols, rc.map((r, i) => [String(i + 1), { t: r.n + (i < k.join && k.elim.every(scored) ? '  > final' : ''), bold: true }, r.P, r.W, r.F, r.A, dcell(r.D)]));
    }
    if (k.final) { need(60); pdf.text('FINAL', M, y + 10, 9, { bold: true, color: CYAN }); y += 18; }
    if (k.final) tableP([{ t: 'MATCH', w: 80 }, { t: 'TEAM A', w: 160 }, { t: 'SCORE', w: 66, align: 'center' }, { t: 'TEAM B', w: CW - 306 }],
      [['Final', cell(k.final, k.final.a), { t: k.final.sa != null && k.final.sb != null ? `${k.final.sa} - ${k.final.sb}` : '–', bold: true }, cell(k.final, k.final.b)]]);
  }
  // per-player summary for the day
  const tot = {};
  for (const m of matches) { if (!scored(m)) continue; for (const [t, f, a] of [[m.a, m.sa, m.sb], [m.b, m.sb, m.sa]]) for (const n of t) { const r = tot[n] = tot[n] || { n, P: 0, W: 0, F: 0, A: 0 }; r.P++; r.W += f > a; r.F += f; r.A += a; } }
  const dayRows = Object.values(tot).sort((a, b) => b.W - a.W || (b.F - b.A) - (a.F - a.A));
  if (dayRows.length) {
    heading('Whole day', 'all matches, knockout included');
    tableP(stCols, dayRows.map((r, i) => [String(i + 1), { t: r.n + (champ && champ.includes(r.n) ? '  (champion)' : ''), bold: true }, r.P, r.W, r.F, r.A, dcell(r.F - r.A)]));
  }
  const flagged = matches.filter((m) => scoreProblem(m.sa, m.sb, s.target));
  if (flagged.length) { heading('Score checks'); para(flagged.map((m) => `${m.label}: ${scoreProblem(m.sa, m.sb, s.target)}`).join('  ')); }
  foot();
  return pdf.bytes();
}
function totalPlannedFor() { return totalPlanned(); }
function downloadPDF(s) {
  try { save_(new Blob([dayPDF(s)], { type: 'application/pdf' }), fileBase(s) + '.pdf'); toast('PDF downloaded.'); }
  catch (e) { console.error(e); toast('Could not make the PDF: ' + e.message); }
}
window.matchDay = { dayPDF: (s) => dayPDF(s || S), state: () => S, search, shape, koPlan, table, scoreProblem, pack, unpack, seal, unseal, live: () => ({ RO, lastSent, liveErr, url: S.live ? liveURL() : null }) };

applyPreset();
render();
if (RO) { document.title = 'Live · Match Day · Badminton Arena'; watch(); }
if (!RO) { try { const t = JSON.parse(sessionStorage.getItem('bx-md-took') || 'null'); if (t) { sessionStorage.removeItem('bx-md-took'); setTimeout(() => toast(`Scoring W${t.w} Day ${t.d} on this phone now${t.nm ? `, carried on from ${t.nm}` : ''}.`), 400); } } catch (e) { /* none */ } }
if (SCORER && canLive()) setTimeout(popKeepAlive, 1500);
if (SCORER && canLive()) scorerKeyWorks().then((ok) => {
  if (!ok) { try { localStorage.removeItem(SKEY); } catch (e) { /* none */ } alert('Scoring on this phone was switched off because the organiser passcode changed. Use Organiser login with the new passcode. This phone can still watch.'); location.href = 'matchday.html?watch=1'; return; }
  if (window.__newScorer) toast('This phone can keep score now.');
});
if (!RO && !S.live && S.stage === 'play') follow();
if (!RO) {
  // after a reload, check nobody else has taken over before sending again
  if (S.live && S.stage === 'play') guard().then((ok) => { if (ok) publish(); });
  setInterval(() => { if (!document.hidden) guard(); }, 20000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) guard(); });
}
})();
"""


def _next_day(last):
    m = re.match(r'W(\d+)\s*D(?:ay)?\s*(\d+)', last or '')
    if m:
        return dict(week=int(m.group(1)), day=int(m.group(2)) + 1)
    return dict(week=1, day=1)


# Ratings for the day's fixtures (1-5): the workbook's own Rating history, as on the Season tab ("Rating now").
# Each player gets the rating they had on the last day they played in the Excel, so the site, Match Day and the
# workbook always show the same number (user, 2026-12-08: "excel la yenna last day rating erukko athe tha").
# rating_fit's fitted next-day estimate is NOT used here. A player with no rating yet counts as 3.
def next_ratings(names):
    """Returns (ratings for the fixtures, each player's last rating used, a one-line note)."""
    T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.json'), encoding='utf-8'))
    days = []
    for r in T['daily']:
        if r['day'] not in days: days.append(r['day'])
    by = {(r['player'], r['day']): r for r in T['daily']}
    last_day = days[-1]
    ratings = {}
    for n in names:
        played = [d for d in days if (n, d) in by and by[(n, d)]['played'] and by[(n, d)]['wb_rating'] is not None]
        ratings[n] = by[(n, played[-1])]['wb_rating'] if played else 3
    return ratings, dict(ratings), f"the workbook's Rating history: each player's rating on the last day they played ({last_day})"


# Today's fixed fixture (build/today-fixture.json, optional): on its date the organiser's Match Day opens with exactly
# these players, format and rounds, ready to start. It is checked here so a bad file never reaches the page.
def today_fixture(names):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'today-fixture.json')
    if not os.path.exists(path):
        return None
    f = json.load(open(path, encoding='utf-8'))
    ps, rounds = f['players'], f['rounds']
    assert re.match(r'\d{4}-\d{2}-\d{2}$', f['date']), 'today-fixture.json: date must be YYYY-MM-DD'
    assert all(n in names for n in ps), 'today-fixture.json: unknown player'
    assert all(len(r) == 4 and len(set(r)) == 4 and all(n in ps for n in r) for r in rounds), 'today-fixture.json: each round is four different players from the list'
    pairs = [tuple(sorted(r[i:i + 2])) for r in rounds for i in (0, 2)]
    assert len(pairs) == len(set(pairs)), 'today-fixture.json: a partner pair repeats'
    pid = f"{f['date']}:{hashlib.sha1(json.dumps(rounds).encode()).hexdigest()[:10]}"
    out = dict(id=pid, date=f['date'], players=ps, per=int(f['per']), elims=int(f['elims']), rounds=rounds)
    if f.get('week') and f.get('day'):
        out.update(week=int(f['week']), day=int(f['day']))
    return out


def matchday_html(photos, estimates, last_day, icon_svg):
    import motion3d as _m3
    est = {r['player']: r for r in estimates}
    rate, last, rate_note = next_ratings(list(photos))
    players = sorted(({'n': p, 'adj': round(float(est[p]['adj']), 2), 'r': rate[p], 'last': last.get(p)} for p in photos if p in est),
                     key=lambda r: (-r['r'], -r['adj']))
    from photos import card, data_uri
    # card crops (faces at the same height in every frame), small enough for phones: ~15-20 KB each
    cards = {p: data_uri(card(p, width=300), 66) for p in photos}
    cfg = dict(live=channel(), finals=finals_list(), pop0=popup_setting(), roster=list(photos), players=players, photos={p: photos[p]['avatar'] for p in photos}, cards=cards, last=last_day, next=_next_day(last_day), rateFrom=rate_note, preset=today_fixture(list(photos)))
    data = json.dumps(cfg).replace('</', '<\\/')
    back = ('<svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" transform="translate(8 8)">'
            '<path d="M24 42a6 6 0 0 0 6-6H18a6 6 0 0 0 6 6z"/><path d="M18 36 10 8l14 6 14-6-8 28"/><path d="M24 14v22"/></g></svg>')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Match Day · Badminton Arena</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,{quote(icon_svg)}">
<meta name="theme-color" content="#080B12">
<meta name="description" content="Run a badminton match day: availability, a fair doubles schedule, live scores, standings, eliminators, final and a PDF report.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&family=Orbitron:wght@500..900&display=swap">
<style>{MD_CSS}{_m3.md_css()}</style>
</head>
<body>
<header class="md-top"><div class="md-top-in">
<a class="md-back" href="index.html"><b>{back}</b><span class="md-brand">BADMINTON<i>ARENA</i></span></a>
<span class="md-sp"></span>
<span class="md-live" hidden><i></i><b>LIVE</b><small>waiting</small></span>
<span class="md-prog" hidden><span>0/0</span><span class="md-prog-bar"><i style="width:0"></i></span></span>
</div></header>
<main id="md-app"></main>
<script type="application/json" id="md-cfg">{data}</script>
<script>{MD_JS}</script>
<script>{_m3.md_js()}</script>
</body>
</html>
"""
=======
"""Match Day: a phone-friendly page for running one session day, built next to the report as matchday.html.

1. Setup: who is available (and from which round), matches per player, eliminator matches, game length.
2. Schedule: one court, doubles rounds. A randomised search picks the fairest draw it can find:
   everyone gets their number of matches, partners differ, nobody plays three in a row if it can be
   helped, rests are spread, and (optionally) teams are matched on 1-5 ratings (the workbook's Rating
   history: each player's rating on the last day they played). The day's draw is exact (exactDraw):
   no partner pair twice, then the closest teams the ratings allow, then the rests.
3. Scores: typed in per game and kept in this browser (localStorage), standings update live.
4. Knockout, following the formats used in the workbook:
   0 eliminators  - final straight away: seeds 1 + 4 against seeds 2 + 3.
   1 eliminator, 6+ players - seeds 1 and 2 go to the final; seeds 3-6 play one eliminator (3 + 6 v 4 + 5);
                    its points are added to the qualifier, the four are re-ranked, and the top two join:
                    seed 1 takes the lower of the two, seed 2 the higher.
   1 eliminator, 5 players  - seed 1 goes to the final; seeds 2-5 play one eliminator (2 + 5 v 3 + 4);
                    re-ranked, the top three join: the first two pair up, the third partners seed 1.
   2-3 eliminators - seed 1 goes to the final; up to six of the next seeds play the eliminators with
                    changing partners; re-ranked, the top three join as above.
   Qualifier ranking: points difference, then points scored, then wins (as in the workbook).
5. When the final is in: a PDF of the whole day downloads from the page (no library: a small PDF
   writer is built in). Match Day never changes the season report: the PDF is the day's record.
6. Starting a day: 'Live on site' sends the day to watching phones; 'PDF only' keeps it on this phone.
"""
import json, re, os, secrets, base64, hashlib
from html import escape
from urllib.parse import quote

MD_NAV_CSS = r"""
/* Match Day link in the Arena nav */
.ar-mdlink { flex: none; display: inline-flex; align-items: center; gap: 7px; height: 36px; padding: 0 14px; border-radius: 10px; text-decoration: none;
  font: 800 12px/1 var(--ar-h, "Orbitron", sans-serif); letter-spacing: .12em; text-transform: uppercase; color: #0a0f00; background: var(--ar-lime, #C6FF00);
  box-shadow: 0 0 18px rgba(198, 255, 0, .35); transition: transform .15s ease, box-shadow .15s ease; }
/* the nav has no room left for the 'Through W.. D..' badge once Match Day is in; the hero shows the latest day */
.ar-nav-in > .ar-live { display: none !important; }
.ar-mdlink .ar-mddot { display: none; width: 8px; height: 8px; border-radius: 50%; background: #fff; flex: none; }
.ar-mdlink.is-live { background: #FF3B5C; color: #fff; box-shadow: 0 0 22px rgba(255, 59, 92, .55); }
.ar-mdlink.is-live svg { display: none; }
.ar-mdlink.is-live .ar-mddot { display: inline-block; animation: ar-mdpulse 1.4s ease-out infinite; }
.ar-mdlink.is-done { background: var(--ar-cyan, #00D9FF); color: #001318; }
.ar-mdlink.is-mine .ar-mddot { display: inline-block; background: #FF3B5C; }
@keyframes ar-mdpulse { 0% { box-shadow: 0 0 0 0 rgba(255, 255, 255, .8); } 70% { box-shadow: 0 0 0 8px rgba(255, 255, 255, 0); } 100% { box-shadow: 0 0 0 0 rgba(255, 255, 255, 0); } }
@media (max-width: 420px) { .ar-nav-in > .ar-mdlink.is-live, .ar-nav-in > .ar-mdlink.is-done { width: auto; padding: 0 10px; } .ar-nav-in > .ar-mdlink.is-live span, .ar-nav-in > .ar-mdlink.is-done span { display: inline; } }
.ar-mdlink:hover { transform: translateY(-1px); box-shadow: 0 0 26px rgba(198, 255, 0, .55); }
.ar-mdlink svg { width: 15px; height: 15px; }
.ar-menu .ar-mdlink { height: 48px; justify-content: center; font-size: 14px; border-radius: 12px; }
@media (max-width: 1219px) { .ar-nav-in > .ar-mdlink { height: 34px; padding: 0 11px; font-size: 11px; margin-left: auto; } }
@media (max-width: 420px) { .ar-nav-in > .ar-mdlink span { display: none; } .ar-nav-in > .ar-mdlink { width: 38px; padding: 0; justify-content: center; } }
"""

MD_ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
           '<rect x="3" y="4.5" width="18" height="16" rx="3"/><path d="M3 9.5h18M8 2.5v4M16 2.5v4M8 14l2.5 2.5L16 12"/></svg>')


def nav_link(menu=False):
    return f'<a class="ar-mdlink" href="matchday.html">{MD_ICON}<i class="ar-mddot" aria-hidden="true"></i><span>Match Day</span></a>'


SITE_URL = 'https://johninfant021.github.io/Badminton_Report/'


def channel():
    """The site's own live channel, kept in build/live-channel.json so every build and every phone agrees:
    relay topic, AES key (scrambles updates; it is in the site, so it is not a secret), the PUBLIC half of the
    scorer's signing key, and the private half locked with the organiser passcode ("lock"). The passcode is set
    and changed with build/set_passcode.py, which also makes a new key (so every old scorer link stops working)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'live-channel.json')
    ch = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
    changed = False
    if not ch.get('t'):
        abc = 'abcdefghijkmnpqrstuvwxyz23456789'
        ch['t'] = 'bxa-' + ''.join(secrets.choice(abc) for _ in range(18))
        ch['k'] = base64.urlsafe_b64encode(secrets.token_bytes(16)).decode().rstrip('=')
        changed = True
    if changed:
        json.dump(ch, open(path, 'w', encoding='utf-8'), indent=1)
    if not ch.get('pub'):
        print('==> Match Day has no organiser passcode yet: run  python build/set_passcode.py  (scoring stays off until then)')
    return ch



def finals_list():
    """Every day's final, newest first: [{day, champs, score}] for the organiser's pop-up day picker."""
    try:
        T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.json'), encoding='utf-8'))
    except Exception:
        return []
    out = []
    for m in T['matches']:
        if m.get('stage') == 'Final' and m.get('winner'):
            out.append(dict(day=m['day'], champs=m['winner'], score=f"{max(m['score_a'], m['score_b'])}-{min(m['score_a'], m['score_b'])}"))
    return out[::-1]


def popup_setting():
    """The organiser's newest pop-up setting (a signed relay message), baked into the build so it outlives the
    relay's 12 hours. Kept in live-channel.json "pop"; refreshed from the relay when it has a newer one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'live-channel.json')
    ch = channel()
    pub = ch.get('pub') or {}
    best = ch.get('pop') or ''
    if not pub.get('x'):
        return best
    try:
        import urllib.request
        from cryptography.hazmat.primitives.asymmetric import ec, utils
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        dec = lambda s: base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))
        key = ec.EllipticCurvePublicNumbers(int.from_bytes(dec(pub['x']), 'big'), int.from_bytes(dec(pub['y']), 'big'), ec.SECP256R1()).public_key()

        def ts_of(msg):
            i = msg.rfind('.')
            if i < 1: return None
            sig = dec(msg[i + 1:])
            key.verify(utils.encode_dss_signature(int.from_bytes(sig[:32], 'big'), int.from_bytes(sig[32:], 'big')), msg[:i].encode(), ec.ECDSA(hashes.SHA256()))
            u = dec(msg[:i]); o = json.loads(AESGCM(dec(ch['k'])).decrypt(u[:12], u[12:], None))
            return o.get('ts') if o.get('kind') == 'pop' else None

        best_ts = None
        if best:
            try: best_ts = ts_of(best)
            except Exception: best, best_ts = '', None
        raw = urllib.request.urlopen(f"https://ntfy.sh/{ch['t']}-pop/json?poll=1&since=12h", timeout=8).read().decode()
        for line in raw.strip().splitlines():
            try:
                m = json.loads(line)
                if m.get('event') != 'message': continue
                t = ts_of(m['message'])
                if t and (best_ts is None or t > best_ts): best, best_ts = m['message'], t
            except Exception:
                continue
        if best and best != ch.get('pop'):
            ch['pop'] = best
            json.dump(ch, open(path, 'w', encoding='utf-8'), indent=1)
    except Exception:
        pass   # offline: keep what was baked last time
    return best

def nav_js():
    """On the Arena page:
    - the Match Day button turns into LIVE NOW while a day is being played (or TODAY'S RESULT for a few hours
      after the final); a phone that holds the scorer link keeps the Match Day button, which opens scoring;
    - when a live Match Day has finished (its final is in) and that day is not on the site yet, its result is
      handed to the champions pop-up (window.bxLiveResult for the first look, then a 'bx-live-result' event).
    Only updates signed with the scorer key count."""
    ch = channel()
    pub = ch.get('pub') or {}
    try:
        _M = json.load(open('tables.json', encoding='utf-8'))['matches']
        site_last = _M[-1]['day']
        # the site's last final: a live day with the same champions and score is that day under another name
        # (the workbook may rename a day after it was scored live), so it is not shown as a new result
        _f = next((m for m in reversed(_M) if m['stage'] == 'Final' and m['winner']), None)
        site_fin = dict(c=sorted(_f['winner'].split(' + ')), w=max(_f['score_a'], _f['score_b']), l=min(_f['score_a'], _f['score_b'])) if _f else None
    except Exception:
        site_last, site_fin = '', None
    roster = ['Anto', 'Jothi Sai', 'John', 'Pawan', 'Dinesh', 'Pratap', 'Bhanu']
    try:
        from photos import FILES
        roster = list(FILES)
    except Exception:
        pass
    cfg = json.dumps(dict(t=ch['t'], k=ch.get('k', ''), x=pub.get('x', ''), y=pub.get('y', ''), hb=ch.get('hide_before', 0), roster=roster, sl=site_last, sf=site_fin, pop0=popup_setting()))
    return "(() => {\nconst CH = " + cfg + r""";
let resolveFirst = null;
window.bxLiveResult = new Promise((r) => { resolveFirst = r; });
window.bxPopSetting = Promise.resolve(null);
const first = (v) => { if (resolveFirst) { resolveFirst(v); resolveFirst = null; } };
const links = [...document.querySelectorAll('.ar-mdlink')];
let scorer = '', mine = null;
try { scorer = localStorage.getItem('bx-md-scorer') || ''; mine = JSON.parse(localStorage.getItem('bx-matchday-v1')); } catch (e) { /* none */ }
if (scorer) links.forEach((a) => a.classList.toggle('is-mine', !!(mine && mine.stage === 'play' && mine.live)));
else links.forEach((a) => { a.href = 'matchday.html?watch=1'; });
if (!CH.x || !(window.crypto && crypto.subtle && window.isSecureContext)) { first(null); return; }
const set = (st) => { if (scorer) return; links.forEach((a) => {
  a.classList.toggle('is-live', st === 'live'); a.classList.toggle('is-done', st === 'done');
  a.querySelector('span').textContent = st === 'live' ? 'Live now' : st === 'done' ? "Today's result" : 'Match Day';
  a.setAttribute('aria-label', st === 'live' ? 'Live scores: watch the match day now' : st === 'done' ? "Today's match day result" : 'Match Day');
}); };
const dec = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0));
let key = null, aes = null;
const ok = async (msg) => {
  const i = String(msg).lastIndexOf('.'); if (i < 1) return false;
  key = key || await crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CH.x, y: CH.y, ext: true }, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['verify']);
  try { return await crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, key, dec(msg.slice(i + 1)), new TextEncoder().encode(msg.slice(0, i))); } catch (e) { return false; }
};
const read = async (msg) => {
  aes = aes || await crypto.subtle.importKey('raw', dec(CH.k), 'AES-GCM', false, ['decrypt']);
  const u = dec(msg.slice(0, msg.lastIndexOf('.')));
  return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: u.slice(0, 12) }, aes, u.slice(12))));
};
// the organiser's pop-up setting (latest / a chosen day / off): newest signed one of the relay's and the baked copy;
// re-posted once it is 6 hours old so the relay's 12-hour memory never runs out while people visit
window.bxPopSetting = (async () => {
  const cand = CH.pop0 ? [{ message: CH.pop0, time: 0, baked: true }] : [];
  const pull = async (since) => {
    const r = await fetch('https://ntfy.sh/' + CH.t + '-pop/json?poll=1&since=' + since);
    return (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((m) => m && m.event === 'message');
  };
  try {
    let got = await pull('latest');
    // junk posted after the organiser's setting must not hide it: then read the 12-hour history too
    if (got.length && !(await ok(got[got.length - 1].message))) got = await pull('12h');
    cand.push(...got);
  } catch (e) { /* offline: the baked copy still counts */ }
  let best = null;
  for (const m of cand) {
    if (!(await ok(m.message))) continue;
    let o = null; try { o = await read(m.message); } catch (e) { continue; }
    if (!o || o.kind !== 'pop') continue;
    if (!best || o.ts > best.o.ts) best = { o, m };
  }
  if (!best) return null;
  const fresh = cand.some((c) => !c.baked && c.message === best.m.message && Date.now() / 1000 - c.time < 6 * 3600);
  if (!fresh) fetch('https://ntfy.sh/' + CH.t + '-pop', { method: 'POST', body: best.m.message }).catch(() => {});
  return best.o;
})().catch(() => null);
// a finished live day (final scored) turned into what the champions pop-up needs
const done = (r, T) => r && r[4] >= 0 && r[5] >= 0 && r[4] !== r[5] && Math.max(r[4], r[5]) >= T;
const resultOf = (o) => {
  if (!o || o.v !== 1 || o.off || !o.k || !done(o.k.f, o.t)) return null;
  // players outside the squad list (guests added on Match Day) come after it, named in o.g
  const N = (i) => CH.roster[i] ?? ((o.g || [])[i - CH.roster.length] || [])[0], f = o.k.f;
  const A = [N(f[0]), N(f[1])], B = [N(f[2]), N(f[3])], aWon = f[4] > f[5];
  const rec = {};
  for (const r of [...(o.q || []), ...(o.k.el || []), f]) {
    if (!done(r, o.t)) continue;
    const a = [N(r[0]), N(r[1])], b = [N(r[2]), N(r[3])], w = r[4] > r[5];
    for (const [side, won, diff] of [[a, w, r[4] - r[5]], [b, !w, r[5] - r[4]]]) for (const n of side) { const x = rec[n] = rec[n] || { W: 0, L: 0, D: 0 }; won ? x.W++ : x.L++; x.D += diff; }
  }
  const champs = aWon ? A : B, runners = aWon ? B : A;
  // MVP of the day: best points difference of everyone who played, then most wins, then a champion (as on Match Day)
  const mvp = Object.keys(rec).sort((p, q) => rec[q].D - rec[p].D || rec[q].W - rec[p].W || champs.includes(q) - champs.includes(p))[0];
  return { day: `W${o.w} D${o.d}`, w: o.w, d: o.d, champs, runners, ws: Math.max(f[4], f[5]), ls: Math.min(f[4], f[5]), rec, mvp, ts: o.ts };
};
// newest message first (one small request); the 12-hour history only if the newest is not the scorer's
const get = async (since) => {
  const r = await fetch('https://ntfy.sh/' + CH.t + '/json?poll=1&since=' + since); if (!r.ok) throw new Error(r.status);
  return (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((x) => x && x.event === 'message');
};
// newest scorer-signed update that is not "live ended", if it is a finished day
const findResult = async (ms) => {
  for (let i = ms.length - 1; i >= 0; i--) {
    if (!(await ok(ms[i].message))) continue;
    if (ms[i].time * 1000 < CH.hb) break;
    const tg = ms[i].tags || [];
    if (tg.includes('off')) continue;
    if (!tg.includes('done')) return null;
    try { return resultOf(await read(ms[i].message)); } catch (e) { return null; }
  }
  return null;
};
let lastId = '';
const check = async () => {
  try {
    let ms = await get('latest');
    if (ms.length && !(await ok(ms[ms.length - 1].message))) ms = await get('12h');
    let state = '', top = null;
    for (let i = ms.length - 1; i >= 0; i--) {
      if (!(await ok(ms[i].message))) continue;
      if (ms[i].time * 1000 < CH.hb) break;
      top = ms[i];
      if (Date.now() / 1000 - ms[i].time <= 5 * 3600) { const tg = ms[i].tags || []; state = tg.includes('off') ? '' : tg.includes('done') ? 'done' : 'live'; }
      break;
    }
    set(state);
    if (!top) { first(null); return; }
    if (top.id === lastId) { first(null); return; }
    lastId = top.id;
    const tg = top.tags || [];
    let res = null;
    if (tg.includes('done')) res = await findResult([top]);
    else if (tg.includes('off')) res = await findResult(await get('12h'));   // live was ended after the final: the result is just before
    const onSite = (x) => x.day === CH.sl || (CH.sf && x.champs.slice().sort().join('+') === CH.sf.c.join('+') && x.ws === CH.sf.w && x.ls === CH.sf.l);
    if (res && !onSite(res)) { first(res); dispatchEvent(new CustomEvent('bx-live-result', { detail: res })); }
    else first(null);
  } catch (e) { first(null); /* offline: leave things as they are */ }
};
check(); setInterval(() => { if (!document.hidden) check(); }, 120000);
})();"""


MD_CSS = r"""
:root { --bg: #080B12; --card: #111722; --card2: #161e2c; --line: rgba(255, 255, 255, .08); --fg: #EEF2F7; --mut: #8993A4;
  --lime: #C6FF00; --cyan: #00D9FF; --red: #FF4D6A; --amber: #FFB020; --h: "Orbitron", "Inter", sans-serif; --b: "Inter", ui-sans-serif, system-ui, sans-serif; color-scheme: dark; }
* { box-sizing: border-box; }
html { background: var(--bg); -webkit-text-size-adjust: 100%; }
body { margin: 0; min-height: 100vh; background: radial-gradient(70% 40% at 85% -5%, rgba(0, 217, 255, .12), transparent 70%), radial-gradient(60% 35% at 0% 10%, rgba(198, 255, 0, .07), transparent 70%), var(--bg);
  color: var(--fg); font: 15px/1.45 var(--b); font-feature-settings: "tnum"; padding-bottom: 90px; }
button, input, select { font: inherit; color: inherit; }
button { cursor: pointer; }
.md-top { position: sticky; top: 0; z-index: 20; background: #080b12; border-bottom: 1px solid var(--line); }
html { scroll-padding-top: 72px; }
.md-top-in { max-width: 980px; margin: 0 auto; height: 60px; padding: 0 16px; display: flex; align-items: center; gap: 12px; }
.md-back { display: inline-flex; align-items: center; gap: 8px; color: var(--mut); text-decoration: none; font-weight: 600; font-size: 14px; }
.md-back:hover { color: var(--fg); }
.md-back b { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 10px; background: var(--lime); color: #0a0f00; }
.md-back b svg { width: 20px; height: 20px; }
.md-brand { font: 900 15px/1 var(--h); letter-spacing: .14em; color: var(--fg); }
.md-brand i { font-style: normal; color: var(--lime); }
.md-top .md-sp { flex: 1; }
.md-prog[hidden], .md-live[hidden] { display: none !important; }
.md-live { display: inline-flex; align-items: center; gap: 7px; padding: 6px 10px; border-radius: 999px; background: rgba(255, 59, 92, .12); border: 1px solid rgba(255, 59, 92, .45); font: 800 11px/1 var(--h); letter-spacing: .14em; color: #ff8fa3; }
.md-live small { font: 600 11px/1 var(--b); letter-spacing: 0; color: var(--mut); }
.md-live i, .md-dot { position: relative; width: 8px; height: 8px; border-radius: 50%; background: #ff3b5c; flex: none; display: inline-block; }
/* the pulse is a ring that scales and fades (no repaint every frame) */
.md-live i::after, .md-dot::after { content: ""; position: absolute; inset: 0; border-radius: 50%; background: inherit; animation: md-ping 1.6s ease-out infinite; }
.md-btn .md-dot::after, .md-live.off i::after, .md-watch.done .md-dot::after { display: none; }
@keyframes md-ping { to { transform: scale(2.8); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .md-live i::after, .md-dot::after { animation: none; display: none; } }
.md-live.idle { background: rgba(255, 255, 255, .05); border-color: var(--line); color: var(--mut); }
.md-live.idle i { background: var(--mut); animation: none; }
.md-live.idle i::after { display: none; }
.md-live.off { background: rgba(255, 176, 32, .1); border-color: rgba(255, 176, 32, .4); color: var(--amber); }
.md-live.off i { background: var(--amber); animation: none; }
@keyframes md-pulse { 70% { box-shadow: 0 0 0 9px rgba(255, 59, 92, 0); } 100% { box-shadow: 0 0 0 0 rgba(255, 59, 92, 0); } }
.md-liveline { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 10px; font-size: 14px; }
.md-liveline b { font: 800 12px/1 var(--h); letter-spacing: .16em; color: #ff8fa3; }
.md-liveline span:nth-last-child(1 of :not(sr-fx)) { color: var(--mut); }
.md-lc.on { border-color: rgba(255, 59, 92, .35); background: linear-gradient(180deg, rgba(255, 59, 92, .07), transparent 50%), var(--card); }
.md-btn .md-dot { background: #0a0f00; animation: none; }
.md-watch { display: flex; align-items: center; gap: 10px; padding: 14px 16px; border-radius: 16px; text-decoration: none; color: var(--fg);
  background: linear-gradient(90deg, rgba(255, 59, 92, .2), rgba(255, 59, 92, .05)); border: 1px solid rgba(255, 59, 92, .5); }
.md-watch b { font: 800 12px/1 var(--h); letter-spacing: .16em; color: #ff8fa3; }
.md-watch span:not(.md-dot) { flex: 1; color: var(--mut); font-size: 14px; }
.md-popopts { display: grid; gap: 8px; }
.md-popo { display: flex; gap: 12px; align-items: flex-start; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--line); background: var(--card2); cursor: pointer; }
.md-popo input { margin-top: 3px; width: 18px; height: 18px; accent-color: var(--lime); flex: none; }
.md-popo span { display: grid; gap: 4px; min-width: 0; }
.md-popo b { font: 800 13px/1.2 var(--h); letter-spacing: .08em; text-transform: uppercase; }
.md-popo em { font-style: normal; font-size: 13px; color: var(--mut); }
.md-popo select { margin-top: 4px; height: 40px; max-width: 100%; padding: 0 10px; border-radius: 10px; border: 1px solid var(--line); background: #0d121b; color: var(--fg); font-size: 13.5px; }
.md-popo:has(input:checked) { border-color: rgba(198, 255, 0, .55); background: linear-gradient(180deg, rgba(198, 255, 0, .06), transparent), var(--card2); }
.md-watchrow { display: flex; flex-wrap: wrap; gap: 10px; align-items: stretch; }
.md-watchrow .md-watch { flex: 1 1 280px; }
.md-watchrow .md-btn { height: auto; min-height: 52px; }
.md-watch em { font-style: normal; font-size: 22px; color: #ff8fa3; }
.md-watch.done { background: linear-gradient(90deg, rgba(198, 255, 0, .16), rgba(198, 255, 0, .04)); border-color: rgba(198, 255, 0, .45); }
.md-watch.done b, .md-watch.done em { color: var(--lime); }
.md-watch.done .md-dot { background: var(--lime); animation: none; }
a.md-btn { color: inherit; }
.md-sc.ro b { display: grid; place-items: center; min-width: 58px; height: 52px; padding: 0 8px; border-radius: 12px; border: 1.5px solid var(--line); background: #0d121b; font: 800 22px/1 var(--h); }
.md-m.done .md-sc.ro b { border-color: rgba(198, 255, 0, .3); }
@media (max-width: 560px) { .md-live small { display: none; } }

.md-prog { display: flex; align-items: center; gap: 10px; font: 700 12px/1 var(--h); letter-spacing: .08em; color: var(--mut); }
.md-prog-bar { width: 90px; height: 6px; border-radius: 3px; background: rgba(255, 255, 255, .08); overflow: hidden; }
.md-prog-bar i { display: block; height: 100%; background: linear-gradient(90deg, var(--cyan), var(--lime)); border-radius: 3px; }
main { max-width: 980px; margin: 0 auto; padding: 18px 16px 0; display: grid; gap: 18px; }
.md-hero h1 { margin: 6px 0 4px; font: 900 clamp(26px, 6vw, 40px)/1.05 var(--h); letter-spacing: .04em; text-transform: uppercase; }
.md-hero h1 span { color: var(--lime); }
.md-hero p { margin: 0; color: var(--mut); }
.md-kick { font: 700 11px/1 var(--h); letter-spacing: .22em; color: var(--cyan); text-transform: uppercase; }
.md-card { background: linear-gradient(180deg, rgba(255, 255, 255, .025), transparent 40%), var(--card); border: 1px solid var(--line); border-radius: 20px; padding: 18px; }
.md-card > h2 { margin: 0 0 14px; display: flex; align-items: center; gap: 10px; font: 800 15px/1.2 var(--h); letter-spacing: .1em; text-transform: uppercase; }
.md-card > h2::before { content: ""; width: 5px; height: 18px; border-radius: 3px; background: linear-gradient(180deg, var(--lime), var(--cyan)); }
.md-card > h2 small { margin-left: auto; font: 600 12px/1 var(--b); letter-spacing: 0; text-transform: none; color: var(--mut); }
.md-note { margin: 10px 0 0; color: var(--mut); font-size: 13.5px; }
.md-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; }
.md-f { display: grid; gap: 6px; min-width: 0; }
.md-f > span { font: 700 10.5px/1 var(--h); letter-spacing: .16em; text-transform: uppercase; color: var(--mut); }
.md-in { height: 46px; padding: 0 12px; border-radius: 12px; border: 1px solid var(--line); background: var(--card2); min-width: 0; }
.md-in:focus { outline: 2px solid var(--cyan); outline-offset: 1px; }
.md-in.sm { width: 86px; }
/* players */
.md-pl { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 10px; }
.md-p { position: relative; display: grid; justify-items: center; gap: 6px; padding: 14px 8px 10px; border-radius: 16px; border: 1.5px solid var(--line); background: var(--card2); text-align: center; transition: border-color .15s ease, opacity .15s ease, background .15s ease; }
.md-p > button.md-tog { position: absolute; inset: 0; border: 0; background: transparent; border-radius: inherit; }
.md-p .md-av { width: 64px; height: 64px; }
.md-p b { font-size: 14.5px; }
.md-p em { font-style: normal; font-size: 12px; color: var(--mut); }
.md-p .md-rt { display: grid; justify-items: center; gap: 2px; min-height: 30px; }
.md-star { color: #FFD23F; letter-spacing: 1px; font-size: 13px; }
.md-star s { text-decoration: none; color: rgba(255, 255, 255, .15); }
.md-rt i { font-style: normal; font-size: 11px; font-weight: 700; }
.md-rt i.up { color: var(--lime); } .md-rt i.dn { color: var(--red); } .md-rt i.ov { color: var(--cyan); }
.md-p .md-chk { position: absolute; top: 8px; right: 8px; width: 22px; height: 22px; border-radius: 7px; border: 1.5px solid var(--mut); display: grid; place-items: center; color: #0a0f00; font-weight: 900; font-size: 13px; }
.md-p.on { border-color: rgba(198, 255, 0, .7); background: linear-gradient(180deg, rgba(198, 255, 0, .08), transparent 60%), var(--card2); }
.md-p.on .md-chk { background: var(--lime); border-color: var(--lime); }
.md-p:not(.on) { opacity: .55; }
.md-p:not(.on) .md-av { filter: grayscale(1); }
.md-p select { position: relative; z-index: 2; height: 32px; padding: 0 6px; border-radius: 9px; border: 1px solid var(--line); background: #0d121b; font-size: 12.5px; }
.md-p:not(.on) select { visibility: hidden; }
.md-p .md-gx { position: absolute; top: 6px; left: 6px; z-index: 2; width: 26px; height: 26px; border-radius: 8px; border: 1px solid var(--line); background: #0d121b; color: var(--mut); font-size: 17px; line-height: 1; display: grid; place-items: center; cursor: pointer; }
.md-p .md-gx:hover { color: var(--red); border-color: var(--red); }
.md-p select.md-grt, .md-add select.md-grt { color: #FFD23F; letter-spacing: 1px; }
.md-addt { cursor: pointer; border-style: dashed; color: var(--mut); font: inherit; opacity: 1 !important; align-content: center; min-height: 150px; }
.md-addt:hover, .md-addt:focus-visible { border-color: var(--cyan); color: var(--fg); }
.md-addt .md-plus { width: 52px; height: 52px; border-radius: 50%; border: 2px dashed currentColor; display: grid; place-items: center; font-size: 28px; font-weight: 300; color: var(--cyan); }
.md-add { opacity: 1 !important; gap: 8px; border-color: rgba(0, 217, 255, .6) !important; background: var(--card2) !important; }
.md-add .md-in { height: 38px; width: 100%; text-align: center; }
.md-add select { visibility: visible !important; width: 100%; }
.md-p:not(.on) select.md-grt { visibility: visible; }
.md-addb { display: flex; gap: 6px; width: 100%; }
.md-addb .md-btn { flex: 1; min-width: 0; padding: 0 8px; height: 36px; }
.md-av { display: block; border-radius: 50%; object-fit: cover; background: #1c2433; border: 2px solid rgba(255, 255, 255, .12); flex: none; }
/* steppers / segmented */
.md-step { display: inline-flex; align-items: center; border: 1px solid var(--line); border-radius: 12px; background: var(--card2); overflow: hidden; height: 46px; }
.md-step button { width: 46px; height: 100%; border: 0; background: transparent; font-size: 22px; font-weight: 700; }
.md-step button:hover { background: rgba(255, 255, 255, .06); }
.md-step output { min-width: 40px; text-align: center; font: 800 20px/1 var(--h); }
.md-seg { display: inline-flex; padding: 4px; gap: 4px; border-radius: 12px; border: 1px solid var(--line); background: var(--card2); }
.md-seg button { min-width: 44px; height: 38px; border: 0; border-radius: 9px; background: transparent; font: 800 15px/1 var(--h); }
.md-seg button[aria-pressed="true"] { background: var(--lime); color: #0a0f00; }
.md-seg button:disabled { opacity: .25; cursor: not-allowed; }
.md-chkline { display: flex; align-items: center; gap: 10px; min-height: 46px; font-size: 14px; }
.md-chkline input { width: 20px; height: 20px; accent-color: var(--lime); }
.md-sum { margin-top: 14px; padding: 12px 14px; border-radius: 14px; background: rgba(0, 217, 255, .07); border: 1px solid rgba(0, 217, 255, .25); font-size: 14px; }
.md-sum b { color: var(--cyan); }
.md-err { margin-top: 12px; padding: 12px 14px; border-radius: 14px; background: rgba(255, 77, 106, .1); border: 1px solid rgba(255, 77, 106, .4); color: #ffc2cc; font-size: 14px; }
/* buttons */
.md-btns { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }
.md-btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; height: 48px; padding: 0 18px; border-radius: 13px; border: 1px solid var(--line); background: var(--card2);
  font: 800 13px/1 var(--h); letter-spacing: .1em; text-transform: uppercase; text-decoration: none; }
.md-btn:hover { border-color: rgba(255, 255, 255, .25); }
.md-btn.go { background: var(--lime); border-color: var(--lime); color: #0a0f00; box-shadow: 0 0 22px rgba(198, 255, 0, .3); }
.md-btn.cy { background: var(--cyan); border-color: var(--cyan); color: #001318; }
.md-btn.warn { color: #ffb3c0; border-color: rgba(255, 77, 106, .35); }
.md-btn svg { width: 18px; height: 18px; }
.md-btn:disabled { opacity: .4; cursor: not-allowed; }
/* stats chips */
.md-stats { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.md-stat { padding: 7px 11px; border-radius: 10px; background: var(--card2); border: 1px solid var(--line); font-size: 12.5px; color: var(--mut); }
.md-stat b { color: var(--fg); font-family: var(--h); }
.md-stat.ok b { color: var(--lime); }
.md-stat.bad b { color: var(--amber); }
/* matches */
.md-ms { display: grid; gap: 10px; }
.md-m { border: 1px solid var(--line); border-radius: 16px; background: var(--card2); padding: 12px; display: grid; gap: 10px; }
.md-m-h { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--mut); }
.md-m-h b { font: 800 12px/1 var(--h); letter-spacing: .14em; color: var(--fg); text-transform: uppercase; }
.md-m-h .md-sp { flex: 1; }
.md-m-h .md-tag { padding: 4px 8px; border-radius: 7px; background: rgba(255, 255, 255, .06); }
.md-m-b { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 10px; }
.md-t { display: flex; align-items: center; gap: 10px; min-width: 0; padding: 8px; border-radius: 12px; border: 1px solid transparent; }
.md-t.r { flex-direction: row-reverse; text-align: right; }
.md-t .md-avs { display: flex; flex: none; }
.md-t .md-avs .md-av { width: 38px; height: 38px; }
.md-t .md-avs .md-av + .md-av { margin-left: -12px; }
.md-t .md-nm { display: grid; min-width: 0; font-weight: 700; font-size: 14px; line-height: 1.25; }
.md-t .md-nm span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.md-t.win { border-color: rgba(198, 255, 0, .55); background: rgba(198, 255, 0, .07); }
.md-t.win .md-nm { color: var(--lime); }
.md-t.lose { opacity: .6; }
.md-sc { display: flex; align-items: center; gap: 6px; }
.md-sc input { width: 58px; height: 52px; text-align: center; border-radius: 12px; border: 1.5px solid var(--line); background: #0d121b; font: 800 22px/1 var(--h); -moz-appearance: textfield; }
.md-sc input::-webkit-outer-spin-button, .md-sc input::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.md-sc input:focus { outline: none; border-color: var(--cyan); box-shadow: 0 0 0 3px rgba(0, 217, 255, .25); }
.md-sc i { color: var(--mut); font-style: normal; }
.md-m.done { border-color: rgba(198, 255, 0, .25); }
.md-m-f { font-size: 12.5px; color: var(--mut); display: flex; flex-wrap: wrap; gap: 4px 12px; }
.md-m-f .w { color: var(--amber); }
.md-pv .md-m-b { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); }
.md-vs { font: 900 13px/1 var(--h); color: var(--mut); letter-spacing: .1em; }
/* tables */
.md-tbl { width: 100%; border-collapse: separate; border-spacing: 0 4px; font-size: 14px; }
.md-tbl th { padding: 6px 8px; text-align: right; font: 700 10.5px/1 var(--h); letter-spacing: .12em; text-transform: uppercase; color: var(--mut); }
.md-tbl th:nth-child(2), .md-tbl td:nth-child(2) { text-align: left; }
.md-tbl td { padding: 8px; text-align: right; background: var(--card2); }
.md-tbl td:first-child { border-radius: 10px 0 0 10px; text-align: center; font: 800 13px/1 var(--h); color: var(--mut); width: 40px; }
.md-tbl td:last-child { border-radius: 0 10px 10px 0; }
.md-tbl td.p { display: flex; align-items: center; gap: 9px; font-weight: 700; }
.md-tbl td.p .md-av { width: 28px; height: 28px; }
.md-tbl .pos { color: var(--lime); font-weight: 700; }
.md-tbl .neg { color: var(--red); font-weight: 700; }
.md-tbl tr.top td:first-child { color: var(--lime); }
.md-tbl tr.out td { opacity: .5; }
.md-tbl-wrap { overflow-x: auto; }
/* champions */
.md-champ { position: relative; overflow: hidden; text-align: center; padding: 26px 18px; border-radius: 22px; border: 1px solid rgba(198, 255, 0, .5);
  background: radial-gradient(80% 90% at 50% 0%, rgba(198, 255, 0, .22), transparent 70%), var(--card); }
.md-champ .md-kick { color: var(--lime); }
.md-champ h2 { margin: 10px 0 6px; font: 900 clamp(22px, 5.5vw, 34px)/1.1 var(--h); text-transform: uppercase; letter-spacing: .04em; }
.md-champ .md-avs { display: flex; justify-content: center; margin: 14px 0 6px; }
.md-champ .md-av { width: 84px; height: 84px; border: 3px solid var(--lime); box-shadow: 0 0 26px rgba(198, 255, 0, .45); }
.md-champ .md-av + .md-av { margin-left: -14px; }
.md-champ p { margin: 0; color: var(--mut); }
.md-champ .md-btns { justify-content: center; }
.md-hist { display: grid; gap: 8px; }
.md-hist-i { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 12px; background: var(--card2); border: 1px solid var(--line); font-size: 13.5px; }
.md-hist-i b { font-family: var(--h); font-size: 12.5px; letter-spacing: .06em; }
.md-hist-i span { flex: 1; color: var(--mut); min-width: 0; }
.md-hist-i button { height: 34px; padding: 0 12px; border-radius: 9px; border: 1px solid var(--line); background: #0d121b; font: 800 11px/1 var(--h); letter-spacing: .1em; }
.md-foot { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; padding: 8px 0 20px; }
.md-toast { position: fixed; left: 50%; bottom: 22px; z-index: 50; transform: translateX(-50%); padding: 12px 16px; border-radius: 12px; background: #1b2434; border: 1px solid var(--line);
  box-shadow: 0 12px 40px rgba(0, 0, 0, .5); font-size: 14px; animation: md-t .25s ease-out both; }
@keyframes md-t { from { opacity: 0; transform: translate(-50%, 10px); } }
@media (max-width: 560px) {
  .md-card { padding: 14px; border-radius: 18px; }
  /* one row on phones too: team A | score | team B, avatars above the names */
  .md-m-b, .md-pv .md-m-b { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); gap: 6px; }
  .md-t, .md-t.r { flex-direction: column; justify-content: center; text-align: center; gap: 6px; padding: 8px 4px; align-self: stretch; }
  .md-t .md-avs .md-av { width: 36px; height: 36px; }
  .md-t .md-nm { font-size: 13px; justify-items: center; width: 100%; }
  .md-sc { justify-content: center; gap: 4px; }
  .md-sc input, .md-sc.ro b { width: 46px; min-width: 46px; height: 48px; font-size: 20px; padding: 0; border-radius: 11px; }
  .md-pl { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .md-prog-bar { width: 54px; }
  .md-tbl { font-size: 13px; }
  .md-tbl td, .md-tbl th { padding: 7px 5px; }
}
/* on court now: the match being played, its live score, who is next */
.md-now { position: relative; overflow: hidden; padding: 16px; border-radius: 20px; border: 1px solid rgba(0, 217, 255, .35);
  background: radial-gradient(90% 120% at 50% -20%, rgba(0, 217, 255, .16), transparent 60%), var(--card); }
.md-now.play { border-color: rgba(255, 59, 92, .5); background: radial-gradient(90% 120% at 50% -20%, rgba(255, 59, 92, .16), transparent 60%), var(--card); }
.md-now-h { display: flex; align-items: center; gap: 8px; font: 800 11px/1.2 var(--h); letter-spacing: .18em; text-transform: uppercase; color: var(--cyan); }
.md-now.play .md-now-h { color: #ff8fa3; }
.md-now-h .md-sp { flex: 1; }
.md-now-h small { font: 600 12px/1.3 var(--b); letter-spacing: 0; text-transform: none; color: var(--mut); text-align: right; }
.md-board { display: grid; gap: 8px; margin-top: 14px; }
.md-tm { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 16px; background: rgba(8, 11, 18, .45); border: 1px solid var(--line); }
.md-tm.lead { border-color: rgba(198, 255, 0, .45); background: rgba(198, 255, 0, .06); }
.md-tm .md-avs { display: flex; }
.md-tm .md-av { width: 46px; height: 46px; }
.md-tm .md-av + .md-av { margin-left: -14px; }
.md-tm .nm { display: grid; min-width: 0; font-weight: 800; font-size: 15px; line-height: 1.25; }
.md-tm .nm span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.md-tm.lead .nm { color: var(--lime); }
.md-tm .sc { min-width: 1.6em; text-align: right; font: 900 44px/1 var(--h); }
.md-tm.lead .sc { color: var(--lime); }
.md-tm .sc.bump { animation: md-bump .5s ease-out; }
@keyframes md-bump { 30% { transform: scale(1.25); } }
.md-tm.has-pts { grid-template-columns: auto minmax(0, 1fr) auto auto; }
.md-pts { display: flex; gap: 6px; }
.md-pt { height: 52px; min-width: 60px; border-radius: 14px; border: 1px solid rgba(198, 255, 0, .5); background: rgba(198, 255, 0, .12); color: var(--lime); font: 900 18px/1 var(--h); touch-action: manipulation; }
.md-pt.minus { min-width: 42px; border-color: var(--line); background: var(--card2); color: var(--mut); font-size: 15px; }
.md-pt:active { transform: scale(.96); }
.md-next { margin-top: 14px; display: grid; gap: 6px; font-size: 13.5px; color: var(--mut); }
/* stages of the day */
.md-steps { display: flex; align-items: center; gap: 6px; margin: 4px 0 14px; overflow-x: auto; scrollbar-width: none; }
.md-steps::-webkit-scrollbar { display: none; }
.md-steps { overflow: visible; min-width: 0; max-width: 100%; }
.md-st-row { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; overflow-x: auto; scrollbar-width: none; }
.md-st-row::-webkit-scrollbar { display: none; }
.md-st-row > b { flex: 1 1 10px; min-width: 10px; height: 2px; border-radius: 2px; background: var(--line); }
@media (max-width: 600px) { .md-st-row { gap: 4px; } .md-st-row > b { min-width: 4px; } }
.md-stepback { flex: none; display: inline-flex; align-items: center; gap: 6px; height: 34px; padding: 0 14px 0 10px; margin-right: 4px; cursor: pointer; color: var(--fg);
  font: 800 11px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; border: 1px solid rgba(255, 176, 32, .55); background: linear-gradient(90deg, rgba(255, 176, 32, .18), rgba(255, 176, 32, .05));
  clip-path: polygon(10px 0, 100% 0, 100% 100%, 10px 100%, 0 50%); padding-left: 16px; }
.md-stepback span { font: 900 18px/1 var(--b); color: var(--amber); margin-top: -2px; }
.md-stepback em { font-style: normal; }
.md-stepback:hover { background: rgba(255, 176, 32, .28); }
.md-backbar { display: flex; justify-content: center; padding: 10px 0 2px; }
.md-backbar .md-stepback { height: 50px; padding: 0 28px 0 32px; margin: 0; font-size: 13px; text-decoration: none; }
.md-backbar .md-stepback span { font-size: 22px; }
@media (max-width: 600px) { .md-backbar .md-stepback { height: 48px; width: 100%; justify-content: center; font-size: 12px; letter-spacing: .12em; padding: 0 20px 0 26px; } }
.md-stepback:focus-visible { outline: 2px solid var(--amber); outline-offset: 2px; }
@media (max-width: 600px) { .md-stepback { height: 30px; padding: 0 10px 0 14px; font-size: 9.5px; letter-spacing: .08em; } .md-stepback span { font-size: 16px; } }
.md-steps > b { flex: 1 1 10px; min-width: 10px; height: 2px; border-radius: 2px; background: var(--line); }
.md-st { display: inline-flex; align-items: center; gap: 7px; flex: none; padding: 7px 12px 7px 7px; border-radius: 999px; border: 1px solid var(--line); background: var(--card2);
  font: 700 11px/1 var(--h); letter-spacing: .12em; text-transform: uppercase; color: var(--mut); }
.md-st i { display: grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; font-style: normal; font-size: 11px; background: rgba(255, 255, 255, .08); color: var(--fg); }
.md-st.done { color: var(--lime); border-color: rgba(198, 255, 0, .35); }
.md-st.done i { background: var(--lime); color: #0a0f00; }
.md-st.now { color: var(--fg); border-color: var(--cyan); box-shadow: 0 0 16px rgba(0, 217, 255, .25); }
.md-st.now i { background: var(--cyan); color: #001318; }
@media (max-width: 600px) { .md-steps { gap: 4px; } .md-steps > b { min-width: 4px; } .md-st { gap: 5px; padding: 5px 8px 5px 5px; font-size: 9.5px; letter-spacing: .05em; } .md-st i { width: 17px; height: 17px; font-size: 10px; } }
/* correcting a score */
.md-edit { display: inline-flex; align-items: center; gap: 5px; margin-left: auto; height: 30px; padding: 0 11px; border-radius: 9px; border: 1px solid var(--line); background: rgba(255, 255, 255, .04);
  color: var(--fg); font: 700 12px/1 var(--b); cursor: pointer; }
.md-edit:hover { border-color: var(--cyan); color: var(--cyan); }
.md-edit svg, .md-btn svg.ed { width: 14px; height: 14px; }
.md-m-f { align-items: center; }
.md-last { margin-top: 12px; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; align-items: center; gap: 10px; font-size: 13.5px; color: var(--mut); }
.md-last b { color: var(--fg); }
.md-last em { font: 700 10.5px/1 var(--h); font-style: normal; letter-spacing: .16em; text-transform: uppercase; color: var(--cyan); margin-right: 8px; }
.md-now.fix { border-color: rgba(255, 176, 32, .6); background: radial-gradient(90% 120% at 50% -20%, rgba(255, 176, 32, .14), transparent 60%), var(--card); }
.md-now.fix .md-now-h { color: var(--amber); }
.md-fix { margin-top: 14px; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.md-fix p { margin: 0; flex: 1 1 200px; color: var(--mut); font-size: 13.5px; }
.md-now.gold { border-color: rgba(255, 210, 63, .55); background: radial-gradient(90% 120% at 50% -20%, rgba(255, 210, 63, .14), transparent 60%), var(--card); }
.md-now.gold .md-now-h { color: #FFD23F; }
/* moving on to the next stage */
.md-step-cta { margin-top: 14px; padding: 14px; border-radius: 16px; border: 1px solid rgba(198, 255, 0, .35); background: rgba(198, 255, 0, .06); }
.md-step-cta p { margin: 0 0 4px; font-size: 14px; color: var(--fg); }
.md-step-cta .md-btn { margin-top: 10px; }
.md-step-cta .md-btns .md-btn { margin-top: 0; }
.md-step-cta.gold { border-color: rgba(255, 210, 63, .45); background: rgba(255, 210, 63, .07); }
.md-next b { color: var(--fg); font-weight: 700; }
.md-next em { font: 700 10.5px/1 var(--h); font-style: normal; letter-spacing: .16em; text-transform: uppercase; color: var(--cyan); margin-right: 8px; }
.md-now .md-note { margin-top: 10px; }
.md-m.inplay { border-color: rgba(255, 59, 92, .45); }
.md-m-f .p { color: #ff8fa3; font-weight: 700; }
.md-m.flash { animation: md-flash 1.8s ease-out; }
@keyframes md-flash { 0%, 35% { box-shadow: 0 0 0 2px var(--lime), 0 0 30px rgba(198, 255, 0, .4); } }
@media (max-width: 560px) {
  .md-tm { gap: 10px; padding: 9px 10px; }
  .md-tm .md-av { width: 38px; height: 38px; }
  .md-tm .md-av + .md-av { margin-left: -12px; }
  .md-tm .nm { font-size: 13.5px; }
  .md-tm .sc { font-size: 36px; }
  .md-tm.has-pts { grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: "av nm sc" "pt pt pt"; }
  .md-tm.has-pts .md-avs { grid-area: av; } .md-tm.has-pts .nm { grid-area: nm; } .md-tm.has-pts .sc { grid-area: sc; }
  .md-tm.has-pts .md-pts { grid-area: pt; }
  .md-tm.has-pts .md-pt { flex: 1; }
  .md-tm.has-pts .md-pt.minus { flex: 0 0 64px; }
}
@media (prefers-reduced-motion: reduce) { .md-tm .sc.bump, .md-m.flash { animation: none; } }
.md-login { display: grid; gap: 12px; max-width: 420px; }
.md-toplogin { margin-top: 14px; }
.md-adopt { flex-wrap: wrap; }
.md-adopt .md-watch { flex: 1 1 260px; cursor: default; }
.md-login .md-in { width: 100%; }
.md-login .md-err { margin: 0; }
.md-by { display: inline-block; margin-top: 6px; font-size: 13px; color: var(--mut); }
.md-by b { color: var(--fg); }
/* =====================================================================
   HOLO PLAYER CARDS — angled frame, light running round the edge, sheen across the photo
   ===================================================================== */
.pk { --cut: 13px; --tc: #00D9FF; --tc2: #C6FF00; position: relative; width: 100%; aspect-ratio: 5 / 7.2; isolation: isolate; overflow: hidden;
  clip-path: polygon(var(--cut) 0, 100% 0, 100% calc(100% - var(--cut)), calc(100% - var(--cut)) 100%, 0 100%, 0 var(--cut));
  background: linear-gradient(160deg, var(--tc), rgba(255, 255, 255, .1) 42%, rgba(255, 255, 255, .04) 58%, var(--tc2)); }
.pk-ring { position: absolute; left: 50%; top: 50%; width: 190%; aspect-ratio: 1; margin: -95% 0 0 -95%; z-index: 0;
  background: conic-gradient(from 0deg, transparent 0 58%, var(--tc) 70%, #fff 75%, var(--tc2) 80%, transparent 92%); animation: pk-spin 4.6s linear infinite var(--d, 0ms); }
.pk-in { position: absolute; inset: 2px; z-index: 1; overflow: hidden; background: #0b1018;
  clip-path: polygon(calc(var(--cut) - 1px) 0, 100% 0, 100% calc(100% - var(--cut) + 1px), calc(100% - var(--cut) + 1px) 100%, 0 100%, 0 calc(var(--cut) - 1px)); }
.pk-in img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: 50% 30%; }
.pk-sheen { position: absolute; top: -10%; bottom: -10%; left: -20%; width: 60%; background: linear-gradient(100deg, transparent, rgba(255, 255, 255, .22) 45%, rgba(255, 255, 255, .05) 55%, transparent);
  transform: translateX(-130%) skewX(-12deg); animation: pk-sheen 5.2s ease-in-out infinite var(--d, 0ms); pointer-events: none; }
.pk-plate { position: absolute; left: 0; right: 0; bottom: 0; display: grid; gap: 2px; padding: 22px 8px 9px;
  background: linear-gradient(180deg, transparent, rgba(5, 8, 14, .78) 38%, rgba(5, 8, 14, .95)); }
.pk-plate::after { content: ""; position: absolute; left: 8px; bottom: 4px; width: 46%; height: 2px; border-radius: 2px; background: linear-gradient(90deg, var(--tc), var(--tc2)); }
.pk-nm { font: 900 clamp(9.5px, 2.6vw, 13px)/1.08 var(--h); letter-spacing: .05em; text-transform: uppercase; overflow-wrap: anywhere; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.pk-sub { font: 700 10px/1.15 var(--b); color: #b7c0cf; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pk-badge { position: absolute; top: 5px; right: 5px; z-index: 2; padding: 4px 6px 3px; border-radius: 6px; font: 900 9.5px/1 var(--h); letter-spacing: .08em; color: #05080e; background: linear-gradient(135deg, var(--tc), var(--tc2)); }
.pk.ta { --tc: #00D9FF; --tc2: #C6FF00; }
.pk.tb { --tc: #FF3B7F; --tc2: #FFB020; }
.pk.gold { --tc: #FFE27A; --tc2: #FF9F1C; }
.pk.mvp { --tc: #C6FF00; --tc2: #FFE27A; }
@keyframes pk-spin { to { transform: rotate(360deg); } }
@keyframes pk-sheen { 0%, 55% { transform: translateX(-130%) skewX(-12deg); } 80%, 100% { transform: translateX(260%) skewX(-12deg); } }

/* on court now: two card pairs, a big score each, VS between */
.md-board { display: grid; gap: 0; margin-top: 14px; }
.md-tm { display: grid; grid-template-columns: minmax(0, 190px) minmax(0, 1fr); align-items: center; gap: 14px; padding: 10px; border-radius: 18px; background: rgba(8, 11, 18, .45); border: 1px solid var(--line); transition: border-color .3s ease, background-color .3s ease; }
.md-tm.lead { border-color: rgba(198, 255, 0, .5); background: rgba(198, 255, 0, .06); }
.md-tm-c { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.md-tm-r { display: grid; justify-items: center; align-content: center; gap: 10px; }
.md-tm .sc { font: 900 clamp(44px, 13vw, 64px)/1 var(--h); letter-spacing: .02em; }
.md-tm.lead .sc { color: var(--lime); }
.md-tm .sc { text-align: center; min-width: 0; }
.md-tm .sc.bump { animation: md-bump .5s ease-out; }
.md-tm .md-pts { display: flex; gap: 6px; width: 100%; max-width: 220px; }
.md-tm .md-pt { flex: 1; } .md-tm .md-pt.minus { flex: 0 0 46px; }
.md-vsbar { position: relative; display: grid; place-items: center; height: 26px; margin: 2px 0; }
.md-vsbar::before { content: ""; position: absolute; left: 10%; right: 10%; top: 50%; height: 1px; background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .22), transparent); }
.md-vsbar b { position: relative; padding: 4px 12px; border-radius: 999px; font: 900 11px/1 var(--h); letter-spacing: .2em; color: #05080e; background: linear-gradient(90deg, var(--cyan), #FF3B7F); }
@media (max-width: 560px) {
  .md-tm { grid-template-columns: minmax(0, 168px) minmax(0, 1fr); gap: 10px; padding: 8px; }
  .md-tm .md-pt { min-width: 0; height: 48px; }
}

/* on court now, one row: team A | score box | team B */
.md-board.md-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr) minmax(0, 1fr); align-items: stretch; gap: 10px; margin-top: 14px; }
.md-side { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; align-content: center; padding: 8px; border-radius: 18px; background: rgba(8, 11, 18, .45); border: 1px solid var(--line); transition: border-color .3s ease, background-color .3s ease; }
.md-side.a { border-color: rgba(0, 217, 255, .28); } .md-side.b { border-color: rgba(255, 59, 127, .28); }
.md-side.lead { border-color: rgba(198, 255, 0, .55); background: rgba(198, 255, 0, .06); }
.md-scbox { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; align-content: center; gap: 8px 18px; padding: 12px 10px; border-radius: 18px;
  background: linear-gradient(180deg, rgba(255, 255, 255, .05), rgba(8, 11, 18, .55)); border: 1px solid rgba(255, 255, 255, .14); box-shadow: inset 0 1px 0 rgba(255, 255, 255, .06); }
.md-sc-k { position: relative; display: grid; justify-items: stretch; gap: 8px; min-width: 0; }
.md-sc-k.b::before { content: ""; position: absolute; left: -10px; top: 4px; height: 1.1em; width: 2px; font-size: clamp(40px, 7vw, 72px); border-radius: 2px; background: rgba(255, 255, 255, .22); }
.md-sc-k .sc { display: block; text-align: center; font: 900 clamp(40px, 7vw, 72px)/1 var(--h); letter-spacing: .02em; padding: 4px 0 2px; }
.md-sc-k.a .sc { color: #7fecff; } .md-sc-k.b .sc { color: #ff8fb6; }
.md-sc-k.lead .sc { color: var(--lime); text-shadow: 0 0 22px rgba(198, 255, 0, .35); }
.md-sc-k .sc.bump { animation: md-bump .5s ease-out; }
.md-sc-k .md-pt { width: 100%; min-width: 0; height: 52px; }
.md-sc-k .md-pt.minus { height: 38px; }
.md-sc-vs { grid-column: 1 / -1; order: -1; display: grid; justify-items: center; }
.md-sc-vs b { padding: 4px 8px; border-radius: 999px; font: 900 10px/1 var(--h); letter-spacing: .16em; color: #05080e; background: linear-gradient(90deg, var(--cyan), #FF3B7F); }
@media (max-width: 720px) {
  .md-board.md-row { grid-template-columns: minmax(0, .78fr) minmax(0, 1.1fr) minmax(0, .78fr); gap: 6px; }
  .md-side { grid-template-columns: 1fr; gap: 5px; padding: 5px; border-radius: 14px; }
  .md-scbox { padding: 10px 6px; gap: 6px 14px; border-radius: 14px; }
  .md-sc-k.b::before { left: -8px; font-size: clamp(32px, 10vw, 48px); }
  .md-sc-k { gap: 6px; }
  .md-sc-k .sc { font-size: clamp(32px, 10vw, 48px); }
  .md-sc-k .md-pt { height: 50px; font-size: 17px; border-radius: 12px; }
  .md-sc-k .md-pt.minus { height: 36px; font-size: 13px; }
  .md-sc-vs b { padding: 3px 5px; font-size: 8.5px; letter-spacing: .1em; }
  .md-side .pk-sub { font-size: 9px; }
}
/* phones: the score box gets the width it needs, so two-digit scores and the +1/−1 buttons stay inside it */
.md-sc-k { grid-template-columns: minmax(0, 1fr); container-type: inline-size; }
.md-sc-k .sc { font-size: min(clamp(40px, 7vw, 72px), 58cqi); white-space: nowrap; }
.md-sc-k.b::before { font-size: min(clamp(40px, 7vw, 72px), 58cqi); }
@media (max-width: 720px) {
  .md-board.md-row { grid-template-columns: minmax(0, .72fr) minmax(0, 1.25fr) minmax(0, .72fr); gap: 6px; }
  .md-scbox { gap: 6px 12px; padding: 10px 7px; }
  .md-sc-k .sc { font-size: min(46px, 58cqi); }
  .md-sc-k.b::before { left: -7px; font-size: min(46px, 58cqi); }
  .md-sc-k .md-pt { height: 46px; font-size: 16px; }
  .md-sc-k .md-pt.minus { height: 34px; }
}
@media (max-width: 380px) {
  .md-now { padding: 12px; }
  .md-board.md-row { gap: 5px; }
}

/* champions section on the page (stays after the show) */
.md-champ .md-cards { display: flex; justify-content: center; gap: 10px; margin: 16px auto 8px; }
.md-champ .md-cards .pk { width: min(150px, 38vw); }
.md-mvp { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 14px; align-items: center; max-width: 360px; margin: 18px auto 4px; padding: 12px; border-radius: 16px; text-align: left;
  background: linear-gradient(90deg, rgba(198, 255, 0, .1), rgba(255, 226, 122, .05)); border: 1px solid rgba(198, 255, 0, .35); }
.md-mvp .md-kick { color: var(--lime); }
.md-mvp > div > b { display: block; margin: 6px 0 2px; font: 900 18px/1.1 var(--h); text-transform: uppercase; }
.md-mvp > div > span { color: var(--mut); font-size: 13px; }

/* =====================================================================
   REVEALS — knockout, final, champions + MVP (full screen, tap to close)
   ===================================================================== */
.rv { position: fixed; inset: 0; z-index: 80; display: flex; flex-direction: column; padding: 18px; overflow-y: auto; -webkit-overflow-scrolling: touch; animation: rv-in .35s ease-out both; }
.rv-bg { position: fixed; inset: 0; background: radial-gradient(90% 70% at 50% 38%, #142038, #070a12 62%, #04060b); }
.rv.gone { animation: rv-out .3s ease-in both; }
.rv-in { position: relative; margin: auto; width: min(760px, 100%); text-align: center; perspective: 1100px; padding: 8px 0 20px; }
.rv-kick { font: 800 12px/1 var(--h); letter-spacing: .34em; color: var(--cyan); text-transform: uppercase; animation: rv-up .6s ease-out .1s both; }
.rv-t { margin: 10px 0 18px; font: 900 clamp(34px, 10vw, 72px)/.95 var(--h); letter-spacing: .04em; text-transform: uppercase;
  background: linear-gradient(90deg, #fff, var(--cyan) 45%, var(--lime)); -webkit-background-clip: text; background-clip: text; color: transparent; animation: rv-slam .7s cubic-bezier(.2, .9, .25, 1.15) .2s both; }
.rv-m { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 12px; margin: 0 auto 14px; max-width: 640px; }
.rv-m + .rv-m { margin-top: 18px; }
.rv-team { display: grid; gap: 8px; }
.rv-team .rv-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.rv-team .rv-cards .pk { animation: rv-deal .85s cubic-bezier(.2, .9, .25, 1.15) var(--d, 0ms) both; }
.rv-team > span { font: 800 11px/1.2 var(--h); letter-spacing: .14em; text-transform: uppercase; color: var(--mut); animation: rv-up .5s ease-out var(--d2, 900ms) both; }
.rv-vs { font: 900 clamp(22px, 6vw, 40px)/1 var(--h); color: #fff; animation: rv-pop .6s cubic-bezier(.2, .9, .25, 1.5) var(--dv, 1000ms) both; }
.rv-vs i { font-style: normal; background: linear-gradient(180deg, var(--cyan), #FF3B7F); -webkit-background-clip: text; background-clip: text; color: transparent; }
.rv-sub { margin: 8px auto 0; max-width: 520px; color: #c2cad8; font-size: 14px; animation: rv-up .5s ease-out 1.3s both; }
.rv-x { margin-top: 20px; height: 46px; padding: 0 22px; border-radius: 13px; border: 1px solid rgba(255, 255, 255, .2); background: rgba(255, 255, 255, .06); font: 800 12px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; animation: rv-up .5s ease-out 1.5s both; }
.rv-final .rv-t { background-image: linear-gradient(90deg, #fff, #FFE27A 45%, #FF9F1C); }
.rv-final .rv-kick { color: #FFE27A; }
/* champions */
.rv-champ .rv-kick { color: #FFE27A; }
.rv-champ .rv-t { background-image: linear-gradient(90deg, #FFF5CC, #FFE27A 40%, #FF9F1C); }
.rv-rays { position: absolute; left: 50%; top: 34%; width: 900px; height: 900px; margin: -450px 0 0 -450px; border-radius: 50%; pointer-events: none;
  background: repeating-conic-gradient(rgba(255, 226, 122, .13) 0 8deg, transparent 8deg 22deg); animation: rv-rays 24s linear infinite, rv-in 1s ease-out both;
  -webkit-mask: radial-gradient(closest-side, #000 25%, transparent); mask: radial-gradient(closest-side, #000 25%, transparent); }
.rv-crown { display: block; width: 46px; height: 46px; margin: 0 auto 6px; color: #FFE27A; animation: rv-pop .6s cubic-bezier(.2, .9, .25, 1.5) .3s both; }
.rv-pair { display: flex; justify-content: center; gap: 12px; }
.rv-pair .pk { width: min(200px, 40vw); animation: rv-rise 1s cubic-bezier(.2, .9, .25, 1.12) var(--d, 0ms) both; }
.rv-score { margin: 16px 0 0; font: 900 clamp(26px, 7vw, 40px)/1 var(--h); color: #FFE27A; animation: rv-up .5s ease-out 1.2s both; }
.rv-score small { display: block; margin-top: 8px; font: 600 14px/1.3 var(--b); color: #c2cad8; }
.rv-mvp { display: grid; grid-template-columns: minmax(0, 130px) minmax(0, 1fr); align-items: center; gap: 16px; max-width: 420px; margin: 24px auto 0; padding: 14px; border-radius: 18px; text-align: left;
  background: linear-gradient(100deg, rgba(198, 255, 0, .14), rgba(255, 226, 122, .06)); border: 1px solid rgba(198, 255, 0, .45); animation: rv-slide .8s cubic-bezier(.2, .9, .25, 1.1) 2.4s both; }
.rv-mvp .pk { animation: rv-deal .85s cubic-bezier(.2, .9, .25, 1.15) 2.6s both; }
.rv-mvp em { display: block; font: 900 12px/1 var(--h); font-style: normal; letter-spacing: .26em; color: var(--lime); }
.rv-mvp > div > b { display: block; margin: 8px 0 4px; font: 900 clamp(20px, 5.5vw, 28px)/1.05 var(--h); text-transform: uppercase; }
.rv-mvp > div > span { color: #c2cad8; font-size: 13.5px; line-height: 1.4; }
.rv-conf { position: fixed; inset: 0; pointer-events: none; overflow: hidden; }
.rv-conf i { position: absolute; top: -20px; width: 8px; height: 14px; border-radius: 2px; background: var(--c); animation: rv-fall var(--t, 3.2s) linear var(--d, 0ms) both; }
.rv-btns { display: flex; justify-content: center; flex-wrap: wrap; gap: 10px; margin-top: 18px; animation: rv-up .5s ease-out 3s both; }
.rv-btns .md-btn { min-width: 150px; }
.rv-btns .rv-x { margin-top: 0; height: 48px; }
@keyframes rv-in { from { opacity: 0; } }
@keyframes rv-out { to { opacity: 0; } }
@keyframes rv-up { from { opacity: 0; transform: translateY(14px); } }
@keyframes rv-slam { from { opacity: 0; transform: scale(1.6); } }
@keyframes rv-pop { from { opacity: 0; transform: scale(.2); } }
@keyframes rv-deal { from { opacity: 0; transform: translateY(70px) rotateY(95deg) scale(.82); } 60% { opacity: 1; } }
@keyframes rv-rise { from { opacity: 0; transform: translateY(120px) scale(.7); } 70% { transform: translateY(-8px) scale(1.03); } }
@keyframes rv-slide { from { opacity: 0; transform: translateY(40px); } }
@keyframes rv-rays { to { transform: rotate(360deg); } }
@keyframes rv-fall { from { transform: translate3d(0, 0, 0) rotate(0); } to { transform: translate3d(var(--x, 0), 110vh, 0) rotate(var(--r, 540deg)); } }
@media (max-width: 560px) {
  .rv { padding: 14px 10px; }
  .rv-m { gap: 8px; }
  .rv-team .rv-cards { gap: 4px; }
  .rv-mvp { grid-template-columns: 104px minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
  .pk-ring, .pk-sheen, .rv-rays, .rv-conf { animation: none !important; }
  .rv *, .rv { animation-duration: .01ms !important; animation-delay: 0ms !important; }
  .rv-conf { display: none; }
}
@media print { .md-top, .md-btns, .md-foot, .md-now, .rv { display: none; } }

/* ===== gaming skin for the section panels and round cards (looks only: no markup or data change) ===== */
.md-card { position: relative; border-radius: 0; border: 1px solid rgba(0, 217, 255, .16);
  clip-path: polygon(0 0, calc(100% - 22px) 0, 100% 22px, 100% 100%, 22px 100%, 0 calc(100% - 22px));
  background: linear-gradient(135deg, rgba(0, 217, 255, .06), transparent 30%), repeating-linear-gradient(0deg, rgba(255, 255, 255, .012) 0 1px, transparent 1px 3px), var(--card); }
.md-card::after { content: ""; position: absolute; top: 0; right: 0; width: 32px; height: 32px; background: linear-gradient(225deg, var(--cyan) 0 50%, transparent 50%); opacity: .55; pointer-events: none; }
.md-card > h2 { font-size: 16px; letter-spacing: .16em; text-shadow: 0 0 18px rgba(0, 217, 255, .35); }
.md-card > h2::before { width: 8px; height: 20px; border-radius: 0; transform: skewX(-18deg); box-shadow: 0 0 12px rgba(198, 255, 0, .6); }
.md-card > h2 small { font: 700 10.5px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; color: var(--cyan); padding: 5px 9px; border: 1px solid rgba(0, 217, 255, .3); background: rgba(0, 217, 255, .06); transform: skewX(-12deg); }

.md-m { position: relative; border-radius: 0; padding: 0 0 12px; gap: 12px; overflow: hidden; border: 1px solid transparent;
  clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 16px, 100% 100%, 16px 100%, 0 calc(100% - 16px));
  background: linear-gradient(180deg, #151d2b, #0e141f) padding-box, linear-gradient(120deg, rgba(0, 217, 255, .45), rgba(255, 255, 255, .06) 45%, rgba(255, 59, 127, .45)) border-box; }
.md-m::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 3px; background: linear-gradient(180deg, var(--cyan), transparent); }
.md-m::after { content: ""; position: absolute; inset: 0 0 0 auto; width: 3px; background: linear-gradient(0deg, #FF3B7F, transparent); }
.md-m.done { background: linear-gradient(180deg, #151d2b, #0e141f) padding-box, linear-gradient(120deg, rgba(198, 255, 0, .6), rgba(255, 255, 255, .06) 50%, rgba(198, 255, 0, .35)) border-box; }
.md-m.inplay { background: radial-gradient(80% 90% at 50% 0, rgba(255, 59, 92, .14), transparent 70%), linear-gradient(180deg, #151d2b, #0e141f) padding-box, linear-gradient(120deg, #FF3B5C, rgba(255, 255, 255, .08) 50%, #FF3B5C) border-box; }
.md-m-h { padding: 0 14px 0 0; background: linear-gradient(90deg, rgba(0, 217, 255, .1), transparent 70%); border-bottom: 1px solid rgba(255, 255, 255, .06); min-height: 34px; }
.md-m-h b { align-self: stretch; display: grid; place-items: center; padding: 0 18px 0 14px; font-size: 11.5px; letter-spacing: .18em; color: #001318;
  background: linear-gradient(90deg, var(--cyan), #6ff0ff); clip-path: polygon(0 0, 100% 0, calc(100% - 12px) 100%, 0 100%); }
.md-m.done .md-m-h b { background: linear-gradient(90deg, var(--lime), #e4ff7a); color: #0a0f00; }
.md-m.inplay .md-m-h b { background: linear-gradient(90deg, #FF3B5C, #ff8fa3); color: #1a0006; }
.md-m-h > span:not(.md-sp) { font: 600 11.5px/1.2 var(--b); color: #93a0b4; }
.md-m-b { padding: 0 14px; }
.md-m-f { padding: 10px 14px 0; border-top: 1px dashed rgba(255, 255, 255, .07); font: 600 12px/1.3 var(--b); }

.md-t { position: relative; border-radius: 0; padding: 10px 8px; background: rgba(255, 255, 255, .025);
  clip-path: polygon(10px 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%, 0 10px); }
.md-t .md-nm { font: 800 12.5px/1.3 var(--h); letter-spacing: .06em; text-transform: uppercase; }
.md-t .md-avs .md-av { box-shadow: 0 0 0 2px #0e141f, 0 0 0 3.5px rgba(0, 217, 255, .55); }
.md-t.r .md-avs .md-av { box-shadow: 0 0 0 2px #0e141f, 0 0 0 3.5px rgba(255, 59, 127, .55); }
.md-t.win { border-color: transparent; background: linear-gradient(180deg, rgba(198, 255, 0, .16), rgba(198, 255, 0, .04)); box-shadow: inset 0 0 0 1px rgba(198, 255, 0, .6), inset 0 -14px 24px -14px rgba(198, 255, 0, .35); }
.md-t.win .md-nm { color: var(--lime); text-shadow: 0 0 12px rgba(198, 255, 0, .45); }
.md-t.win .md-avs .md-av { box-shadow: 0 0 0 2px #0e141f, 0 0 0 3.5px var(--lime), 0 0 14px rgba(198, 255, 0, .5); }
.md-t.win::after { content: "WIN"; position: absolute; top: 0; right: 0; padding: 3px 7px 3px 9px; font: 900 8.5px/1 var(--h); letter-spacing: .14em; color: #0a0f00; background: var(--lime);
  clip-path: polygon(6px 0, 100% 0, 100% 100%, 0 100%); }
.md-t.r.win::after { right: auto; left: 0; padding: 3px 9px 3px 7px; clip-path: polygon(0 0, 100% 0, calc(100% - 6px) 100%, 0 100%); }
.md-t.lose { opacity: .5; filter: grayscale(.7); }

.md-sc input, .md-sc.ro b { border-radius: 0; border: 1px solid rgba(0, 217, 255, .35); color: #eafcff;
  background: linear-gradient(180deg, #0a1220, #05080e); box-shadow: inset 0 0 14px rgba(0, 217, 255, .12), 0 0 0 1px rgba(0, 0, 0, .5);
  clip-path: polygon(8px 0, 100% 0, 100% calc(100% - 8px), calc(100% - 8px) 100%, 0 100%, 0 8px); font-family: var(--h); font-weight: 900; text-shadow: 0 0 10px rgba(0, 217, 255, .5); }
.md-sc input[data-s="b"], .md-sc.ro b:last-of-type { border-color: rgba(255, 59, 127, .4); box-shadow: inset 0 0 14px rgba(255, 59, 127, .12), 0 0 0 1px rgba(0, 0, 0, .5); text-shadow: 0 0 10px rgba(255, 59, 127, .5); }
.md-sc input:focus { border-color: var(--lime); box-shadow: inset 0 0 16px rgba(198, 255, 0, .25); }
.md-m.done .md-sc input, .md-m.done .md-sc.ro b { color: #fff; }
.md-sc i { font-size: 0; }
.md-sc i::after { content: "VS"; display: inline-block; padding: 3px 5px; font: 900 9px/1 var(--h); letter-spacing: .12em; color: #05080e; background: linear-gradient(90deg, var(--cyan), #FF3B7F); transform: skewX(-12deg); }

.md-edit { border-radius: 0; height: 30px; padding: 0 14px; font: 800 10.5px/1 var(--h); letter-spacing: .14em; text-transform: uppercase; color: var(--cyan);
  border: 1px solid rgba(0, 217, 255, .45); background: rgba(0, 217, 255, .07); clip-path: polygon(8px 0, 100% 0, calc(100% - 8px) 100%, 0 100%); }
.md-edit:hover { background: rgba(0, 217, 255, .18); color: #fff; }
@media (max-width: 560px) {
  .md-card { clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 16px, 100% 100%, 16px 100%, 0 calc(100% - 16px)); }
  .md-m-b { padding: 0 10px; }
  .md-m-h { padding-right: 10px; }
  .md-m-h b { padding: 0 14px 0 10px; font-size: 10.5px; }
  .md-m-h > span:not(.md-sp) { font-size: 10.5px; text-align: right; }
  .md-m-f { padding: 10px 10px 0; }
  .md-t { padding: 12px 4px 8px; }
  .md-t .md-nm { font-size: 11px; letter-spacing: .04em; }
  .md-sc i::after { padding: 2px 3px; font-size: 7.5px; letter-spacing: .06em; }
}
"""

MD_JS = r"""
(() => {
const CFG = JSON.parse(document.getElementById('md-cfg').textContent);
const KEY = 'bx-matchday-v1', HKEY = 'bx-matchday-history-v1';
const ORDER = CFG.players.map((p) => p.n);
// guest players: new people added on Match Day who are not in the workbook yet. Kept in the day as
// S.guests = [{ n: name, r: rating 1-5 }]; they play, score and show live like everyone else, but the site's
// stats only count them once they are added to the workbook.
const squad = (s = S) => (s && s.guests && s.guests.length ? ORDER.concat(s.guests.map((g) => g.n)) : ORDER);
const guestOf = (n, s = S) => ((s && s.guests) || []).find((g) => g.n === n);
// pairing strength: the 1-5 rating from the workbook's Rating history (the last day each player played)
const BASE_RATE = Object.fromEntries(CFG.players.map((p) => [p.n, p.r]));
const RATE = (n) => BASE_RATE[n] || (guestOf(n) || {}).r || 3;   // see matchday.next_ratings
const GUEST_MAX = 20;
let addOpen = false;   // the "Add player" form is open
const app = document.getElementById('md-app');
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sum = (a) => a.reduce((x, y) => x + y, 0);
const pk = (x, y) => (x < y ? x + '|' + y : y + '|' + x);
const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
// a player with no photo yet (a guest): their initials on a coloured disc
const INI = {};
function initialsPic(n) {
  if (INI[n]) return INI[n];
  const w = String(n).trim().split(/\s+/).filter(Boolean);
  const t = ((w[0] || '?')[0] + (w.length > 1 ? w[w.length - 1][0] : (w[0] || '').slice(1, 2))).toUpperCase();
  let h = 0; for (const c of String(n)) h = (h * 31 + c.charCodeAt(0)) % 360;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl(${h},55%,34%)"/><stop offset="1" stop-color="hsl(${(h + 40) % 360},60%,18%)"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/><text x="50" y="50" dy=".36em" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-weight="800" font-size="38" fill="#fff">${esc(t)}</text></svg>`;
  return (INI[n] = 'data:image/svg+xml,' + encodeURIComponent(svg));
}
const PIC = (n) => CFG.photos[n] || initialsPic(n);
const av = (n) => `<img class="md-av" src="${PIC(n)}" alt="">`;
const avs = (t) => `<span class="md-avs">${t.map(av).join('')}</span>`;
const tname = (t) => t.join(' + ');
// holo player card: frame with a light running round it, the player's card photo, name plate
const CARDIMG = (n) => (CFG.cards && CFG.cards[n]) || PIC(n);
const pcard = (n, o = {}) => `<div class="pk ${o.cls || ''}" style="${o.d != null ? `--d:${o.d}ms` : ''}"><div class="pk-ring"></div><div class="pk-in"><img src="${CARDIMG(n)}" alt="${esc(n)}" decoding="async"><i class="pk-sheen"></i>${o.badge ? `<b class="pk-badge">${o.badge}</b>` : ''}<div class="pk-plate"><span class="pk-nm">${esc(n)}</span>${o.sub ? `<span class="pk-sub">${o.sub}</span>` : ''}</div></div></div>`;
// today's record for one player, over every finished match of the day
function dayRec(n) { let W = 0, L = 0, D = 0; for (const m of allMatches()) { if (!scored(m)) continue; const a = m.a.includes(n), b = m.b.includes(n); if (!a && !b) continue; const f = a ? m.sa : m.sb, g = a ? m.sb : m.sa; W += f > g; L += f < g; D += f - g; } return { W, L, D }; }
const recTxt = (n) => { const r = dayRec(n); return r.W + r.L ? `${r.W}–${r.L} · ${sg(r.D)}` : '0–0 today'; };
// MVP of the day: best points difference over every match of the day, then most wins, then the champions
function dayMVP() {
  const ch = champion() || [];
  return squad().filter((n) => S.avail[n] && S.avail[n].on).map((n) => ({ n, ...dayRec(n) }))
    .sort((x, y) => y.D - x.D || y.W - x.W || ch.includes(y.n) - ch.includes(x.n))[0];
}
const str = (t) => sum(t.map((n) => RATE(n)));
const evenTxt = (a, b) => { const x = str(a), y = str(b); return x === y ? `Even on ratings (${x} v ${y})` : `Ratings ${x} v ${y}: ${tname(x > y ? a : b)} slightly stronger`; };
const sg = (v, d = 0) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
const todayISO = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const ICON = {
  pdf: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>',
  shuffle: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/></svg>',
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15l13-7.5z"/></svg>',
  edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
  trophy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8"/></svg>',
};

/* ------------------------------------------------------------------ state */
const blank = () => ({ v: 1, stage: 'setup', week: CFG.next.week, dayNo: CFG.next.day, date: todayISO(), target: 21, per: 4, elims: 1, balance: true,
  avail: Object.fromEntries(ORDER.map((n) => [n, { on: true, from: 1 }])), guests: [], draft: null, qual: [], ko: null });
// keep guests (and tick them) when a fresh day starts from this one
const withGuests = (s, gs) => { s.guests = (gs || []).map((g) => ({ n: g.n, r: g.r })); for (const g of s.guests) s.avail[g.n] = s.avail[g.n] || { on: true, from: 1 }; return s; };
const load = () => { try { const s = JSON.parse(localStorage.getItem(KEY)); if (s && s.v === 1) { for (const n of ORDER) s.avail[n] = s.avail[n] || { on: false, from: 1 }; withGuests(s, Array.isArray(s.guests) ? s.guests : []);
  // a setup saved before newer days reached the site would offer a day that is already played
  if (s.stage === 'setup' && (+s.week < CFG.next.week || (+s.week === CFG.next.week && +s.dayNo < CFG.next.day))) { s.week = CFG.next.week; s.dayNo = CFG.next.day; s.date = todayISO(); s.draft = null; }
  return s; } } catch (e) { /* fresh */ } return blank(); };
// today's fixed fixture (CFG.preset, from build/today-fixture.json): on its date the organiser's setup opens with
// exactly these players, format and rounds, ready to start. Applied once per phone, and never over a day in play.
function applyPreset() {
  const p = CFG.preset;
  if (RO || !p || p.date !== todayISO() || S.stage !== 'setup' || S.preset === p.id) return;
  if (!p.players.every((n) => squad().includes(n))) return;
  for (const n of squad()) S.avail[n] = { on: p.players.includes(n), from: 1 };
  Object.assign(S, { per: p.per, elims: p.elims, balance: true, date: p.date, preset: p.id });
  if (p.week && p.day) { S.week = p.week; S.dayNo = p.day; }
  const sh = shape(), rounds = p.rounds.map((r) => ({ a: [r[0], r[1]], b: [r[2], r[3]] }));
  const tgt = Object.fromEntries(sh.ps.map((n) => [n, 0])); rounds.forEach((r) => r.a.concat(r.b).forEach((n) => { tgt[n]++; }));
  S.draft = { rounds, ev: evaluate(rounds, sh.ps, sh.from, true), tgt, ps: sh.ps, from: sh.from, base: sh.base, balance: true, preset: true };
  save();
}
const LIVE_HOST = 'https://ntfy.sh';
// ---- instant lane: free public MQTT brokers over a WebSocket (HiveMQ and EMQX). They carry exactly the same
// scrambled, signed text as ntfy.sh but have no daily cap, so the organiser's phone sends every point at once.
// ntfy.sh stays the record of the day (late joiners, the site's LIVE button, takeovers) and the fallback if
// both brokers are down. Anything on these topics without the organiser's signature is ignored.
const FAST_URLS = ['wss://broker.hivemq.com:8884/mqtt', 'wss://broker.emqx.io:8084/mqtt'];
const fastTopic = (t) => 'bxa/' + t;
// minimal MQTT 3.1.1 client: CONNECT, SUBSCRIBE (QoS 0), PUBLISH (QoS 0, retained), PINGREQ; reconnects by itself
function mqttLink(url, topic, onMsg, onState) {
  const te = new TextEncoder(), td = new TextDecoder();
  const cat = (...parts) => { const n = parts.reduce((a, x) => a + x.length, 0), o = new Uint8Array(n); let i = 0; for (const x of parts) { o.set(x, i); i += x.length; } return o; };
  const str = (v) => { const b = te.encode(v); return cat(new Uint8Array([b.length >> 8, b.length & 255]), b); };
  const vlen = (n) => { const o = []; do { let d = n % 128; n = Math.floor(n / 128); if (n) d |= 128; o.push(d); } while (n); return new Uint8Array(o); };
  const pkt = (h, body) => cat(new Uint8Array([h]), vlen(body.length), body);
  let ws = null, up = false, buf = new Uint8Array(0), ping = 0, retry = 0, stopped = false, pending = null, timer = 0;
  const set = (v) => { if (up !== v) { up = v; if (onState) onState(v); } };
  const send = (b) => { try { ws.send(b); return true; } catch (e) { return false; } };
  const pub = (text) => send(pkt(0x31, cat(str(topic), te.encode(text))));
  function drop() {
    set(false); clearInterval(ping); buf = new Uint8Array(0);
    if (stopped) return;
    clearTimeout(timer); timer = setTimeout(open, Math.min(30000, 1000 * 2 ** retry++));
  }
  function read(data) {
    buf = cat(buf, new Uint8Array(data));
    for (;;) {
      if (buf.length < 2) return;
      let n = 0, mul = 1, i = 1, d;
      do { if (i >= buf.length) return; d = buf[i++]; n += (d & 127) * mul; mul *= 128; } while (d & 128);
      if (buf.length < i + n) return;
      const h = buf[0], body = buf.subarray(i, i + n); buf = buf.slice(i + n);
      const type = h >> 4;
      if (type === 2) {   // CONNACK
        if (body[1] !== 0) { try { ws.close(); } catch (e) { /* closed */ } return; }
        retry = 0; set(true);
        clearInterval(ping); ping = setInterval(() => send(new Uint8Array([0xC0, 0])), 30000);
        if (onMsg) send(pkt(0x82, cat(new Uint8Array([0, 1]), str(topic), new Uint8Array([0]))));
        if (pending) { pub(pending); pending = null; }
      } else if (type === 3 && onMsg) {   // PUBLISH
        const tl = (body[0] << 8) | body[1], off = 2 + tl + (((h >> 1) & 3) ? 2 : 0);
        try { onMsg(td.decode(body.subarray(off))); } catch (e) { /* not ours */ }
      }
    }
  }
  function open() {
    if (stopped || (ws && ws.readyState < 2)) return;
    try { ws = new WebSocket(url, ['mqtt']); } catch (e) { drop(); return; }
    ws.binaryType = 'arraybuffer';
    ws.onopen = () => send(pkt(0x10, cat(str('MQTT'), new Uint8Array([4, 2, 0, 60]), str('bx' + Math.random().toString(36).slice(2, 12)))));
    ws.onmessage = (ev) => read(ev.data);
    ws.onclose = drop;
    ws.onerror = () => { try { ws.close(); } catch (e) { /* closed */ } };
  }
  open();
  return {
    get up() { return up; },
    publish(text) { if (up && pub(text)) return; pending = text; open(); },
    kick() { if (!up) { retry = 0; clearTimeout(timer); open(); } },
    close() { stopped = true; clearTimeout(timer); clearInterval(ping); set(false); try { ws.close(); } catch (e) { /* closed */ } },
  };
}
const QS = new URLSearchParams(location.search);
// Scoring rights. The organiser types the passcode once on a phone ("Organiser login"): it unlocks the
// scorer key, which the site carries only in locked form (CFG.live.lock, made by build/set_passcode.py),
// and the phone remembers the key until "Logout". The key signs every live update; a phone
// without it can only watch, and every phone ignores updates that are not signed with it.
// (An old-style scorer link, matchday.html#scorer=<key>, still works while its key is the current one.)
const SKEY = 'bx-md-scorer', NKEY = 'bx-md-name';
const PHONE = (() => { try { return localStorage.getItem(NKEY) || ''; } catch (e) { return ''; } })();
const SCORER = (() => {
  const m = location.hash.match(/scorer=([A-Za-z0-9_-]{40,})/);
  if (m) { try { localStorage.setItem(SKEY, m[1]); } catch (e) { /* private window: works for this visit */ } window.history.replaceState(null, '', location.pathname + location.search); window.__newScorer = true; }
  try { return localStorage.getItem(SKEY) || (m ? m[1] : ''); } catch (e) { return m ? m[1] : ''; }
})();
const WATCH = QS.has('watch') || !SCORER || !CFG.live.pub;
const LIVE_T = CFG.live.t, LIVE_K = CFG.live.k;
const RO = WATCH;
let S = RO ? Object.assign(blank(), { stage: 'wait' }) : load();
// a random id for this phone, so a scorer can tell its own updates from another phone's
const DEV = (() => { try { let d = localStorage.getItem('bx-md-dev'); if (!d) { d = Math.random().toString(36).slice(2, 10); localStorage.setItem('bx-md-dev', d); } return d; } catch (e) { return 'tmp' + Math.random().toString(36).slice(2, 8); } })();
const goLiveState = () => ({ t: CFG.live.t, k: CFG.live.k, since: Date.now() });
const save = () => { if (RO) return; if (!S.live && fol && S.stage === 'play') takeOver(); try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* private mode: keeps working for this visit */ } schedulePublish(); };
const history = () => { try { return JSON.parse(localStorage.getItem(HKEY)) || []; } catch (e) { return []; } };
const dayLabel = (s = S) => `W${s.week} Day ${s.dayNo}`;
const toast = (msg) => { document.querySelector('.md-toast')?.remove(); const t = document.createElement('div'); t.className = 'md-toast'; t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), 2600); };

/* ------------------------------------------------------------------ live sharing
   The scorer's phone sends the day, encrypted, to a free public relay (ntfy.sh) after each change.
   Other phones open the share link and get every update within a second or two. The key travels
   only in the link's #fragment, which browsers never send to any server, so the relay sees ciphertext. */
const ROSTER = CFG.roster;
const b64u = {
  enc: (u8) => { let s = ''; u8.forEach((b) => { s += String.fromCharCode(b); }); return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); },
  dec: (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0)),
};
const canLive = () => !!(window.crypto && crypto.subtle && window.isSecureContext);
const aes = (raw) => crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['encrypt', 'decrypt']);
async function seal(obj, k) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, await aes(b64u.dec(k)), new TextEncoder().encode(JSON.stringify(obj))));
  const out = new Uint8Array(12 + ct.length); out.set(iv); out.set(ct, 12); return b64u.enc(out);
}
async function unseal(str, k) {
  const u = b64u.dec(str);
  const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: u.slice(0, 12) }, await aes(b64u.dec(k)), u.slice(12));
  return JSON.parse(new TextDecoder().decode(pt));
}
// compact form: players as their place in the fixed squad list, matches as [a1, a2, b1, b2, scoreA, scoreB]
// Players outside that list (guests) follow it in order, and their names and ratings travel in 'g'.
function pack(s) {
  const extra = squad(s).filter((n) => !ROSTER.includes(n));
  const L = ROSTER.concat(extra), RI = (n) => L.indexOf(n);
  const pm = (m) => [...m.a.map(RI), ...m.b.map(RI), m.sa ?? -1, m.sb ?? -1];
  return { v: 1, ts: Date.now(), src: DEV, nm: PHONE, st: s.stage, w: s.week, d: s.dayNo, dt: s.date, t: s.target, e: s.elims,
    p: L.map((n) => (s.avail[n] && s.avail[n].on ? (s.avail[n].from || 1) : 0)), r: L.map((n) => (s.rate && s.rate[n]) || BASE_RATE[n] || (guestOf(n, s) || {}).r || 3), q: s.qual.map(pm),
    g: extra.length ? extra.map((n) => [n, (guestOf(n, s) || {}).r || BASE_RATE[n] || 3]) : undefined,
    k: s.ko ? { E: s.ko.E, s: s.ko.seeds.map(RI), dr: s.ko.direct.map(RI), pl: s.ko.pool.map(RI), j: s.ko.join, el: s.ko.elim.map(pm), f: s.ko.final ? pm(s.ko.final) : null, x: s.ko.finalStale ? 1 : 0, fg: s.ko.fGo === false ? 0 : 1, cg: s.ko.cGo === false ? 0 : 1 } : null };
}
function unpack(o) {
  const s = blank();
  Object.assign(s, { week: o.w, dayNo: o.d, date: o.dt, target: o.t, elims: o.e, stage: o.st === 'play' && o.q.length ? 'play' : 'wait' });
  const G = (Array.isArray(o.g) ? o.g : []).map(([n, r]) => ({ n: String(n).slice(0, GUEST_MAX), r: Math.max(1, Math.min(5, +r || 3)) }));
  const L = ROSTER.concat(G.map((g) => g.n)), RN = (i) => L[i];
  const um = (r) => ({ a: [RN(r[0]), RN(r[1])], b: [RN(r[2]), RN(r[3])], sa: r[4] < 0 ? null : r[4], sb: r[5] < 0 ? null : r[5] });
  s.avail = Object.fromEntries(L.map((n, i) => [n, { on: o.p[i] > 0, from: o.p[i] || 1 }]));
  // guests are the extra names that are not on this site's player list
  s.guests = G.filter((g) => !ORDER.includes(g.n));
  s.qual = o.q.map(um);
  if (o.r) s.rate = Object.fromEntries(L.map((n, i) => [n, o.r[i]]));
  if (o.k) {
    const seeds = o.k.s.map(RN);
    s.ko = { E: o.k.E, seeds, direct: o.k.dr.map(RN), pool: o.k.pl.map(RN), join: o.k.j, elim: o.k.el.map(um), final: o.k.f ? um(o.k.f) : null, finalStale: !!o.k.x, fGo: o.k.fg !== 0, cGo: o.k.cg !== 0, text: koPlan(seeds, o.k.E, true).text };
  }
  return s;
}


// The relay allows each connection about one request every 5 seconds and 200 MB a day, and phones at the
// court share one Wi-Fi address, so reads ask for the newest message only; the 12-hour history is fetched
// only when the newest one is not the scorer's (someone else wrote to the channel).
async function liveMessages(since = '12h') {
  const r = await fetch(`${LIVE_HOST}/${CFG.live.t}/json?poll=1&since=${since}`);
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((x) => x && x.event === 'message');
}
// newest update that carries a valid scorer signature (anything else on the channel is ignored)
async function latestLive() {
  let ms = await liveMessages('latest');
  if (!ms.length) return null;
  if (!(await readMsg(ms[ms.length - 1].message))) ms = await liveMessages('12h');
  for (let i = ms.length - 1; i >= 0; i--) {
    const o = await readMsg(ms[i].message);
    if (o && o.v === 1) return hidden(o) ? null : { o, time: ms[i].time, done: (ms[i].tags || []).includes('done'), off: !!o.off };
  }
  return null;
}
const clock = (ms) => new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

// ---- more than one organiser device. One device sends the live scores at a time; the others FOLLOW them
// (their copy of the day updates as scores come in). Entering a score on a following device makes it the
// sender: its new scores go on top of the latest live ones, so nothing entered on the other device is lost.
// S.synced = each match as last sent or received, so a device can tell which scores are its own new ones.
let fol = null;          // following: { es, ts, nm, take }
let tsFloor = 0;         // newest update time seen: this device's updates are always stamped after it,
const noteTs = (t) => { if (t > tsFloor) tsFloor = t; };   // so phones whose clocks differ never look older
const DAYF = ['week', 'dayNo', 'date', 'target', 'elims', 'avail', 'guests', 'qual', 'ko', 'rate'];
const dayFrom = (dst, src) => { DAYF.forEach((f) => { if (f in src) dst[f] = src[f]; }); return dst; };
function matchIds(s) {
  const o = {};
  (s.qual || []).forEach((m, i) => { o['q' + i] = m; });
  if (s.ko) { (s.ko.elim || []).forEach((m, i) => { o['e' + i] = m; }); if (s.ko.final) o.f = s.ko.final; }
  return o;
}
const scoreKey = (m) => `${m.a.join('+')}|${m.b.join('+')}|${m.sa ?? ''}-${m.sb ?? ''}`;
const snap = (s) => Object.fromEntries(Object.entries(matchIds(s)).map(([k, m]) => [k, scoreKey(m)]));
// this device's own scores not yet sent (a day saved before this was tracked: only scores the live day lacks)
function edits(s, live) {
  const L = matchIds(s);
  if (s.synced) return Object.keys(L).filter((k) => s.synced[k] !== scoreKey(L[k]));
  const R = live ? matchIds(live) : {};
  return Object.keys(L).filter((k) => (L[k].sa != null || L[k].sb != null) && R[k] && R[k].sa == null && R[k].sb == null);
}
// the live day with this device's unsent scores on top
function mergeInto(live, local) {
  const ids = edits(local, live);
  if (!ids.length) return live;
  if (!live.ko && local.ko) live.ko = JSON.parse(JSON.stringify(local.ko));
  const L = matchIds(local), R = matchIds(live);
  for (const k of ids) {
    const a = L[k], b = R[k];
    if (a && b && a.a.join() === b.a.join() && a.b.join() === b.b.join()) { b.sa = a.sa; b.sb = a.sb; }
  }
  return live;
}
const keepLocal = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* private mode */ } };
function stopFollow() {
  if (fol && fol.es) { try { fol.es.close(); } catch (e) { /* closed */ } }
  if (fol && fol.fast) fol.fast.forEach((l) => l.close());
  fol = null;
}
// a score entered here while following: this device sends from now on
function takeOver() {
  const nm = fol && fol.nm;
  stopFollow();
  S.live = Object.assign(goLiveState(), { since: tsFloor || Date.now() });
  takenMsg = ''; takenOff = false;
  toast(`This ${/Mobi|Android/i.test(navigator.userAgent) ? 'phone' : 'device'} is sending the live scores now${nm ? ` (was ${nm})` : ''}.`);
}
function follow() {
  if (RO || fol || S.live || S.stage !== 'play' || !SCORER || !canLive()) return;
  const f = fol = { es: null, ts: 0, nm: '' };
  f.take = (o) => {
    if (fol !== f || !o || o.v !== 1 || o.src === DEV || o.ts <= f.ts || hidden(o)) return;
    f.ts = o.ts; noteTs(o.ts);
    if (o.off) { stopFollow(); liveUI(); return; }
    const st = unpack(o);
    if (st.stage !== 'play' || st.week !== S.week || st.dayNo !== S.dayNo || S.live) return;
    f.nm = o.nm || '';
    // keep the cursor where it was if a score is being typed when the update comes in
    const a = document.activeElement, at = a && a.dataset && a.dataset.m ? [a.dataset.m, a.dataset.s] : null;
    const y = scrollY;
    dayFrom(S, mergeInto(st, S)); S.synced = snap(st);
    keepLocal(); render(); scrollTo(0, y);
    if (at) app.querySelector(`input[data-m="${at[0]}"][data-s="${at[1]}"]`)?.focus({ preventScroll: true });
    if (edits(S).length) save();   // scores entered here that the live day lacks: send them
  };
  latestLive().then((l) => { if (l) f.take(l.o); }).catch(() => { /* offline */ });
  const connect = () => {
    if (fol !== f) return;
    try { if (f.es) f.es.close(); } catch (e) { /* closed */ }
    f.es = new EventSource(`${LIVE_HOST}/${LIVE_T}/sse`);
    f.es.onmessage = (ev) => { try { const m = JSON.parse(ev.data); if (m.event === 'message') readMsg(m.message).then((o) => f.take(o)).catch(() => {}); } catch (e) { /* keepalive */ } };
  };
  connect();
  f.fast = FAST_URLS.map((u) => mqttLink(u, fastTopic(LIVE_T), (msg) => { readMsg(msg).then((o) => f.take(o)).catch(() => {}); }, null));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden || fol !== f) return;
    latestLive().then((l) => { if (l) f.take(l.o); }).catch(() => {});
    if (!f.es || f.es.readyState === 2) connect();
    f.fast.forEach((l) => l.kick());
  });
  liveUI();
}

// ---- scorer side: if another phone has taken over the live scores, stop sending so the two never fight
let takenMsg = '';
let takenOff = false;
async function guard(seen) {
  if (RO || !S.live || S.live.t !== CFG.live.t || !canLive()) return true;
  try {
    const l = seen || await latestLive();
    if (l) noteTs(l.o.ts);
    if (l && l.o.src && l.o.src !== DEV && l.o.ts > (S.live.since || 0)) {
      const st = l.o.off ? null : unpack(l.o);
      const same = st && st.stage === 'play' && st.week === S.week && st.dayNo === S.dayNo;
      if (same && edits(S, st).length) {
        // another device sent after this one, but this one has scores it hasn't: carry on from its latest with ours on top
        const y = scrollY;
        dayFrom(S, mergeInto(st, S)); S.synced = snap(st); S.live.since = l.o.ts;
        keepLocal(); render(); scrollTo(0, y);
        return true;
      }
      S.live = null; keepLocal(); clearTimeout(pubT); fastClose();
      takenOff = !!l.o.off;
      takenMsg = l.o.off
        ? `Live was ended for everyone${l.o.nm ? ` on ${l.o.nm}` : ' from another phone'} at ${clock(l.o.ts)}. This phone has stopped sending; its scores are still here.`
        : same ? '' : `${l.o.nm || 'Another phone'} took over the live scores at ${clock(l.o.ts)} (W${l.o.w} Day ${l.o.d}). This phone has stopped sending, so it won't overwrite them.`;
      if (same) { follow(); fol && fol.take(l.o); toast(`${l.o.nm || 'Another device'} is sending the live scores. This one follows them: enter a score here to carry on from here.`); }
      else toast(l.o.off ? 'Live was ended for everyone.' : 'Another phone is keeping the live score now.');
      liveUI();
      return false;
    }
  } catch (e) { /* offline: carry on */ }
  return true;
}
let pubT = 0, pubBusy = false, pubAgain = false, lastSent = 0, liveErr = '';
// The relay takes 250 messages a day from one phone (checked: ntfy.sh/v1/account, basis "ip"). So:
//  - urgent updates go out within a second: a finished result, a stage change, and the big moments of a
//    game in play (first point, the interval at 11, game point);
//  - other points share what is left of today's allowance: the gap is today's remaining play time divided by
//    the messages left after keeping room for every remaining result and moment (between 10 and 45 seconds);
//  - once DAY_SOFT messages have gone, only finished results are sent.
// Every point also goes out at once on the instant lane (FAST_URLS), which has no daily cap.
const LIVE_GAP_MIN = 10000, LIVE_GAP_MAX = 45000, DAY_SOFT = 230, MATCH_MS = 11 * 60000;
let sentRes = '', sentMom = '';
const resultSig = () => S.stage + '|' + order().filter(([, m]) => final_(m)).map(([id, m]) => id + ':' + m.sa + '-' + m.sb).join(',');
// moments reached by each game in play: 1 first point, 2 the interval (11 in a game to 21), 3 game point
const momentSig = () => order().filter(([, m]) => inPlay(m)).map(([id, m]) => {
  const hi = Math.max(m.sa ?? 0, m.sb ?? 0);
  return id + ':' + (1 + (hi >= Math.ceil(S.target / 2) ? 1 : 0) + (hi >= S.target - 1 ? 1 : 0));
}).join(',');
function liveGap() {
  const left = order().filter(([, m]) => !final_(m)).length + (S.stage === 'play' && !S.ko ? 2 : 0);
  const spare = DAY_SOFT - sentToday() - left * 4 - 6;   // keep room for each remaining result and its moments
  if (spare <= 0) return Infinity;
  return Math.min(LIVE_GAP_MAX, Math.max(LIVE_GAP_MIN, Math.max(1, left) * MATCH_MS / spare));
}
// every update from this device is stamped after anything seen, so phones whose clocks differ never look older
const stamp = (o) => { o.ts = Math.max(o.ts, tsFloor + 1, ((S.live && S.live.since) || 0) + 1); noteTs(o.ts); return o; };
const sentToday = () => { try { const o = JSON.parse(localStorage.getItem('bx-md-sent')); return o && o.d === todayISO() ? o.n : 0; } catch (e) { return 0; } };
const countSent = () => { try { localStorage.setItem('bx-md-sent', JSON.stringify({ d: todayISO(), n: sentToday() + 1 })); } catch (e) { /* private mode */ } };
const midGame = () => S.stage === 'play' && allMatches().some((m) => started(m) && !final_(m));
// instant lane, organiser side: every change goes out at once. The links also listen, so if another
// organiser device starts sending, this one hears it within a second and steps back (see guard).
let fastPub = null, fastPubT = '', fastT = 0;
const fastUp = () => !!(fastPub && fastPub.some((l) => l.up));
function fastLinks(t) {
  if (fastPub && fastPubT === t) return fastPub;
  if (fastPub) fastPub.forEach((l) => l.close());
  fastPubT = t;
  const heard = (msg) => readMsg(msg).then((o) => {
    if (!o || o.v !== 1 || !o.src || o.src === DEV || hidden(o) || !S.live || S.live.t !== t || o.ts <= (S.live.since || 0)) return;
    guard({ o }).then((ok) => { if (ok && S.live) schedulePublish(300); });
  }).catch(() => { /* not ours */ });
  return (fastPub = FAST_URLS.map((u) => mqttLink(u, fastTopic(t), heard, () => liveUI())));
}
function fastClose() { clearTimeout(fastT); if (fastPub) fastPub.forEach((l) => l.close()); fastPub = null; fastPubT = ''; }
function fastSend(body, t) { if (canLive()) fastLinks(t).forEach((l) => l.publish(body)); }
function scheduleFast() {
  clearTimeout(fastT);
  fastT = setTimeout(async () => {
    if (RO || !S.live || !canLive() || !SCORER) return;
    try { fastSend(await signed(await seal(stamp(pack(S)), CFG.live.k)), S.live.t); } catch (e) { /* the ntfy update still goes */ }
  }, 150);
}
function schedulePublish(delay = 900) {
  if (RO) return;
  if (!S.live) { fastClose(); return; }
  scheduleFast();
  clearTimeout(pubT);
  const result = resultSig() !== sentRes, moment = momentSig() !== sentMom && sentToday() < DAY_SOFT;
  if (result || moment) delay = Math.min(delay, 500);
  else if (midGame()) {
    const gap = sentToday() >= DAY_SOFT ? Infinity : liveGap();
    if (!isFinite(gap)) { liveUI(); return; }
    delay = Math.max(delay, lastSent + gap - Date.now());
  }
  pubT = setTimeout(publish, delay); liveUI();
}
async function publish() {
  if (RO || !S.live) return;
  if (pubBusy) { pubAgain = true; return; }
  pubBusy = true;
  if (S.live.t === CFG.live.t && !(await guard())) { pubBusy = false; return; }
  try {
    const o = stamp(pack(S)), sent = snap(S), res = resultSig(), mom = momentSig();
    const body = await signed(await seal(o, CFG.live.k));
    // the tag is the one thing the site's LIVE button can read without the key: playing, or finished
    const r = await fetch(`${LIVE_HOST}/${S.live.t}?tags=${champion() ? 'done' : 'playing'}`, { method: 'POST', body });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    lastSent = Date.now(); liveErr = ''; countSent(); sentRes = res; sentMom = mom;
    S.synced = sent; keepLocal();
  } catch (e) {
    liveErr = 'The last update did not go out (no connection?). Trying again…';
    clearTimeout(pubT); pubT = setTimeout(publish, 8000);
  } finally {
    pubBusy = false; liveUI();
    if (pubAgain) { pubAgain = false; schedulePublish(300); }
  }
}
// tell every watcher the live day is over (signed like any update, tagged 'off' for the Arena button)
async function publishOff() {
  if (RO || !S.live || !canLive()) return true;
  return endLive(S.live.t);
}
async function endLive(topic = CFG.live.t) {
  if (!SCORER || !canLive()) return false;
  clearTimeout(pubT);
  try {
    const ts = Math.max(Date.now(), tsFloor + 1); noteTs(ts);
    const body = await signed(await seal({ v: 1, ts, src: DEV, nm: PHONE, off: 1 }, CFG.live.k));
    clearTimeout(fastT); fastSend(body, topic);   // watchers see ENDED at once; the retained copy tells late joiners too
    const r = await fetch(`${LIVE_HOST}/${topic}?tags=off`, { method: 'POST', body });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    countSent(); return true;
  } catch (e) { toast('Could not reach the relay to end live for everyone (no connection?). Try End live again.'); return false; }
}
const liveURL = () => `${location.origin}${location.pathname}?watch=1`;
async function shareLive(copyOnly) {
  if (!S.live) return;
  const url = liveURL();
  if (!copyOnly && navigator.share) {
    try { await navigator.share({ title: 'Badminton Arena · live scores', text: `Live schedule and scores, ${dayLabel()}`, url }); return; } catch (e) { if (e && e.name === 'AbortError') return; }
  }
  try { await navigator.clipboard.writeText(url); toast('Link copied: paste it in the group chat.'); } catch (e) { window.prompt('Copy this link and send it to the group', url); }
}
async function goLive() {
  if (!canLive()) { toast('Live scores work when the site is opened from its web address (https), not from a file.'); return; }
  S.live = goLiveState(); takenMsg = ''; takenOff = false;
  save(); liveUI(); await publish();
}
function liveUI() {
  const box = document.getElementById('md-live'); if (!box || RO) return;
  const when = lastSent ? new Date(lastSent).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '';
  box.innerHTML = !S.live && fol
    ? `<section class="md-card md-lc"><h2>Live for everyone</h2><div class="md-liveline"><span class="md-dot"></span><b>FOLLOWING</b><span>Scores entered on <b style="color:inherit;letter-spacing:0;font:inherit;font-weight:700">${esc(fol.nm || 'the other device')}</b> show here as they come in. Enter a score here and this ${/Mobi|Android/i.test(navigator.userAgent) ? 'phone' : 'device'} sends the live scores from then on.</span></div></section>`
    : !S.live
    ? (takenMsg
      ? `<section class="md-card md-lc"><h2>Live for everyone</h2><div class="md-err" style="margin-top:0">${esc(takenMsg)}</div>
         <p class="md-note">${takenOff ? 'To show this day again, go live: everyone sees this phone\'s scores.' : 'If that was a mistake, take it back: this phone\'s scores become the live ones again.'}</p>
         <div class="md-btns"><button type="button" class="md-btn go" data-act="golive"><span class="md-dot"></span> ${takenOff ? 'Go live again' : 'Take it back'}</button></div></section>`
      : `<section class="md-card md-lc"><h2>Live for everyone</h2><p class="md-note" style="margin-top:0">PDF only: this day's scores stay on this phone. Download the PDF when it ends. To let everyone follow it on the site instead, go live.</p>
       <div class="md-btns"><button type="button" class="md-btn go" data-act="golive"><span class="md-dot"></span> Go live</button></div></section>`)
    : `<section class="md-card md-lc on"><h2>Live for everyone <small>${liveErr ? '' : when ? 'last update ' + when : 'connecting…'}</small></h2>
       <div class="md-liveline"><span class="md-dot"></span><b>LIVE</b><span>On the site now: anyone who taps <b style="color:inherit;letter-spacing:0;font:inherit;font-weight:700">LIVE</b> sees this day, updating as you enter scores.</span></div>
       ${liveErr ? `<div class="md-err">${esc(liveErr)}</div>` : ''}
       <p class="md-note">${fastUp() ? '<b style="color:var(--lime)">Instant:</b> every point reaches watchers within a second or two.'
         : 'Instant relay connecting… until it is up, watchers get ' + (sentToday() >= DAY_SOFT ? 'each finished result (today\'s backup allowance is nearly used up).'
           : (midGame() ? `points about every ${Math.round(Math.min(LIVE_GAP_MAX, liveGap()) / 1000)} seconds and ` : '') + 'every finished result at once.')}</p>
       <div class="md-btns"><button type="button" class="md-btn" data-act="share">Share watch link</button><button type="button" class="md-btn" data-act="rename">Phone name</button><button type="button" class="md-btn warn" data-act="stoplive">End live</button></div>
       <p class="md-note">Watchers see the scores as entered on <b>${esc(PHONE || 'this phone')}</b>. Updates go in scrambled, signed form through free relays: ntfy.sh (kept 12 hours) and, for instant points, the public HiveMQ and EMQX brokers.</p></section>`;
}

// ---- viewer side
let lastTs = 0, seenAt = 0, liveState = 'connecting', scorerName = '', endedAt = 0, fastSub = [];
const liveOK = () => liveState === 'live' || fastSub.some((l) => l.up);
function badge() {
  const b = document.querySelector('.md-live'); if (!b) return;
  b.hidden = false;
  const ago = lastTs ? Math.max(0, Math.round((Date.now() - lastTs) / 1000)) : null;
  // the badge says what is happening: LIVE only while a day is being played
  const playing = S.stage === 'play' && !endedAt;
  const label = !liveOK() ? 'OFFLINE' : endedAt ? 'ENDED' : playing ? 'LIVE' : lastTs ? 'SETTING UP' : 'NO GAME';
  b.querySelector('b').textContent = label;
  b.querySelector('small').textContent = !liveOK() ? 'reconnecting…'
    : endedAt ? `at ${clock(endedAt)}`
    : !playing ? (lastTs ? 'starting soon' : 'waiting')
    : ago < 5 ? 'just now' : ago < 60 ? `${ago}s ago` : ago < 5400 ? `${Math.round(ago / 60)}m ago` : `${Math.round(ago / 3600)}h ago`;
  b.classList.toggle('off', !liveOK() || (playing && ago != null && ago > 1800));
  b.classList.toggle('idle', liveOK() && !playing);
  b.setAttribute('aria-label', label === 'LIVE' ? 'Live now' : label.toLowerCase());
}

// live_channel.json "hide_before": days sent before it were cleared from the site and are not shown again
const hidden = (o) => !!(CFG.live.hide_before && o.ts < CFG.live.hide_before);
async function applyObj(o) {
  if (!o || o.v !== 1 || o.ts <= lastTs || hidden(o)) return;   // the same update can arrive on both lanes
  if (o.off) { lastTs = o.ts; seenAt = Date.now(); endedAt = o.ts; scorerName = o.nm || ''; S = Object.assign(blank(), { stage: 'wait' }); render(); badge(); return; }
  endedAt = 0;
  const first = !lastTs; lastTs = o.ts; seenAt = Date.now();
  const before = first || S.stage !== 'play' ? null : doneIds();
  const y = scrollY; scorerName = o.nm || '';
  S = unpack(o); render(); scrollTo(0, y); badge();
  if (!before || S.stage !== 'play') return;
  // results that came in with this update: light the card and say who won
  const fresh = order().filter(([id, m]) => final_(m) && !before.has(id + ':' + m.sa + '-' + m.sb));
  fresh.forEach(([id]) => app.querySelector(`[data-card="${id}"]`)?.classList.add('flash'));
  const last = fresh[fresh.length - 1];
  if (last) { const m = last[1], w = winner(m); toast(champion() ? `${tname(w)} are the champions!` : `${last[2]}: ${tname(w)} win ${Math.max(m.sa, m.sb)}-${Math.min(m.sa, m.sb)}`); }
}
const doneIds = () => new Set(order().filter(([, m]) => final_(m)).map(([id, m]) => id + ':' + m.sa + '-' + m.sb));
async function applyMsg(msg) {
  try { await applyObj(await readMsg(msg)); } catch (e) { /* not signed by the scorer, or not ours */ }
}
async function pollLatest() {
  try { const l = await latestLive(); if (l) { await applyObj(l.o); return true; } } catch (e) { /* offline */ }
  return false;
}
// ---- signatures (ECDSA P-256): the site holds only the public half
const ECDSA = { name: 'ECDSA', namedCurve: 'P-256' }, SIG = { name: 'ECDSA', hash: 'SHA-256' };
let pubP = null, privP = null;
const pubKey = () => (pubP = pubP || crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CFG.live.pub.x, y: CFG.live.pub.y, ext: true }, ECDSA, false, ['verify']));
const privKey = () => (privP = privP || crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CFG.live.pub.x, y: CFG.live.pub.y, d: SCORER, ext: true }, ECDSA, false, ['sign']));
async function signed(body) {
  const sig = new Uint8Array(await crypto.subtle.sign(SIG, await privKey(), new TextEncoder().encode(body)));
  return body + '.' + b64u.enc(sig);
}
async function readMsg(msg) {
  const i = String(msg).lastIndexOf('.'); if (i < 1) return null;
  const body = msg.slice(0, i);
  let ok = false;
  try { ok = await crypto.subtle.verify(SIG, await pubKey(), b64u.dec(msg.slice(i + 1)), new TextEncoder().encode(body)); } catch (e) { ok = false; }
  return ok ? unseal(body, CFG.live.k) : null;
}
async function scorerKeyWorks() {
  try { const t = new TextEncoder().encode('scorer-check'); const sg = await crypto.subtle.sign(SIG, await privKey(), t); return await crypto.subtle.verify(SIG, await pubKey(), sg, t); } catch (e) { return false; }
}
function watch() {
  if (!canLive()) { app.innerHTML = '<section class="md-card"><h2>Live scores</h2><p class="md-note">Open this link in an up-to-date browser, from the site\'s https address.</p></section>'; return; }
  pollLatest().then((got) => { if (!got && S.stage === 'wait') render(); });
  let es = null;
  const connect = () => {
    try { if (es) es.close(); } catch (e) { /* closed */ }
    es = new EventSource(`${LIVE_HOST}/${LIVE_T}/sse`);
    es.onopen = () => { const back = liveState === 'down'; liveState = 'live'; badge(); if (back) pollLatest(); };
    es.onmessage = (ev) => { try { const m = JSON.parse(ev.data); if (m.event === 'message') applyMsg(m.message); } catch (e) { /* keepalive */ } };
    es.onerror = () => { liveState = 'down'; badge(); };
  };
  connect();
  fastSub = FAST_URLS.map((u) => mqttLink(u, fastTopic(LIVE_T), (msg) => applyMsg(msg), () => badge()));
  setInterval(badge, 5000);
  // the live connection brings every update; while it is down, catch up every 20 s (and straight away when the phone wakes the page)
  setInterval(() => { if (liveState !== 'live' && !document.hidden) pollLatest(); }, 20000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { pollLatest(); if (!es || es.readyState === 2) connect(); fastSub.forEach((l) => l.kick()); } });
}
// organiser login: the passcode unlocks the scorer key on this phone (wrong passcode: nothing unlocks)
const loginBtn = () => (CFG.live.lock && !SCORER ? '<button type="button" class="md-btn" data-act="login">Organiser login</button>' : '');
// watchers' pages: the organiser's way in, at the top of the page
const topLogin = () => (CFG.live.lock && !SCORER ? '<div class="md-btns md-toplogin"><button type="button" class="md-btn cy" data-act="login">Organiser login</button></div>' : '');
async function unlockKey(pass) {
  const L = CFG.live.lock;
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pass), 'PBKDF2', false, ['deriveKey']);
  const k = await crypto.subtle.deriveKey({ name: 'PBKDF2', salt: b64u.dec(L.salt), iterations: L.iter, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
  try { return new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64u.dec(L.iv) }, k, b64u.dec(L.ct))); } catch (e) { return ''; }
}
function showLogin() {
  const box = document.getElementById('md-login'); if (!box) return;
  box.innerHTML = `<section class="md-card"><h2>Organiser login</h2>
    <form class="md-login" data-login>
      <label class="md-f"><span>Passcode</span><input class="md-in" type="password" name="pw" autocomplete="current-password" required></label>
      <label class="md-f"><span>Name for this phone</span><input class="md-in" name="nm" maxlength="24" required placeholder="e.g. Anto's phone" value="${esc(PHONE)}"></label>
      <p class="md-note" style="margin:0">Watchers see this name next to the scores. This phone stays logged in until you log out.</p>
      <div class="md-err" hidden></div>
      <div class="md-btns" style="margin-top:4px"><button type="submit" class="md-btn go">Unlock scoring</button></div></form></section>`;
  app.querySelectorAll('[data-act="login"]').forEach((x) => { x.style.display = 'none'; });
  box.querySelector('input[name="pw"]').focus(); box.scrollIntoView({ behavior: 'smooth', block: 'center' });
}
app.addEventListener('submit', async (e) => {
  const f = e.target.closest('[data-login]'); if (!f) return;
  e.preventDefault();
  const btn = f.querySelector('button[type="submit"]'), err = f.querySelector('.md-err');
  if (!canLive()) { err.hidden = false; err.textContent = 'Open Match Day from the site\'s web address (https) to log in.'; return; }
  btn.disabled = true; btn.textContent = 'Checking…'; err.hidden = true;
  const d = await unlockKey(f.pw.value);
  let ok = false;
  if (d) { try { const t = new TextEncoder().encode('login-check'); const pk = await crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: CFG.live.pub.x, y: CFG.live.pub.y, d, ext: true }, ECDSA, false, ['sign']); ok = await crypto.subtle.verify(SIG, await pubKey(), await crypto.subtle.sign(SIG, pk, t), t); } catch (x) { ok = false; } }
  if (!ok) { btn.disabled = false; btn.textContent = 'Unlock scoring'; err.hidden = false; err.textContent = 'That passcode is not right.'; f.pw.select(); return; }
  try { localStorage.setItem(SKEY, d); localStorage.setItem(NKEY, f.nm.value.trim().slice(0, 24)); } catch (x) { err.hidden = false; err.textContent = 'This browser cannot save (private mode?). Use a normal window.'; btn.disabled = false; btn.textContent = 'Unlock scoring'; return; }
  // a day already live from another device (made on the laptop, say): open it here, ready for scores
  btn.textContent = 'Opening the live day…';
  const l = await liveElsewhere();
  if (l) { try { adoptLive(l.o); } catch (x) { /* could not save: open this phone's own day */ } }
  window.location.href = 'matchday.html';
});

function renderWait() {
  app.innerHTML = `<section class="md-hero"><div class="md-kick">Live scores</div><h1>Match <span>Day</span></h1>
    <p>${endedAt ? `The live day was ended at ${clock(endedAt)}${scorerName ? ` on ${esc(scorerName)}` : ''}. The next one appears here by itself when the organiser starts it.` : lastTs ? 'The scorer is setting up the day. The schedule appears here as soon as it starts.' : 'No match day is live right now. When the scorer starts one, it appears here by itself: no need to refresh.'}</p>${topLogin()}</section>
    <div id="md-login"></div>
    <section class="md-card"><div class="md-liveline"><span class="md-dot"></span><b>WATCHING</b><span>${endedAt ? 'Nothing is live now. This page wakes up by itself for the next day.' : 'Connected and waiting for the scorer.'}</span></div>
    <div class="md-btns"><a class="md-btn" href="index.html">Back to the Arena</a>${SCORER ? '<a class="md-btn" href="matchday.html">Open scoring</a>' : ''}</div>
    ${SCORER ? '' : '<p class="md-note">Only the organiser can schedule a day and keep score. Everyone else watches here.</p>'}</section>`;
}

/* ------------------------------------------------------------------ rules */
// rally scoring to the target (21): win by two from deuce, capped at target + 9 (30)
const scoreProblem = (a, b, T) => {
  if (a == null || b == null) return null;
  if (a === b) return 'The scores are level: a game needs a winner.';
  const hi = Math.max(a, b), lo = Math.min(a, b), cap = T + 9;
  if (hi < T) return `Nobody has reached ${T} yet.`;
  if (hi === T) return lo <= T - 2 ? null : `${hi}-${lo}: past ${T - 1}-all a game needs a two-point lead.`;
  if (hi < cap) return hi - lo === 2 ? null : `${hi}-${lo}: past ${T} a game ends on a two-point lead.`;
  if (hi === cap) return lo >= cap - 2 ? null : `${hi}-${lo} is not a possible finish.`;
  return `${hi} is past the ${cap}-point cap.`;
};
// finished: both scores in, someone reached the target, and the game is not still going (21-20 is not over)
const scored = (m) => !!m && m.sa != null && m.sb != null && m.sa !== m.sb && Math.max(m.sa, m.sb) >= S.target && !inPlay(m);
const started = (m) => !!m && (m.sa != null || m.sb != null);
// in play: started and nobody has won yet (below the target, or within a point past 20-all: 21-20 is not over).
// An irregular score typed on purpose (23-20) counts as finished, with its warning on the card.
const inPlay = (m) => { if (!started(m)) return false; const x = m.sa ?? 0, y = m.sb ?? 0, hi = Math.max(x, y); return hi < S.target || (Math.abs(x - y) < 2 && hi < S.target + 9); };
const final_ = scored;
const winner = (m) => (scored(m) ? (m.sa > m.sb ? m.a : m.b) : null);

// qualifier table: points difference, then points scored, then wins, then season ranking (as in the workbook)
function table(ms, players) {
  const t = Object.fromEntries(players.map((n) => [n, { n, P: 0, W: 0, F: 0, A: 0 }]));
  for (const m of ms) {
    if (!scored(m)) continue;
    for (const [side, f, a] of [[m.a, m.sa, m.sb], [m.b, m.sb, m.sa]]) for (const n of side) { const r = t[n]; if (!r) continue; r.P++; r.W += f > a; r.F += f; r.A += a; }
  }
  return Object.values(t).map((r) => ({ ...r, D: r.F - r.A }))
    .sort((x, y) => y.D - x.D || y.F - x.F || y.W - x.W || squad().indexOf(x.n) - squad().indexOf(y.n));
}

/* ------------------------------------------------------------------ scheduling */
function shape(s = S) {
  const ps = squad(s).filter((n) => s.avail[n].on);
  const from = Object.fromEntries(ps.map((n) => [n, Math.max(1, s.avail[n].from || 1)]));
  if (ps.length < 4) return { ps, err: 'Pick at least four players.' };
  let R = Math.ceil(ps.length * s.per / 4);
  for (let k = 0; k < 6; k++) {
    const tot = sum(ps.map((n) => Math.min(s.per, Math.max(0, R - from[n] + 1))));
    const R2 = Math.max(1, Math.ceil(tot / 4));
    if (R2 === R) break; R = R2;
  }
  // no partner pair twice in the qualifier: every round uses two pairs and n players make only n(n-1)/2,
  // so the day stops at that many rounds and the matches are shared out (some play one more than others)
  const pairs = ps.length * (ps.length - 1) / 2, Rmax = Math.floor(pairs / 2);
  const capped = R > Rmax;
  if (capped) R = Rmax;
  const per = capped ? Math.floor(4 * R / ps.length) : s.per;
  const cap = Object.fromEntries(ps.map((n) => [n, Math.max(0, R - from[n] + 1)]));
  const base = Object.fromEntries(ps.map((n) => [n, Math.min(per, cap[n])]));
  const extra = 4 * R - sum(Object.values(base));
  const roomy = ps.filter((n) => base[n] < cap[n]).length;
  let err = null;
  for (let r = 1; r <= R && !err; r++) { const k = ps.filter((n) => from[n] <= r).length; if (k < 4) err = `Only ${k} players are there in round ${r}: move a late start earlier.`; }
  if (!err && extra > roomy) err = 'The late starts leave too few matches to share out: move a late start earlier or lower the matches each.';
  return { ps, from, R, cap, base, extra, err, per, capped, pairs };
}

function evaluate(rounds, ps, from, balance) {
  const part = new Map(), opp = new Map();
  let gaps = 0, worst = 0, run3 = 0, longRest = 0, maxRun = 0, runPen = 0, restPen = 0, b2b = 0, b2bTop = 0, same4 = 0, sameNext = 0;
  const quad = new Map(); let prevQ = '';
  for (const r of rounds) {
    const q = [...r.a, ...r.b].sort().join('|');
    if (quad.has(q)) same4++; if (q === prevQ) sameNext++; quad.set(q, 1); prevQ = q;
    part.set(pk(...r.a), (part.get(pk(...r.a)) || 0) + 1); part.set(pk(...r.b), (part.get(pk(...r.b)) || 0) + 1);
    for (const x of r.a) for (const y of r.b) opp.set(pk(x, y), (opp.get(pk(x, y)) || 0) + 1);
    const g = Math.abs(str(r.a) - str(r.b)); gaps += g; worst = Math.max(worst, g);
  }
  for (const n of ps) {
    let run = 0, rest = 0, played = 0;
    const total = rounds.filter((r) => r.a.includes(n) || r.b.includes(n)).length;
    let wait = 0, mine = 0;
    rounds.forEach((r, i) => {
      if (i + 1 < from[n]) return;
      if (r.a.includes(n) || r.b.includes(n)) { run++; played++; maxRun = Math.max(maxRun, run); if (run >= 2) mine++; if (run >= 3) { run3++; runPen += run - 2; } rest = 0; }
      else {
        run = 0;
        if (played > 0 && played < total) { rest++; if (rest >= 2) { longRest++; restPen += rest - 1; } }
        else if (!played) { wait++; if (wait >= 2) restPen += wait - 1; }   // a long wait before the first match counts too
      }
    });
    b2b += mine; b2bTop = Math.max(b2bTop, mine);
  }
  let rep = 0; part.forEach((c) => { rep += Math.max(0, c - 1); });
  let oppOver = 0; opp.forEach((c) => { oppOver += Math.max(0, c - 2); });
  // longer runs and longer waits cost more and more: one six-in-a-row is far worse than two threes
  // back-to-back matches: a rest after every match is the aim, so each one costs, and nobody should get many
  const cost = 1000 * rep + 400 * sameNext + 200 * runPen + 45 * b2b + 25 * b2bTop + 40 * same4 + 14 * restPen + 12 * oppOver + (balance ? 3 * gaps + 6 * worst : 0);
  return { cost, rep, run3, maxRun, longRest, oppOver, runPen, restPen, b2b, b2bTop, same4, meanGap: rounds.length ? gaps / rounds.length : 0, worst };
}

function attempt(ps, R, from, tgt, balance) {
  const left = { ...tgt }, run = {}, rest = {}, part = new Map(), opp = new Map();
  ps.forEach((n) => { run[n] = 0; rest[n] = 0; });
  const rounds = [];
  for (let r = 1; r <= R; r++) {
    const here = ps.filter((n) => from[n] <= r && left[n] > 0);
    if (here.length < 4) return null;
    const togo = R - r + 1;
    const four = here.map((n) => {
      const must = left[n] >= togo ? 1000 : 0;
      const tired = run[n] >= 2 ? -7 : run[n] === 1 ? -3 : 0;
      return [n, must + 4 * left[n] / togo + tired + 0.9 * rest[n] + Math.random() * 1.3];
    }).sort((x, y) => y[1] - x[1]).slice(0, 4).map((x) => x[0]);
    const [p, q, u, v] = four;
    let best = null, bc = Infinity;
    for (const [a, b] of [[[p, q], [u, v]], [[p, u], [q, v]], [[p, v], [q, u]]]) {
      let c = 70 * ((part.get(pk(...a)) || 0) + (part.get(pk(...b)) || 0));
      for (const x of a) for (const y of b) { const o = opp.get(pk(x, y)) || 0; c += o >= 2 ? 12 * (o - 1) : o; }
      if (balance) c += 3.5 * Math.abs(str(a) - str(b));
      c += Math.random() * 0.6;
      if (c < bc) { bc = c; best = Math.random() < 0.5 ? [a, b] : [b, a]; }
    }
    const [a, b] = best;
    rounds.push({ a, b });
    part.set(pk(...a), (part.get(pk(...a)) || 0) + 1); part.set(pk(...b), (part.get(pk(...b)) || 0) + 1);
    for (const x of a) for (const y of b) opp.set(pk(x, y), (opp.get(pk(x, y)) || 0) + 1);
    for (const n of ps) {
      if (from[n] > r) continue;
      if (four.includes(n)) { left[n]--; run[n]++; rest[n] = 0; } else { run[n] = 0; rest[n]++; }
    }
  }
  if (ps.some((n) => left[n] !== 0)) return null;
  return rounds;
}

function search(ps, R, from, base, cap, extra, balance, ms = 380) {
  let best = null;
  const t0 = performance.now();
  for (let it = 0; it < 20000 && (it < 400 || performance.now() - t0 < ms); it++) {
    const tgt = { ...base };
    shuffle(ps.filter((n) => base[n] < cap[n])).slice(0, extra).forEach((n) => { tgt[n]++; });
    const rounds = attempt(ps, R, from, tgt, balance);
    if (!rounds) continue;
    const ev = evaluate(rounds, ps, from, balance);
    if (!best || ev.cost < best.ev.cost) best = { rounds, ev, tgt };
  }
  return best;
}

// Exact draw, used for the day's schedule. Priorities, in order:
//   1. no partner pair twice (a pair repeats only when there are too few pairs for the matches asked for),
//   2. teams as even as the ratings allow: the smallest widest gap, then the smallest total gap,
//   3. then rests: nobody three in a row if it can be helped, rests spread out (scored by evaluate()).
// It lists every possible match, picks sets of matches that meet the counts by backtracking (closest
// matches first, ties in random order so each draw differs), then puts each set into round order.
function orderRounds(set, ps, R, from) {
  const left = set.slice(), rounds = [], run = {}, rest = {}, rem = {};
  ps.forEach((n) => { run[n] = 0; rest[n] = 0; rem[n] = 0; });
  set.forEach((m) => m.a.concat(m.b).forEach((n) => { rem[n]++; }));
  for (let r = 1; r <= R; r++) {
    const togo = R - r + 1;
    let bi = -1, bs = -Infinity;
    left.forEach((m, i) => {
      const four = m.a.concat(m.b);
      if (four.some((n) => from[n] > r)) return;
      let sc = Math.random() * 1.5;
      for (const n of four) sc += (run[n] >= 2 ? -8 : run[n] === 1 ? -0.8 : 0) + 0.9 * rest[n] + 4 * rem[n] / togo;
      // anyone who must play every round left has to be in this one
      for (const n of ps) if (from[n] <= r && rem[n] >= togo && !four.includes(n)) sc -= 1000;
      if (sc > bs) { bs = sc; bi = i; }
    });
    if (bi < 0) return null;
    const m = left.splice(bi, 1)[0], four = m.a.concat(m.b);
    rounds.push(Math.random() < 0.5 ? { a: m.a, b: m.b } : { a: m.b, b: m.a });
    for (const n of ps) {
      if (from[n] > r) continue;
      if (four.includes(n)) { run[n]++; rest[n] = 0; rem[n]--; } else { run[n] = 0; rest[n]++; }
    }
  }
  return rounds;
}

// Rests: swap rounds while it spreads them better (nobody three in a row, no long waits mid-day), keeping late starts valid.
function polish(rounds, ps, from, balance) {
  const valid = (t) => t.every((r, i) => r.a.concat(r.b).every((n) => from[n] <= i + 1));
  let cur = rounds.slice(), ev = evaluate(cur, ps, from, balance), better = true;
  const tryIt = (t) => { if (!valid(t)) return; const e = evaluate(t, ps, from, balance); if (e.cost < ev.cost) { cur = t; ev = e; better = true; } };
  for (let pass = 0; better && pass < 8; pass++) {
    better = false;
    for (let i = 0; i < cur.length; i++) for (let j = 0; j < cur.length; j++) {
      if (i === j) continue;
      if (i < j) { const t = cur.slice(); [t[i], t[j]] = [t[j], t[i]]; tryIt(t); }   // swap two rounds
      const t = cur.slice(); t.splice(j, 0, t.splice(i, 1)[0]); tryIt(t);            // move one round
    }
  }
  return { rounds: cur, ev };
}

function exactDraw(ps, R, from, base, cap, balance, ms = 1200) {
  const t0 = performance.now();
  // exactly the matches asked for; one more only for the few the court total forces (players x matches not a multiple of 4)
  const extra = 4 * R - sum(ps.map((n) => base[n]));
  const up = Object.fromEntries(ps.map((n) => [n, extra > 0 && base[n] < cap[n] ? base[n] + 1 : base[n]]));
  const pairs = [];
  for (let i = 0; i < ps.length; i++) for (let j = i + 1; j < ps.length; j++) pairs.push([ps[i], ps[j]]);
  const all = [];
  for (let i = 0; i < pairs.length; i++) for (let j = i + 1; j < pairs.length; j++) {
    const a = pairs[i], b = pairs[j];
    if (a.some((x) => b.includes(x))) continue;
    all.push({ a, b, g: Math.abs(str(a) - str(b)), ka: pk(...a), kb: pk(...b) });
  }
  const gaps = balance ? [...new Set(all.map((m) => m.g))].sort((x, y) => x - y) : [Infinity];
  const LIMIT = 30000, npairs = pairs.length;
  // repeats allowed: none, unless there are fewer different pairs than the matches need; then as few as possible
  const minRep = Math.max(0, 2 * R - npairs);
  let held = null, wider = 0;
  // the fewest back-to-backs one court allows: two rounds of four from k players share at least 8 - k of them
  let lowB2b = 0;
  for (let r = 2; r <= R; r++) lowB2b += Math.max(0, 8 - ps.filter((n) => from[n] <= r).length);
  const rested = (ev) => !ev.runPen && !ev.restPen && (lowB2b === 0 || ev.b2b <= lowB2b) && ev.b2bTop <= Math.max(1, Math.ceil(lowB2b / ps.length));
  for (let budget = minRep; budget <= minRep + 4; budget++) {
    const maxUse = budget ? (2 * npairs >= 2 * R ? 2 : 3) : 1;
    // when every pair has to play, the gap can't be smaller than the closest match the hardest pair can get
    const lb = 2 * R - budget >= npairs ? Math.max(...pairs.map((q) => Math.min(...all.filter((m) => m.ka === pk(...q) || m.kb === pk(...q)).map((m) => m.g)))) : 0;
    for (const G of gaps) {
      if (G < lb) continue;
      const cand = all.filter((m) => m.g <= G);
      const sets = [];
      let misses = 0;
      for (let pass = 0; pass < 40 && sets.length < 60 && misses < 3 && performance.now() - t0 < ms; pass++) {
        const order = shuffle(cand.slice()).sort((x, y) => x.g - y.g);   // closest first; the sort keeps the random order of ties
        const cnt = Object.fromEntries(ps.map((n) => [n, 0])), use = new Map(), pick = [], inSet = new Set();
        let nodes = 0, found = 0, reps = 0;
        const again = (m) => ((use.get(m.ka) || 0) > 0) + ((use.get(m.kb) || 0) > 0);
        const fits = (m) => !inSet.has(m) && (use.get(m.ka) || 0) < maxUse && (use.get(m.kb) || 0) < maxUse && reps + again(m) <= budget && !m.a.concat(m.b).some((n) => cnt[n] >= up[n]);
        const go = () => {
          if (++nodes > LIMIT || found >= 3) return;
          if ((nodes & 511) === 0 && performance.now() - t0 > ms) { nodes = LIMIT + 1; return; }
          const togo = R - pick.length;
          if (!togo) { if (ps.every((n) => cnt[n] >= base[n])) { sets.push(pick.slice()); found++; } return; }
          if (sum(ps.map((n) => Math.max(0, base[n] - cnt[n]))) > 4 * togo) return;
          const open = order.filter(fits);
          if (open.length < togo) return;
          // the player who still needs matches and has the fewest ways to get them is placed first
          let who = null, opts = null;
          for (const n of ps) {
            const need = base[n] - cnt[n]; if (need <= 0) continue;
            const o = open.filter((m) => m.a.includes(n) || m.b.includes(n));
            if (o.length < need) return;
            if (!opts || o.length < opts.length) { who = n; opts = o; }
          }
          if (!who) opts = open;   // everyone has their matches: the rest are the extra ones
          for (const m of opts) {
            const four = m.a.concat(m.b), rr = again(m);
            reps += rr; four.forEach((n) => { cnt[n]++; }); use.set(m.ka, (use.get(m.ka) || 0) + 1); use.set(m.kb, (use.get(m.kb) || 0) + 1); pick.push(m); inSet.add(m);
            go();
            reps -= rr; pick.pop(); inSet.delete(m); four.forEach((n) => { cnt[n]--; }); use.set(m.ka, use.get(m.ka) - 1); use.set(m.kb, use.get(m.kb) - 1);
            if (nodes > LIMIT || found >= 3) return;
          }
        };
        go();
        if (!found && nodes <= LIMIT) break;   // searched every set at this gap: none fits, so try a wider gap
        if (!found) misses++;
      }
      // order every set a few ways, then polish the rests of the most promising orders
      const cands = [];
      for (const set of sets) {
        const tops = [];
        for (let k = 0; k < 25; k++) {
          const rounds = orderRounds(set, ps, R, from); if (!rounds) continue;
          tops.push({ rounds, ev: evaluate(rounds, ps, from, balance) });
        }
        tops.sort((x, y) => x.ev.cost - y.ev.cost);
        cands.push(...tops.slice(0, 2));
      }
      cands.sort((x, y) => x.ev.cost - y.ev.cost);
      let best = null;
      for (const c of cands.slice(0, 8)) {
        const pol = polish(c.rounds, ps, from, balance);
        if (!best || pol.ev.cost < best.ev.cost) {
          const tgt = Object.fromEntries(ps.map((n) => [n, 0])); pol.rounds.forEach((r) => r.a.concat(r.b).forEach((n) => { tgt[n]++; }));
          best = { rounds: pol.rounds, ev: pol.ev, tgt };
        }
      }
      // a three-in-a-row, a long wait, more back-to-backs than the court forces, or one player carrying more
      // than their share of them at the closest gap: look a few gaps wider for a draw that rests everyone better
      if (best && (!held || best.ev.cost < held.ev.cost)) held = best;
      if (held && (rested(held.ev) || ++wider > 6)) return held;
      if (performance.now() - t0 >= ms) return held;
    }
    if (held) return held;
  }
  return held;
}

// The day's draw. Rules, in order: (1) every player gets exactly the matches asked for (a few get one more only
// when players x matches is not a multiple of 4), (2) no partner pair twice unless there are too few pairs,
// (3) proper rest: nobody three in a row and no long waits when the numbers allow it, (4) teams as even as
// the ratings (the latest day's, see matchday.next_ratings) allow. Two generators, the better draw wins.
function drawDay(sh, balance) {
  const ex = exactDraw(sh.ps, sh.R, sh.from, sh.base, sh.cap, balance);
  let se = search(sh.ps, sh.R, sh.from, sh.base, sh.cap, sh.extra, balance);
  if (se) { const p = polish(se.rounds, sh.ps, sh.from, balance); se = { rounds: p.rounds, ev: p.ev, tgt: se.tgt }; }
  if (!ex) return se;
  if (!se) return ex;
  return se.ev.cost < ex.ev.cost ? se : ex;
}

/* ------------------------------------------------------------------ knockout */
// The eliminators follow straight on from the last qualifier: put them in the order that gives its four
// players a rest first where they can (fewest back-to-backs, never three in a row if it can be helped).
// Only the order changes; who plays with whom stays as drawn.
function restAfterQual(rounds) {
  const last = S.qual && S.qual[S.qual.length - 1];
  if (!last || rounds.length < 2) return rounds;
  const perms = (a) => (a.length < 2 ? [a] : a.flatMap((x, i) => perms(a.filter((_, j) => j !== i)).map((p) => [x, ...p])));
  const cost = (seq) => {
    const run = {}; let c = 0;
    [last, ...seq].forEach((r) => {
      const four = r.a.concat(r.b);
      Object.keys(run).forEach((n) => { if (!four.includes(n)) run[n] = 0; });
      four.forEach((n) => { run[n] = (run[n] || 0) + 1; if (run[n] >= 2) c += 1; if (run[n] >= 3) c += 10; });
    });
    return c;
  };
  let pick = rounds, pc = cost(rounds);
  for (const p of perms(rounds)) { const c = cost(p); if (c < pc) { pick = p; pc = c; } }
  return pick;
}
function koPlan(seeds, E, textOnly) {
  const N = seeds.length, s = seeds;
  if (E === 0 || N < 5) return { E: 0, direct: s.slice(0, 4), pool: [], join: 0, elim: [], final: { a: [s[0], s[3]], b: [s[1], s[2]], sa: null, sb: null },
    text: 'No eliminator: seeds 1 and 4 take on seeds 2 and 3 in the final.' };
  if (E === 1 && N >= 6) return { E: 1, direct: [s[0], s[1]], pool: s.slice(2, 6), join: 2, elim: [{ a: [s[2], s[5]], b: [s[3], s[4]], sa: null, sb: null }], final: null,
    text: 'Seeds 1 and 2 go straight to the final. Seeds 3-6 play one eliminator; its points are added to their qualifier totals, the four are re-ranked, and the top two join the final: seed 1 takes the lower of the two, seed 2 the higher.' + (N > 6 ? ` Seed${N > 7 ? 's 7-' + N : ' 7'} umpire${N > 7 ? '' : 's'}.` : '') };
  if (E === 1) return { E: 1, direct: [s[0]], pool: s.slice(1, 5), join: 3, elim: [{ a: [s[1], s[4]], b: [s[2], s[3]], sa: null, sb: null }], final: null,
    text: 'Seed 1 goes straight to the final and umpires the eliminator. Seeds 2-5 play one eliminator; its points are added to their qualifier totals, the four are re-ranked, and the top three join: the first two pair up and the third partners seed 1.' };
  const pool = s.slice(1, 7);
  const k = pool.length, slots = 4 * E, b = Math.floor(slots / k);
  const from = Object.fromEntries(pool.map((n) => [n, 1]));
  const base = Object.fromEntries(pool.map((n) => [n, b]));
  const cap = Object.fromEntries(pool.map((n) => [n, E]));
  const best = textOnly ? null : search(pool, E, from, base, cap, slots - b * k, true, 200);
  const elim = restAfterQual(best ? best.rounds : []).map((r) => ({ a: r.a, b: r.b, sa: null, sb: null }));
  return { E, direct: [s[0]], pool, join: 3, elim, final: null,
    text: `Seed 1 goes straight to the final and umpires. Seeds 2-${k + 1} play ${E} eliminators with changing partners; their points are added to the qualifier totals, the ${k} are re-ranked, and the top three join: the first two pair up and the third partners seed 1.` };
}
function recount() {
  if (!S.ko || !S.ko.pool.length) return [];
  const q = table(S.qual, squad().filter((n) => S.avail[n].on));
  const e = table(S.ko.elim, S.ko.pool);
  const byN = Object.fromEntries(e.map((r) => [r.n, r]));
  return q.filter((r) => S.ko.pool.includes(r.n)).map((r) => {
    const x = byN[r.n] || { P: 0, W: 0, F: 0, A: 0 };
    return { n: r.n, P: r.P + x.P, W: r.W + x.W, F: r.F + x.F, A: r.A + x.A, D: r.D + x.F - x.A, inE: x.P, seed: S.ko.seeds.indexOf(r.n) };
  }).sort((x, y) => y.D - x.D || y.F - x.F || y.W - x.W || x.seed - y.seed);
}
function finalTeams() {
  const k = S.ko; if (!k) return null;
  if (k.E === 0) return k.final;
  if (!k.elim.every(scored)) return null;
  const rc = recount();
  if (k.join === 2) return { a: [k.direct[0], rc[1].n], b: [k.direct[1], rc[0].n] };
  return { a: [k.direct[0], rc[2].n], b: [rc[0].n, rc[1].n] };
}
const sameTeams = (f, t) => f && t && pk(...f.a) === pk(...t.a) && pk(...f.b) === pk(...t.b);
function syncFinal() {
  const k = S.ko; if (!k || k.E === 0) return;
  const t = finalTeams();
  if (!t) { if (k.final && k.final.sa == null && k.final.sb == null) { k.final = null; if (k.fGo) k.fGo = false; } return; }
  if (!k.final) { if (k.fGo === false) return; k.final = { a: t.a, b: t.b, sa: null, sb: null }; }
  else if (!sameTeams(k.final, t)) {
    if (k.final.sa == null && k.final.sb == null) k.final = { a: t.a, b: t.b, sa: null, sb: null };
    else k.finalStale = true;
  } else k.finalStale = false;
}

/* ------------------------------------------------------------------ all matches of the day */
function allMatches(s = S) {
  const out = s.qual.map((m, i) => ({ ...m, label: `Round ${i + 1}`, stage: 'q' }));
  if (s.ko) {
    s.ko.elim.forEach((m, i) => out.push({ ...m, label: s.ko.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', stage: 'e' }));
    if (s.ko.final) out.push({ ...s.ko.final, label: 'Final', stage: 'f' });
  }
  return out;
}
const totalPlanned = () => S.qual.length + (S.ko ? S.ko.elim.length + 1 : (S.elims >= 2 ? S.elims : Math.min(S.elims, 1)) + 1);
const champion = () => (S.ko && S.ko.final && S.ko.cGo !== false && scored(S.ko.final) ? winner(S.ko.final) : null);
// the final is scored but the organiser has not confirmed it yet (the champions are revealed on Confirm)
const finalWaiting = () => !!(S.ko && S.ko.final && S.ko.cGo === false && scored(S.ko.final));
// every eliminator is scored but the organiser has not moved on to the final yet
const elimWaiting = () => !!(S.ko && S.ko.elim.length && !S.ko.final && S.ko.fGo === false && S.ko.elim.every(scored));

/* ------------------------------------------------------------------ rendering: setup */
// rating shown on a player's tile: today's rating, and how it moved since the last day they played
function rateTag(p) {
  const r = RATE(p.n), mv = p.last ? p.r - p.last : 0;
  const arrow = mv > 0 ? `<i class="up">▲ from ${p.last}</i>` : mv < 0 ? `<i class="dn">▼ from ${p.last}</i>` : '';
  return `<span class="md-star" title="Rating ${r} of 5 for this day: ${esc(CFG.rateFrom || '')}">${'★'.repeat(r)}<s>${'★'.repeat(5 - r)}</s></span>${arrow}`;
}
// ---- organiser: the site's winner pop-up (latest / a chosen day / off), signed and sent on its own channel ----
const POPKEY = 'bx-md-pop';
const popTopic = () => `${LIVE_HOST}/${CFG.live.t}-pop`;
const popLabel = (o) => (!o || o.mode === 'latest' ? 'latest result' : o.mode === 'off' ? 'off' : `showing ${o.day}`);
async function popCurrent() {
  let best = null;
  const tryMsg = async (msg) => { try { const o = await readMsg(msg); if (o && o.kind === 'pop' && (!best || o.ts > best.o.ts)) best = { o, msg }; } catch (e) { /* not ours */ } };
  try { const r = await fetch(`${popTopic()}/json?poll=1&since=12h`); for (const l of (await r.text()).trim().split('\n').filter(Boolean)) { try { const m = JSON.parse(l); if (m.event === 'message') await tryMsg(m.message); } catch (e) { /* skip */ } } } catch (e) { /* offline */ }
  try { const mine = localStorage.getItem(POPKEY); if (mine) await tryMsg(mine); } catch (e) { /* none */ }
  if (CFG.pop0) await tryMsg(CFG.pop0);
  return best;
}
function popUI() {
  const card = document.getElementById('md-popcard'); if (!card || RO || !SCORER || !canLive()) { if (card && (RO || !SCORER)) card.remove(); return; }
  popCurrent().then((b) => {
    const now = document.getElementById('md-popnow'); if (now) now.textContent = 'now: ' + popLabel(b && b.o);
    if (!b) return;
    const r = card.querySelector(`input[value="${b.o.mode}"]`); if (r) r.checked = true;
    if (b.o.mode === 'day') { const sel = document.getElementById('md-popday'); if (sel) sel.value = b.o.day; }
  });
}
async function popSave(btn) {
  const card = document.getElementById('md-popcard'); if (!card) return;
  const mode = (card.querySelector('input[name="md-pop"]:checked') || {}).value || 'latest';
  const day = mode === 'day' ? document.getElementById('md-popday').value : '';
  if (!confirm(mode === 'off' ? 'Turn the winner popup off for everyone?' : mode === 'day' ? `Show the ${day} champions in the popup for everyone?` : 'Go back to showing the latest result automatically?')) return;
  btn.disabled = true;
  try {
    const body = await signed(await seal({ v: 1, kind: 'pop', mode, day, ts: Date.now(), nm: PHONE }, CFG.live.k));
    const r = await fetch(popTopic(), { method: 'POST', body });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    try { localStorage.setItem(POPKEY, body); } catch (e) { /* private mode */ }
    const now = document.getElementById('md-popnow'); if (now) now.textContent = 'now: ' + popLabel({ mode, day });
    toast(mode === 'off' ? 'Popup turned off for everyone.' : mode === 'day' ? `Popup now shows ${day}.` : 'Popup back to the latest result.');
  } catch (e) { toast('Could not save (no connection?). Try again.'); }
  btn.disabled = false;
}
// the organiser's phone keeps its last setting alive on the relay (it forgets after 12 hours)
async function popKeepAlive() {
  if (RO || !SCORER || !canLive()) return;
  let mine = ''; try { mine = localStorage.getItem(POPKEY) || ''; } catch (e) { return; }
  if (!mine) return;
  try {
    const r = await fetch(`${popTopic()}/json?poll=1&since=latest`);
    const m = (await r.text()).trim().split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch (e) { return null; } }).filter((x) => x && x.event === 'message').pop();
    const mo = await readMsg(mine); if (!mo) return;
    let lo = null; if (m) { try { lo = await readMsg(m.message); } catch (e) { lo = null; } }
    if (lo && lo.kind === 'pop' && lo.ts > mo.ts) return;                        // someone set a newer one
    if (m && m.message === mine && Date.now() / 1000 - m.time < 6 * 3600) return;  // still fresh
    await fetch(popTopic(), { method: 'POST', body: mine });
  } catch (e) { /* offline */ }
}
function renderSetup() {
  setTimeout(popUI, 0);
  setTimeout(watchBanner, 0);
  const sh = shape();
  const N = sh.ps.length;
  const maxE = maxElims(N);
  if (S.elims > maxE) S.elims = maxE;
  const R = sh.R || 0;
  const counts = sh.err ? '' : (() => {
    const more = sh.extra, late = sh.ps.filter((n) => sh.base[n] < sh.per);
    let t = `<b>${N} players</b> · <b>${R} rounds</b> · `;
    t += more ? `${N - more} play <b>${sh.per}</b>, ${more} play <b>${sh.per + 1}</b> (${4 * R} places don't split evenly)` : `everyone plays <b>${sh.per}</b>`;
    if (sh.capped) t += ` · <b>no partner twice:</b> ${N} players make only ${sh.pairs} different pairs, so ${R} rounds is the most without a repeat (${S.per} each would need ${Math.ceil(N * S.per / 4)})`;
    if (late.length) t += ` · late: ${late.map((n) => `${esc(n)} ${sh.base[n]}`).join(', ')}`;
    const ko = S.elims === 0 || N < 5 ? 1 : (S.elims === 1 ? 2 : S.elims + 1);
    return t + ` · knockout <b>${ko}</b> match${ko > 1 ? 'es' : ''} · <b>${R + ko}</b> matches in all`;
  })();
  const koText = sh.err || N < 4 ? '' : koPlan(sh.ps.slice(), Math.min(S.elims, maxE), true).text;
  const rounds = Math.max(R, 1);
  const hist = history();
  app.innerHTML = `
  <div id="md-watch"></div>
  <section class="md-hero"><div class="md-kick">Session setup</div><h1>Match <span>Day</span></h1>
    <p>Pick who's playing, set the format, and the schedule is drawn for you. Scores save on this phone as you go.</p></section>
  <section class="md-card"><h2>Session</h2>
    <div class="md-row">
      <label class="md-f"><span>Week</span><input class="md-in sm" type="number" min="1" inputmode="numeric" data-k="week" value="${esc(S.week)}"></label>
      <label class="md-f"><span>Day</span><input class="md-in sm" type="number" min="1" inputmode="numeric" data-k="dayNo" value="${esc(S.dayNo)}"></label>
      <label class="md-f"><span>Date</span><input class="md-in" type="date" data-k="date" value="${esc(S.date)}"></label>
      <label class="md-f"><span>Game to</span><select class="md-in" data-k="target">${[21, 15, 11].map((t) => `<option value="${t}"${S.target === t ? ' selected' : ''}>${t} points</option>`).join('')}</select></label>
    </div>
    <p class="md-note">Last day on the site: ${esc(CFG.last)}. Teams are balanced on each player's rating (★), taken from ${esc(CFG.rateFrom || 'the workbook')}. Nobody gets the same partner twice in the qualifier (the number of rounds is kept to what the players allow), and with balancing on every match is as close on ratings as the draw allows.</p></section>
  <section class="md-card"><h2>Who's playing today? <small>${N} of ${squad().length}</small></h2>
    <div class="md-pl">${CFG.players.map((p) => {
      const a = S.avail[p.n];
      return `<div class="md-p${a.on ? ' on' : ''}"><button type="button" class="md-tog" data-tog="${esc(p.n)}" aria-pressed="${a.on}" aria-label="${esc(p.n)} playing"></button>
        <span class="md-chk">${a.on ? '✓' : ''}</span>${av(p.n)}<b>${esc(p.n)}</b>
        <em class="md-rt">${rateTag(p)}</em>
        <select data-from="${esc(p.n)}" aria-label="${esc(p.n)} joins from">${Array.from({ length: Math.max(rounds, a.from) }, (_, i) => `<option value="${i + 1}"${a.from === i + 1 ? ' selected' : ''}>${i ? `Joins round ${i + 1}` : 'From the start'}</option>`).join('')}</select></div>`;
    }).join('')}${(S.guests || []).map((g) => {
      const a = S.avail[g.n];
      return `<div class="md-p md-gp${a.on ? ' on' : ''}"><button type="button" class="md-tog" data-tog="${esc(g.n)}" aria-pressed="${a.on}" aria-label="${esc(g.n)} playing"></button>
        <span class="md-chk">${a.on ? '✓' : ''}</span><button type="button" class="md-gx" data-gdel="${esc(g.n)}" aria-label="Remove ${esc(g.n)}" title="Remove">×</button>${av(g.n)}<b>${esc(g.n)}</b>
        <em class="md-rt"><select class="md-grt" data-grate="${esc(g.n)}" aria-label="${esc(g.n)} rating">${[5, 4, 3, 2, 1].map((r) => `<option value="${r}"${g.r === r ? ' selected' : ''}>${'★'.repeat(r)}${'☆'.repeat(5 - r)}</option>`).join('')}</select><i class="ov">New player</i></em>
        <select data-from="${esc(g.n)}" aria-label="${esc(g.n)} joins from">${Array.from({ length: Math.max(rounds, a.from) }, (_, i) => `<option value="${i + 1}"${a.from === i + 1 ? ' selected' : ''}>${i ? `Joins round ${i + 1}` : 'From the start'}</option>`).join('')}</select></div>`;
    }).join('')}${addOpen ? `<form class="md-p md-add on" data-gform>
        <b>Add a player</b>
        <input class="md-in" id="md-gname" maxlength="${GUEST_MAX}" placeholder="Name" autocomplete="off" enterkeyhint="done" aria-label="New player's name">
        <select class="md-grt" id="md-grate" aria-label="Rating"><option value="" selected disabled>Pick a rating</option>${[5, 4, 3, 2, 1].map((r) => `<option value="${r}">${'★'.repeat(r)}${'☆'.repeat(5 - r)} ${r}</option>`).join('')}</select>
        <span class="md-addb"><button type="submit" class="md-btn go">Add</button><button type="button" class="md-btn" data-act="gcancel">Cancel</button></span></form>`
      : `<button type="button" class="md-p md-addt" data-act="gopen"><span class="md-plus">+</span><b>Add player</b><em>Someone new today</em></button>`}</div>
    ${(S.guests || []).length ? `<p class="md-note">New players play, score and show live like everyone else. Set their rating (★) so the teams stay balanced. They appear in the site's stats once they are added to the workbook.</p>` : ''}</section>
  <section class="md-card"><h2>Format</h2>
    <div class="md-row">
      <div class="md-f"><span>Matches each</span><div class="md-step"><button type="button" data-per="-1" aria-label="Fewer">−</button><output>${S.per}</output><button type="button" data-per="1" aria-label="More">+</button></div></div>
      <div class="md-f"><span>Eliminator matches</span><div class="md-seg">${[0, 1, 2, 3].map((e) => `<button type="button" data-el="${e}" aria-pressed="${S.elims === e}"${e > maxE ? ' disabled' : ''}>${e}</button>`).join('')}</div></div>
      <label class="md-chkline"><input type="checkbox" data-k="balance"${S.balance ? ' checked' : ''}>Balance teams by today's ratings</label>
    </div>
    ${sh.err ? `<div class="md-err">${esc(sh.err)}</div>` : `<div class="md-sum">${counts}</div>`}
    ${koText ? `<p class="md-note"><b>Knockout.</b> ${esc(koText)}</p>` : ''}
    <div class="md-btns"><button type="button" class="md-btn go" data-act="draw"${sh.err ? ' disabled' : ''}>${ICON.shuffle} Make the schedule</button></div>
  </section>
  ${S.draft ? renderDraft() : ''}
  <section class="md-card" id="md-popcard"><h2>Winner popup on the site <small id="md-popnow">checking…</small></h2>
    <div class="md-popopts">
      <label class="md-popo"><input type="radio" name="md-pop" value="latest" checked><span><b>Latest result</b><em>The newest final, or a live Match Day as soon as its final is in (automatic).</em></span></label>
      <label class="md-popo"><input type="radio" name="md-pop" value="day"><span><b>A chosen day</b><em>Always show this day's champions:</em>
        <select id="md-popday" aria-label="Day to show">${(CFG.finals || []).map((f) => `<option value="${esc(f.day)}">${esc(f.day)} · ${esc(f.champs)} · ${esc(f.score)}</option>`).join('')}</select></span></label>
      <label class="md-popo"><input type="radio" name="md-pop" value="off"><span><b>Off</b><em>No popup and no trophy button on the site.</em></span></label>
    </div>
    <div class="md-btns"><button type="button" class="md-btn go" data-act="popsave">Save for everyone</button></div>
    <p class="md-note">Everyone sees the change the next time they open the site.</p></section>
  <section class="md-card"><h2>Scoring access</h2><p class="md-note" style="margin-top:0">This phone is unlocked for scoring${PHONE ? ` as <b>${esc(PHONE)}</b>` : ''}. Everyone else only watches. To let someone else score, give them the passcode; change it any time with build/set_passcode.py.</p>
    <div class="md-btns"><button type="button" class="md-btn" data-act="rename">Phone name</button><button type="button" class="md-btn warn" data-act="dropscore">Logout</button></div></section>
  ${hist.length ? `<section class="md-card"><h2>Past match days <small>on this phone</small></h2><div class="md-hist">${hist.map((h, i) => `<div class="md-hist-i"><b>${esc(dayLabel(h))}</b><span>${esc(h.date)} · ${esc(h.champ ? 'Champions ' + tname(h.champ) : 'not finished')}</span><button type="button" data-hpdf="${i}">PDF</button></div>`).join('')}</div></section>` : ''}${homeBack()}`;
}

// The live day another device is scoring, if one is in play (not ended, not finished, under 5 hours old)
async function liveElsewhere() {
  try {
    const l = await latestLive();
    if (!l || l.off || l.done || l.o.src === DEV || Date.now() / 1000 - l.time >= 5 * 3600) return null;
    return unpack(l.o).stage === 'play' ? l : null;
  } catch (e) { return null; }
}
// put a live day on this phone as its own, ready to score: the other device sees the newer update and stops sending
function adoptLive(o) {
  // 'since' after the update it carries on from, even if the other device's clock runs ahead of this one
  const st = Object.assign(blank(), unpack(o), { stage: 'play', draft: null, live: Object.assign(goLiveState(), { since: o.ts || Date.now() }) });
  st.synced = snap(st);
  localStorage.setItem(KEY, JSON.stringify(st));
  try { sessionStorage.setItem('bx-md-took', JSON.stringify({ w: st.week, d: st.dayNo, nm: o.nm || '' })); } catch (e) { /* private mode */ }
}
// is somebody else's day live right now? (reads only the relay's timestamp and tag, no key needed)
async function liveNow() {
  try { const l = await latestLive(); return l && !l.off && Date.now() / 1000 - l.time < 5 * 3600 ? { done: l.done, time: l.time } : null; } catch (e) { return null; }
}
let elsewhere = null;
function watchBanner() {
  if (RO || !canLive()) return;
  // an organiser phone that is not sending: offer to carry on the live day here, in one tap
  if (SCORER && !S.live && !fol) liveElsewhere().then((l) => {
    const box = document.getElementById('md-watch'); elsewhere = l; if (!box || !l) return;
    if (S.stage === 'play' && l.o.w === S.week && l.o.d === S.dayNo) { follow(); return; }
    const o = l.o;
    box.innerHTML = `<div class="md-watchrow md-adopt"><div class="md-watch"><span class="md-dot"></span><b>LIVE NOW</b><span>W${o.w} Day ${o.d} is being scored${o.nm ? ` on ${esc(o.nm)}` : ''}. Carry on scoring it on this ${/Mobi|Android/i.test(navigator.userAgent) ? 'phone' : 'device'}?</span></div>`
      + '<button type="button" class="md-btn go" data-act="adopt">Continue scoring here</button><a class="md-btn" href="matchday.html?watch=1">Watch</a></div>';
  });
  if (S.stage === 'play') return;
  liveNow().then((l) => {
    const box = document.getElementById('md-watch'); if (!box || !l || S.stage === 'play' || elsewhere || box.querySelector('.md-adopt')) return;
    box.innerHTML = `<div class="md-watchrow"><a class="md-watch${l.done ? ' done' : ''}" href="matchday.html?watch=1"><span class="md-dot"></span><b>${l.done ? "TODAY'S RESULT" : 'LIVE NOW'}</b><span>${l.done ? 'See how the day finished' : 'A match day is being played: watch it, or take over the scoring from there'}</span><em>›</em></a>`
      + `${SCORER ? '<button type="button" class="md-btn warn" data-act="endlive">End live</button>' : ''}</div>`;
  });
}

// Plain words for any rule the numbers made impossible (the draw always gets as close as it can).
function draftWhy(d) {
  const ev = d.ev, out = [];
  const more = d.base ? d.ps.filter((n) => d.tgt[n] > d.base[n]) : [];
  if (more.length) out.push(`${more.join(', ')} ${more.length > 1 ? 'play' : 'plays'} one extra: every match needs four players, so the total has to fill whole matches.`);
  if (ev.rep) out.push(`With ${d.ps.length} players there are not enough different partners for ${d.rounds.length} rounds, so ${ev.rep > 1 ? 'a few pairs team up' : 'one pair teams up'} twice.`);
  if (ev.b2b) out.push(d.ps.length < 8
    ? `One court, four play: with ${d.ps.length} players every round has to bring back someone from the round before, so some back-to-back matches can't be avoided: ${ev.b2b} in all, at most ${ev.b2bTop} for anyone.`
    : `${ev.b2b} back-to-back ${ev.b2b > 1 ? 'matches' : 'match'}, at most ${ev.b2bTop} for anyone: none at all would keep the same two groups of four all day.`);
  if (ev.maxRun > 2) out.push(`With ${d.ps.length} players some three-in-a-rows cannot be avoided: take a short break where needed.`);
  return out.length ? ' ' + out.join(' ') : '';
}

function renderDraft() {
  const d = S.draft;
  const ev = d.ev;
  const rows = d.rounds.map((r, i) => {
    const rest = d.ps.filter((n) => !r.a.includes(n) && !r.b.includes(n) && d.from[n] <= i + 1);
    const g = str(r.a) - str(r.b);
    return `<div class="md-m md-pv"><div class="md-m-h"><b>Round ${i + 1}</b><span class="md-sp"></span>${rest.length ? `<span>Rest: ${esc(rest.join(', '))}</span>` : ''}</div>
      <div class="md-m-b"><div class="md-t">${avs(r.a)}<span class="md-nm">${r.a.map((n) => `<span>${esc(n)}</span>`).join('')}</span></div>
      <span class="md-vs">VS</span><div class="md-t r">${avs(r.b)}<span class="md-nm">${r.b.map((n) => `<span>${esc(n)}</span>`).join('')}</span></div></div>
      <div class="md-m-f"><span>${esc(evenTxt(r.a, r.b))}</span></div></div>`;
  }).join('');
  const counts = d.ps.map((n) => `${esc(n)} ${d.tgt[n]}`).join(' · ');
  return `<section class="md-card" id="md-draft"><h2>Schedule <small>${d.rounds.length} rounds</small></h2>
    <div class="md-stats">
      <span class="md-stat ${ev.rep ? 'bad' : 'ok'}">Partner repeats <b>${ev.rep}</b></span>
      <span class="md-stat ${ev.maxRun > 2 ? 'bad' : 'ok'}">Most in a row <b>${ev.maxRun}</b></span>
      ${ev.b2b != null ? `<span class="md-stat ${ev.b2bTop > 1 ? 'bad' : 'ok'}">Back-to-back <b>${ev.b2b}</b></span>` : ''}
      <span class="md-stat ${ev.longRest ? 'bad' : 'ok'}">Double rests <b>${ev.longRest}</b></span>
      ${d.balance ? `<span class="md-stat ${ev.worst <= 1 ? 'ok' : ''}">Avg rating gap <b>${ev.meanGap.toFixed(1)}</b></span><span class="md-stat ${ev.worst <= 1 ? 'ok' : 'bad'}">Widest gap <b>${ev.worst}</b></span>` : ''}
    </div>
    ${d.preset ? '<p class="md-note"><b>Today&rsquo;s fixture</b>, set on the site. Start it as it is; Shuffle again only if you want a different draw.</p>' : ''}
    <p class="md-note">Matches: ${counts}.${draftWhy(d)}</p>
    <div class="md-ms" style="margin-top:12px">${rows}</div>
    <div class="md-btns"><button type="button" class="md-btn" data-act="draw">${ICON.shuffle} Shuffle again</button>${canLive() && CFG.live.pub ? `<button type="button" class="md-btn go" data-act="start" data-live="1">${ICON.play} Start · live on site</button><button type="button" class="md-btn cy" data-act="start" data-live="0">${ICON.play} Start · PDF only</button>` : `<button type="button" class="md-btn go" data-act="start" data-live="0">${ICON.play} Start the day</button>`}</div>
    <p class="md-note">Live on site: everyone watching follows the scores. PDF only: nothing leaves this phone; download the PDF at the end. Either way the season report does not change.</p></section>`;
}

/* ------------------------------------------------------------------ rendering: the day */
function teamHTML(t, side, m) {
  const w = winner(m);
  const cls = w ? (w === t ? ' win' : ' lose') : '';
  return `<div class="md-t${side ? ' r' : ''}${cls}">${avs(t)}<span class="md-nm">${t.map((n) => `<span>${esc(n)}</span>`).join('')}</span></div>`;
}
function matchHTML(m, id, label, extra = '') {
  const prob = scoreProblem(m.sa, m.sb, S.target);
  const g = str(m.a) - str(m.b);
  return `<div class="md-m${scored(m) ? ' done' : ''}${inPlay(m) ? ' inplay' : ''}" data-card="${id}"><div class="md-m-h"><b>${esc(label)}</b><span class="md-sp"></span>${extra}</div>
    <div class="md-m-b">${teamHTML(m.a, 0, m)}
      ${RO ? `<div class="md-sc ro"><b>${m.sa ?? ''}</b><i>–</i><b>${m.sb ?? ''}</b></div>` : `<div class="md-sc"><input type="number" inputmode="numeric" min="0" max="99" aria-label="${esc(tname(m.a))} score" data-m="${id}" data-s="a" value="${m.sa ?? ''}"><i>–</i><input type="number" inputmode="numeric" min="0" max="99" aria-label="${esc(tname(m.b))} score" data-m="${id}" data-s="b" value="${m.sb ?? ''}"></div>`}
      ${teamHTML(m.b, 1, m)}</div>
    <div class="md-m-f">${footHTML(m, id)}</div></div>`;
}
const editBtn = (id) => (RO ? '' : `<button type="button" class="md-edit" data-edit="${id}" aria-label="Correct this score on the big scoreboard">${ICON.edit}Edit</button>`);
function footHTML(m, id) {
  const prob = scoreProblem(m.sa, m.sb, S.target), g = str(m.a) - str(m.b);
  if (inPlay(m)) return `<span class="p">● In play ${m.sa ?? 0}-${m.sb ?? 0}</span>`;
  if (prob) return `<span class="w">⚠ ${esc(prob)}</span>${id && started(m) ? editBtn(id) : ''}`;
  if (scored(m)) return `<span>${esc(tname(winner(m)))} win ${Math.max(m.sa, m.sb)}-${Math.min(m.sa, m.sb)}</span>${id ? editBtn(id) : ''}`;
  return `<span>${esc(evenTxt(m.a, m.b))}</span>`;
}
const tblHTML = (rows, opts = {}) => `<div class="md-tbl-wrap"><table class="md-tbl"><thead><tr><th>#</th><th>Player</th><th>P</th><th>W</th><th>For</th><th>Agst</th><th>Diff</th>${opts.inE ? '<th>Elim</th>' : ''}</tr></thead><tbody>${rows.map((r, i) =>
  `<tr class="${(opts.top || 0) > i ? 'top' : ''}${opts.out && opts.out(r, i) ? ' out' : ''}"><td>${i + 1}</td><td class="p">${av(r.n)}${esc(r.n)}</td><td>${r.P}</td><td>${r.W}</td><td>${r.F}</td><td>${r.A}</td><td class="${r.D > 0 ? 'pos' : r.D < 0 ? 'neg' : ''}">${sg(r.D)}</td>${opts.inE ? `<td>${r.inE}</td>` : ''}</tr>`).join('')}</tbody></table></div>`;

function restOf(i) { const ps = squad().filter((n) => S.avail[n].on); const m = S.qual[i]; return ps.filter((n) => !m.a.includes(n) && !m.b.includes(n) && (S.avail[n].from || 1) <= i + 1); }

function renderDay() {
  const ps = squad().filter((n) => S.avail[n].on);
  app.innerHTML = `
  <section class="md-hero"><div class="md-kick">${RO ? (lastTs && Date.now() - lastTs > 30 * 60000 ? `Last update ${clock(lastTs)} · ` : 'Live · ') : ''}${esc(S.date)} · game to ${S.target}</div><h1>${esc(`Week ${S.week}`)} <span>Day ${esc(S.dayNo)}</span></h1>
    <p>${ps.length} players: ${esc(ps.join(', '))}.${RO && scorerName ? `<br><span class="md-by">Scores entered on <b>${esc(scorerName)}</b></span>` : ''}</p>${RO && SCORER && !champion() ? '<div class="md-btns"><button type="button" class="md-btn go" data-act="takeover">Continue scoring on this phone</button></div>' : ''}${RO ? topLogin() : ''}</section>
  <nav class="md-steps" id="md-steps" aria-label="Stages of the day"></nav>
  ${RO ? '<div id="md-login"></div>' : ''}
  ${RO ? '' : '<div id="md-watch"></div>'}
  <div id="md-champ"></div>
  <div id="md-now"></div>
  ${RO ? '' : '<div id="md-live"></div>'}
  <section class="md-card"><h2>Qualifier <small>${S.qual.length} rounds</small></h2>
    <div class="md-ms">${S.qual.map((m, i) => { const rest = restOf(i); return matchHTML(m, 'q' + i, `Round ${i + 1}`, rest.length ? `<span>Rest: ${esc(rest.join(', '))}</span>` : ''); }).join('')}</div></section>
  <section class="md-card"><h2>Standings <small>diff, then points for</small></h2><div id="md-table"></div></section>
  <section class="md-card"><h2>Knockout</h2><div id="md-ko"></div></section>
  <div class="md-backbar" id="md-backbar"></div>
  <div class="md-foot"><button type="button" class="md-btn" data-act="pdf">${ICON.pdf} PDF so far</button>${RO && SCORER && !champion() ? '<button type="button" class="md-btn cy" data-act="takeover">Continue scoring on this phone</button>' : ''}${RO ? '' : '<button type="button" class="md-btn" data-act="setup">Back to setup</button><button type="button" class="md-btn warn" data-act="reset">Clear the day</button><button type="button" class="md-btn warn" data-act="dropscore">Logout</button>'}</div>`;
  refresh(true); liveUI();
  if (!RO && !S.live) setTimeout(watchBanner, 0);
}

let koSig = '', finSig = '', editId = null;
// Qualifier > Knockout > Final > Champions: done, current or still to come
function paintSteps() {
  const box = $('#md-steps'); if (!box) return;
  const k = S.ko, qDone = S.qual.every(scored);
  const st = [['Qualifier', qDone]];
  if (!k || k.elim.length) st.push(['Eliminator', !!(k && k.elim.length && k.elim.every(scored) && k.final)]);
  st.push(['Final', !!(k && k.final && scored(k.final))], ['Champions', !!champion()]);
  const cur = st.findIndex((x) => !x[1]);
  paintBack();
  box.innerHTML = '<div class="md-st-row">' + st.map(([t, d], i) => `<span class="md-st${d ? ' done' : i === cur ? ' now' : ''}"><i>${d ? '✓' : i + 1}</i>${t}</span>`).join('<b aria-hidden="true"></b>') + '</div>';
  // narrow screens: Back stays put and the steps slide so the current one is in view
  const row = box.querySelector('.md-st-row'), nw = row.querySelector('.md-st.now') || row.querySelector('.md-st:last-of-type');
  if (nw && row.scrollWidth > row.clientWidth) { const over = nw.getBoundingClientRect().right - row.getBoundingClientRect().right; if (over > 0) row.scrollLeft += over + 6; }
}
// the Back button sits at the end of the page: one step back for the scorer, the Arena home for watchers
const homeBack = () => '<div class="md-backbar"><a class="md-stepback" href="index.html"><span aria-hidden="true">‹</span><em>Back to the Arena</em></a></div>';
function paintBack() {
  const el = $('#md-backbar'); if (!el) return;
  const bk = backInfo();
  el.innerHTML = bk ? `<button type="button" class="md-stepback" data-act="back" aria-label="Go back one step, to the ${bk.to.toLowerCase()}"><span aria-hidden="true">‹</span><em>Back to ${bk.to.toLowerCase()}</em></button>`
    : `<a class="md-stepback" href="index.html"><span aria-hidden="true">‹</span><em>Back to the Arena</em></a>`;
  const su = document.querySelector('.md-foot [data-act="setup"]'); if (su) su.style.display = bk && bk.setup ? 'none' : '';
}
// one step back (scorer only): champions -> final, final -> eliminator, knockout -> qualifier, qualifier -> setup.
// Scores of the step being undone are cleared, so it always asks first.
function backInfo() {
  if (RO || S.stage !== 'play') return null;
  const k = S.ko, has = (m) => m && (m.sa != null || m.sb != null);
  if (champion()) return { to: 'Final', ask: 'Go back to the final? The champions are taken back until you confirm the final again. The final score stays.',
    run: () => { k.cGo = false; rvForget('champ'); } };
  if (finalWaiting() && editId !== 'f') return { to: 'Final', quiet: true, run: () => { editId = 'f'; } };
  if (k && k.final && k.elim.length) return { to: 'Eliminator', ask: `Go back to the eliminator? ${has(k.final) ? `The final score (${k.final.sa ?? 0}-${k.final.sb ?? 0}) is cleared, and the final` : 'The final'} is paired again when you press Go to the final.`,
    run: () => { k.final = null; k.fGo = false; k.cGo = false; k.finalStale = false; rvForget('fin'); rvForget('champ'); } };
  if (k) { const n = [...k.elim, k.final].filter(has).length;
    return { to: 'Qualifier', ask: `Go back to the qualifier? The knockout seeding is undone${n ? ` and ${n} knockout score${n > 1 ? 's are' : ' is'} cleared` : ''}. Seed it again once the qualifier scores are right.`,
      run: () => { S.ko = null; rvForget('ko'); rvForget('fin'); rvForget('champ'); } }; }
  return { to: 'Setup', setup: true };
}
const maxElims = (N) => (N >= 6 ? 3 : N === 5 ? 2 : 0);
function refresh(force) {
  if (S.stage !== 'play') return;
  const ps = squad().filter((n) => S.avail[n].on);
  const q = table(S.qual, ps);
  const qDone = S.qual.every(scored);
  $('#md-table').innerHTML = tblHTML(q, { top: qDone ? (S.ko ? S.ko.direct.length : 0) : 0 }) + (qDone ? '' : `<p class="md-note">${S.qual.filter(scored).length} of ${S.qual.length} qualifier scores in.</p>`);
  // knockout
  const ko = $('#md-ko');
  syncFinal();
  const sigA = JSON.stringify([!!S.ko, S.ko && S.ko.elim.map((m) => [m.a, m.b]), qDone]);
  const sigB = JSON.stringify([S.ko && S.ko.final && [S.ko.final.a, S.ko.final.b], S.ko && S.ko.finalStale, S.ko && S.ko.elim.every(scored), S.ko && S.ko.fGo]);
  if (force || sigA !== koSig) {
    koSig = sigA; finSig = '';
    if (!S.ko) {
      ko.innerHTML = qDone
        ? (RO ? '<p class="md-note" style="margin-top:0">All qualifier scores are in. The knockout appears here once the scorer seeds it.</p>' : `<p class="md-note" style="margin-top:0">All qualifier scores are in. Lock the standings to seed the knockout.</p><div class="md-btns"><button type="button" class="md-btn go" data-act="lock">Seed the knockout</button></div>`)
        : `<p class="md-note" style="margin-top:0">${esc(koPlan(ps.slice(), Math.min(S.elims, maxElims(ps.length)), true).text)} It is seeded once every qualifier score is in.</p>`;
    } else {
      const k = S.ko;
      let h = `<p class="md-note" style="margin-top:0">${esc(k.text)}</p>`;
      h += `<p class="md-note">Seeds: ${k.seeds.map((n, i) => `${i + 1}. ${esc(n)}`).join(' · ')}</p>`;
      if (k.elim.length) h += `<div class="md-ms" style="margin-top:12px">${k.elim.map((m, i) => matchHTML(m, 'e' + i, k.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', `<span>${esc(k.direct.join(' & '))} umpire${k.direct.length > 1 ? '' : 's'}</span>`)).join('')}</div>`;
      if (k.pool.length) h += `<h3 class="md-kick" style="margin:18px 0 6px">Recount: qualifier + eliminator</h3><div id="md-rc"></div>`;
      ko.innerHTML = h + '<div id="md-fin"></div>';
    }
  }
  const fin = $('#md-fin');
  if (fin && (force || sigB !== finSig || !fin.firstChild)) {
    finSig = sigB;
    const k = S.ko;
    if (k.final) fin.innerHTML = `<div class="md-ms" style="margin-top:14px">${matchHTML(k.final, 'f', 'Final')}</div>${k.finalStale ? '<div class="md-err">The recount changed after the final was scored. Check the final teams, or clear its score to re-pair it.</div>' : ''}<div id="md-crown"></div>`;
    else fin.innerHTML = !k.elim.length ? '' : elimWaiting()
      ? (RO ? '<p class="md-note">The eliminator is over. The final appears once the scorer confirms it.</p>'
        : `<div class="md-step-cta"><p>${k.elim.length > 1 ? 'Every eliminator is' : 'The eliminator is'} scored. Check ${k.elim.length > 1 ? 'the scores' : 'the score'} and the recount above, then move on.</p><button type="button" class="md-btn go" data-act="tofinal">${ICON.play} Go to the final</button></div>`)
      : `<p class="md-note">The final is paired once ${k.elim.length > 1 ? 'every eliminator score is' : 'the eliminator score is'} in.</p>`;
  }
  const cr = $('#md-crown');
  if (cr) cr.innerHTML = finalWaiting() ? (RO ? '<p class="md-note">The final is over. The champions are revealed once the scorer confirms the score.</p>'
    : `<div class="md-step-cta gold"><p>Final: <b>${esc(tname(winner(S.ko.final)))}</b> win ${Math.max(S.ko.final.sa, S.ko.final.sb)}-${Math.min(S.ko.final.sa, S.ko.final.sb)}. Is that right?</p><div class="md-btns"><button type="button" class="md-btn go" data-act="crown">${ICON.trophy} Confirm &amp; reveal champions</button>${editBtn('f').replace('md-edit', 'md-btn')}</div></div>`) : '';
  paintSteps();
  const rc = $('#md-rc');
  if (rc && S.ko) { const r = recount(); const any = S.ko.elim.some(scored); rc.innerHTML = tblHTML(r, { inE: true, top: any ? S.ko.join : 0, out: (x, i) => S.ko.elim.every(scored) && i >= S.ko.join }); }
  // progress + champions
  const all = allMatches(), done = all.filter(scored).length, tot = Math.max(totalPlanned(), all.length);
  const pb = $('.md-prog'); if (pb) { pb.hidden = false; pb.querySelector('span').textContent = `${done}/${tot}`; pb.querySelector('i').style.width = (100 * done / tot) + '%'; }
  paintNow();
  const ch = champion(), box = $('#md-champ');
  const mvp = ch ? dayMVP() : null;
  if (box) box.innerHTML = ch ? `<section class="md-champ"><div class="md-kick">Champions · ${esc(dayLabel())}</div><div class="md-cards">${ch.map((n, i) => pcard(n, { cls: 'gold', sub: recTxt(n), badge: mvp && mvp.n === n ? 'MVP' : '', d: i * 600 })).join('')}</div><h2>${esc(tname(ch))}</h2>
    <p>Won the final ${Math.max(S.ko.final.sa, S.ko.final.sb)}-${Math.min(S.ko.final.sa, S.ko.final.sb)} over ${esc(tname(ch === S.ko.final.a ? S.ko.final.b : S.ko.final.a))}.</p>
    ${mvp ? `<div class="md-mvp">${pcard(mvp.n, { cls: 'mvp', badge: 'MVP' })}<div><div class="md-kick">MVP of the day</div><b>${esc(mvp.n)}</b><span>${mvp.W}–${mvp.L} today · ${sg(mvp.D)} points: the best points difference of the day.</span></div></div>` : ''}
    <div class="md-btns"><button type="button" class="md-btn go" data-act="pdf">${ICON.pdf} Download PDF</button>${RO ? '' : '<button type="button" class="md-btn cy" data-act="new">New match day</button>'}${!RO && S.live ? '<button type="button" class="md-btn warn" data-act="stoplive">End live</button>' : ''}${'<button type="button" class="md-btn" data-act="replay">Replay the show</button>'}</div></section>` : '';
  checkReveals();
}

/* ------------------------------------------------------------------ reveals: knockout, final, champions + MVP
   Each plays once per phone per day (sessionStorage), when that stage arrives while the page is open.
   A watcher who opens the page after the final still gets the champions show once. Tap, Esc or Continue closes. */
const RVK = () => `md-rv:${S.week}:${S.dayNo}:${S.date}`;
const rvSeen = () => { try { return JSON.parse(sessionStorage.getItem(RVK())) || []; } catch (e) { return []; } };
const rvMark = (k) => { try { sessionStorage.setItem(RVK(), JSON.stringify([...new Set([...rvSeen(), k])])); } catch (e) { /* private mode */ } };
const rvForget = (k) => { try { sessionStorage.setItem(RVK(), JSON.stringify(rvSeen().filter((x) => x !== k))); } catch (e) { /* private mode */ } };
let rvPrev = null, rvTimer = 0;
function checkReveals() {
  if (S.stage !== 'play') { rvPrev = null; return; }
  const f = { ko: !!(S.ko && S.ko.elim.length), fin: !!(S.ko && S.ko.final), champ: !!champion() }, was = rvPrev; rvPrev = f;
  const seen = rvSeen();
  if (f.champ) { if (!seen.includes('champ') && !(was && was.champ)) showChamp(); return; }
  if (!was) return;
  if (f.fin && !was.fin && !seen.includes('fin')) { showVersus('fin'); return; }
  if (f.ko && !was.ko && !seen.includes('ko')) showVersus('ko');
}
function rvOpen(cls, html, auto) {
  closeReveal(true);
  const el = document.createElement('div'); el.className = 'rv ' + cls; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true');
  el.innerHTML = `<div class="rv-bg"></div>${html}`;
  // the show sits outside the page's own button handling: its PDF button is handled here; anything else closes it
  el.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && b.dataset.act === 'pdf') { downloadPDF(S); return; } closeReveal(); });
  document.body.appendChild(el); el.querySelector('.rv-x, .md-btn')?.focus({ preventScroll: true });
  if (auto) rvTimer = setTimeout(() => closeReveal(), auto);
}
function closeReveal(now) {
  clearTimeout(rvTimer); const el = document.querySelector('.rv'); if (!el) return;
  if (now) { el.remove(); return; }
  el.classList.add('gone'); setTimeout(() => el.remove(), 300);
}
addEventListener('keydown', (e) => { if (e.key === 'Escape') closeReveal(); });
function showVersus(kind) {
  rvMark(kind);
  const k = S.ko, ms = kind === 'fin' ? [k.final] : k.elim;
  const row = (m, i) => { const base = i * 900; return `<div class="rv-m">
      <div class="rv-team"><div class="rv-cards">${m.a.map((n, j) => pcard(n, { cls: kind === 'fin' ? 'gold' : 'ta', badge: '#' + (k.seeds.indexOf(n) + 1), d: base + 300 + j * 180 })).join('')}</div><span style="--d2:${base + 1000}ms">${esc(tname(m.a))}</span></div>
      <div class="rv-vs" style="--dv:${base + 900}ms"><i>VS</i></div>
      <div class="rv-team"><div class="rv-cards">${m.b.map((n, j) => pcard(n, { cls: kind === 'fin' ? 'gold' : 'tb', badge: '#' + (k.seeds.indexOf(n) + 1), d: base + 560 + j * 180 })).join('')}</div><span style="--d2:${base + 1000}ms">${esc(tname(m.b))}</span></div></div>`; };
  const sub = kind === 'fin' ? `Game to ${S.target}. The winners are ${esc(dayLabel())} champions.`
    : `${esc(k.direct.join(' & '))} ${k.direct.length > 1 ? 'wait' : 'waits'} in the final. ${k.elim.length > 1 ? 'The eliminators decide' : 'The eliminator decides'} who joins the final.`;
  rvOpen(kind === 'fin' ? 'rv-final' : 'rv-ko', `<div class="rv-in"><div class="rv-kick">${kind === 'fin' ? esc(dayLabel()) + ' · the decider' : 'Knockout'}</div>
    <h2 class="rv-t">${kind === 'fin' ? 'The Final' : ms.length > 1 ? 'Eliminators' : 'Eliminator'}</h2>${ms.map(row).join('')}
    <p class="rv-sub">${sub}</p><button type="button" class="rv-x">Continue</button></div>`, 9000 + ms.length * 900);
}
function showChamp() {
  rvMark('champ');
  const ch = champion(), f = S.ko.final, other = ch === f.a ? f.b : f.a, mvp = dayMVP();
  const cols = ['#FFE27A', '#C6FF00', '#00D9FF', '#FF3B7F', '#FFB020', '#ffffff'];
  const conf = Array.from({ length: 42 }, (_, i) => `<i style="left:${(i * 37) % 100}%;--c:${cols[i % cols.length]};--d:${(i % 14) * 140}ms;--t:${2.6 + (i % 5) * .35}s;--x:${((i * 53) % 120) - 60}px;--r:${360 + (i % 4) * 180}deg"></i>`).join('');
  rvOpen('rv-champ', `<div class="rv-conf" aria-hidden="true">${conf}</div><div class="rv-rays" aria-hidden="true"></div>
    <div class="rv-in"><svg class="rv-crown" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3 7l4.5 4L12 4l4.5 7L21 7l-2 12H5z"/></svg>
      <div class="rv-kick">Champions · ${esc(dayLabel())}</div><h2 class="rv-t">${esc(tname(ch))}</h2>
      <div class="rv-pair">${ch.map((n, i) => pcard(n, { cls: 'gold', sub: recTxt(n), badge: mvp && mvp.n === n ? 'MVP' : '', d: 400 + i * 260 })).join('')}</div>
      <div class="rv-score">${Math.max(f.sa, f.sb)}–${Math.min(f.sa, f.sb)}<small>won the final over ${esc(tname(other))}</small></div>
      ${mvp ? `<div class="rv-mvp">${pcard(mvp.n, { cls: 'mvp', badge: 'MVP' })}<div><em>MVP of the day</em><b>${esc(mvp.n)}</b><span>${mvp.W}–${mvp.L} today, ${sg(mvp.D)} points: the best points difference of the day.</span></div></div>` : ''}
      <div class="rv-btns"><button type="button" class="md-btn go" data-act="pdf">${ICON.pdf} Download PDF</button><button type="button" class="md-btn rv-x">Close</button></div></div>`, 0);
}

/* ------------------------------------------------------------------ on court now */
// every match of the day in playing order: [id, match, label, { rest, ump }]
function order() {
  const o = S.qual.map((m, i) => ['q' + i, m, `Round ${i + 1}`, { rest: restOf(i), ump: [] }]);
  if (S.ko) {
    S.ko.elim.forEach((m, i) => o.push(['e' + i, m, S.ko.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', { rest: [], ump: S.ko.direct.slice() }]));
    if (S.ko.final) o.push(['f', S.ko.final, 'Final', { rest: [], ump: [] }]);
  }
  return o;
}
let nowWas = null;
function paintNow() {
  const box = $('#md-now'); if (!box) return;
  const all = order(), fixing = !RO && editId ? all.find(([i]) => i === editId) : null;
  if (!fixing) editId = null;
  if (S.stage !== 'play' || (champion() && !fixing)) { box.innerHTML = ''; nowWas = null; return; }
  const open = all.filter(([, m]) => !final_(m));
  const cur = fixing || open.find(([, m]) => started(m)) || open[0];
  const done = all.filter(([, m]) => final_(m)), lastR = done[done.length - 1];
  const lastLine = !RO && lastR && !fixing ? `<div class="md-last"><span><em>Last result</em>${esc(lastR[2])}: <b>${esc(tname(winner(lastR[1])))}</b> win ${Math.max(lastR[1].sa, lastR[1].sb)}-${Math.min(lastR[1].sa, lastR[1].sb)}</span>${editBtn(lastR[0])}</div>` : '';
  if (!cur) {
    const qDone = S.qual.every(scored);
    let msg, cta = '';
    if (finalWaiting()) {
      const f = S.ko.final;
      msg = RO ? 'The final is over. The champions are revealed once the scorer confirms the score.' : `Final over: <b>${esc(tname(winner(f)))}</b> win ${Math.max(f.sa, f.sb)}-${Math.min(f.sa, f.sb)}. Check the score, then reveal the champions.`;
      cta = RO ? '' : `<div class="md-btns"><button type="button" class="md-btn go" data-act="crown">${ICON.trophy} Confirm &amp; reveal champions</button>${editBtn('f').replace('md-edit', 'md-btn')}</div>`;
    } else if (elimWaiting()) {
      msg = RO ? 'The eliminator is over. The final appears once the scorer confirms it.' : `${S.ko.elim.length > 1 ? 'Every eliminator is' : 'The eliminator is'} scored. Check the recount below, then go to the final.`;
      cta = RO ? '' : `<div class="md-btns"><button type="button" class="md-btn go" data-act="tofinal">${ICON.play} Go to the final</button></div>`;
    } else msg = qDone && !S.ko ? (RO ? 'Every qualifier score is in. The knockout starts as soon as the scorer seeds it.' : 'Every qualifier score is in. Check the standings, then seed the knockout.') : 'The final is paired once the eliminator scores are in.';
    if (qDone && !S.ko && !RO) cta = '<div class="md-btns"><button type="button" class="md-btn go" data-act="lock">Seed the knockout</button></div>';
    box.innerHTML = `<section class="md-now${finalWaiting() ? ' gold' : ''}"><div class="md-now-h"><span>${finalWaiting() ? 'Final result' : 'Next step'}</span></div><p class="md-note">${msg}</p>${cta}${finalWaiting() ? '' : lastLine}</section>`;
    nowWas = null; return;
  }
  const [id, m, label, side] = cur, nxt = open.filter((x) => x !== cur)[0];
  const quiet = RO && lastTs && Date.now() - lastTs > 30 * 60000, live = started(m) && !quiet;
  const lead = live && (m.sa ?? 0) !== (m.sb ?? 0) ? ((m.sa ?? 0) > (m.sb ?? 0) ? 'a' : 'b') : '';
  const g = str(m.a) - str(m.b);
  // one row: team A cards | score box (both scores, +1/-1 under each) | team B cards
  const sideH = (t, k) => `<div class="md-side ${k}${lead === k ? ' lead' : ''}">${t.map((n, i) => pcard(n, { cls: k === 'a' ? 'ta' : 'tb', sub: recTxt(n), d: i * 700 + (k === 'b' ? 350 : 0) })).join('')}</div>`;
  const scH = (k) => `<div class="md-sc-k ${k}${lead === k ? ' lead' : ''}"><b class="sc" data-s="${k}" aria-label="${esc(tname(m[k]))}: ${m['s' + k] ?? 0}">${m['s' + k] ?? 0}</b>${RO ? '' : `<button type="button" class="md-pt" data-pt="${k}" data-d="1" aria-label="Point to ${esc(tname(m[k]))}">+1</button><button type="button" class="md-pt minus" data-pt="${k}" data-d="-1" aria-label="Take a point off ${esc(tname(m[k]))}">−1</button>`}</div>`;
  const boxH = `<div class="md-scbox">${scH('a')}<div class="md-sc-vs"><b>VS</b></div>${scH('b')}</div>`;
  const nextLine = nxt ? `<div><em>Up next</em><b>${esc(tname(nxt[1].a))}</b> v <b>${esc(tname(nxt[1].b))}</b> · ${esc(nxt[2])}</div>`
    : `<div><em>Up next</em>${id === 'f' ? 'Nothing: this is the last match of the day.' : S.ko ? 'The final, once it is paired.' : 'The knockout, once every qualifier score is in.'}</div>`;
  box.innerHTML = `<section class="md-now${live && !fixing ? ' play' : ''}${fixing ? ' fix' : ''}" data-now="${id}">
    ${quiet ? `<p class="md-note" style="margin:0 0 12px">No update from the scorer since ${clock(lastTs)}${Date.now() - lastTs > 20 * 3600000 ? ` on ${new Date(lastTs).toLocaleDateString([], { day: 'numeric', month: 'short' })}` : ''}. Play may have stopped, or the rest was not entered.</p>` : ''}
    <div class="md-now-h">${live && !fixing ? '<span class="md-dot"></span>' : ''}<span>${fixing ? 'Correcting' : live ? 'On court now' : quiet ? 'Last known' : 'Up now'} · ${esc(label)}</span><span class="md-sp"></span><small>${g === 0 ? 'Even on ratings' : `${esc(tname(g > 0 ? m.a : m.b))} rated higher`}</small></div>
    <div class="md-board md-row" aria-live="polite">${sideH(m.a, 'a')}${boxH}${sideH(m.b, 'b')}</div>
    ${scoreProblem(m.sa, m.sb, S.target) && !inPlay(m) ? `<p class="md-note">${esc(scoreProblem(m.sa, m.sb, S.target))}</p>` : ''}
    ${fixing ? `<div class="md-fix"><p>Use +1 and −1 to put the score right${id[0] === 'q' && S.ko ? '. If the standings change, the knockout is re-seeded' : id === 'f' ? '. Then confirm the final again' : ''}.</p><button type="button" class="md-btn go" data-act="editdone">✓ Done</button></div>`
      : `<div class="md-next">${side.rest.length ? `<div><em>Resting</em>${esc(side.rest.join(', '))}</div>` : ''}${side.ump.length ? `<div><em>Umpires</em>${esc(side.ump.join(', '))}</div>` : ''}${nextLine}</div>${lastLine}`}</section>`;
  if (nowWas && nowWas.id === id) for (const k of ['a', 'b']) if ((m['s' + k] ?? 0) !== nowWas[k]) box.querySelector(`.md-board .sc[data-s="${k}"]`)?.classList.add('bump');
  nowWas = { id, a: m.sa ?? 0, b: m.sb ?? 0 };
}

function render() {
  const pb = $('.md-prog'); if (pb) pb.hidden = S.stage !== 'play';
  if (RO) {
    const lb = document.getElementById('md-login'), keep = lb && lb.querySelector('form') ? lb : null;
    const foc = keep && keep.contains(document.activeElement) ? document.activeElement : null;
    if (S.stage === 'play') renderDay(); else renderWait();
    if (keep) { document.getElementById('md-login')?.replaceWith(keep); app.querySelectorAll('[data-act="login"]').forEach((x) => { x.style.display = 'none'; }); if (foc) foc.focus({ preventScroll: true }); }
    return;
  }
  if (S.stage === 'play') renderDay(); else renderSetup();
}

/* ------------------------------------------------------------------ events */
const getM = (id) => (id === 'f' ? S.ko.final : id[0] === 'q' ? S.qual[+id.slice(1)] : S.ko.elim[+id.slice(1)]);
function paintCard(id) {
  const m = getM(id), card = app.querySelector(`[data-card="${id}"]`); if (!m || !card) return;
  card.classList.toggle('done', scored(m)); card.classList.toggle('inplay', inPlay(m));
  const w = winner(m), ts = card.querySelectorAll('.md-t');
  ts[0].className = 'md-t' + (w ? (w === m.a ? ' win' : ' lose') : '');
  ts[1].className = 'md-t r' + (w ? (w === m.b ? ' win' : ' lose') : '');
  card.querySelector('.md-m-f').innerHTML = footHTML(m, id);
  if (RO) return;
  for (const k of ['a', 'b']) { const inp = card.querySelector(`input[data-s="${k}"]`), v = m['s' + k]; if (inp && document.activeElement !== inp && inp.value !== String(v ?? '')) inp.value = v ?? ''; }
}
app.addEventListener('input', (e) => {
  const t = e.target;
  if (t.dataset.m) {
    const id = t.dataset.m, m = getM(id); if (!m) return;
    const v = t.value === '' ? null : Math.max(0, Math.min(99, parseInt(t.value, 10)));
    m[t.dataset.s === 'a' ? 'sa' : 'sb'] = Number.isFinite(v) ? v : null;
    save(); paintCard(id); refresh(false);
    if (t.dataset.s === 'a' && t.value.length >= 2) t.parentElement.querySelector('[data-s="b"]')?.focus();
    return;
  }
  if (t.dataset.k) {
    const k = t.dataset.k;
    S[k] = t.type === 'checkbox' ? t.checked : (k === 'target' || k === 'week' || k === 'dayNo') ? (parseInt(t.value, 10) || (k === 'target' ? 21 : 1)) : t.value;
    if (k === 'balance' || k === 'target') { S.draft = null; renderSetup(); }
    save();
  }
});
// add a guest: a name that is new today, and the starting rating the organiser picks for them
// (everyone else's rating comes from the workbook)
app.addEventListener('submit', (e) => {
  const f = e.target.closest('[data-gform]'); if (!f) return;
  e.preventDefault();
  const n = ($('#md-gname', f).value || '').replace(/\s+/g, ' ').trim().slice(0, GUEST_MAX);
  const r = parseInt($('#md-grate', f).value, 10);
  if (!n) { toast('Type the new player\'s name.'); $('#md-gname', f).focus(); return; }
  if (!(r >= 1 && r <= 5)) { toast(`Pick a rating for ${n} (1 to 5).`); $('#md-grate', f).focus(); return; }
  const same = squad().concat(ROSTER).find((x) => x.toLowerCase() === n.toLowerCase());
  if (same) { toast(`${same} is already on the list.`); $('#md-gname', f).select(); return; }
  S.guests = (S.guests || []).concat({ n, r }); S.avail[n] = { on: true, from: 1 };
  S.draft = null; addOpen = false; save(); renderSetup(); toast(`${n} added (rating ${r}).`);
});
app.addEventListener('change', (e) => {
  const t = e.target;
  if (t.dataset.from) { S.avail[t.dataset.from].from = parseInt(t.value, 10) || 1; S.draft = null; save(); renderSetup(); }
  if (t.dataset.grate) { const g = guestOf(t.dataset.grate); if (g) { g.r = Math.max(1, Math.min(5, parseInt(t.value, 10) || 3)); S.draft = null; save(); renderSetup(); } }
  if (t.dataset.m && t.dataset.m[0] === 'q' && S.ko) {
    const ps = squad().filter((n) => S.avail[n].on);
    const seeds = table(S.qual, ps).map((r) => r.n);
    if (seeds.join() === S.ko.seeds.join()) return;
    const koScores = S.ko.elim.some((x) => x.sa != null || x.sb != null) || (S.ko.final && (S.ko.final.sa != null || S.ko.final.sb != null));
    if (koScores && !confirm('That changes the qualifier order. Re-seed the knockout? Its scores will be cleared.')) return;
    S.ko = S.qual.every(scored) ? { ...koPlan(seeds, maxElims(ps.length) < S.elims ? maxElims(ps.length) : S.elims), seeds, cGo: false } : null;
    if (S.ko) S.ko.fGo = S.ko.E === 0;
    save(); refresh(true); toast('Knockout re-seeded from the new standings.');
  }
});
app.addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.tog) { const a = S.avail[b.dataset.tog]; a.on = !a.on; S.draft = null; save(); renderSetup(); return; }
  if (b.dataset.gdel) {
    const n = b.dataset.gdel; if (!confirm(`Remove ${n} from today's players?`)) return;
    S.guests = (S.guests || []).filter((g) => g.n !== n); delete S.avail[n]; S.draft = null; save(); renderSetup(); toast(`${n} removed.`); return;
  }
  if (b.dataset.per) { S.per = Math.max(1, Math.min(10, S.per + +b.dataset.per)); S.draft = null; save(); renderSetup(); return; }
  if (b.dataset.el) { S.elims = +b.dataset.el; save(); renderSetup(); return; }
  if (b.dataset.hpdf) { const h = history()[+b.dataset.hpdf]; if (h) downloadPDF(h); return; }
  if (b.dataset.edit) {
    if (RO) return;
    const id = b.dataset.edit; if (!getM(id)) return;
    if (id === 'f' && champion()) {
      if (!confirm('Correct the final? The champions are taken back until you confirm the final again.')) return;
      S.ko.cGo = false; rvForget('champ'); save();
    }
    editId = id; refresh(true);
    $('#md-now')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return;
  }
  if (b.dataset.pt) {
    if (RO) return;
    const id = b.closest('[data-now]')?.dataset.now, m = id && getM(id); if (!m) return;
    const k = 's' + b.dataset.pt, o = k === 'sa' ? 'sb' : 'sa', was = final_(m);
    m[k] = Math.max(0, (m[k] ?? 0) + +b.dataset.d); if (m[o] == null) m[o] = 0;
    if (!m.sa && !m.sb) { m.sa = null; m.sb = null; }
    save(); paintCard(id); refresh(false);
    if (!was && final_(m)) toast(`${tname(winner(m))} win ${Math.max(m.sa, m.sb)}-${Math.min(m.sa, m.sb)}`);
    // a finished qualifier can change the seeding, as when a score is typed
    if (id[0] === 'q' && S.ko && final_(m)) app.querySelector(`input[data-m="${id}"]`)?.dispatchEvent(new Event('change', { bubbles: true }));
    return;
  }
  const act = b.dataset.act; if (!act) return;
  if (act === 'login') { showLogin(); return; }
  if (act === 'replay') { if (champion()) showChamp(); return; }
  if (RO && act !== 'pdf' && !(act === 'takeover' && SCORER)) return;
  if (act === 'draw') {
    const sh = shape(); if (sh.err) return;
    const best = drawDay(sh, S.balance);
    if (!best) { toast('No schedule fits those settings: try fewer matches or move a late start earlier.'); return; }
    S.draft = { rounds: best.rounds, ev: best.ev, tgt: best.tgt, ps: sh.ps, from: sh.from, base: sh.base, balance: S.balance };
    save(); renderSetup(); $('#md-draft')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return;
  }
  if (act === 'start') {
    if (!S.draft) return;
    (async () => {
      let live = b.dataset.live === '1' && canLive();
      if (live) {
        b.disabled = true;
        let l = null; try { l = await latestLive(); } catch (err) { /* offline */ }
        b.disabled = false;
        if (l && !l.done && !l.off && l.o.src !== DEV && l.o.st === 'play' && Date.now() / 1000 - l.time < 5 * 3600) {
          live = confirm(`W${l.o.w} Day ${l.o.d} is live right now from another phone (last update ${clock(l.o.ts)}).\n\nOK: start yours and make it the live one for everyone.\nCancel: start yours as PDF only (theirs stays live).`);
        }
      }
      S.qual = S.draft.rounds.map((r) => ({ a: r.a, b: r.b, sa: null, sb: null }));
      S.ko = null; S.stage = 'play'; S.live = live ? goLiveState() : null; takenMsg = '';
      save(); scrollTo(0, 0); render();
    })();
    return;
  }
  if (act === 'editdone') {
    const m = editId && getM(editId);
    if (m && started(m) && !final_(m) && !confirm(`${scoreProblem(m.sa, m.sb, S.target) || 'This match is not finished'}. Leave it like this?`)) return;
    editId = null; refresh(true); return;
  }
  if (act === 'tofinal') {
    if (!S.ko || !S.ko.elim.every(scored)) return;
    S.ko.fGo = true; syncFinal(); save(); refresh(true);
    $('#md-now')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return;
  }
  if (act === 'crown') {
    if (!finalWaiting()) return;
    editId = null; S.ko.cGo = true; save(); refresh(true); scrollTo({ top: 0, behavior: 'smooth' }); return;
  }
  if (act === 'lock') {
    const ps = squad().filter((n) => S.avail[n].on);
    const seeds = table(S.qual, ps).map((r) => r.n);
    const E = Math.min(S.elims, maxElims(ps.length));
    S.ko = { ...koPlan(seeds, E), seeds, fGo: E === 0, cGo: false };
    save(); refresh(true); return;
  }
  if (act === 'back') {
    const bk = backInfo(); if (!bk) return;
    if (bk.quiet) { bk.run(); refresh(true); $('#md-now')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
    if (!bk.setup) { if (!confirm(bk.ask)) return; editId = null; bk.run(); save(); refresh(true); toast(`Back to the ${bk.to.toLowerCase()}.`); scrollTo({ top: 0, behavior: 'smooth' }); return; }
  }
  if (act === 'setup' || act === 'back') {
    const any = allMatches().some((m) => m.sa != null || m.sb != null);
    if (any && !confirm('Go back to setup? The scores entered so far stay until you make a new schedule and start it.')) return;
    S.stage = 'setup'; save(); render(); return;
  }
  if (act === 'reset') { if (!confirm(S.live ? 'Clear this match day? Its schedule and scores will be deleted from this phone, and live ends for everyone.' : 'Clear this match day? Its schedule and scores will be deleted from this phone.')) return; if (S.live) publishOff(); const keep = { week: S.week, dayNo: S.dayNo }, gs = S.guests; S = blank(); Object.assign(S, keep); withGuests(S, gs); save(); render(); return; }
  if (act === 'pdf') { downloadPDF(S); return; }
  if (act === 'gopen') { addOpen = true; renderSetup(); $('#md-gname')?.focus(); return; }
  if (act === 'gcancel') { addOpen = false; renderSetup(); return; }
  if (act === 'takeover') {
    let mine = null; try { mine = JSON.parse(localStorage.getItem(KEY)); } catch (err) { /* none */ }
    const extra = mine && mine.stage === 'play' && mine.qual && mine.qual.length && !(mine.week === S.week && mine.dayNo === S.dayNo) ? ` The day already on this phone (W${mine.week} Day ${mine.dayNo}) will be replaced.` : '';
    if (!confirm(`Keep score on this phone from now on? You carry on from exactly where the live scores are, and the other phone stops sending.${extra}`)) return;
    const st = Object.assign(blank(), S, { stage: 'play', draft: null, live: Object.assign(goLiveState(), { since: lastTs || Date.now() }) });
    st.synced = snap(st);
    try { localStorage.setItem(KEY, JSON.stringify(st)); sessionStorage.setItem('bx-md-took', JSON.stringify({ w: st.week, d: st.dayNo, nm: scorerName })); } catch (err) { toast('This browser cannot save (private mode?). Use a normal window.'); return; }
    location.href = 'matchday.html';
    return;
  }
  if (act === 'adopt') {
    if (!SCORER || !elsewhere) return;
    const o = elsewhere.o, mine = S.stage === 'play' && S.qual.length && !(S.week === o.w && S.dayNo === o.d);
    if (mine && !confirm(`Carry on W${o.w} Day ${o.d} here? The day on this device (W${S.week} Day ${S.dayNo}) will be replaced: download its PDF first if you need it.`)) return;
    try { adoptLive(o); } catch (err) { toast('This browser cannot save (private mode?). Use a normal window.'); return; }
    location.href = 'matchday.html'; return;
  }
  if (RO) return;
  if (act === 'golive') { goLive(); return; }
  if (act === 'rename') {
    const n = (prompt('Name for this phone (watchers see it next to the scores)', PHONE) || '').trim().slice(0, 24);
    if (!n) return; try { localStorage.setItem(NKEY, n); } catch (err) { /* private mode */ } location.reload(); return;
  }
  if (act === 'popsave') { popSave(b); return; }
  if (act === 'dropscore') {
    const live = !!(S.live && S.stage === 'play');
    // logging out only turns this phone into a viewer: live stays on for everyone (End live is the way to stop it)
    if (!confirm(`Log out of organiser on this phone? It becomes a viewer.${live ? ' Live stays on for everyone with the scores so far; log in on any device to carry on scoring.' : ''} The day's scores stay saved here.`)) return;
    b.disabled = true;
    (async () => {
      // send the latest scores first, so watchers are not left one update behind
      if (live) { clearTimeout(pubT); await publish(); }
      try { localStorage.removeItem(SKEY); } catch (err) { /* nothing stored */ }
      location.href = live ? 'matchday.html?watch=1' : 'matchday.html';
    })();
    return;
  }
  if (act === 'share') { shareLive(false); return; }
  if (act === 'copy') { shareLive(true); return; }
  if (act === 'endlive') {
    if (!confirm('End live for everyone? Watching phones stop showing the day, and the site\'s button goes back to Match Day. Scores saved on any phone stay there.')) return;
    b.disabled = true;
    endLive().then((ok) => {
      b.disabled = false; if (!ok) return;
      if (S.live) { S.live = null; save(); }
      const box = document.getElementById('md-watch'); if (box) box.innerHTML = '';
      liveUI(); toast('Live ended for everyone.');
    });
    return;
  }
  if (act === 'stoplive') {
    if (!confirm('End live for everyone? Watching phones clear this day straight away, and the site\'s button goes back to Match Day. The scores stay on this phone.')) return;
    b.disabled = true;
    publishOff().then((ok) => { b.disabled = false; if (!ok) return; S.live = null; save(); liveUI(); refresh(true); toast('Live ended for everyone.'); });
    return;
  }
  if (act === 'new') {
    const h = history(); h.unshift(JSON.parse(JSON.stringify({ ...S, champ: champion() }))); try { localStorage.setItem(HKEY, JSON.stringify(h.slice(0, 20))); } catch (err) { /* full */ }
    const next = { week: S.week, dayNo: (parseInt(S.dayNo, 10) || 0) + 1, avail: S.avail, per: S.per, elims: S.elims, target: S.target, balance: S.balance, rate: {} };
    const gs = S.guests; S = blank(); Object.assign(S, next); withGuests(S, gs); applyPreset(); save(); scrollTo(0, 0); render(); return;
  }
});

/* ------------------------------------------------------------------ exports */
function fileBase(s) { return `Badminton-W${s.week}-Day-${s.dayNo}-${s.date}`; }
function save_(blob, name) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
}
/* ---------- a small PDF writer: Helvetica, text, rectangles and lines, A4 pages ---------- */
const HW = [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584];
const HB = [278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584];
const WIN = { '…': 133, '–': 150, '—': 151, '’': 146, '‘': 145, '“': 147, '”': 148, '·': 183, '•': 149, '−': 45, '×': 215, 'é': 233 };
const enc = (s) => Array.from(String(s)).map((c) => { const k = c.charCodeAt(0); if (k >= 32 && k < 127) return c; if (WIN[c] != null) return String.fromCharCode(WIN[c]); return '?'; }).join('');
const tw = (s, size, bold) => { let w = 0; for (const c of enc(s)) { const k = c.charCodeAt(0); w += (k >= 32 && k < 127) ? (bold ? HB : HW)[k - 32] : 556; } return w * size / 1000; };
function PDF() {
  const W = 595.28, H = 841.89, pages = []; let cur;
  const n = (v) => (Math.round(v * 100) / 100).toString();
  const col = (c) => [parseInt(c.slice(1, 3), 16) / 255, parseInt(c.slice(3, 5), 16) / 255, parseInt(c.slice(5, 7), 16) / 255].map((v) => v.toFixed(3)).join(' ');
  const api = {
    W, H,
    page() { cur = []; pages.push(cur); },
    rect(x, y, w, h, c) { cur.push(`${col(c)} rg ${n(x)} ${n(H - y - h)} ${n(w)} ${n(h)} re f`); },
    line(x1, y1, x2, y2, c, w = 0.6) { cur.push(`${col(c)} RG ${n(w)} w ${n(x1)} ${n(H - y1)} m ${n(x2)} ${n(H - y2)} l S`); },
    text(s, x, y, size, o = {}) {
      const e = enc(s).replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');
      const w = tw(s, size, o.bold);
      const xx = o.align === 'right' ? x - w : o.align === 'center' ? x - w / 2 : x;
      cur.push(`BT ${col(o.color || '#111827')} rg /${o.bold ? 'F2' : 'F1'} ${n(size)} Tf ${n(xx)} ${n(H - y)} Td (${e}) Tj ET`);
    },
    bytes() {
      const objs = [];
      const add = (s) => { objs.push(s); return objs.length; };
      add('<< /Type /Catalog /Pages 2 0 R >>');
      add('PAGES');
      add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>');
      add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>');
      const kids = [];
      for (const p of pages) {
        const body = p.join('\n');
        const c = add(`<< /Length ${body.length} >>\nstream\n${body}\nendstream`);
        kids.push(add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${c} 0 R >>`));
      }
      objs[1] = `<< /Type /Pages /Kids [${kids.map((k) => k + ' 0 R').join(' ')}] /Count ${kids.length} >>`;
      let out = '%PDF-1.4\n%\xE2\xE3\xCF\xD3\n'; const offs = [];
      objs.forEach((o, i) => { offs.push(out.length); out += `${i + 1} 0 obj\n${o}\nendobj\n`; });
      const x = out.length;
      out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offs.map((o) => String(o).padStart(10, '0') + ' 00000 n \n').join('');
      out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${x}\n%%EOF`;
      const u = new Uint8Array(out.length); for (let i = 0; i < out.length; i++) u[i] = out.charCodeAt(i) & 255;
      return u;
    },
  };
  return api;
}

function dayPDF(s) { const saved = S; S = s; try { return dayPDF_(s); } finally { S = saved; } }
function dayPDF_(s) {
  const pdf = PDF(); const M = 40, X2 = pdf.W - M, CW = X2 - M;
  const DARK = '#0B0F17', LIME = '#C6FF00', CYAN = '#0891B2', MUT = '#6B7280', ROW = '#F3F5F8', LINE = '#E5E7EB', GREEN = '#3F6212', RED = '#B91C1C';
  const ps = squad(s).filter((n) => s.avail[n].on);
  const matches = allMatches(s);
  const qual = matches.filter((m) => m.stage === 'q');
  const champ = s.ko && s.ko.final && scored(s.ko.final) ? winner(s.ko.final) : null;
  let y = 0, pageNo = 0;
  const stamp = new Date().toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  const foot = () => { pdf.line(M, pdf.H - 34, X2, pdf.H - 34, LINE); pdf.text(`Badminton Arena · Match Day report · generated ${stamp}`, M, pdf.H - 20, 8, { color: MUT }); pdf.text(`Page ${pageNo}`, X2, pdf.H - 20, 8, { color: MUT, align: 'right' }); };
  const newPage = () => { if (pageNo) foot(); pdf.page(); pageNo++; y = M; if (pageNo > 1) { pdf.text(`${dayLabel(s)} · ${s.date}`, M, y + 8, 9, { color: MUT, bold: true }); y += 22; } };
  const need = (h) => { if (y + h > pdf.H - 50) newPage(); };
  const wrap = (txt, size, width, bold) => { const out = []; let line = ''; for (const w of String(txt).split(/\s+/)) { const t = line ? line + ' ' + w : w; if (tw(t, size, bold) > width && line) { out.push(line); line = w; } else line = t; } if (line) out.push(line); return out; };
  const para = (txt, size = 9.5, color = '#374151') => { for (const l of wrap(txt, size, CW)) { need(size + 4); pdf.text(l, M, y + size, size, { color }); y += size + 4; } y += 4; };
  const heading = (t, sub) => { need(40); y += 10; pdf.rect(M, y, 4, 16, LIME); pdf.text(t.toUpperCase(), M + 12, y + 13, 12.5, { bold: true, color: DARK }); if (sub) pdf.text(sub, X2, y + 13, 9, { color: MUT, align: 'right' }); y += 26; };
  // cols: [{t, w, align}] ; rows: arrays of cells {t, bold, color}
  const tableP = (cols, rows) => {
    const rh = 19;
    const head = () => { pdf.rect(M, y, CW, rh, DARK); let x = M; for (const c of cols) { const tx = c.align === 'right' ? x + c.w - 6 : c.align === 'center' ? x + c.w / 2 : x + 6; pdf.text(c.t, tx, y + 13, 8, { bold: true, color: '#FFFFFF', align: c.align }); x += c.w; } y += rh; };
    need(rh * 2 + 4); head();
    rows.forEach((r, i) => {
      if (y + rh > pdf.H - 50) { newPage(); head(); }
      if (i % 2 === 0) pdf.rect(M, y, CW, rh, ROW);
      let x = M;
      r.forEach((cell, j) => {
        const c = cols[j], o = typeof cell === 'object' && cell ? cell : { t: cell };
        let t = String(o.t ?? ''); const size = 9.2;
        while (t.length > 1 && tw(t, size, o.bold) > c.w - 10) t = t.slice(0, -2) + '…';
        const tx = c.align === 'right' ? x + c.w - 6 : c.align === 'center' ? x + c.w / 2 : x + 6;
        pdf.text(t, tx, y + 13, size, { bold: o.bold, color: o.color || '#111827', align: c.align });
        x += c.w;
      });
      y += rh;
    });
    y += 8;
  };
  newPage();
  // header band
  pdf.rect(0, 0, pdf.W, 96, DARK);
  pdf.rect(0, 96, pdf.W, 3, LIME);
  pdf.text('BADMINTON ARENA', M, 40, 22, { bold: true, color: LIME });
  pdf.text('MATCH DAY REPORT', M, 60, 9.5, { bold: true, color: '#7DD3FC' });
  pdf.text(`Week ${s.week} · Day ${s.dayNo}`, X2, 40, 17, { bold: true, color: '#FFFFFF', align: 'right' });
  const dt = (() => { try { return new Date(s.date + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }); } catch (e) { return s.date; } })();
  pdf.text(dt, X2, 58, 9.5, { color: '#CBD5E1', align: 'right' });
  pdf.text(`${ps.length} players · game to ${s.target} · ${qual.length} qualifier rounds · ${s.ko ? s.ko.elim.length : s.elims} eliminator${(s.ko ? s.ko.elim.length : s.elims) === 1 ? '' : 's'} + final`, M, 82, 9, { color: '#CBD5E1' });
  y = 116;
  if (champ) {
    const f = s.ko.final, lo = champ === f.a ? f.b : f.a;
    pdf.rect(M, y, CW, 64, '#F7FEE7'); pdf.rect(M, y, 5, 64, LIME);
    pdf.text('CHAMPIONS', M + 18, y + 20, 9, { bold: true, color: GREEN });
    pdf.text(tname(champ), M + 18, y + 42, 19, { bold: true, color: DARK });
    pdf.text(`Final ${Math.max(f.sa, f.sb)}-${Math.min(f.sa, f.sb)} over ${tname(lo)}`, X2 - 14, y + 42, 10, { color: '#374151', align: 'right' });
    y += 78;
  } else { para(`In progress: ${matches.filter(scored).length} of ${Math.max(totalPlannedFor(s), matches.length)} matches have scores.`, 10, '#92400E'); }
  para(`Players: ${ps.map((n) => n + ((s.avail[n].from || 1) > 1 ? ` (from round ${s.avail[n].from})` : '')).join(', ')}.`);
  // qualifier
  heading('Qualifier', `${qual.filter(scored).length} of ${qual.length} played`);
  const cell = (m, t) => ({ t: tname(t), bold: winner(m) === t, color: winner(m) ? (winner(m) === t ? '#111827' : MUT) : '#111827' });
  tableP([{ t: 'ROUND', w: 62 }, { t: 'TEAM A', w: 150 }, { t: 'SCORE', w: 66, align: 'center' }, { t: 'TEAM B', w: 150 }, { t: 'RESTING', w: CW - 428 }],
    qual.map((m, i) => [`Round ${i + 1}`, cell(m, m.a), { t: m.sa != null && m.sb != null ? `${m.sa} - ${m.sb}` : '–', bold: true }, cell(m, m.b),
      { t: ps.filter((n) => !m.a.includes(n) && !m.b.includes(n) && (s.avail[n].from || 1) <= i + 1).join(', '), color: MUT }]));
  // standings
  const q = table(s.qual, ps);
  heading('Standings', 'points difference, then points scored');
  const stCols = [{ t: '#', w: 34, align: 'center' }, { t: 'PLAYER', w: CW - 34 - 5 * 62 }, { t: 'P', w: 62, align: 'right' }, { t: 'W', w: 62, align: 'right' }, { t: 'FOR', w: 62, align: 'right' }, { t: 'AGAINST', w: 62, align: 'right' }, { t: 'DIFF', w: 62, align: 'right' }];
  const dcell = (d) => ({ t: (d > 0 ? '+' : '') + d, bold: true, color: d > 0 ? GREEN : d < 0 ? RED : '#111827' });
  tableP(stCols, q.map((r, i) => [String(i + 1), { t: r.n, bold: true }, r.P, r.W, r.F, r.A, dcell(r.D)]));
  // knockout
  if (s.ko) {
    const k = s.ko;
    heading('Knockout');
    para(k.text);
    if (k.elim.length) tableP([{ t: 'MATCH', w: 80 }, { t: 'TEAM A', w: 160 }, { t: 'SCORE', w: 66, align: 'center' }, { t: 'TEAM B', w: CW - 306 }],
      k.elim.map((m, i) => [k.elim.length > 1 ? `Eliminator ${i + 1}` : 'Eliminator', cell(m, m.a), { t: m.sa != null && m.sb != null ? `${m.sa} - ${m.sb}` : '–', bold: true }, cell(m, m.b)]));
    if (k.pool.length) {
      const rc = recount();
      need(30); pdf.text('RECOUNT · qualifier + eliminator', M, y + 10, 9, { bold: true, color: CYAN }); y += 18;
      tableP(stCols, rc.map((r, i) => [String(i + 1), { t: r.n + (i < k.join && k.elim.every(scored) ? '  > final' : ''), bold: true }, r.P, r.W, r.F, r.A, dcell(r.D)]));
    }
    if (k.final) { need(60); pdf.text('FINAL', M, y + 10, 9, { bold: true, color: CYAN }); y += 18; }
    if (k.final) tableP([{ t: 'MATCH', w: 80 }, { t: 'TEAM A', w: 160 }, { t: 'SCORE', w: 66, align: 'center' }, { t: 'TEAM B', w: CW - 306 }],
      [['Final', cell(k.final, k.final.a), { t: k.final.sa != null && k.final.sb != null ? `${k.final.sa} - ${k.final.sb}` : '–', bold: true }, cell(k.final, k.final.b)]]);
  }
  // per-player summary for the day
  const tot = {};
  for (const m of matches) { if (!scored(m)) continue; for (const [t, f, a] of [[m.a, m.sa, m.sb], [m.b, m.sb, m.sa]]) for (const n of t) { const r = tot[n] = tot[n] || { n, P: 0, W: 0, F: 0, A: 0 }; r.P++; r.W += f > a; r.F += f; r.A += a; } }
  const dayRows = Object.values(tot).sort((a, b) => b.W - a.W || (b.F - b.A) - (a.F - a.A));
  if (dayRows.length) {
    heading('Whole day', 'all matches, knockout included');
    tableP(stCols, dayRows.map((r, i) => [String(i + 1), { t: r.n + (champ && champ.includes(r.n) ? '  (champion)' : ''), bold: true }, r.P, r.W, r.F, r.A, dcell(r.F - r.A)]));
  }
  const flagged = matches.filter((m) => scoreProblem(m.sa, m.sb, s.target));
  if (flagged.length) { heading('Score checks'); para(flagged.map((m) => `${m.label}: ${scoreProblem(m.sa, m.sb, s.target)}`).join('  ')); }
  foot();
  return pdf.bytes();
}
function totalPlannedFor() { return totalPlanned(); }
function downloadPDF(s) {
  try { save_(new Blob([dayPDF(s)], { type: 'application/pdf' }), fileBase(s) + '.pdf'); toast('PDF downloaded.'); }
  catch (e) { console.error(e); toast('Could not make the PDF: ' + e.message); }
}
window.matchDay = { dayPDF: (s) => dayPDF(s || S), state: () => S, search, shape, koPlan, table, scoreProblem, pack, unpack, seal, unseal, live: () => ({ RO, lastSent, liveErr, url: S.live ? liveURL() : null }) };

applyPreset();
render();
if (RO) { document.title = 'Live · Match Day · Badminton Arena'; watch(); }
if (!RO) { try { const t = JSON.parse(sessionStorage.getItem('bx-md-took') || 'null'); if (t) { sessionStorage.removeItem('bx-md-took'); setTimeout(() => toast(`Scoring W${t.w} Day ${t.d} on this phone now${t.nm ? `, carried on from ${t.nm}` : ''}.`), 400); } } catch (e) { /* none */ } }
if (SCORER && canLive()) setTimeout(popKeepAlive, 1500);
if (SCORER && canLive()) scorerKeyWorks().then((ok) => {
  if (!ok) { try { localStorage.removeItem(SKEY); } catch (e) { /* none */ } alert('Scoring on this phone was switched off because the organiser passcode changed. Use Organiser login with the new passcode. This phone can still watch.'); location.href = 'matchday.html?watch=1'; return; }
  if (window.__newScorer) toast('This phone can keep score now.');
});
if (!RO && !S.live && S.stage === 'play') follow();
if (!RO) {
  // after a reload, check nobody else has taken over before sending again
  if (S.live && S.stage === 'play') guard().then((ok) => { if (ok) publish(); });
  setInterval(() => { if (!document.hidden) guard(); }, 20000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) guard(); });
}
})();
"""


def _next_day(last):
    m = re.match(r'W(\d+)\s*D(?:ay)?\s*(\d+)', last or '')
    if m:
        return dict(week=int(m.group(1)), day=int(m.group(2)) + 1)
    return dict(week=1, day=1)


# Ratings for the day's fixtures (1-5): the workbook's own Rating history, as on the Season tab ("Rating now").
# Each player gets the rating they had on the last day they played in the Excel, so the site, Match Day and the
# workbook always show the same number (user, 2026-12-08: "excel la yenna last day rating erukko athe tha").
# rating_fit's fitted next-day estimate is NOT used here. A player with no rating yet counts as 3.
def next_ratings(names):
    """Returns (ratings for the fixtures, each player's last rating used, a one-line note)."""
    T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.json'), encoding='utf-8'))
    days = []
    for r in T['daily']:
        if r['day'] not in days: days.append(r['day'])
    by = {(r['player'], r['day']): r for r in T['daily']}
    last_day = days[-1]
    ratings = {}
    for n in names:
        played = [d for d in days if (n, d) in by and by[(n, d)]['played'] and by[(n, d)]['wb_rating'] is not None]
        ratings[n] = by[(n, played[-1])]['wb_rating'] if played else 3
    return ratings, dict(ratings), f"the workbook's Rating history: each player's rating on the last day they played ({last_day})"


# Today's fixed fixture (build/today-fixture.json, optional): on its date the organiser's Match Day opens with exactly
# these players, format and rounds, ready to start. It is checked here so a bad file never reaches the page.
def today_fixture(names):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'today-fixture.json')
    if not os.path.exists(path):
        return None
    f = json.load(open(path, encoding='utf-8'))
    ps, rounds = f['players'], f['rounds']
    assert re.match(r'\d{4}-\d{2}-\d{2}$', f['date']), 'today-fixture.json: date must be YYYY-MM-DD'
    assert all(n in names for n in ps), 'today-fixture.json: unknown player'
    assert all(len(r) == 4 and len(set(r)) == 4 and all(n in ps for n in r) for r in rounds), 'today-fixture.json: each round is four different players from the list'
    pairs = [tuple(sorted(r[i:i + 2])) for r in rounds for i in (0, 2)]
    assert len(pairs) == len(set(pairs)), 'today-fixture.json: a partner pair repeats'
    pid = f"{f['date']}:{hashlib.sha1(json.dumps(rounds).encode()).hexdigest()[:10]}"
    out = dict(id=pid, date=f['date'], players=ps, per=int(f['per']), elims=int(f['elims']), rounds=rounds)
    if f.get('week') and f.get('day'):
        out.update(week=int(f['week']), day=int(f['day']))
    return out


def matchday_html(photos, estimates, last_day, icon_svg):
    import motion3d as _m3
    est = {r['player']: r for r in estimates}
    rate, last, rate_note = next_ratings(list(photos))
    players = sorted(({'n': p, 'adj': round(float(est[p]['adj']), 2), 'r': rate[p], 'last': last.get(p)} for p in photos if p in est),
                     key=lambda r: (-r['r'], -r['adj']))
    from photos import card, data_uri
    # card crops (faces at the same height in every frame), small enough for phones: ~15-20 KB each
    cards = {p: data_uri(card(p, width=300), 66) for p in photos}
    cfg = dict(live=channel(), finals=finals_list(), pop0=popup_setting(), roster=list(photos), players=players, photos={p: photos[p]['avatar'] for p in photos}, cards=cards, last=last_day, next=_next_day(last_day), rateFrom=rate_note, preset=today_fixture(list(photos)))
    data = json.dumps(cfg).replace('</', '<\\/')
    back = ('<svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" transform="translate(8 8)">'
            '<path d="M24 42a6 6 0 0 0 6-6H18a6 6 0 0 0 6 6z"/><path d="M18 36 10 8l14 6 14-6-8 28"/><path d="M24 14v22"/></g></svg>')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Match Day · Badminton Arena</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,{quote(icon_svg)}">
<meta name="theme-color" content="#080B12">
<meta name="description" content="Run a badminton match day: availability, a fair doubles schedule, live scores, standings, eliminators, final and a PDF report.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&family=Orbitron:wght@500..900&display=swap">
<style>{MD_CSS}{_m3.md_css()}</style>
</head>
<body>
<header class="md-top"><div class="md-top-in">
<a class="md-back" href="index.html"><b>{back}</b><span class="md-brand">BADMINTON<i>ARENA</i></span></a>
<span class="md-sp"></span>
<span class="md-live" hidden><i></i><b>LIVE</b><small>waiting</small></span>
<span class="md-prog" hidden><span>0/0</span><span class="md-prog-bar"><i style="width:0"></i></span></span>
</div></header>
<main id="md-app"></main>
<script type="application/json" id="md-cfg">{data}</script>
<script>{MD_JS}</script>
<script>{_m3.md_js()}</script>
</body>
</html>
"""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
