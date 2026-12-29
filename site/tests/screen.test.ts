// 빌드한 확인 목록 스크립트를 작은 가짜 화면에서 돌려 본다. 먼저 npm run build를 돌려야 한다.
import assert from 'node:assert/strict';
import path from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { dist, page } from './helpers.ts';

/** 확인 목록 스크립트가 쓰는 만큼만 흉내 낸 화면 요소 */
class El {
  children: El[] = [];
  attrs = new Map<string, string>();
  dataset: Record<string, string> = {};
  className = '';
  text = '';
  value = '';
  type = '';
  href = '';
  download = '';
  hidden = false;
  disabled = false;
  checked = false;
  classList = { toggle: () => {} };
  #on: Record<string, ((e: unknown) => void)[]> = {};
  tag: string;
  constructor(tag = 'div', className = '') { this.tag = tag; this.className = className; }
  get textContent(): string { return this.text + this.children.map((c) => c.textContent).join(''); }
  set textContent(v: string) { this.text = v; this.children = []; }
  get firstText() { return this.text; }
  append(...nodes: El[]) { this.children.push(...nodes); }
  replaceChildren(...nodes: El[]) { this.text = ''; this.children = nodes; }
  addEventListener(type: string, f: (e: unknown) => void) { (this.#on[type] ??= []).push(f); }
  setAttribute(k: string, v: string) { this.attrs.set(k, v); }
  getAttribute(k: string) { return this.attrs.get(k) ?? null; }
  removeAttribute(k: string) { this.attrs.delete(k); }
  focus() {}
  select() {}
  click() { for (const f of this.#on.click ?? []) f({ preventDefault() {} }); }
  matches(s: string): boolean {
    if (s.startsWith('.')) return this.className.split(' ').includes(s.slice(1));
    if (s.startsWith('[data-')) return s.slice(6, -1) in this.dataset;
    return this.tag === s;
  }
  querySelectorAll(s: string): El[] { return this.children.flatMap((c) => [...(c.matches(s) ? [c] : []), ...c.querySelectorAll(s)]); }
  querySelector(s: string) { return this.querySelectorAll(s)[0] ?? null; }
}

const html = page('checklist/boarding');
const script = path.join(dist, html.match(/<script type="module" src="[^"]*(\/_astro\/[^"]+)"/)![1]);
const attr = (name: string) => html.match(new RegExp(`data-${name}="([^"]*)"`))![1].replaceAll('&quot;', '"').replaceAll('&#34;', '"');

let opened = 0;
async function open(search = '', saved: Record<string, string> = {}) {
  const byId = new Map<string, El>();
  const $ = (id: string) => byId.get(id) ?? byId.set(id, new El()).get(id)!;
  const root = $('checklist');
  root.dataset = { kind: attr('kind'), regions: attr('regions') };
  const questions = [...html.matchAll(/<li data-item="(\w+)"[\s\S]*?<\/li>/g)].map(([li, id]) => {
    const item = new El('li');
    item.dataset.item = id;
    const box = new El('input');
    box.dataset.check = id;
    const tag = li.match(/<label [^>]*>/)![0];
    const label = new El('label', tag.match(/class="([^"]*)"/)?.[1] ?? '');
    label.setAttribute('for', tag.match(/for="([^"]*)"/)![1]);
    const cells = new El('div', 'cells');
    item.append(box, label, cells);
    root.append(item);
    return { id, box, label, cells };
  });
  const map = new Map(Object.entries(saved));
  const downloads: El[] = [];
  const set = (name: string, value: unknown) => Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
  set('document', {
    title: '',
    getElementById: $,
    createElement: (tag: string) => {
      const el = new El(tag);
      if (tag === 'a') downloads.push(el);
      return el;
    },
  });
  set('location', new URL(`http://x/checklist/boarding/${search}`));
  set('localStorage', { getItem: (k: string) => map.get(k) ?? null, removeItem: (k: string) => void map.delete(k), setItem: (k: string, v: string) => void map.set(k, v) });
  set('history', { replaceState: () => {} });
  set('navigator', {});
  await import(`${pathToFileURL(script).href}?${++opened}`);
  const rows = () => $('candidates').children;
  const buttons = (row: El) => row.querySelectorAll('button');
  return { $, map, rows, buttons, questions, downloads };
}
const query = (list: [string, string][]) => `?${new URLSearchParams(list.flatMap(([name, region]) => [['place', name], ['region', region]]))}`;

test('주소로 받은 후보도 한 번에 뺄 수 있다', async () => {
  const s = await open(query([['몽', 'gg-suwon']]));
  assert.deepEqual(s.buttons(s.rows()[0]).map((b) => b.firstText), ['후보에 담기', '빼기']);
  s.buttons(s.rows()[0]).find((b) => b.firstText === '빼기')!.click();
  assert.equal(s.rows().length, 0);
  assert.ok(!(s.map.get('before-boarding:picks') ?? '').includes('몽'));
});

test('주소로 받은 후보를 담으면 빼기만 남는다', async () => {
  const s = await open(query([['몽', 'gg-suwon']]));
  s.buttons(s.rows()[0]).find((b) => b.firstText === '후보에 담기')!.click();
  assert.deepEqual(s.buttons(s.rows()[0]).map((b) => b.firstText), ['빼기']);
  assert.ok(s.map.get('before-boarding:picks')!.includes('몽'));
});

test('저장 값이 겹쳐 있어도 후보는 한 번, 확인한 수는 문항 수를 넘지 않는다', async () => {
  const c = { name: '몽', region: 'gg-suwon' };
  const s = await open('', { 'before-boarding:picks': JSON.stringify([c, c]), 'before-boarding:checks:gg-suwon/몽': JSON.stringify([...Array(9).fill('number'), '없는문항']) });
  assert.equal(s.rows().length, 1);
  assert.equal(s.rows()[0].querySelector('.progress')!.textContent, `${s.questions.length}개 중 1개 확인`);
});

test('날짜가 아니면 일정 파일을 만들지 않고 안내한다', async () => {
  const s = await open();
  s.$('date').value = '20266-01-01';
  s.$('ics').click();
  assert.equal(s.$('said').textContent, '날짜를 다시 골라 주세요.');
  assert.equal(s.downloads.length, 0);
  s.$('date').value = '';
  s.$('ics').click();
  assert.equal(s.$('said').textContent, '맡기는 날을 먼저 골라 주세요.');
});

test('맞는 날짜면 일정 파일을 만든다', async () => {
  const s = await open();
  const wait = globalThis.setTimeout;
  globalThis.setTimeout = (() => 0) as never;
  try {
    s.$('date').value = '2027-02-05';
    s.$('ics').click();
  } finally {
    globalThis.setTimeout = wait;
  }
  assert.deepEqual(s.downloads.map((a) => a.download), ['맡기는날-2027-02-05.ics']);
});

test('나란히 볼 때는 질문 글이 숨긴 칸을 가리키지 않고, 한 곳이면 다시 가리킨다', async () => {
  const s = await open(query([['몽', 'gg-suwon'], ['댕', 'gg-suwon']]));
  assert.ok(s.questions.every((q) => q.box.hidden && q.label.getAttribute('for') === null));
  s.buttons(s.rows()[0]).find((b) => b.firstText === '빼기')!.click();
  assert.ok(s.questions.every((q) => !q.box.hidden && q.label.getAttribute('for') === `c-${q.id}`));
});

test('이름이 같은 다른 지역 후보는 지역 이름으로 가른다', async () => {
  const s = await open(query([['몽', 'gg-suwon'], ['몽', 'gg-yongin'], ['댕', 'gg-suwon']]));
  assert.deepEqual(s.questions[0].cells.children.map((c) => c.textContent), ['몽 (수원)', '몽 (용인)', '댕']);
  assert.deepEqual(s.rows().map((r) => s.buttons(r).at(-1)!.textContent), ['빼기: 몽 (수원)', '빼기: 몽 (용인)', '빼기: 댕']);
});
