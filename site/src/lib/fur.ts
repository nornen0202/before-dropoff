// 개와 털. 그림 파일 없이 털 가닥을 계산해 그린다. 가닥마다 뿌리 자리, 방향, 길이가 따로 있어
// 빗이 지난 가닥만 짧아지고 옆 가닥은 긴 채로 남는다. 화면(WebGL2, 2D)과 공유 그림(SVG)이 같은 가닥을 쓴다.
export type Part = 'body' | 'legs' | 'head' | 'tail';
export type Mm = number | null;
type Rgb = [number, number, number];
type Disc = [x: number, y: number, rx: number, ry: number, rot: number, color: Rgb];
interface Blob { part: Part; x: number; y: number; rx: number; ry: number; rot: number; flow: [number, number]; long: number; tone: number; radial?: boolean }
interface Hair { part: Part; x: number; y: number; a: number; long: number; fore: number; bend: number; phase: number; w: number; shade: number; edge: number; rank: number; mx: number; my: number }

/** 털색. root, mid, tip은 긴 털의 뿌리에서 끝까지, short는 짧게 깎은 자리. side는 옆모습 그림의 가닥 색 */
export const COATS = {
  brown: { name: '갈색', root: [.5, .27, .12], mid: [.84, .56, .29], tip: [.98, .8, .55], short: [.76, .5, .27], side: ['#a96d38', '#c68849', '#dba566', '#efc793', '#d3965a'] },
  white: { name: '흰색', root: [.6, .55, .52], mid: [.93, .91, .89], tip: [1, 1, 1], short: [.8, .75, .72], side: ['#a59c95', '#bdb4ad', '#cfc8c2', '#ded9d4', '#b3aaa3'] },
  black: { name: '검정', root: [.04, .04, .05], mid: [.17, .17, .2], tip: [.42, .42, .47], short: [.36, .33, .34], side: ['#17171a', '#26262b', '#3a3a40', '#505058', '#2f2f35'] },
  gray: { name: '회색', root: [.25, .26, .29], mid: [.56, .58, .61], tip: [.86, .88, .9], short: [.46, .46, .48], side: ['#55585d', '#6d7177', '#868a90', '#a3a7ac', '#777b81'] },
} satisfies Record<string, { name: string; root: Rgb; mid: Rgb; tip: Rgb; short: Rgb; side: string[] }>;
export type Coat = keyof typeof COATS;

export const WORLD = { w: 360, h: 300 };
export const UNIT_PER_MM = 1.45;          // 그림에서 1mm. 길이끼리의 비율은 지키고 개의 크기와는 맞지 않는다.
/** 처음 저절로 쓸 때의 두 자리(앞쪽, 뒤쪽)와 이름표 자리. 사이의 안 깎은 털이 비교가 된다 */
export const BANDS = { radius: 34, lines: [[214, 154, 165, 152], [103, 152, 52, 156]], tags: [[182, 210], [84, 210]] } as const;
const SCISSOR: Record<Part, number> = { body: 18, legs: 14, head: 17, tail: 20 }; // 가위컷: 숫자 없이 둥글게 다듬은 모양

let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
const gauss = () => (rnd() + rnd() + rnd() - 1.5) / 1.5;

// 몸을 이루는 덩어리. 뒤에 있는 것부터 그린다. flow: 털이 눕는 방향, long: 다 자란 길이, tone: 밝기
const BLOBS: Blob[] = [
  { part: 'tail', x: 60, y: 128, rx: 17, ry: 27, rot: -0.5, flow: [-0.5, -0.7], long: 30, tone: 0.98 },
  { part: 'legs', x: 126, y: 232, rx: 14, ry: 36, rot: 0.05, flow: [-0.1, 1], long: 17, tone: 0.72 },
  { part: 'legs', x: 222, y: 234, rx: 14, ry: 35, rot: 0, flow: [0, 1], long: 17, tone: 0.72 },
  { part: 'body', x: 146, y: 172, rx: 84, ry: 50, rot: 0.03, flow: [-0.75, 0.62], long: 33, tone: 1 },
  { part: 'legs', x: 96, y: 226, rx: 18, ry: 42, rot: 0.08, flow: [-0.12, 1], long: 19, tone: 0.97 },
  { part: 'legs', x: 194, y: 230, rx: 17, ry: 40, rot: 0, flow: [-0.05, 1], long: 19, tone: 0.97 },
  { part: 'body', x: 206, y: 164, rx: 40, ry: 48, rot: -0.2, flow: [-0.35, 0.94], long: 32, tone: 1.02 },
  { part: 'head', x: 246, y: 100, rx: 54, ry: 48, rot: 0, radial: true, flow: [0, 0.35], long: 27, tone: 1.04 },
  { part: 'head', x: 196, y: 104, rx: 15, ry: 35, rot: 0.28, flow: [-0.35, 1], long: 25, tone: 0.86 },
  { part: 'head', x: 297, y: 104, rx: 15, ry: 35, rot: -0.28, flow: [0.35, 1], long: 25, tone: 0.86 },
  { part: 'head', x: 246, y: 122, rx: 23, ry: 15, rot: 0, radial: true, flow: [0, 0.8], long: 11, tone: 1.14 },
];
const FACE: Disc[] = [ // x, y, rx, ry, 회전, 색
  [229, 101, 7.6, 8.2, 0, [0.42, 0.26, 0.16]], [263, 101, 7.6, 8.2, 0, [0.42, 0.26, 0.16]], // 검은 개에서도 눈이 보이게 둔 테
  [229, 101, 6.2, 6.8, 0, [0.1, 0.06, 0.05]], [263, 101, 6.2, 6.8, 0, [0.1, 0.06, 0.05]],
  [226.8, 98.2, 2.1, 2.2, 0, [1, 1, 1]], [260.8, 98.2, 2.1, 2.2, 0, [1, 1, 1]],
  [246, 128.5, 4.6, 5.4, 0, [0.86, 0.42, 0.42]],
  [246, 120, 0.8, 4.4, 0, [0.2, 0.12, 0.1]],
  [242, 125.2, 5, 0.95, -0.42, [0.2, 0.12, 0.1]], [250, 125.2, 5, 0.95, 0.42, [0.2, 0.12, 0.1]],
  [246, 114, 8.4, 6.1, 0, [0.36, 0.3, 0.29]], [246, 114.2, 7.5, 5.3, 0, [0.1, 0.07, 0.07]], [243.8, 111.9, 2.4, 1.2, -0.2, [0.62, 0.55, 0.53]],
];

function grow(density: number) {
  seed = 7;
  const out: Hair[] = [], starts: number[] = [];
  const lock = (b: Blob, x: number, y: number, nx: number, ny: number, edge: number, opts: { turn?: number; long?: number; order?: number } = {}) => {
    const against = b.radial ? 0 : Math.max(0, -(nx * b.flow[0] + ny * b.flow[1]));
    const w = (0.28 + 0.9 * edge * edge) * (1 - against * (b.part === 'body' ? 0.25 : 0.95)); // 가장자리일수록 바깥으로 선다
    const f = b.radial ? [nx * 0.9 + b.flow[0], ny * 0.9 + b.flow[1]] : b.flow;
    const dx = f[0] * (1 - 0.6 * edge * edge * (1 - against)) + nx * w, dy = f[1] * (1 - 0.6 * edge * edge * (1 - against)) + ny * w;
    const angle = Math.atan2(dy, dx) + gauss() * 0.34 + (opts.turn || 0);
    const light = 0.93 - 0.2 * ny - 0.07 * nx + gauss() * 0.075;
    const bend = gauss() * 0.42, phase = rnd() * 6.28;
    const fore = (0.62 + 0.38 * edge) * (0.88 + rnd() * 0.24);
    const hairs: Hair[] = [];
    const c = Math.cos(angle), s = Math.sin(angle);
    for (let k = 0; k < 7; k++) {
      const across = (k - 3) * 0.95 + gauss() * 0.5, along = gauss() * 2.6;
      hairs.push({
        part: b.part, x: x - s * across + c * along, y: y + c * across + s * along,
        a: angle - across * 0.055 + gauss() * 0.05, long: (opts.long || b.long) * fore * (0.92 + rnd() * 0.12), fore,
        bend: bend + gauss() * 0.06, phase, w: 1.05 + rnd() * 0.55, shade: b.tone * light * (0.95 + rnd() * 0.1), edge, rank: (k * 3) % 7, mx: 0, my: 0,
      });
    }
    return { order: opts.order ?? (b.radial ? Math.hypot(nx, ny) * edge * 100 : (x - b.x) * b.flow[0] + (y - b.y) * b.flow[1]), hairs };
  };
  for (const b of BLOBS) {
    starts.push(out.length);
    const locks: ReturnType<typeof lock>[] = [], n = Math.round(Math.PI * b.rx * b.ry * density / 7);
    const cr = Math.cos(b.rot), sr = Math.sin(b.rot);
    for (let i = 0; i < n * 1.16; i++) {
      const r = i < n ? Math.sqrt((i + 0.5) / n) : 0.97 + rnd() * 0.05, th = i * 2.39996 + rnd() * 0.5;
      const u = Math.cos(th) * r * b.rx, v = Math.sin(th) * r * b.ry;
      let nx = u / (b.rx * b.rx), ny = v / (b.ry * b.ry);
      const m = Math.hypot(nx, ny) || 1; nx /= m; ny /= m;
      const x = b.x + u * cr - v * sr, y = b.y + u * sr + v * cr;
      const NX = nx * cr - ny * sr, NY = nx * sr + ny * cr;
      if (b.part === 'head' && b.rx > 50 && Math.hypot((x - 246) / 26, (y - 108) / 15) < 1) continue; // 눈 자리는 짧은 털
      if (y > 268) continue;
      locks.push(lock(b, x, y, NX, NY, r));
    }
    locks.sort((p, q) => q.order - p.order);
    for (const l of locks) out.push(...l.hairs);
    if (b.part === 'head' && b.rx > 50) { // 눈 둘레의 짧은 털
      for (let i = 0; i < 150; i++) {
        const x = 246 + (rnd() * 2 - 1) * 28, y = 108 + (rnd() * 2 - 1) * 16;
        out.push(...lock(b, x, y, (x - 246) / 28, 0.3, 0.3, { long: 9 }).hairs);
      }
    }
  }
  const face = out.length; // 여기까지 그린 뒤 눈코입을 그리고, 그 위에 앞머리를 덮는다
  const head = BLOBS[7], fringe: ReturnType<typeof lock>[] = [];
  for (let i = 0; i < 60; i++) {
    const side = i % 2 ? 1 : -1, x = 246 + side * (1 + rnd() * 36), y = 58 + rnd() * 27 + Math.abs(x - 246) * 0.12;
    const eye = Math.abs(Math.abs(x - 246) - 17) < 11;       // 눈 위 앞머리는 짧게 두어 두 눈이 다 보이게 한다
    fringe.push(lock(head, x, eye ? Math.min(y, 80) : y, side * 0.5, 0.45, 0.55, { long: eye ? 13 : 18, order: y }));
  }
  fringe.sort((p, q) => q.order - p.order);
  for (const l of fringe) out.push(...l.hairs);
  return { hairs: out, face, starts };
}

const VS = `#version 300 es
in vec2 v; in vec4 A; in vec4 B; in float cur; uniform vec2 world; uniform vec3 root,mid,tip,shorn; out vec3 col;
void main(){
  float s=v.x*cur,u=s/A.w; vec2 d=vec2(cos(A.z),sin(A.z)),n=vec2(-d.y,d.x);
  vec2 p=A.xy+d*s+n*(B.x*s*u)+vec2(0.,.2*s*u)+n*sin(u*5.5+B.y)*u*2.4;
  vec2 q=normalize(d+n*(2.*B.x*u+cos(u*5.5+B.y)*u*13./A.w)+vec2(0.,.4*u));
  float trim=1.-cur/A.w, cropped=smoothstep(.62,.86,trim);
  float w=B.z*(1.-.78*u*u)*(v.x>.99?.62:1.)*(1.+.45*cropped); // 짧은 털은 굵게 그려 바탕이 비치지 않게 한다
  p+=vec2(-q.y,q.x)*v.y*w;
  float k=.5*v.x+.5*u;
  vec3 c=k<.45?mix(root,mid,k/.45):mix(mid,tip,(k-.45)/.55);
  c=mix(c,shorn*(.9+.2*v.x),cropped*.94); // 깎은 자리는 결 없이 고른 색
  col=c*B.w; gl_Position=vec4(p.x/world.x*2.-1.,1.-p.y/world.y*2.,0.,1.);
}`;
const FS = `#version 300 es
precision mediump float; in vec3 col; out vec4 o; void main(){o=vec4(min(col,vec3(1.)),1.);}`;
const VD = `#version 300 es
precision mediump float; in vec2 v; uniform vec4 E; uniform float R; uniform vec2 world; out vec2 q;
void main(){ q=v*1.2; vec2 l=q*E.zw; float c=cos(R),s=sin(R); vec2 p=E.xy+vec2(l.x*c-l.y*s,l.x*s+l.y*c);
  gl_Position=vec4(p.x/world.x*2.-1.,1.-p.y/world.y*2.,0.,1.);}`;
const FD = `#version 300 es
precision mediump float; in vec2 q; uniform vec3 C; uniform float L; uniform vec4 E; uniform float R; out vec4 o;
void main(){ float r=length(q),a=1.-smoothstep(1.-fwidth(r),1.+fwidth(r),r); vec2 n=normalize(q/E.zw+1e-5); n=vec2(n.x*cos(R)-n.y*sin(R),n.x*sin(R)+n.y*cos(R));
  vec3 c=C*(1.-L*(.07+(.2*n.y+.07*n.x)*min(1.,r*1.6))); o=vec4(c*a,a);}`;
const SEG = 6;

function program(gl: WebGL2RenderingContext, vs: string, fs: string) {
  const p = gl.createProgram()!;
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]] as const) {
    const s = gl.createShader(type)!; gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || 'link');
  return p;
}

const rgb = (v: number[]) => `rgb(${v.map((x) => Math.min(255, Math.max(0, Math.round(x * 255)))).join()})`;
const mix = (a: number[], b: number[], t: number) => a.map((x, i) => x + (b[i] - x) * t);
const ease = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

export class Dog {
  h: Hair[];
  cur: Float32Array<ArrayBuffer>;
  mode: 'webgl2' | '2d' | 'none' = 'none';
  coat: Coat = 'brown';
  /** 처음 가닥 수에 견준 지금 가닥 수 */
  kept = 1;
  private starts: number[];
  private face: number;
  private cells = new Map<number, number[]>();
  private lo = 0;
  private hi = 0;
  private gl: WebGL2RenderingContext | null = null;
  private c2: CanvasRenderingContext2D | null = null;
  private pf!: WebGLProgram; private pd!: WebGLProgram;
  private bufs: WebGLBuffer[] = [];
  private vao: WebGLVertexArrayObject[] = [];
  private vq!: WebGLVertexArrayObject;

  canvas: HTMLCanvasElement | null;
  /** canvas가 없으면 그리지 않고 가닥만 만든다(공유 그림, 시험) */
  constructor(canvas: HTMLCanvasElement | null, { force2d = false, density = 0.4 } = {}) {
    this.canvas = canvas;
    this.gl = force2d ? null : canvas?.getContext('webgl2', { antialias: true, alpha: true, powerPreference: 'low-power' }) ?? null;
    const g = grow(this.gl || !canvas ? density : 0.16);
    this.face = g.face; this.starts = g.starts; this.h = g.hairs;
    this.cur = Float32Array.from(this.h, (h) => h.long);
    for (const h of this.h) { const s = h.long * 0.5; h.mx = h.x + Math.cos(h.a) * s; h.my = h.y + Math.sin(h.a) * s; }
    this.index();
    if (this.gl) this.setup(this.gl); else if (canvas) { this.c2 = canvas.getContext('2d'); if (!this.c2) throw new Error('그릴 수 없는 브라우저'); this.mode = '2d'; }
  }
  get n() { return this.h.length; }
  private key(x: number, y: number) { return Math.floor(x / 16) + 64 * Math.floor(y / 16); }
  private index() { // 겉에서 만져도 깎이도록 가장자리 털은 가운데 자리로도 찾는다
    this.cells = new Map();
    this.h.forEach((h, i) => {
      for (const key of new Set([this.key(h.x, h.y), this.key(h.mx, h.my)])) {
        const cell = this.cells.get(key);
        if (cell) cell.push(i); else this.cells.set(key, [i]);
      }
    });
    this.lo = this.n; this.hi = 0;
  }
  /** 느린 기기: 묶음마다 가닥을 솎고 남은 가닥을 굵게 한다. 깎은 자리는 그대로다 */
  thin(to: number) {
    const keep = this.h.map((h) => h.rank < Math.round(7 * to)), left = (end: number) => { let n = 0; for (let i = 0; i < end; i++) n += Number(keep[i]); return n; };
    const wide = (this.kept / to) ** 0.6;
    this.starts = this.starts.map(left); this.face = left(this.face);
    this.cur = this.cur.filter((_, i) => keep[i]);
    this.h = this.h.filter((_, i) => keep[i]).map((h) => ({ ...h, w: h.w * wide }));
    this.kept = to;
    this.index();
    if (this.gl) this.buffers(this.gl);
  }
  setup(gl: WebGL2RenderingContext) {
    this.gl = gl; this.mode = 'webgl2';
    this.pf = program(gl, VS, FS); this.pd = program(gl, VD, FD);
    for (const p of [this.pf, this.pd]) { gl.useProgram(p); gl.uniform2f(gl.getUniformLocation(p, 'world'), WORLD.w, WORLD.h); }
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    this.bufs = []; this.vao = [];
    this.buffers(gl);
    this.paint(this.coat);
  }
  private buffers(gl: WebGL2RenderingContext) {
    for (const b of this.bufs) gl.deleteBuffer(b);
    for (const v of this.vao) gl.deleteVertexArray(v);
    const strip: number[] = [];
    for (let i = 0; i <= SEG; i++) strip.push(i / SEG, -0.5, i / SEG, 0.5);
    const buf = (data: Float32Array<ArrayBuffer>, use: number) => { const b = gl.createBuffer()!; gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, use); return b; };
    const stat = new Float32Array(this.n * 8);
    this.h.forEach((h, i) => stat.set([h.x, h.y, h.a, h.long, h.bend, h.phase, h.w, h.shade], i * 8));
    const [bs, bc, bv, bq] = this.bufs = [buf(stat, gl.STATIC_DRAW), buf(this.cur, gl.DYNAMIC_DRAW), buf(new Float32Array(strip), gl.STATIC_DRAW), buf(new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW)];
    const at = (p: WebGLProgram, name: string, b: WebGLBuffer, size: number, stride: number, off: number, div: number) => {
      const l = gl.getAttribLocation(p, name);
      gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, size, gl.FLOAT, false, stride, off); gl.vertexAttribDivisor(l, div);
    };
    this.vao = [...this.starts, this.face].map((from) => {
      const vao = gl.createVertexArray()!; gl.bindVertexArray(vao);
      at(this.pf, 'v', bv, 2, 0, 0, 0); at(this.pf, 'A', bs, 4, 32, from * 32, 1); at(this.pf, 'B', bs, 4, 32, from * 32 + 16, 1); at(this.pf, 'cur', bc, 1, 4, from * 4, 1);
      return vao;
    });
    this.vq = gl.createVertexArray()!; gl.bindVertexArray(this.vq); at(this.pd, 'v', bq, 2, 0, 0, 0);
  }
  paint(coat: Coat) {
    this.coat = coat;
    const { gl } = this; if (!gl) return;
    gl.useProgram(this.pf);
    for (const [name, key] of [['root', 'root'], ['mid', 'mid'], ['tip', 'tip'], ['shorn', 'short']] as const) gl.uniform3fv(gl.getUniformLocation(this.pf, name), COATS[coat][key]);
  }
  /** 남길 길이(그림 단위). mm가 null이면 가위컷 */
  target(mm: Mm, part: Part) { return mm === null ? SCISSOR[part] : mm * UNIT_PER_MM; }
  /** 두 점 사이를 지난 빗. 짧아진 가닥 수, 닿은 가닥 수, 다 자란 채로 남은 가닥 수를 준다 */
  comb(x0: number, y0: number, x1: number, y1: number, radius: number, mm: Mm) {
    let cut = 0, touched = 0, full = 0;
    const dx = x1 - x0, dy = y1 - y0, len2 = dx * dx + dy * dy, seen = new Set<number>();
    const near = (px: number, py: number) => {
      const t = len2 ? Math.max(0, Math.min(1, ((px - x0) * dx + (py - y0) * dy) / len2)) : 0;
      const ex = px - x0 - t * dx, ey = py - y0 - t * dy; return ex * ex + ey * ey < radius * radius;
    };
    for (let gx = Math.floor((Math.min(x0, x1) - radius) / 16); gx <= Math.floor((Math.max(x0, x1) + radius) / 16); gx++)
      for (let gy = Math.floor((Math.min(y0, y1) - radius) / 16); gy <= Math.floor((Math.max(y0, y1) + radius) / 16); gy++)
        for (const i of this.cells.get(gx + 64 * gy) ?? []) {
          if (seen.has(i)) continue;
          seen.add(i);
          const h = this.h[i];
          if (!(near(h.x, h.y) || (h.edge > 0.72 && near(h.mx, h.my)))) continue;
          touched++;
          cut += this.trim(i, this.target(mm, h.part));
          full += Number(this.cur[i] > h.long - 0.05);
        }
    return { cut, touched, full };
  }
  private trim(i: number, to: number) {
    const want = to * this.h[i].fore;
    if (this.cur[i] <= want + 0.05) return 0;
    this.cur[i] = want; this.lo = Math.min(this.lo, i); this.hi = Math.max(this.hi, i + 1);
    return 1;
  }
  part(name: Part, mm: Mm) { let cut = 0; const to = this.target(mm, name); this.h.forEach((h, i) => { if (h.part === name) cut += this.trim(i, to); }); return cut; }
  /** 그 부위가 다 자란 채인가. 고른 길이보다 그림의 털이 짧아 깎이지 않은 것을 가려낸다 */
  grown(name: Part) { let n = 0, all = 0; this.h.forEach((h, i) => { if (h.part === name) { all++; n += Number(this.cur[i] > h.long - 0.05); } }); return n > all / 2; }
  /** 두 길이로 깎은 자리를 나란히 */
  beside(mms: Mm[]) { mms.forEach((mm, i) => { const [x0, y0, x1, y1] = BANDS.lines[i]; this.comb(x0, y0, x1, y1, BANDS.radius, mm); }); }
  regrow(k: number) { // k: 0..1, 남은 차이를 줄인다
    for (let i = 0; i < this.n; i++) this.cur[i] += (this.h[i].long - this.cur[i]) * k;
    this.lo = 0; this.hi = this.n;
  }
  size(cssW: number, dpr: number) {
    const c = this.canvas; if (!c) return;
    const w = Math.round(cssW * dpr), h = Math.round(cssW * dpr * WORLD.h / WORLD.w);
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  }
  private base(b: Blob): Disc { return [b.x, Math.min(b.y, 270 - b.ry), b.rx, b.ry, b.rot, COATS[this.coat].short.map((v) => v * b.tone) as Rgb]; }
  draw() {
    const { gl, canvas } = this;
    if (!gl || !canvas) return this.draw2d();
    if (this.hi > this.lo) { gl.bindBuffer(gl.ARRAY_BUFFER, this.bufs[1]); gl.bufferSubData(gl.ARRAY_BUFFER, this.lo * 4, this.cur, this.lo, this.hi - this.lo); }
    this.lo = this.n; this.hi = 0;
    gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    const ends = [...this.starts.slice(1), this.face, this.n], at = ['E', 'R', 'C', 'L'].map((k) => gl.getUniformLocation(this.pd, k));
    const disc = ([x, y, rx, ry, rot, c]: Disc, lit: number) => { gl.uniform4f(at[0], x, y, rx, ry); gl.uniform1f(at[1], rot); gl.uniform3f(at[2], ...c); gl.uniform1f(at[3], lit); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); };
    this.vao.forEach((vao, i) => { // 덩어리마다 바탕을 깔고 털을 덮는다. 앞머리는 눈코입 위에 덮는다
      const b = BLOBS[i], from = [...this.starts, this.face][i];
      gl.useProgram(this.pd); gl.bindVertexArray(this.vq);
      if (b) disc(this.base(b), 1); else FACE.forEach((f) => disc(f, 0));
      gl.useProgram(this.pf); gl.bindVertexArray(vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, SEG * 2 + 2, ends[i] - from);
    });
  }
  /** 가닥 하나를 곡선으로: 시작, 꺾이는 곳, 끝, 색 둘(뿌리 쪽, 끝 쪽), 굵기 */
  private curve(i: number) {
    const h = this.h[i], s = this.cur[i], u = s / h.long, c = Math.cos(h.a), n = Math.sin(h.a), b = h.bend * s * u, p = COATS[this.coat];
    const cropped = ease(0.62, 0.86, 1 - u) * 0.94, tint = (v: Rgb) => mix(v, p.short, cropped).map((x) => x * h.shade);
    return { from: [h.x, h.y], turn: [h.x + c * s * 0.55, h.y + n * s * 0.55], to: [h.x + c * s - n * b, h.y + n * s + c * b + 0.2 * s * u], low: tint(mix(p.root, p.mid, 0.7) as Rgb), high: tint(mix(p.mid, p.tip, 0.55) as Rgb), w: h.w * (1.5 + cropped * 0.6) };
  }
  private draw2d() { // WebGL2가 없는 기기: 가닥을 줄여 같은 규칙으로 그린다
    const c = this.c2, canvas = this.canvas; if (!c || !canvas) return;
    const k = canvas.width / WORLD.w;
    c.setTransform(k, 0, 0, k, 0, 0); c.clearRect(0, 0, WORLD.w, WORLD.h);
    const disc = ([x, y, rx, ry, rot, col]: Disc) => { c.fillStyle = rgb(col); c.beginPath(); c.ellipse(x, y, rx, ry, rot, 0, 7); c.fill(); };
    c.lineCap = 'round';
    for (let i = 0; i < this.n; i++) {
      const b = this.starts.indexOf(i); if (b >= 0) disc(this.base(BLOBS[b]));
      if (i === this.face) FACE.forEach(disc);
      const h = this.curve(i);
      c.strokeStyle = rgb(mix(h.low, h.high, 0.6)); c.lineWidth = h.w;
      c.beginPath(); c.moveTo(h.from[0], h.from[1]); c.quadraticCurveTo(h.turn[0], h.turn[1], h.to[0], h.to[1]); c.stroke();
    }
  }
  /** 같은 그림을 SVG 조각으로. 공유 그림과 스크립트가 없을 때의 그림에 쓴다 */
  svg() {
    const f = (x: number) => x.toFixed(1), out: string[] = [];
    const disc = ([x, y, rx, ry, rot, c]: Disc) => out.push(`<ellipse rx="${rx}" ry="${ry}" transform="translate(${x} ${y}) rotate(${f(rot * 57.3)})" fill="${rgb(c)}"/>`);
    this.h.forEach((_, i) => {
      const b = this.starts.indexOf(i); if (b >= 0) disc(this.base(BLOBS[b]));
      if (i === this.face) FACE.forEach(disc);
      const { from, turn, to, low, high, w } = this.curve(i), half = [0, 1].map((k) => (from[k] + 2 * turn[k] + to[k]) / 4);
      out.push(`<path d="M${from.map(f)}Q${turn.map(f)} ${to.map(f)}" stroke="${rgb(low)}" stroke-width="${f(w * 0.72)}"/><path d="M${half.map(f)}Q${[0, 1].map((k) => f((turn[k] + to[k]) / 2))} ${to.map(f)}" stroke="${rgb(high)}" stroke-width="${f(w * 0.66)}"/>`);
    });
    return `<g fill="none" stroke-linecap="round">${out.join('')}</g>`;
  }
}
