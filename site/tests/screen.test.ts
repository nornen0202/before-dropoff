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
  fire(type: string) { for (const f of this.#on[type] ?? []) f({ preventDefault() {} }); }
  click() { this.fire('click'); }
  matches(s: string): boolean {
    if (s.startsWith('.')) return this.className.split(' ').includes(s.slice(1));
    if (s.startsWith('[data-')) return s.slice(6, -1) in this.dataset;
    return this.tag === s;
  }
  querySelectorAll(s: string): El[] { return this.children.flatMap((c) => [...(c.matches(s) ? [c] : []), ...c.querySelectorAll(s)]); }
  querySelector(s: string) { return this.querySelectorAll(s)[0] ?? null; }
}

const html = page('checklist/grooming');
const script = path.join(dist, html.match(/<script type="module" src="[^"]*(\/_astro\/[^"]+)"/)![1]);
const attr = (name: string) => html.match(new RegExp(`data-${name}="([^"]*)"`))![1].replaceAll('&quot;', '"').replaceAll('&#34;', '"');

let opened = 0;
async function open(search = '', saved: Record<string, string> = {}, blocked = false) {
  const byId = new Map<string, El>();
  const $ = (id: string) => byId.get(id) ?? byId.set(id, new El()).get(id)!;
  const root = $('checklist');
  root.dataset = { kind: attr('kind'), regions: attr('regions') };
  $('sources').textContent = html.match(/<script type="application\/json" id="sources"[^>]*>([\s\S]*?)<\/script>/)![1];
  for (const id of ['storage', 'no-region', 'no-place']) $(id).hidden = html.includes(`id="${id}" class="notice" role="status" hidden`);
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
  set('location', new URL(`http://x/checklist/grooming/${search}`));
  set('localStorage', { getItem: (k: string) => map.get(k) ?? null, removeItem: (k: string) => void map.delete(k), setItem: (k: string, v: string) => { if (blocked) throw new Error('막힘'); map.set(k, v); } });
  set('history', { replaceState: () => {} });
  set('navigator', {});
  await import(`${pathToFileURL(script).href}?${++opened}`);
  const rows = () => $('candidates').children;
  const buttons = (row: El) => row.querySelectorAll('button');
  return { $, map, rows, buttons, questions, downloads, submit: () => $('add').fire('submit') };
}
const query = (list: [string, string][]) => `?${new URLSearchParams(list.flatMap(([name, region]) => [['place', name], ['region', region]]))}`;

test('주소로 받은 후보도 한 번에 뺄 수 있다', async () => {
  const s = await open(query([['몽', 'gg-suwon']]));
  assert.deepEqual(s.buttons(s.rows()[0]).map((b) => b.firstText), ['후보에 담기', '빼기']);
  s.buttons(s.rows()[0]).find((b) => b.firstText === '빼기')!.click();
  assert.equal(s.rows().length, 0);
  assert.ok(!(s.map.get('before-grooming:picks') ?? '').includes('몽'));
});

test('주소로 받은 후보를 담으면 빼기만 남는다', async () => {
  const s = await open(query([['몽', 'gg-suwon']]));
  s.buttons(s.rows()[0]).find((b) => b.firstText === '후보에 담기')!.click();
  assert.deepEqual(s.buttons(s.rows()[0]).map((b) => b.firstText), ['빼기']);
  assert.ok(s.map.get('before-grooming:picks')!.includes('몽'));
});

test('저장 값이 겹쳐 있어도 후보는 한 번, 확인한 수는 문항 수를 넘지 않는다', async () => {
  const c = { name: '몽', region: 'gg-suwon' };
  const s = await open('', { 'before-grooming:picks': JSON.stringify([c, c]), 'before-grooming:checks:gg-suwon/몽': JSON.stringify([...Array(9).fill('number'), '없는문항']) });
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
  assert.equal(s.$('said').textContent, '미용 예약일을 먼저 골라 주세요.');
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
  assert.deepEqual(s.downloads.map((a) => a.download), ['미용예약-2027-02-05.ics']);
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

const real = JSON.parse(html.match(/<script type="application\/json" id="sources"[^>]*>([\s\S]*?)<\/script>/)![1])['gg-suwon'];

test('자료에 있는 이름이면 안내 없이 그 지역의 GenRank 질문으로 이어 준다', async () => {
  const s = await open(query([[real.names[0], 'gg-suwon'], ['직접 적은 곳', '']]));
  assert.ok(s.$('no-region').hidden && s.$('no-place').hidden && s.$('storage').hidden);
  const links = s.rows().map((r) => r.querySelectorAll('a').map((a) => [a.href, a.textContent]));
  assert.deepEqual(links, [[[`https://www.genrank.com/ko-kr/q/${real.question}`, 'GenRank에서 질문 보기: 수원']], []]);
});

test('주소에 적힌 가게가 그 지역 화면에 없으면 알리고, 빼면 안내도 사라진다', async () => {
  const s = await open(query([['없는 가게', 'gg-suwon']]));
  assert.ok(!s.$('no-place').hidden && s.$('no-region').hidden);
  assert.ok(s.$('no-place').textContent.startsWith('지역 화면에 없는 이름이에요: 없는 가게(수원).'));
  assert.equal(s.rows()[0].querySelectorAll('a').length, 0);
  s.buttons(s.rows()[0]).find((b) => b.firstText === '빼기')!.click();
  assert.ok(s.$('no-place').hidden);
});

test('주소에 적힌 지역이 자료에 없으면 가게가 없어도 알린다', async () => {
  for (const search of ['?region=nowhere', query([['몽', 'nowhere']]), '?region=constructor']) {
    const s = await open(search);
    assert.ok(!s.$('no-region').hidden && s.$('no-place').hidden, search);
  }
  for (const search of ['', '?region=gg-suwon', query([['몽', '']])]) assert.ok((await open(search)).$('no-region').hidden, search);
});

test('기기 저장이 막혀 있으면 열자마자 알리고, 체크는 화면에 남는다', async () => {
  const s = await open('', {}, true);
  assert.ok(!s.$('storage').hidden);
  s.$('place').value = '몽';
  s.submit();
  assert.equal(s.rows().length, 1);
  assert.equal(s.map.size, 0);
});

/** 등록 확인 첫 화면의 "내 위치로 가까운 지역 고르기"를 돌려 본다 */
async function near(geolocation: unknown) {
  const home = page('grooming');
  const box = new El('div', 'near') as El & { nextElementSibling: El };
  box.dataset = { spots: home.match(/data-spots="([^"]*)"/)![1].replaceAll('&quot;', '"').replaceAll('&#34;', '"') };
  const button = new El('button');
  box.append(button);
  box.nextElementSibling = new El('p');
  const set = (name: string, value: unknown) => Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
  set('document', { querySelectorAll: (s: string) => (s === '.near' ? [box] : []), createElement: (tag: string) => new El(tag) });
  set('location', new URL('http://x/'));
  set('addEventListener', () => {});
  set('navigator', { geolocation });
  const file = path.join(dist, home.match(/<script type="module" src="[^"]*(\/_astro\/[^"]+)"/)![1]);
  await import(`${pathToFileURL(file).href}?${++opened}`);
  button.click();
  return { button, said: box.nextElementSibling };
}

test('등록 확인: 위치를 허용하지 않거나 찾지 못하면 목록에서 고르라고 하고 단추를 다시 쓸 수 있다', async () => {
  const fail = (code: number) => ({ getCurrentPosition: (_: unknown, no: (e: unknown) => void) => no({ code, PERMISSION_DENIED: 1 }) });
  for (const [geo, want] of [[undefined, '이 브라우저는 위치를 알려 주지 않아요.'], [fail(1), '위치를 쓰지 않도록 되어 있어요.'], [fail(3), '지금은 위치를 찾지 못했어요.']] as const) {
    const s = await near(geo);
    assert.ok(s.said.textContent.startsWith(want) && s.said.textContent.includes('아래 목록에서'), want);
    assert.equal(s.button.disabled, false);
  }
  // 묻는 창에 답하지 않아 브라우저가 아무 말이 없을 때, 그리고 그 뒤에 늦게 허용했을 때
  const real = globalThis.setTimeout, later: [() => void, number][] = [];
  let allow = (_: unknown) => {};
  try {
    globalThis.setTimeout = ((fn: () => void, ms: number) => later.push([fn, ms])) as unknown as typeof setTimeout;
    const slow = await near({ getCurrentPosition: (ok: typeof allow) => { allow = ok; } });
    assert.ok(slow.button.disabled);
    const [run, ms] = later.find(([, ms]) => ms >= 10000)!;
    assert.equal(ms, 12000); run();
    assert.ok(slow.said.textContent.startsWith('아직 위치를 받지 못했어요.'));
    assert.ok(!slow.button.disabled);
    allow({ coords: { latitude: 37.2636, longitude: 127.0286 } });
    assert.equal(slow.said.textContent, '가장 가까운 지역을 찾았어요. 수원 보기');
  } finally { globalThis.setTimeout = real; }
  const found = await near({ getCurrentPosition: (ok: (p: unknown) => void) => ok({ coords: { latitude: 37.2636, longitude: 127.0286 } }) });
  assert.equal(found.said.textContent, '가장 가까운 지역을 찾았어요. 수원 보기');
});

test('공유 창과 복사가 안 되면 까닭을 알리고, 복사할 주소를 보여 준다', async () => {
  const s = await open(query([['몽', 'gg-suwon']]));
  const press = async (navigator: unknown) => {
    Object.defineProperty(globalThis, 'navigator', { value: navigator, configurable: true, writable: true });
    s.$('share').click();
    await new Promise((r) => setImmediate(r));
    return [s.$('said').textContent, s.$('manual').hidden];
  };
  const fail = (name: string) => async () => { throw Object.assign(new Error(name), { name }); };
  const copied = '공유 창을 열 수 없어 링크를 복사했어요. 붙여 넣어 보내세요.';
  assert.deepEqual(await press({ share: fail('NotAllowedError'), clipboard: { writeText: async () => {} } }), [copied, true]);
  assert.deepEqual(await press({ clipboard: { writeText: fail('NotAllowedError') } }), ['이 브라우저에서는 공유와 복사를 할 수 없어요.', false]);
  assert.ok(s.$('link').value.includes('/checklist/grooming/?place='));
  assert.deepEqual(await press({}), ['이 브라우저에서는 공유와 복사를 할 수 없어요.', false]);
  assert.deepEqual(await press({ share: fail('AbortError') }), ['', true]);
});
