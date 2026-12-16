"""The live relay: three free public MQTT brokers, used side by side.

HiveMQ and Mosquitto keep ("retain") the newest message on a topic and hand it to anybody who connects later.
EMQX is quick at passing points on but often does not keep them, so it is never relied on for what came before.
Every update (live scores, the winner pop-up setting) is scrambled and signed before it is sent. Anything on these
topics without the organiser's signature is ignored, so the brokers never need to be trusted.
(ntfy.sh carried the day's record until 17 Dec 2026, when it was found refusing posts from the site's address.)

JS      the browser side, shared by Match Day and the Arena page: mqttLink (a lasting link), relayRead (what is
        there now) and relayPost (send one message, true once a broker that keeps it has confirmed it).
read()  the same look-up for the build, over TLS with the standard library only.
"""
import os, socket, ssl, time
from concurrent.futures import ThreadPoolExecutor

HOSTS = [('broker.hivemq.com', 8883), ('test.mosquitto.org', 8886)]
PREFIX = 'bxa/'

JS = r"""
const KEEPS = ['wss://broker.hivemq.com:8884/mqtt', 'wss://test.mosquitto.org:8081/mqtt'];   // these hold the newest message for late joiners
const FAST_URLS = [...KEEPS, 'wss://broker.emqx.io:8084/mqtt'];
const fastTopic = (t) => 'bxa/' + t;
// minimal MQTT 3.1.1 client: CONNECT, SUBSCRIBE (QoS 0), PUBLISH (QoS 1, retained), PINGREQ; reconnects by itself.
// After each (re)connect the broker first hands over what it holds; a waiting update goes out just after that, so a
// phone that was away hears about a newer update before its own old one could replace it.
function mqttLink(url, topics, onMsg, onState, onReady) {
  const te = new TextEncoder(), td = new TextDecoder(), T = [].concat(topics);
  const cat = (...parts) => { const n = parts.reduce((a, x) => a + x.length, 0), o = new Uint8Array(n); let i = 0; for (const x of parts) { o.set(x, i); i += x.length; } return o; };
  const str = (v) => { const b = te.encode(v); return cat(new Uint8Array([b.length >> 8, b.length & 255]), b); };
  const vlen = (n) => { const o = []; do { let d = n % 128; n = Math.floor(n / 128); if (n) d |= 128; o.push(d); } while (n); return new Uint8Array(o); };
  const pkt = (h, body) => cat(new Uint8Array([h]), vlen(body.length), body);
  let ws = null, up = false, ready = false, buf = new Uint8Array(0), ping = 0, retry = 0, stopped = false, pending = null, timer = 0, calm = 0, probe = 0, heard = 0, id = 1;
  const waits = new Map();   // packet id -> the update sent under it, until the broker confirms it
  const set = (v) => { if (up !== v) { up = v; if (onState) onState(v); } };
  const send = (b) => { try { ws.send(b); return true; } catch (e) { return false; } };
  function flush() {
    if (!ready || !pending) return;
    const p = pending; pending = null; id = id > 60000 ? 2 : id + 1;
    waits.set(id, p);
    send(pkt(0x33, cat(str(T[0]), new Uint8Array([id >> 8, id & 255]), te.encode(p.text))));
  }
  function drop() {
    ready = false; set(false); clearInterval(ping); clearTimeout(calm); clearTimeout(probe); buf = new Uint8Array(0);
    const un = [...waits.values()]; waits.clear();
    if (un.length && !pending) pending = un.pop();   // cut off before it was confirmed: send the newest again
    un.forEach((p) => p.done(false));
    if (stopped) return;
    clearTimeout(timer); timer = setTimeout(open, Math.min(30000, 1000 * 2 ** retry++));
  }
  const settle = (ms) => { clearTimeout(calm); calm = setTimeout(() => { ready = true; flush(); if (onReady) onReady(); }, ms); };
  function read(data) {
    heard = Date.now(); buf = cat(buf, new Uint8Array(data));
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
        clearInterval(ping); ping = setInterval(() => { if (Date.now() - heard > 75000) { try { ws.close(); } catch (e) { /* closed */ } } else send(new Uint8Array([0xC0, 0])); }, 30000);
        if (onMsg) send(pkt(0x82, cat(new Uint8Array([0, 1]), ...T.map((t) => cat(str(t), new Uint8Array([0])))))); else settle(0);
      } else if (type === 9) settle(250);   // SUBACK: what the broker holds follows straight away
      else if (type === 4) { const k = (body[0] << 8) | body[1], p = waits.get(k); waits.delete(k); if (p) p.done(true); }   // PUBACK
      else if (type === 3 && onMsg) {   // PUBLISH
        const tl = (body[0] << 8) | body[1], off = 2 + tl + (((h >> 1) & 3) ? 2 : 0);
        try { onMsg(td.decode(body.subarray(off)), td.decode(body.subarray(2, 2 + tl))); } catch (e) { /* not ours */ }
      }
    }
  }
  function open() {
    if (stopped || (ws && ws.readyState < 2)) return;
    let w; try { w = ws = new WebSocket(url, ['mqtt']); } catch (e) { drop(); return; }
    w.binaryType = 'arraybuffer';
    w.onopen = () => send(pkt(0x10, cat(str('MQTT'), new Uint8Array([4, 2, 0, 60]), str('bx' + Math.random().toString(36).slice(2, 12)))));
    w.onmessage = (ev) => read(ev.data);
    w.onclose = drop;
    w.onerror = () => { try { w.close(); } catch (e) { /* closed */ } };
  }
  open();
  return {
    get up() { return up; },
    // resolves true when the broker confirms it, false after a while (it stays queued and still goes once back online)
    publish(text, wait = 8000) {
      return new Promise((res) => {
        if (pending) pending.done(false);
        pending = { text, done: res }; setTimeout(() => res(false), wait);
        if (ready) flush(); else open();
      });
    },
    // the page woke up: reconnect now, and replace a link that looks open but no longer answers
    kick() {
      if (!up) { retry = 0; clearTimeout(timer); open(); return; }
      const t = Date.now(); send(new Uint8Array([0xC0, 0])); clearTimeout(probe);
      probe = setTimeout(() => { if (up && heard < t) { try { ws.close(); } catch (e) { /* closed */ } } }, 4000);
    },
    close() { stopped = true; pending = null; clearTimeout(timer); clearTimeout(calm); clearTimeout(probe); clearInterval(ping); set(false); try { ws.close(); } catch (e) { /* closed */ } },
  };
}
// true as soon as one broker has confirmed the message
const anyTrue = (ps) => new Promise((res) => { let n = ps.length; ps.forEach((p) => p.then((ok) => { if (ok) res(true); else if (!--n) res(false); })); });
// what the brokers hold on these topics now: [{ topic, text }], at most one per broker and topic; fails when none answers.
// Only a broker that keeps messages can say "nothing there", so a quick empty answer from the other one never counts.
// The promise's .got fills as messages arrive, for a caller that cannot wait for the end.
function relayRead(topics, wait = 12000) {
  const got = [];
  return Object.assign(new Promise((res, rej) => {
    const links = []; let answered = 0, over = false, soon = 0;
    const end = () => { if (over) return; over = true; clearTimeout(soon); clearTimeout(last); links.forEach((l) => l.close()); if (answered) res(got); else rej(new Error('no relay')); };
    const last = setTimeout(end, wait);
    FAST_URLS.forEach((u) => {
      let said = false;
      links.push(mqttLink(u, topics, (text, topic) => got.push({ topic, text }), null, () => {
        if (said || over) return;
        said = true; answered++;
        if (answered >= FAST_URLS.length) end();
        else if (KEEPS.includes(u) && !soon) soon = setTimeout(end, got.length ? 150 : 2500);   // the slower ones are not waited for long
      }));
    });
  }), { got });
}
async function relayPost(topic, text) {
  const links = FAST_URLS.map((u) => mqttLink(u, topic, null, null));
  const sent = links.map((l) => l.publish(text, 20000));
  Promise.all(sent).then(() => links.forEach((l) => l.close()));
  return anyTrue(sent.slice(0, KEEPS.length));
}
"""


def _one(host, port, topic, wait):
    """The retained message one broker holds on a topic, or None."""
    enc = lambda s: len(s.encode()).to_bytes(2, 'big') + s.encode()

    def pkt(h, body):
        n, out = len(body), bytearray([h])
        while True:
            d = n % 128; n //= 128
            out.append(d | 128 if n else d)
            if not n:
                return bytes(out) + body
    end = time.time() + wait
    with socket.create_connection((host, port), timeout=wait) as raw, ssl.create_default_context().wrap_socket(raw, server_hostname=host) as s:
        def take(n):
            b = b''
            while len(b) < n:
                s.settimeout(max(.05, end - time.time())); c = s.recv(n - len(b))
                if not c:
                    raise OSError('closed')
                b += c
            return b

        def packet():
            h = take(1)[0]; n, mul = 0, 1
            while True:
                d = take(1)[0]; n += (d & 127) * mul; mul *= 128
                if not d & 128:
                    return h, take(n)
        s.sendall(pkt(0x10, enc('MQTT') + bytes([4, 2, 0, 60]) + enc('bxb' + os.urandom(5).hex())))
        h, b = packet()
        if h >> 4 != 2 or b[1]:
            return None
        s.sendall(pkt(0x82, b'\x00\x01' + enc(topic) + b'\x00'))
        while True:
            try:
                h, b = packet()
            except (TimeoutError, socket.timeout):
                return None
            if h >> 4 == 9:
                end = min(end, time.time() + 1.2)   # what it holds follows straight away, or not at all
            elif h >> 4 == 3:
                tl = int.from_bytes(b[:2], 'big')
                return b[2 + tl + (2 if (h >> 1) & 3 else 0):].decode('utf-8', 'replace')


def read(topic, wait=12):
    """Newest messages held for a topic (one per broker that answers). Unreachable brokers are skipped."""
    def ask(hp):
        try:
            return _one(*hp, PREFIX + topic, wait)
        except (OSError, ssl.SSLError, ValueError, IndexError):
            return None
    with ThreadPoolExecutor(len(HOSTS)) as ex:
        return [m for m in ex.map(ask, HOSTS) if m]
