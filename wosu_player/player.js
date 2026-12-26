/*
 * A dedicated player for wosu! (https://wosu.dino.icu), osu!standard, no mods.
 *
 * Paste this file into the page's console before you start a map. From then on
 * it plays every map you start. `wosuPlayer.off()` stops it, `wosuPlayer.on()`
 * brings it back.
 *
 * How it plays: it does not look at pixels. It reads the selected map from the
 * site's own storage (circles, sliders, spinners and their times), follows the
 * music through the Web Audio clock, and sends ordinary pointer moves and Z / X
 * key presses. It never uses the game's Autoplay mod and never touches its score.
 * It refuses to play while you are signed in, so its results stay on this PC.
 *
 * Slider curves, stacking and the clock smoothing follow the game's source
 * (github.com/Mostlime12195/wosu, MIT licence, Copyright (c) 2015 Drew DeVault).
 */
(() => {
    'use strict';
    if (window.wosuPlayer) window.wosuPlayer.off();

    // ---------------------------------------------------------------- files

    async function readStore(name, key) {
        const db = await new Promise((ok, no) => {
            const q = indexedDB.open('webosu');
            q.onsuccess = () => ok(q.result);
            q.onerror = () => no(q.error);
        });
        try {
            return await new Promise((ok, no) => {
                const s = db.transaction(name).objectStore(name);
                const q = key === undefined ? s.getAll() : s.get(key);
                q.onsuccess = () => ok(q.result);
                q.onerror = () => no(q.error);
            });
        } finally {
            db.close();
        }
    }

    /** One text file out of a zip, found through the central directory. */
    async function unzipText(blob, wanted) {
        const buf = await blob.arrayBuffer();
        const v = new DataView(buf);
        let e = buf.byteLength - 22;
        while (e >= 0 && v.getUint32(e, true) !== 0x06054b50) e--;
        if (e < 0) throw new Error('not a zip file');
        let p = v.getUint32(e + 16, true);
        for (let n = v.getUint16(e + 10, true); n > 0; n--) {
            const nameLen = v.getUint16(p + 28, true);
            const name = new TextDecoder().decode(new Uint8Array(buf, p + 46, nameLen));
            if (name.replace(/\\/g, '/') === wanted) {
                const size = v.getUint32(p + 20, true);
                const h = v.getUint32(p + 42, true);
                const from = h + 30 + v.getUint16(h + 26, true) + v.getUint16(h + 28, true);
                const part = new Blob([new Uint8Array(buf, from, size)]);
                if (v.getUint16(p + 10, true) === 0) return part.text();
                return new Response(part.stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
            }
            p += 46 + nameLen + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
        }
        throw new Error('difficulty not found in the beatmap: ' + wanted);
    }

    // --------------------------------------------------------------- curves

    const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

    function bezier(cp) {
        const steps = Math.max(16, Math.min(400, Math.ceil(cp.slice(1).reduce((s, p, i) => s + dist(p, cp[i]), 0) / 3)));
        const out = [];
        for (let s = 0; s <= steps; s++) {
            const t = s / steps;
            const w = cp.map(p => ({ x: p.x, y: p.y }));
            for (let n = w.length - 1; n > 0; n--) {
                for (let i = 0; i < n; i++) {
                    w[i].x += (w[i + 1].x - w[i].x) * t;
                    w[i].y += (w[i + 1].y - w[i].y) * t;
                }
            }
            out.push(w[0]);
        }
        return out;
    }

    function arc(cp) {
        const [a, b, c] = cp;
        const cross = (b.y - a.y) * (c.x - a.x) - (b.x - a.x) * (c.y - a.y);
        if (Math.abs(cross) <= 1e-3) return cp;
        const d = 2 * (a.x * (b.y - c.y) + b.x * (c.y - a.y) + c.x * (a.y - b.y));
        const A = a.x * a.x + a.y * a.y, B = b.x * b.x + b.y * b.y, C = c.x * c.x + c.y * c.y;
        const o = { x: (A * (b.y - c.y) + B * (c.y - a.y) + C * (a.y - b.y)) / d, y: (A * (c.x - b.x) + B * (a.x - c.x) + C * (b.x - a.x)) / d };
        const r = dist(a, o), from = Math.atan2(a.y - o.y, a.x - o.x);
        let range = Math.atan2(c.y - o.y, c.x - o.x) - from;
        while (range < 0) range += 2 * Math.PI;
        let dir = 1;
        if ((c.y - a.y) * (b.x - a.x) - (c.x - a.x) * (b.y - a.y) < 0) {
            dir = -1;
            range = 2 * Math.PI - range;
        }
        const n = Math.max(8, Math.min(400, Math.ceil((range * r) / 3)));
        return Array.from({ length: n + 1 }, (_, i) => {
            const q = from + (dir * range * i) / n;
            return { x: o.x + Math.cos(q) * r, y: o.y + Math.sin(q) * r };
        });
    }

    function catmull(cp) {
        const out = [];
        for (let i = 0; i < cp.length - 1; i++) {
            const p1 = cp[Math.max(0, i - 1)], p2 = cp[i], p3 = cp[i + 1];
            const p4 = cp[i + 2] || { x: 2 * p3.x - p2.x, y: 2 * p3.y - p2.y };
            const f = (a, b, c, d, t) => 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
            for (let s = 0; s <= 50; s++) out.push({ x: f(p1.x, p2.x, p3.x, p4.x, s / 50), y: f(p1.y, p2.y, p3.y, p4.y, s / 50) });
        }
        return out;
    }

    /** Slider path of exactly `length` pixels; returns a function from progress 0..1 to a point. */
    function sliderPath(type, points, length) {
        const segments = [];
        let from = 0;
        for (let i = 1; type !== 'L' && i < points.length; i++) {
            // A repeated point is a corner: one curve ends there and the next begins.
            if (points[i].x === points[i - 1].x && points[i].y === points[i - 1].y) {
                if (i - from >= 2) segments.push(points.slice(from, i));
                from = i;
            }
        }
        if (points.length - from >= 2) segments.push(points.slice(from));
        const line = [];
        for (const s of segments) {
            const part = type === 'L' ? s : type === 'C' ? catmull(s) : type === 'P' && s.length === 3 ? arc(s) : bezier(s);
            for (const p of part) if (!line.length || dist(p, line[line.length - 1]) > 1e-9) line.push(p);
        }
        if (line.length < 2) return { length: 0, at: () => ({ x: points[0].x, y: points[0].y }) };
        const at = [0];
        for (let i = 1; i < line.length; i++) at.push(at[i - 1] + dist(line[i], line[i - 1]));
        const total = length > 0 ? length : at[at.length - 1];
        return {
            length: total,
            at: t => {
                const d = Math.max(0, Math.min(1, t)) * total;
                let i = 1;
                while (i < line.length - 1 && at[i] < d) i++;
                // Past the last point this carries on straight, as the game does.
                const u = (d - at[i - 1]) / (at[i] - at[i - 1]);
                return { x: line[i - 1].x + (line[i].x - line[i - 1].x) * u, y: line[i - 1].y + (line[i].y - line[i - 1].y) * u };
            },
        };
    }

    // ------------------------------------------------------------------ map

    function parseMap(text) {
        const sec = {};
        let name = '';
        for (const raw of text.replace(/^\ufeff/, '').split(/\r\n|\r|\n/)) {
            const line = raw.trim();
            if (!line || line.startsWith('//')) continue;
            if (/^\[.*\]$/.test(line)) sec[(name = line.slice(1, -1))] = [];
            else if (name) sec[name].push(line);
        }
        const val = (s, k, d) => {
            const row = (sec[s] || []).find(l => l.slice(0, l.indexOf(':')).trim() === k);
            const n = row ? parseFloat(row.slice(row.indexOf(':') + 1)) : NaN;
            return Number.isFinite(n) ? n : d;
        };
        const od = val('Difficulty', 'OverallDifficulty', 5);
        const cs = val('Difficulty', 'CircleSize', 5);
        const ar = val('Difficulty', 'ApproachRate', od);
        const preempt = ar < 5 ? 1200 + 120 * (5 - ar) : 1200 - 150 * (ar - 5);
        const multiplier = val('Difficulty', 'SliderMultiplier', 1.4);

        const timing = (sec.TimingPoints || []).map(l => l.split(',').map(Number))
            .map((p, i) => ({ i, time: p[0], beat: p[1], red: p[1] > 0 && (p.length < 7 || p[6] !== 0) }))
            .filter(p => Number.isFinite(p.time))
            .sort((a, b) => a.time - b.time || b.red - a.red || a.i - b.i);
        const firstRed = timing.find(p => p.red);
        const speedAt = time => {
            let beat = firstRed ? firstRed.beat : 500, sv = 1;
            for (const p of timing) {
                if (p.time > time) break;
                if (p.red) { beat = p.beat; sv = 1; }
                else sv = p.beat < 0 ? Math.max(0.1, Math.min(10, -100 / p.beat)) : 1;
            }
            return { beat, sv };
        };

        const objects = [];
        for (const row of sec.HitObjects || []) {
            const p = row.split(',');
            const type = +p[3];
            const o = { x: +p[0], y: +p[1], time: +p[2], stack: 0 };
            if (type & 1) {
                o.kind = 'circle';
                o.end = o.time;
            } else if (type & 2) {
                o.kind = 'slider';
                const parts = p[5].split('|');
                const pts = [{ x: o.x, y: o.y }, ...parts.slice(1).map(s => ({ x: +s.split(':')[0], y: +s.split(':')[1] }))];
                o.slides = Math.max(1, Math.trunc(+p[6]) || 1);
                o.path = sliderPath(parts[0].toUpperCase(), pts, +p[7] || 0);
                const { beat, sv } = speedAt(o.time);
                o.span = o.path.length / ((100 * multiplier * sv) / beat);
                o.end = o.time + o.span * o.slides;
            } else if (type & 8) {
                o.kind = 'spinner';
                o.end = Math.max(+p[5], o.time + 1);
            } else continue;
            o.tail = o.kind === 'slider' ? o.path.at(o.slides % 2) : { x: o.x, y: o.y };
            objects.push(o);
        }
        objects.sort((a, b) => a.time - b.time);

        // Notes on the same spot are drawn (and hit) a few pixels apart.
        const threshold = preempt * val('General', 'StackLeniency', 0.7);
        for (let i = objects.length - 1; i > 0; i--) {
            let cur = objects[i];
            if (cur.stack !== 0 || cur.kind === 'spinner') continue;
            for (let n = i - 1; n >= 0; n--) {
                const prev = objects[n];
                if (prev.kind === 'spinner') continue;
                if (cur.time - (objects[i].kind === 'circle' ? prev.end : prev.time) > threshold) break;
                if (objects[i].kind === 'circle') {
                    if (prev.kind === 'slider' && dist(prev.tail, cur) < 3) {
                        const by = cur.stack - prev.stack + 1;
                        for (let j = n + 1; j <= i; j++) if (dist(prev.tail, objects[j]) < 3) objects[j].stack -= by;
                        break;
                    }
                    if (dist(prev, cur) < 3) { prev.stack = cur.stack + 1; cur = prev; }
                } else if (dist(prev.tail, cur) < 3) { prev.stack = cur.stack + 1; cur = prev; }
            }
        }
        const step = -3.2 * (1 - (0.7 * (cs - 5)) / 5);
        for (const o of objects) o.shift = o.kind === 'spinner' ? 0 : o.stack * step;

        // Song time at which the game starts the clock: room for the approach, the lead-in and the countdown.
        const first = objects.length ? objects[0].time : 0;
        const countdown = Math.trunc(val('General', 'Countdown', 1));
        let begin = Math.min(0, -Math.max(0, val('General', 'AudioLeadIn', 0)), first - preempt - 1500);
        if (countdown >= 1 && countdown <= 3) {
            const beat = speedAt(first).beat * (countdown === 2 ? 2 : countdown === 3 ? 0.5 : 1);
            begin = Math.min(begin, first - (6 + Math.max(0, Math.trunc(val('General', 'CountdownOffset', 0)))) * beat - 500);
        }
        return { objects, preempt, begin };
    }

    // ----------------------------------------------------------------- plan

    const SPIN_RADIUS = 60;
    const SPIN_SPEED = 0.045; // radians per ms, about 430 turns a minute (the game counts up to 477)

    /** Where the cursor belongs while `o` is being played. */
    function on(o, time) {
        const t = Math.max(o.time, Math.min(o.end, time));
        if (o.kind === 'spinner') {
            const a = (t - o.time) * SPIN_SPEED - Math.PI / 2;
            return { x: 256 + Math.cos(a) * SPIN_RADIUS, y: 192 + Math.sin(a) * SPIN_RADIUS };
        }
        let p = o;
        if (o.kind === 'slider' && o.span > 0) {
            const s = (t - o.time) / o.span;
            const n = Math.min(o.slides - 1, Math.floor(s));
            p = o.path.at(n % 2 ? 1 - (s - n) : s - n);
        }
        return { x: p.x + o.shift, y: p.y + o.shift };
    }

    /** Cursor path: follow the current object, then glide so it arrives just before the next one. */
    function cursorAt(objects, time) {
        let lo = 0, hi = objects.length;
        while (lo < hi) {
            const mid = (lo + hi) >> 1;
            if (objects[mid].time <= time) lo = mid + 1;
            else hi = mid;
        }
        const cur = objects[lo - 1], next = objects[lo];
        if (cur && (time <= cur.end || !next)) return on(cur, time);
        const target = on(next, next.time);
        const from = cur ? on(cur, cur.end) : { x: 256, y: 192 };
        const arrive = next.time - 8;
        const leave = Math.max(cur ? cur.end : -Infinity, arrive - 350);
        const u = arrive > leave ? Math.max(0, Math.min(1, (time - leave) / (arrive - leave))) : 1;
        const e = u * u * (3 - 2 * u);
        return { x: from.x + (target.x - from.x) * e, y: from.y + (target.y - from.y) * e };
    }

    /** Alternate Z and X; every key is up again before its next press. */
    function keyPlan(objects) {
        const plan = [];
        objects.forEach((o, i) => {
            const again = objects[i + 2] ? objects[i + 2].time - 15 : Infinity;
            plan.push({ time: o.time, down: true, key: i % 2, o });
            plan.push({ time: Math.max(o.time + 5, Math.min(again, Math.max(o.time + 55, o.end + 5))), down: false, key: i % 2 });
        });
        return plan.sort((a, b) => a.time - b.time || a.down - b.down);
    }

    // ---------------------------------------------------------------- input

    const KEYS = [{ code: 'KeyZ', key: 'z', down: false }, { code: 'KeyX', key: 'x', down: false }];

    // Sent to the window, where gameplay listens; through the canvas, every move would also run the
    // menus' hit testing for nothing.
    let movedAt = 0;
    function move(p) {
        const r = document.querySelector('canvas').getBoundingClientRect();
        movedAt = performance.now();
        const s = Math.min(r.width / 640, r.height / 480);
        window.dispatchEvent(new PointerEvent('pointermove', {
            pointerId: 1, pointerType: 'mouse', isPrimary: true, button: -1, buttons: 0,
            clientX: r.left + (r.width - 512 * s) / 2 + p.x * s,
            clientY: r.top + (r.height - 384 * s) / 2 + 8 * s + p.y * s,
        }));
    }

    function press(i, down) {
        const k = KEYS[i];
        if (k.down === down) return;
        k.down = down;
        document.body.dispatchEvent(new KeyboardEvent(down ? 'keydown' : 'keyup', { bubbles: true, cancelable: true, code: k.code, key: k.key }));
    }

    // ---------------------------------------------------------------- clock

    const state = { enabled: true, status: 'waiting for a map', map: null, log: [], stalls: [], mouse: [] };
    // For finding the cause of a miss: when the page froze, and when the real mouse moved the cursor.
    window.addEventListener('pointermove', e => {
        if (e.isTrusted && play && music) state.mouse.push(Math.round(raw()));
    }, { capture: true, passive: true });
    const say = s => { state.status = s; state.log.push(s); console.log('[wosu player] ' + s); };
    let music = null; // the music source playing now: { node, ctx, at, song, rate }
    let play = null; // the map being played: { map, plan, next, pre, song, perf, pausedAt }

    const raw = () => music.song + (music.ctx.currentTime - music.at) * 1000 * music.node.playbackRate.value - play.pre;

    /** Song time in ms, smoothed the way the game smooths its coarse audio clock. */
    function songTime() {
        const r = raw(), now = performance.now(), dt = now - play.perf;
        if (dt > 30) state.stalls.push({ at: Math.round(r), ms: Math.round(dt) });
        play.perf = now;
        const guess = play.song + dt * music.node.playbackRate.value;
        play.song = Math.abs(r - guess) > 30 ? r : guess + (r - guess) * (1 - Math.pow(0.5, dt / 100));
        return play.song;
    }

    function tick() {
        if (!play || !music || !state.enabled) return;
        const time = songTime() + 2; // half a timer step, so presses centre on the beat
        const { objects } = play.map;
        while (play.next < play.plan.length && play.plan[play.next].time <= time) {
            const e = play.plan[play.next++];
            // Always on the note's start: when a frame hitch makes the press late, a fast slider's ball
            // has already left the start circle, and a press at the ball would miss.
            if (e.down) move(on(e.o, e.o.time));
            press(e.key, e.down);
        }
        if (performance.now() - movedAt >= 8) move(cursorAt(objects, time));
        if (play.next >= play.plan.length) return finish('finished the map');
        setTimeout(tick, 0);
    }

    function finish(why) {
        press(0, false);
        press(1, false);
        if (play) say(why);
        play = null;
    }

    function resync(time) {
        play.song = time;
        play.perf = performance.now();
        play.pausedAt = null;
        play.next = play.plan.findIndex(e => e.time >= time);
        if (play.next < 0) play.next = play.plan.length;
        tick();
    }

    async function selectedMap() {
        const id = JSON.parse(localStorage.getItem('webosu.settings.v2') || '{}').lastBeatmap || '';
        if (state.map && state.map.id === id) return state.map;
        const cut = id.indexOf('|');
        const blob = cut > 0 && await readStore('blobs', id.slice(0, cut));
        if (!blob) return null;
        const map = parseMap(await unzipText(blob, id.slice(cut + 1)));
        return (state.map = { id, name: id.slice(cut + 1).replace(/\.osu$/, ''), ...map });
    }

    /** The site puts a signed-in player's scores on its public leaderboard. A bot does not belong there. */
    async function signedIn() {
        const r = await fetch('/api/auth/me', { credentials: 'same-origin' });
        return Boolean((await r.json()).user);
    }

    /** Is this music start the beginning of the selected map? (Menus play the same songs.) */
    async function recognise(m) {
        for (let i = 0; i < 12 && music === m && !play; i++) {
            const map = await selectedMap().catch(e => { say('could not read the map: ' + e.message); return null; });
            if (music !== m || play || !state.enabled) return;
            if (map && map.objects.length) {
                const begin = map.begin;
                const pre = m.song - begin; // silence the decoder adds before song time 0
                if (pre > -40 && pre < 120) {
                    if (await signedIn().catch(() => true)) return say('not playing: sign out of wosu! first, so bot scores stay off the public leaderboard');
                    if (music !== m || play || !state.enabled) return;
                    state.stalls = [];
                    state.mouse = [];
                    play = { map, plan: keyPlan(map.objects), pre };
                    say(`playing ${map.name} (${map.objects.length} notes, audio offset ${pre.toFixed(1)} ms)`);
                    return resync(raw());
                }
            }
            await new Promise(r => setTimeout(r, 150));
        }
    }

    const hooks = window.__wosuPlayerHooks || (window.__wosuPlayerHooks = {
        start: AudioBufferSourceNode.prototype.start,
        stop: AudioScheduledSourceNode.prototype.stop,
    });

    AudioBufferSourceNode.prototype.start = function (when = 0, offset = 0, ...rest) {
        const out = hooks.start.call(this, when, offset, ...rest);
        if (this.buffer && this.buffer.duration > 20) {
            const at = this.context.currentTime;
            const wait = Math.max(0, when - at) * this.playbackRate.value;
            const m = (music = { node: this, ctx: this.context, at, song: (offset - wait) * 1000 });
            if (play) {
                const t = raw(), first = play.map.objects[0].time;
                const resumed = play.pausedAt !== null && Math.abs(t - play.pausedAt) < 60;
                const skipped = play.pausedAt !== null && play.pausedAt < first && t > play.pausedAt && t < first - play.map.preempt;
                if (resumed || skipped || Math.abs(t - play.map.begin) < 5) resync(t);
                else finish('left the map');
            }
            if (!play && state.enabled) recognise(m);
        }
        return out;
    };
    AudioBufferSourceNode.prototype.stop = function (...a) {
        if (music && music.node === this) {
            if (play) {
                play.pausedAt = raw();
                press(0, false);
                press(1, false);
            }
            music = null;
        }
        return hooks.stop.apply(this, a);
    };

    window.wosuPlayer = {
        state,
        on() { state.enabled = true; say('on'); },
        off() { finish('stopped'); state.enabled = false; },
        /** Local results, newest first. */
        async scores() {
            return (await readStore('scores')).sort((a, b) => b.date - a.date);
        },
        parseMap, keyPlan, cursorAt,
    };
    say('ready: start any map');
})();
