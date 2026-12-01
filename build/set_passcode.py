"""Set or change the Match Day organiser passcode.

Run it yourself in a terminal (it asks for the passcode and never shows, stores or prints it):

    python build/set_passcode.py

What it does:
- makes a NEW scorer signing key, so every old scorer link and the old passcode stop working at once;
- locks the private half of that key with the passcode (PBKDF2-SHA256, 600 000 rounds, then AES-GCM)
  and stores only the locked form in build/live-channel.json, next to the public half;
- sets "hide_before" to now, so live days sent with the old key are not shown again.

The locked key is public on the site, so the passcode is what protects it: use at least 10 characters,
letters and numbers mixed (for example a few words joined with dashes). A short PIN could be guessed.
Afterwards rebuild (python -P build/run.py) and upload index.html, badminton-season-report.html,
matchday.html and build/live-channel.json. Needs Node.js (it does the key work with the same Web Crypto
the phones use).
"""
import getpass, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROUNDS = 600_000
MIN_LEN = 10

_NODE = r"""
let s = ''; process.stdin.on('data', (d) => { s += d; }).on('end', async () => {
  const { p, iter } = JSON.parse(s); const { subtle } = globalThis.crypto;
  const pair = await subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
  const jwk = await subtle.exportKey('jwk', pair.privateKey);
  const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const base = await subtle.importKey('raw', new TextEncoder().encode(p), 'PBKDF2', false, ['deriveKey']);
  const key = await subtle.deriveKey({ name: 'PBKDF2', salt, iterations: iter, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt']);
  const ct = new Uint8Array(await subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(jwk.d)));
  const b = (u) => Buffer.from(u).toString('base64url');
  process.stdout.write(JSON.stringify({ x: jwk.x, y: jwk.y, salt: b(salt), iv: b(iv), ct: b(ct) }));
});
"""


def lock_new_key(passcode, channel_file=os.path.join(HERE, 'live-channel.json')):
    """Make a new key pair, lock its private half with the passcode and write live-channel.json."""
    if len(passcode) < MIN_LEN:
        raise ValueError(f'The passcode needs at least {MIN_LEN} characters.')
    out = subprocess.run(['node', '-e', _NODE], input=json.dumps(dict(p=passcode, iter=ROUNDS)), capture_output=True, text=True, check=True).stdout
    k = json.loads(out)
    ch = json.load(open(channel_file, encoding='utf-8')) if os.path.exists(channel_file) else {}
    if not ch.get('t'):
        raise SystemExit('live-channel.json has no channel yet: build the site once first (python -P build/run.py).')
    ch['pub'] = dict(x=k['x'], y=k['y'])
    ch['lock'] = dict(salt=k['salt'], iv=k['iv'], ct=k['ct'], iter=ROUNDS)
    ch['hide_before'] = int(time.time() * 1000)
    json.dump(ch, open(channel_file, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    print('Match Day organiser passcode. At least 10 characters; letters and numbers mixed. It is not shown as you type.')
    p1 = getpass.getpass('New passcode: ')
    if len(p1) < MIN_LEN:
        sys.exit(f'Too short: use at least {MIN_LEN} characters. Nothing was changed.')
    if getpass.getpass('Type it again: ') != p1:
        sys.exit('The two did not match. Nothing was changed.')
    try:
        lock_new_key(p1)
    except FileNotFoundError:
        sys.exit('Node.js was not found (it is needed for the key). Nothing was changed.')
    print('Done. Every old scorer link and passcode has stopped working.')
    print('Next: rebuild (python -P build/run.py), then upload index.html, badminton-season-report.html, matchday.html and build/live-channel.json.')
