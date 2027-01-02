// 첫 화면: 개를 쓸어 깎고, 보여 줄 말을 만들고, 실제 크기를 맞춘다. 서버를 부르지 않고, 적은 것은 이 기기에만 둔다.
import { broken, CARD_MM, clear, load, RULER_MM, save } from '../lib/calib.ts';
import { BANDS, COATS, Dog, WORLD, type Coat, type Mm, type Part } from '../lib/fur.ts';
import { hairs, keepFigure, skin, step } from '../lib/side.ts';
import { about, bands, card, colorOf, countLine, josa, LENGTHS, meaning, next, noted, plain, readChosen, readLast, title, unread, unreadLine, writeChosen, writtenLine, type Feel, type Last, type Length, type Rest, type Style } from '../lib/words.ts';

const $ = <T extends HTMLElement = HTMLElement>(s: string) => document.querySelector<T>(s)!;
const $$ = <T extends HTMLElement = HTMLElement>(s: string) => [...document.querySelectorAll<T>(s)];
const { styles, lengths }: { styles: Style[]; lengths: Length[] } = JSON.parse($('#words').textContent!);
const query = new URLSearchParams(location.search);
const still = matchMedia('(prefers-reduced-motion: reduce)');
const store = {
  get(key: string) { try { return localStorage.getItem(`imankeum-${key}`); } catch { return null; } },
  set(key: string, value: string) { try { localStorage.setItem(`imankeum-${key}`, value); return true; } catch { return false; } },
};
let mm: Mm = 6, style = styles[0], rest: Rest = 'scissor', coat: Coat = 'brown', screenFit = load(), way: 'card' | 'ruler' = 'card';
let before = { mm: 6, style: styles[0].key }; // 가위컷에서 돌아올 이름과 길이
const root = document.documentElement;

/* ---------- 고르기 ---------- */
let saying = '';
const told = (html: string) => { if (html !== saying) $('#told').innerHTML = saying = html; };
const invite = () => told(mm === null ? '쓸어 보세요. 지난 자리만 다듬어져요.' : '쓸어 보세요. 지난 자리만 짧아져요.');
/** 길이와 이름은 늘 짝이 맞는다: 숫자가 없으면 가위컷, 있으면 가위컷이 아닌 이름 */
function choose(to: Mm, key = style.key) {
  if (to === null) key = 'scissor'; else before = { mm: to, style: key = key === 'scissor' ? before.style : key };
  mm = to; style = styles.find((s) => s.key === key) ?? styles[0];
  show();
}
/** 고른 것을 화면의 모든 칸에 다시 적는다. 브라우저가 고르는 칸을 제멋대로 되살려도 이것이 이긴다 */
function show() {
  root.style.setProperty('--guard', colorOf(mm));
  $$<HTMLInputElement>('#steps input').forEach((r) => { r.checked = LENGTHS[Number(r.value)].mm === mm; });
  $$<HTMLInputElement>('[name=rest]').forEach((r) => { r.checked = r.value === rest; });
  $$<HTMLInputElement>('[name=coat]').forEach((r) => { r.checked = r.value === coat; });
  $<HTMLSelectElement>('#style').value = style.key;
  $('#tail').textContent = title(mm); $('#say').textContent = countLine(style); $('#mean').textContent = meaning(style);
  $('#written').textContent = writtenLine(mm, lengths, styles.find((s) => s.key === 'scissor')!.with_length);
  if (!sweep) guard(mm);
}
/** 사람이 골랐을 때: 지난 기록의 말을 거두고(어땠는지 묻는 중이면 남긴다) 주소를 맞춘다 */
let chosen = false;
function picked(name = false) {
  if (name || !$('#last').classList.contains('asking')) { $('#say').hidden = false; $('#last').hidden = true; }
  chosen = true; $('#odd').hidden = true; address();
}
const here = () => writeChosen(location.search, { style: style.key, mm, rest, coat }) + location.hash;
function address() { try { history.replaceState(history.state, '', here()); } catch { /* 너무 자주 바꾸면 막는 브라우저가 있다 */ } }
function guard(n: Mm) {
  const color = colorOf(n);
  $('#comb').innerHTML = n === null
    ? `<svg viewBox="0 0 74 132"><g stroke="#17302e" stroke-width="2.5" stroke-linejoin="round"><path d="M27 2q3 34 14 66l-9 5Q21 38 27 2z" fill="#f7faf9"/><path d="M47 2q-3 34-14 66l9 5Q53 38 47 2z" fill="#f7faf9"/></g><g fill="none" stroke="${color}" stroke-width="8"><ellipse cx="22" cy="99" rx="12" ry="19" transform="rotate(18 22 99)"/><ellipse cx="52" cy="99" rx="12" ry="19" transform="rotate(-18 52 99)"/></g><path d="M31 80l6-10 6 10" fill="none" stroke="${color}" stroke-width="8" stroke-linejoin="round"/><circle cx="37" cy="62" r="3" fill="#17302e"/></svg>`
    : clipper(n, color);
}
function clipper(n: number, color: string) {
  const teeth = Math.min(24, 6 + n * 1.3);
  return `<svg viewBox="0 0 74 132"><g fill="${color}">${Array.from({ length: 9 }, (_, i) => `<rect x="${7 + i * 6.9}" y="${24 - teeth}" width="4" height="${teeth + 6}" rx="2"/>`).join('')}<path d="M4 26q0-4 4-4h58q4 0 4 4v11q0 7-7 9l-8 3H19l-8-3q-7-2-7-9z"/></g>
<path d="M20 49h34l-3 64q-1 13-14 13t-14-13z" fill="#f7faf9" stroke="#17302e" stroke-width="2.5"/><path d="M31 70h12v17H31z" fill="${color}"/><text x="37" y="41" text-anchor="middle" font-family="Jua,sans-serif" font-size="16" fill="#fff">${n < 20 ? n : plain(n)}</text></svg>`;
}
$('#style').addEventListener('change', (e) => {
  const key = (e.target as HTMLSelectElement).value;
  halt(); choose(key === 'scissor' ? null : mm ?? before.mm, key); picked(true); invite();
});
$('#steps').addEventListener('change', (e) => { halt(); choose(LENGTHS[Number((e.target as HTMLInputElement).value)].mm); picked(); invite(); });

/* ---------- 털 깎기 ---------- */
let furEl = $<HTMLCanvasElement>('#fur');
const box = $('#dog'), bits = $$<SVGElement & HTMLElement>('.bit');
let dog: Dog;
try { dog = new Dog(furEl, { force2d: query.get('gl') === '0' }); } catch { const c = furEl.cloneNode(true) as HTMLCanvasElement; furEl.replaceWith(c); furEl = c; dog = new Dog(c, { force2d: true }); }
$('#plain').hidden = dog.mode === 'webgl2';
type Stroke = [x0: number, y0: number, x1: number, y1: number, mm: Mm, radius: number];
let k = 1, dpr = 1, dirty = true, frame = 0, last: [number, number] | null = null, queue: Stroke[] = [], regrowing = 0, tally = { cut: 0, touched: 0, full: 0 }, talk = false;
const RADIUS = 25;

/* 느린 기기: 쓰는 동안 화면이 자주 늦으면 한 단계씩 해상도와 가닥 수를 낮춘다 */
const LEVELS = [{ dpr: 2.5, kept: 1 }, { dpr: 1.5, kept: 1 }, { dpr: 1.25, kept: 4 / 7 }, { dpr: 1, kept: 3 / 7 }];
let level = 0, gaps: number[] = [], drawn = 0;
function slow() {
  if (dog.mode === '2d') return 1;
  const gl = furEl.getContext('webgl2'), info = gl?.getExtension('WEBGL_debug_renderer_info');
  return gl && info && /swiftshader|llvmpipe|software|basic render/i.test(String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL))) ? 2 : 0;
}
function lower(to: number) {
  level = Math.min(to, LEVELS.length - 1); gaps = [];
  if (LEVELS[level].kept < dog.kept) dog.thin(LEVELS[level].kept);
  fit();
}
function pace(now: number, drew: boolean) {
  if (drew && drawn) gaps.push(now - drawn);
  drawn = drew ? now : 0;
  if (gaps.length < 8) return;
  const middle = [...gaps].sort((a, b) => a - b)[4]; gaps = [];
  if (middle > 30 && level < LEVELS.length - 1) lower(level + 1);
}
function fit() {
  const w = box.clientWidth; if (!w) return;
  k = w / WORLD.w; dpr = Math.min(LEVELS[level].dpr, devicePixelRatio || 1);
  dog.size(w, dpr);
  if (!last && !sweep) place(...at);
  dirty = true; wake();
}
let at: [number, number] = [22, 194];
function place(x: number, y: number) { at = [x, y]; $('#comb').style.transform = `translate(${(x * k - 37).toFixed(1)}px,${(y * k - 24).toFixed(1)}px) rotate(-14deg)`; }

/* 직접 쓸 때 잘린 털이 떨어진다. 조각을 처음 움직이는 데 100ms쯤 걸리므로 손을 댄 바로 뒤에는 기다린다.
   화면에서 무엇이 움직이는 동안에는 손짓이 다음 화면까지 기다리므로, 저절로 쓸 때는 떨어뜨리지 않는다 */
let bit = 0, quiet = 0, falls: [x: number, y: number, count: number][] = [];
function fall() {
  const tones = COATS[coat].side;
  for (const [x, y, count] of falls) for (let i = 0; i < Math.min(3, count / 14); i++) {
    const el = bits[bit++ % bits.length], x0 = x + (Math.random() - 0.5) * 44, y0 = y + (Math.random() - 0.5) * 26, dx = (Math.random() - 0.5) * 56, turn = Math.random() * 360, floor = 286;
    const spot = (px: number, py: number, a: number, size: number) => `translate(${(px * k).toFixed(1)}px,${(py * k).toFixed(1)}px) rotate(${a.toFixed(0)}deg) scale(${size})`, size = 0.6 + Math.random() * 0.7;
    el.style.color = tones[Math.random() < 0.5 ? 2 : 1];
    el.animate([{ transform: spot(x0, y0, turn, size), opacity: 1, easing: 'ease-out' }, { transform: spot(x0 + dx * 0.3, y0 - 7, turn + 40, size), opacity: 1, offset: 0.2, easing: 'ease-in' }, { transform: spot(x0 + dx, floor, turn + 150, size), opacity: 1, offset: 0.97 }, { transform: spot(x0 + dx, floor, turn + 150, size), opacity: 0 }], { duration: 420 + Math.sqrt(Math.max(0, floor - y0)) * 42 });
  }
  falls = [];
}
function tick(now: number, first = false) {
  frame = 0;
  const t0 = performance.now(), jobs = queue, own = jobs.length; queue = [];
  if (tidy && !first) clean();
  if (talk && !first) { talk = false; tell(false); } // 글은 깎은 그림을 먼저 보인 다음에 바꾼다
  if (sweep) sweeping(now, jobs);
  let felt = 0;
  for (const [x0, y0, x1, y1, to, radius] of jobs) {
    const r = dog.comb(x0, y0, x1, y1, radius, to);
    tally.cut += r.cut; tally.touched += r.touched; tally.full += r.full; felt += r.cut;
    if (r.cut) { dirty = true; if (last && !still.matches && level < 2) falls.push([x1, y1, r.cut]); }
  }
  if (own) { const j = jobs[own - 1]; place(j[2], j[3]); talk = tally.cut > 40; }
  if (felt && last) buzz();
  if (regrowing) { dog.regrow(regrowing === 1 ? 1 : 0.16); regrowing--; dirty = true; }
  if (dirty) dog.draw();
  if (falls.length && now > quiet) fall();
  pace(now, dirty && jobs.length > 0); dirty = false;
  if (jobs.length) (window as { __cut?: (ms: number, state: object) => void }).__cut?.(performance.now() - t0, { level, mode: dog.mode, hairs: dog.n, sweep: Boolean(sweep) }); // 재는 스크립트만 쓴다
  if (queue.length || regrowing || falls.length || sweep || talk || tidy) wake();
}
function wake() { if (!frame) frame = requestAnimationFrame(tick); }
/** 다음 화면을 기다리지 않고 지금 깎아 그린다 */
function cutNow() { cancelAnimationFrame(frame); tick(performance.now(), true); }
function tell(end: boolean) {
  if (tally.cut > 40) told(mm === null ? '지난 자리가 <b>가위컷 모양</b>이 됐어요.' : `지난 자리에 <b>${about(mm)}</b> 남았어요.`);
  else if (end && tally.touched > 40) told(tally.full > tally.touched / 2 ? '그림의 털이 더 짧아 그대로예요.' : '여기는 이미 더 짧아요.');
}

/* 열리면 두 길이로 등을 쓸어 나란히 보여 주고, 빗은 고른 길이로 멈춘다. 손을 대면 바로 그친다 */
// 화면을 여는 일이 끝나기를 잠깐(LOADED) 기다렸다가 쓴다. 합쳐서 1.5초 안
const LOADED = 200, SWEEP_MS = 1250, REST_AT: [number, number] = [22, 194], TURNS = [[0, 0.37], [0.5, 0.87]]; // 앞쪽을 깎는 때, 뒤쪽을 깎는 때
let sweep: { from: number; t: number } | null = null, pair = bands(mm), lastMm: Mm | undefined;
const tags = $$('.tag'), tag = (i: number) => { tags[i].textContent = pair[i].name; tags[i].style.background = colorOf(pair[i].mm); tags[i].hidden = false; };
const smooth = (t: number, from: number, to: number) => { const u = Math.min(1, Math.max(0, (t - from) / (to - from))); return u * u * (3 - 2 * u); };
const between = (a: readonly number[], b: readonly number[], u: number): [number, number] => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u];
function sweeping(now: number, jobs: Stroke[]) {
  sweep!.from ||= now + LOADED;
  if (now < sweep!.from) return;
  const was = sweep!.t, t = Math.min(1, (now - sweep!.from) / SWEEP_MS), [a, b] = BANDS.lines;
  BANDS.lines.forEach((l, i) => {
    const [from, to] = TURNS[i], u0 = smooth(was, from, to), u1 = smooth(t, from, to), start = l.slice(0, 2), end = l.slice(2);
    if (was < from && t >= from) guard(pair[i].mm);
    if (u1 > u0) jobs.push([...between(start, end, u0), ...between(start, end, u1), pair[i].mm, BANDS.radius]);
    if (u1 === 1 && u0 < 1) tag(i);
  });
  place(...(t <= TURNS[0][1] ? between(a.slice(0, 2), a.slice(2), smooth(t, ...TURNS[0] as [number, number]))
    : t <= TURNS[1][0] ? between(a.slice(2), b.slice(0, 2), smooth(t, TURNS[0][1], TURNS[1][0]))
    : t <= TURNS[1][1] ? between(b.slice(0, 2), b.slice(2), smooth(t, ...TURNS[1] as [number, number])) : between(b.slice(2), REST_AT, smooth(t, TURNS[1][1], 1))));
  sweep!.t = t;
  if (t === 1) { sweep = null; told(sideBySide()); }
}
const sideBySide = () => (pair[0].name.startsWith('지난번') ? '지난번과 이번 길이예요. 쓸어 보세요.' : `${josa(pair[0].name, ['과', '와'])} ${pair[1].name} 자리예요. 쓸어 보세요.`);
let tidy = false;
const clean = () => { tidy = false; guard(mm); for (const t of tags) t.hidden = true; };
/** 저절로 쓰는 것을 그친다. 손을 댔을 때는 깎은 그림을 먼저 보이고 빗과 이름표는 다음 화면에서 고친다 */
function halt(later = false) { sweep = null; if (later) tidy = true; else clean(); }
function open() {
  pair = bands(mm, lastMm);
  if (still.matches) { dog.beside(pair.map((p) => p.mm)); [0, 1].forEach(tag); place(...REST_AT); told(sideBySide()); dirty = true; } else { guard(pair[0].mm); place(BANDS.lines[0][0], BANDS.lines[0][1]); sweep = { from: 0, t: -1 }; }
  wake();
}

const where = (e: PointerEvent): [number, number] => { const r = box.getBoundingClientRect(); return [(e.clientX - r.left) / k, (e.clientY - r.top) / k - (e.pointerType === 'touch' ? 16 : 0)]; };
let finger: number | null = null; // 먼저 댄 손가락 하나만 따라간다
box.addEventListener('pointerdown', (e) => {
  if (e.button || (finger !== null && finger !== e.pointerId)) return;
  e.preventDefault(); finger = e.pointerId;
  halt(true); tally = { cut: 0, touched: 0, full: 0 }; regrowing = 0;
  const [x, y] = where(e); last = [x, y]; quiet = performance.now() + 90; queue.push([x, y, x, y, mm, RADIUS]); cutNow();
  try { box.setPointerCapture(e.pointerId); } catch { /* 이미 떼었다 */ }
});
box.addEventListener('pointermove', (e) => {
  if (!last) { if (e.pointerType === 'mouse' && !sweep) place(...where(e)); return; }
  if (e.pointerId !== finger) return;
  const [x, y] = where(e); queue.push([last[0], last[1], x, y, mm, RADIUS]); last = [x, y]; wake();
});
function lift() { if (last) { if (queue.length) cutNow(); talk = false; tell(true); } last = finger = null; hush(); }
for (const type of ['pointerup', 'pointercancel', 'lostpointercapture'] as const) box.addEventListener(type, (e) => { if (e.pointerId === finger) lift(); });
function reset() { falls = []; for (const el of bits) for (const a of el.getAnimations()) a.cancel(); }
$('#regrow').addEventListener('click', () => { halt(); regrowing = still.matches ? 1 : 26; reset(); invite(); wake(); });
const PARTS: Record<Part, [string, string]> = { body: ['몸통에', '몸통은'], legs: ['다리에', '다리는'], head: ['얼굴과 귀에', '얼굴과 귀는'], tail: ['꼬리에', '꼬리는'] };
$$('[data-part]').forEach((b) => b.addEventListener('click', () => {
  halt(); regrowing = 0;
  const part = b.dataset.part as Part, cut = dog.part(part, mm); dirty = true; wake();
  told(!cut ? `${PARTS[part][1]} ${dog.grown(part) ? '그림의 털이 더 짧아 그대로예요' : '이미 더 짧아요'}.` : mm === null ? `${PARTS[part][1]} <b>가위컷 모양</b>이에요.` : `${PARTS[part][0]} <b>${about(mm)}</b> 남았어요.`);
}));
$$('[data-mm]').forEach((b) => b.addEventListener('click', () => { // AI가 말한 문장 그대로: 길이, 이름, 부위
  halt(); regrowing = 0; reset();
  choose(Number(b.dataset.mm), b.dataset.style || style.key); picked(true); dog.regrow(1);
  const parts = b.dataset.parts!.split(' ') as Part[], left = parts.filter((p) => !dog.part(p, mm)); dirty = true; wake();
  told(left.length ? `몸통 <b>${about(mm)}</b>. ${left.map((p) => PARTS[p][1].slice(0, -1)).join(', ')}털 그림은 더 짧아요.` : `${parts.map((p) => PARTS[p][0]).join(' ')} <b>${about(mm)}</b> 남았어요.`);
  box.scrollIntoView({ block: 'center', behavior: still.matches ? 'auto' : 'smooth' });
}));
/* 그래픽 장치가 그림을 거둬 갈 때(오래 둔 탭, 메모리 부족). 돌려받으면 깎은 자리까지 다시 그리고, 2초 안에 돌려받지 못하면 다른 방법으로 처음부터 그린다 */
let lostAt = 0;
furEl.addEventListener('webglcontextlost', (e) => { e.preventDefault(); lostAt = window.setTimeout(redraw, 2000); });
function redraw() {
  const c = furEl.cloneNode(true) as HTMLCanvasElement; furEl.replaceWith(c); furEl = c;
  halt(); dog = new Dog(c, { force2d: true }); dog.paint(coat); level = 1; $('#plain').hidden = false; fit();
  told('그림이 멈춰 처음부터 다시 그렸어요. 다시 쓸어 보세요.');
}
furEl.addEventListener('webglcontextrestored', () => { clearTimeout(lostAt); if (dog.mode === '2d') return; const gl = furEl.getContext('webgl2'); if (gl) dog.setup(gl); dirty = true; wake(); });

/* ---------- 털색, 진동, 소리 ---------- */
function setCoat(to: Coat) {
  coat = to; dog.paint(to); dirty = true; wake();
  $$<HTMLInputElement>('[name=coat]').forEach((r) => { r.checked = r.value === to; });
  $$('#steps svg').forEach((svg, i) => { svg.innerHTML = step(LENGTHS[i].mm, i + 2, COATS[to].side); });
}
$$<HTMLInputElement>('[name=coat]').forEach((r) => r.addEventListener('change', () => { setCoat(r.value as Coat); store.set('coat', r.value); picked(); }));

let shook = 0, audio: AudioContext | null = null, hum: GainNode | null = null, snip = 0;
function buzz() {
  const now = performance.now();
  if (now - shook > 90 && 'vibrate' in navigator && navigator.userActivation?.hasBeenActive) { shook = now; navigator.vibrate(7); }
  if (!audio || !hum) return;
  if (mm !== null) { hum.gain.setTargetAtTime(0.05, audio.currentTime, 0.02); return; }
  if (now - snip < 230) return; // 가위는 사각사각
  snip = now;
  const tone = audio.createOscillator(), g = audio.createGain();
  tone.type = 'triangle'; tone.frequency.setValueAtTime(3200, audio.currentTime); tone.frequency.exponentialRampToValueAtTime(1500, audio.currentTime + 0.06);
  g.gain.setValueAtTime(0.05, audio.currentTime); g.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + 0.08);
  tone.connect(g).connect(audio.destination); tone.start(); tone.stop(audio.currentTime + 0.09);
}
function hush() { if (audio && hum) hum.gain.setTargetAtTime(0, audio.currentTime, 0.04); }
$('#sound').addEventListener('click', async (e) => {
  const on = !audio;
  if (audio) { await audio.close(); audio = hum = null; } else try {
    audio = new AudioContext(); hum = audio.createGain(); hum.gain.value = 0;
    const low = audio.createBiquadFilter(); low.frequency.value = 900; hum.connect(low).connect(audio.destination);
    for (const f of [118, 121, 236]) { const o = audio.createOscillator(); o.type = 'sawtooth'; o.frequency.value = f; o.connect(hum); o.start(); }
  } catch { audio = hum = null; return told('이 브라우저에서는 소리를 낼 수 없어요. 쓸어 깎는 것은 그대로 돼요.'); }
  const b = e.currentTarget as HTMLElement ?? $('#sound'); b.textContent = on ? '소리 끄기' : '소리 켜기'; b.setAttribute('aria-pressed', String(on));
});

/* ---------- 미용사에게 보여 줄 화면 ---------- */
$$<HTMLInputElement>('[name=rest]').forEach((r) => r.addEventListener('change', () => { rest = r.value as Rest; picked(); }));
function showCard() {
  const c = card(mm, rest), real = !broken(screenFit), tones = COATS[coat].side;
  // 그림의 단위를 화면 폭에 맞춘다. 맞춘 화면이면 남길 털이 실제 크기가 된다
  const width = Math.min(480, innerWidth) - 44, h = mm === null ? 0 : real && screenFit ? mm * screenFit.pxPerMm * 346 / width : mm * 6.2;
  const pic = mm === null ? '' : `<div class="pic">${keepFigure(h, about(mm), { tones }).svg}<p>${real ? '맞춘 화면에서 남길 털을 실제 크기로 그렸어요.' : '예시 그림이에요. 실제 크기가 아니에요.'}</p></div>`;
  $('#card').innerHTML = `<dl><dt>${c.body.label}</dt><dd class="${c.body.big ? 'big' : 'shape'}">${c.body.say}</dd><dt>${c.rest.label}</dt><dd>${c.rest.say}</dd></dl><p class="last">${c.last}</p>${pic}`;
  pressed();
}
const sentence = () => { const c = card(mm, rest); return `${c.body.label}: ${c.body.say}\n${c.rest.label}: ${c.rest.say}\n${c.last}`; };
async function picture() {
  const c = card(mm, rest), W = 1080, s = 2.4, top = 900, fig = mm === null ? null : keepFigure(mm * 6.2, about(mm), { labels: false, tones: COATS[coat].side }), H = fig ? Math.round(top + fig.height * s + 130) : 1000, canvas = document.createElement('canvas'), g = canvas.getContext('2d')!;
  canvas.width = W; canvas.height = H;
  const css = getComputedStyle(root), display = css.getPropertyValue('--display'), body = css.getPropertyValue('--body');
  // 글꼴을 받지 못했거나 3초 넘게 걸리면 기기의 글꼴로 만든다
  await Promise.race([Promise.all([document.fonts.load(`40px ${display}`, '약6'), document.fonts.load(`700 40px ${body}`, '길이')]).catch(() => {}), new Promise((ok) => setTimeout(ok, 3000))]);
  g.fillStyle = colorOf(mm); g.fillRect(0, 0, W, H); g.fillStyle = '#fff';
  const write = (text: string, y: number, font: string, x = 70) => { g.font = font; g.fillText(text, x, y); };
  write(c.body.label, 130, `400 48px ${body}`); write(c.body.say, c.body.big ? 350 : 230, `${c.body.big ? 230 : 92}px ${display}`);
  write(c.rest.label, 480, `400 48px ${body}`); write(c.rest.say, 580, `88px ${display}`);
  const [a, b] = c.last.split(' 것 같으면 '); write(`${a} 것 같으면`, 730, `700 56px ${body}`); write(b, 810, `700 56px ${body}`);
  if (fig && mm !== null) {
    const img = new Image();
    img.src = `data:image/svg+xml,${encodeURIComponent(fig.svg)}`; await img.decode();
    g.fillStyle = '#fff'; g.fillRect(0, top, W, H - top); g.drawImage(img, 70, top + 24, fig.width * s, fig.height * s);
    g.fillStyle = '#17302e';
    write('깎을 털', top + 24 + fig.mid * s, `700 40px ${body}`, 70 + 214 * s); write('길어서 줄여 그림', top + 74 + fig.mid * s, `400 34px ${body}`, 70 + 214 * s);
    write(`${about(mm)} 남기기`, top + 40 + (fig.top + mm * 3.1) * s, `700 40px ${body}`, 70 + 234 * s);
    write('예시 그림이에요. 실제 크기가 아니에요.', H - 36, `400 34px ${body}`);
  } else write('이만큼 남겨요', H - 60, `44px ${display}`);
  return new Promise<Blob>((ok, no) => canvas.toBlob((blob) => (blob ? ok(blob) : no(new Error('그림을 만들지 못함'))), 'image/png'));
}
const sent = (text: string) => { $('#sent').textContent = text; };
const fileName = () => `미용-${plain(mm)}.png`;
const made = $<HTMLImageElement>('#made');
function putAway() { if (made.src) URL.revokeObjectURL(made.src); made.removeAttribute('src'); made.hidden = true; }
$('#save').addEventListener('click', async () => {
  sent('그림을 만들고 있어요.');
  try {
    const url = URL.createObjectURL(await picture()), a = document.createElement('a');
    putAway(); made.src = url; made.hidden = false;
    a.href = url; a.download = fileName(); a.click(); // 앱 안의 브라우저에서는 내려받기가 조용히 막히기도 한다. 그래서 그림을 화면에 남긴다
    sent('그림을 만들었어요. 저장되지 않으면 그림을 길게 눌러 저장하세요.');
  } catch { sent('그림을 만들지 못했어요. 화면을 그대로 찍어 주세요.'); }
});
$('#share').addEventListener('click', async () => {
  address();
  const text = `${sentence()}\n${new URL(here(), location.href).href}`; // 주소를 열어도 같은 화면이 나온다. 주소 칸을 바꾸지 못했어도 고른 것을 담는다
  try {
    if (navigator.share) {
      const file = await picture().then((b) => new File([b], fileName(), { type: 'image/png' }), () => null);
      await navigator.share(file && navigator.canShare?.({ files: [file] }) ? { files: [file], text } : { text });
      return sent('');
    }
  } catch (e) { if ((e as Error).name === 'AbortError') return; }
  try { await navigator.clipboard.writeText(text); sent('공유 창을 열 수 없어 보여 줄 말을 복사했어요. 붙여 넣어 보내세요.'); } catch {
    const box = $<HTMLTextAreaElement>('#copy'); box.value = text; box.hidden = false; box.focus(); box.select();
    sent('이 브라우저에서는 공유와 복사를 할 수 없어요. 아래 글을 길게 눌러 복사하세요.');
  }
});

/* ---------- 미용이 끝난 뒤 적어 두기 ---------- */
const note = (): Last | null => readLast(store.get('last'));
/** 적은 것이 지금 카드의 길이일 때만 눌린 것으로 보인다 */
function pressed() { const was = note(); $$('[data-feel]').forEach((b) => b.setAttribute('aria-pressed', String(was?.mm === mm && was.feel === b.dataset.feel))); }
/** of: 어땠는지 적을 미용의 길이 */
function feel(f: Feel, of: Mm) {
  const ok = store.set('last', JSON.stringify({ mm: of, feel: f }));
  shared = false; pressed();
  return ok ? '적어 뒀어요. 다음에 열면 이 기록으로 길이를 골라 놓을게요.' : '이 브라우저에서는 저장할 수 없어요. 사진으로 남겨 두세요.';
}
$$('.feel [data-feel]').forEach((b) => b.addEventListener('click', () => { $('#noted').textContent = feel(b.dataset.feel as Feel, mm); }));
$('#open').addEventListener('click', () => { const was = note(); if (!was || was.feel || was.mm !== mm) store.set('last', JSON.stringify({ mm })); });
let shared = false; // 보여 줄 화면 주소로 바로 들어왔다. 받은 카드일 수 있으므로 이 기기의 기록을 끼워 넣지 않는다
/** 처음 상태로 열었을 때: 지난번 말과 함께 다음 길이를 골라 둔다. 아직 어땠는지 적지 않았으면 묻는다 */
function remember() {
  const was = note(), el = $('#last');
  if (!was) return;
  el.classList.toggle('asking', !was.feel);
  const p = document.createElement('p'); el.replaceChildren(p); el.hidden = false; $('#say').hidden = true;
  if (was.feel) { const to = next({ mm: was.mm, feel: was.feel }); lastMm = was.mm; choose(to.mm); p.textContent = to.say; return; }
  choose(was.mm);
  p.textContent = `지난번에 ${plain(was.mm)}로 보여 줬어요. 미용은 어땠나요?`.replace('컷로', '컷으로');
  for (const [key, text] of [['short', '짧았어요'], ['right', '딱 좋았어요'], ['long', '길었어요']] as const) {
    const b = document.createElement('button'); b.type = 'button'; b.textContent = text; el.append(b);
    b.addEventListener('click', () => { feel(key, was.mm); remember(); if (chosen) address(); halt(); invite(); $('#style').focus({ preventScroll: true }); });
  }
}

/** 길이를 이미 고른 채로 왔을 때: 고른 길이는 두고, 지난번 말과 바꾸는 단추만 보인다 */
function remind() {
  const was = note(), el = $('#last');
  if (!was?.feel || shared) return;
  const last = { mm: was.mm, feel: was.feel }, to = next(last), p = document.createElement('p');
  p.textContent = to.mm === mm ? to.say : noted(last); lastMm = was.mm;
  el.classList.remove('asking'); el.replaceChildren(p); el.hidden = false; $('#say').hidden = true;
  if (to.mm === mm) return;
  const b = document.createElement('button'); b.type = 'button'; b.textContent = `${plain(to.mm)}로 바꾸기`.replace('컷로', '컷으로'); el.append(b);
  b.addEventListener('click', () => { halt(); choose(to.mm); picked(); invite(); $('#steps input:checked').focus({ preventScroll: true }); });
}

/* ---------- 실제 크기 ---------- */
const slide = $<HTMLInputElement>('#slide'), gaugeBox = $('#gauge');
const size = () => (way === 'card' ? CARD_MM : RULER_MM);
let ratio = 0, ratioDpr = 0; // 지금 선이 뜻하는 1mm의 픽셀. 화면 높이가 바뀌어도, 카드와 자를 바꿔도 이어진다
function gauge() { const w = Number(slide.value); $('#shape').style.width = `${w}px`; $('#grip').style.left = `${8 + w}px`; }
function moved() { ratio = Number(slide.value) / size(); gauge(); }
function useWay(to: typeof way) {
  way = to;
  $$('[data-way]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.way === way)));
  $('#shape').className = way;
  $('#how').textContent = way === 'card' ? '신용카드나 교통카드를 세워서 화면에 대고, 왼쪽 선에 카드 왼쪽 끝을 맞춘 뒤 오른쪽 선을 카드 오른쪽 끝까지 옮기세요.' : '자의 0을 왼쪽 선에 대고, 오른쪽 선을 50mm(5cm) 눈금까지 옮기세요.';
  $('#shape-text').textContent = way === 'card' ? '카드를 여기에 세워서 대세요' : '0에서 50mm까지';
  const max = gaugeBox.clientWidth - 12;
  if (!ratio || ratioDpr !== devicePixelRatio) { ratio = Math.min(5.6, (max - 20) / size()); ratioDpr = devicePixelRatio; }
  slide.min = String(size() * 3); slide.max = String(Math.min(max, size() * 9));
  slide.value = String(ratio * size()); gauge();
}
$$('[data-way]').forEach((b) => b.addEventListener('click', () => useWay(b.dataset.way as typeof way)));
slide.addEventListener('input', moved);
const nudge = (d: number) => { slide.value = String(Number(slide.value) + d); moved(); };
$('#less').addEventListener('click', () => nudge(-0.5)); $('#wide').addEventListener('click', () => nudge(0.5));
let grab: { id: number; off: number } | null = null;
gaugeBox.addEventListener('pointerdown', (e) => { if (grab) return; gaugeBox.setPointerCapture(e.pointerId); grab = { id: e.pointerId, off: e.clientX - Number(slide.value) }; });
gaugeBox.addEventListener('pointermove', (e) => { if (grab?.id === e.pointerId) { slide.value = String(e.clientX - grab.off); moved(); } });
for (const t of ['pointerup', 'pointercancel'] as const) gaugeBox.addEventListener(t, (e) => { if (grab?.id === e.pointerId) grab = null; });
/** 손가락으로 화면을 확대한 상태. 이때는 1mm의 픽셀을 잴 수 없다 */
const magnified = () => Math.abs((visualViewport?.scale ?? 1) - 1) > 0.01;
$('#done').addEventListener('click', () => { if (magnified()) return showReal(); screenFit = save(Number(slide.value) / size()); showReal(); $('#real-title').focus(); scrollTo(0, 0); });
$('#again').addEventListener('click', () => { screenFit = null; clear(); showReal(); });
const WHY = {
  none: '기기마다 화면 크기가 달라서, 맞추기 전 그림은 실제 크기가 아니에요.', '': '몸통에 남는 털을 곧게 세운 길이예요.',
  zoom: '브라우저의 배율이 맞출 때와 달라서 지금은 실제 크기가 아니에요. 배율을 되돌리거나, 이 배율에서 선을 새로 맞추세요.', turn: '화면이 돌아가서 지금은 실제 크기가 아니에요. 원래대로 돌리거나 다시 맞춰 주세요.',
};
const PINCHED = '화면을 확대해서 지금은 실제 크기가 아니에요. 두 손가락을 오므려 확대를 풀어 주세요. 확대한 채로는 맞출 수 없어요.';
function showReal() {
  const why = broken(screenFit), out = $('#real-say'), big = magnified();
  $('#real-title').textContent = why ? '화면을 실물에 맞추기' : '실제 크기';
  $('#fit').hidden = !why; $('#life').hidden = Boolean(why);
  out.classList.toggle('off', big || why === 'zoom' || why === 'turn');
  out.textContent = big ? PINCHED : WHY[why] + (screenFit && !load() ? ' 이 브라우저에서는 맞춘 값을 저장할 수 없어, 다시 열면 또 맞춰야 해요.' : '');
  $<HTMLButtonElement>('#done').disabled = big;
  if (why || !screenFit) { useWay(way); return; }
  const p = screenFit.pxPerMm, list = LENGTHS.flatMap((l) => (l.mm === null ? [] : [l.mm])), each = Math.min(86, (Math.min(480, innerWidth) - 20) / 4), H = 13 * p + 40, W = each * 4;
  $('#life-fur').innerHTML = `<svg width="${W}" height="${H + 8}" viewBox="0 0 ${W} ${H + 8}" role="img" aria-label="3, 6, 9, 13mm 털을 실제 크기로 나란히 세운 그림">${list.map((n, i) => hairs(i * each + 4, (i + 1) * each - 10, H, n * p, { seed: i + 3, tones: COATS[coat].side }) + `<text x="${i * each + 4}" y="${H - n * p - 9}">${n}mm</text>`).join('')}${skin(0, W, H)}</svg>`;
}
const recheck = () => { if (!$('#real').hidden) showReal(); if (!$('#show').hidden) showCard(); };
visualViewport?.addEventListener('resize', recheck); addEventListener('resize', () => { fit(); recheck(); });

/* ---------- 화면 옮기기 ---------- */
const VIEWS = ['ask', 'show', 'real'];
let now = '', opened = false;
function route(from?: Event) {
  const name = location.hash.slice(1), view = VIEWS.includes(name) ? name : name === 'main' && now ? now : 'cut', was = now;
  for (const id of ['cut', ...VIEWS]) $(`#${id}`).hidden = id !== view;
  now = view;
  if (view === 'ask') $('#ask-now').textContent = about(mm);
  if (view === 'show') { showCard(); sent(''); putAway(); $('#copy').hidden = true; $('#noted').textContent = ''; }
  if (view === 'ask' || view === 'show' || chosen) address();
  if (view === 'real') showReal();
  if (view === 'cut') { if (was === 'ask' || was === 'show') remind(); fit(); if (!opened) { opened = true; open(); } }
  if (!from || view === was) return;
  if (view !== 'cut') { scrollTo(0, 0); $(`#${view} h2`).focus({ preventScroll: true }); return; }
  const spot = name && document.getElementById(name);
  if (spot) { spot.scrollIntoView(); spot.focus({ preventScroll: true }); } else if (was === 'real') $('#cut a[href="#real"]').focus(); // 누른 자리로 돌아온다
  else { scrollTo(0, 0); ($('#steps input:checked') ?? $('#steps input')).focus({ preventScroll: true }); }
}
addEventListener('hashchange', route);
/* 주소에 고른 것이 붙어 있으면 "/#same" 같은 메뉴가 화면을 새로 부르므로 여기서 옮긴다. 본문으로 바로 가기는 보던 화면의 처음으로 간다 */
document.addEventListener('click', (e) => {
  const a = (e.target as Element).closest<HTMLAnchorElement>('a[href]');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || a.origin !== location.origin || a.pathname !== location.pathname || a.search) return;
  if (a.hash === '#main') { e.preventDefault(); (now === 'cut' ? $('#main') : $(`#${now} h2`)).focus(); return; }
  if (!location.search || !a.hash || a.getAttribute('href')!.startsWith('#')) return; // 서비스 이름은 고른 것이 없는 처음 상태로 새로 연다
  e.preventDefault();
  if (a.hash === location.hash) document.getElementById(a.hash.slice(1))?.scrollIntoView(); else location.hash = a.hash;
});
/* 뒤로 왔을 때 브라우저가 고르는 칸을 스크립트보다 늦게 되살리기도 한다. 고른 것을 다시 적는다 */
addEventListener('pageshow', () => { lift(); show(); recheck(); });

/* ---------- 시작 ---------- */
const asked = readChosen(location.search, styles.map((s) => s.key)), saved = store.get('coat');
$('#odd').textContent = unreadLine(unread(location.search, styles.map((s) => s.key))); $('#odd').hidden = !$('#odd').textContent;
rest = asked.rest ?? rest; chosen = Object.keys(asked).length > 0;
if (asked.coat || (saved && Object.hasOwn(COATS, saved))) setCoat(asked.coat ?? saved as Coat);
choose(asked.mm === undefined ? mm : asked.mm, asked.style);
shared = location.hash === '#show';
if (asked.mm !== undefined) remind(); else if (!asked.style) remember(); // 주소에 길이가 있으면 주소가 먼저다
level = slow(); if (LEVELS[level].kept < 1) dog.thin(LEVELS[level].kept);
route();
root.dataset.ready = '1';
