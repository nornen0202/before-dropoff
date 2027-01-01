// 지금 자료에는 드문 상태를 만들어 빌드한다: 확인된 곳 0, 전화 없음, 좌표 없음, 업종마다 다른 측정 주.
import assert from 'node:assert/strict';
import { cpSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { astroBuild, badLinks, facts, page, site, visible } from './helpers.ts';

const tmp = mkdtempSync(path.join(os.tmpdir(), 'edge-'));
const out = path.join(site, 'dist-edge');
after(() => { rmSync(tmp, { recursive: true }); rmSync(out, { recursive: true, force: true }); });

cpSync(path.join(site, '../data/derived'), tmp, { recursive: true });
const file = (slug: string) => path.join(tmp, 'pets-boarding', `${slug}.json`);
const edit = (slug: string, change: (d: any) => void) => {
  const d = JSON.parse(readFileSync(file(slug), 'utf8'));
  change(d);
  writeFileSync(file(slug), JSON.stringify(d));
};
/** 확인된 곳을 앞의 몇 곳만 남긴다. said는 ‘등록’이라는 낱말이 든 답 수 */
const keep = (places: number, said: number) => (d: any) => {
  const open = d.places.filter((p: any) => p.class === 'registered_open' && p.match_level !== 'partial').slice(0, places);
  const names = d.names.filter((n: any) => n.class !== 'registered_open' || open.some((p: any) => p.names.includes(n.name)));
  const left = names.filter((n: any) => n.class === 'registered_open').length;
  d.places = d.places.filter((p: any) => p.class !== 'registered_open' || open.includes(p));
  d.counts.total -= d.names.length - names.length;
  d.names = names;
  d.counts.registered_open = d.place_counts.names.registered_open = left;
  d.place_counts.registered_open = places;
  d.counts.partial.registered_open = d.place_counts.partial.registered_open = 0;
  d.answer_terms.등록 = said;
};
edit('daejeon', keep(0, 0));
edit('suncheon', keep(0, 2));
edit('mokpo', keep(1, 0));
edit('jinju', keep(1, 1));
edit('yeosu', keep(2, 0));
let blank = '';
edit('gwangju', (d) => {
  const p = d.places.find((x: any) => x.class === 'registered_open');
  blank = p.name;
  Object.assign(p.record, { phone: null, lat: null, lon: null, nearest_vet: null, years: null, address: '전남광주통합특별시' });
});
// 미용만 새 주로 바뀐 경우
const groom = path.join(tmp, 'pets-grooming');
for (const f of readdirSync(groom)) writeFileSync(path.join(groom, f), JSON.stringify({ ...JSON.parse(readFileSync(path.join(groom, f), 'utf8')), week: '2027-01-03' }));
// 미용 색인만 새 자료로 바뀐 경우
const groomIndex = path.join(groom, 'index.json');
const index = JSON.parse(readFileSync(groomIndex, 'utf8'));
index.as_of = '2027-01-05';
index.services['new/model-1'] = '새 AI 1';
Object.assign(index.sources.find((s: any) => s.ledger === '미용업'), { rows: 12345, as_of: '2027-01-05 09:00:00' });
writeFileSync(groomIndex, JSON.stringify(index));
// GitHub Pages는 저장소 이름이 주소에 붙는다. 끝의 빗금이 없어도 된다
const ADDRESS = 'https://someone.example/any-repo';
// 빌드에서 뺀 애견호텔 화면도 함께 만들어, 남겨 둔 코드가 돌아가는지 본다
astroBuild(out, { DATA_DIR: tmp, SITE_URL: ADDRESS, SITE_KINDS: 'boarding,grooming' });

test('주소에 저장소 이름이 붙어도 링크, 글꼴, 공유 이미지, 사이트맵이 맞다', () => {
  assert.deepEqual(badLinks(out, `${ADDRESS}/`), []);
  assert.ok(page('boarding', out).includes('href="/any-repo/boarding/daejeon/"') && page('', out).includes(`content="${ADDRESS}/og/home.png"`));
  assert.ok(readFileSync(path.join(out, 'robots.txt'), 'utf8').includes(`Sitemap: ${ADDRESS}/sitemap-index.xml`));
  assert.ok(readFileSync(path.join(out, 'sitemap-0.xml'), 'utf8').includes(`<loc>${ADDRESS}/method/</loc>`));
});

test('확인된 곳이 0인 지역은 빈 칸 대신 할 일을 알려 준다', () => {
  const html = page('boarding/daejeon', out);
  assert.ok(visible(html).includes('등록·영업 기록과 이어진 곳이 없어요'));
  assert.equal(html.includes('<article class="card"'), false);
  assert.equal(html.includes('id="tools"'), false);
  assert.ok(visible(html).includes('등록·영업 확인 0곳(이름 0개)'));
});

test('0곳이면 고르기 단추를 두지 않고, 1곳이면 고르라고 말하지 않는다', () => {
  const none = '12월 27일 주 AI 답 6편에는 ‘등록’이라는 낱말이 없었어요.', ask = '맡기기 전에 직접 물어보세요.';
  const few = (n: number) => `12월 27일 주 AI 답 6편 중 ‘등록’이라는 낱말이 든 답은 ${n}편이에요. 낱말만 센 것이라 업체의 등록을 확인해 줬다는 뜻은 아니에요.`;
  const list = (slug: string, look = 'button') => [look, `/any-repo/checklist/boarding/?region=${slug}`, '직접 물어볼 다섯 가지'];
  for (const [slug, places, said, todo] of [
    ['daejeon', 0, `${none} ${ask}`, [list('daejeon', 'button solid')]],
    ['suncheon', 0, few(2), [list('suncheon', 'button solid')]],
    ['mokpo', 1, `${none} ${ask}`, [['button solid', '#open', '확인된 1곳 보기'], list('mokpo')]],
    ['jinju', 1, few(1), [['button solid', '#open', '확인된 1곳 보기'], list('jinju')]],
    ['yeosu', 2, `${none} 아래에서 곳을 고른 뒤, ${ask}`, [['button solid', '#open', '확인된 2곳에서 고르기'], list('yeosu')]],
  ] as const) {
    const html = page(`boarding/${slug}`, out), f = facts(html);
    assert.equal(f.said, said, slug);
    assert.deepEqual(f.todo, todo, slug);
    assert.match(f.tag, new RegExp(`등록·영업이 확인된 곳 ${places}곳 \\(이름 \\d+개\\) `), slug);
    assert.equal((html.match(/<article class="card"/g) ?? []).length, places, slug);
    assert.equal(html.includes('href="#open"'), places > 0, slug);
  }
});

test('전화가 없으면 줄을 두지 않고, 좌표와 동네가 없으면 각각 안내한다', () => {
  const card = (page('boarding/gwangju', out).match(/<article class="card"[\s\S]*?<\/article>/g) ?? []).map(visible).find((t) => t.includes(blank))!;
  assert.ok(!card.includes('전화'));
  assert.ok(card.includes('등록 기록에 좌표가 없어 거리를 재지 못했어요'));
  assert.ok(card.includes('등록 주소에 동네 이름이 없어요'));
  assert.ok(!/undefined|null|NaN/.test(card));
});

test('업종마다 측정 주가 다르면 화면마다 맞는 주를 적는다', () => {
  const foot = (url: string) => visible(page(url, out)).match(/출처: GenRank\.com , (.*?)에 시작한 주/)![1];
  assert.equal(foot('method/registry'), '2026년 12월 27일, 2027년 1월 3일');
  assert.equal(foot('boarding/daejeon'), '2026년 12월 27일');
  assert.equal(foot('grooming/daejeon'), '2027년 1월 3일');
  const text = visible(page('grooming/daejeon', out));
  assert.ok(text.includes('AI 답은 2027년 1월 3일에 시작한 주까지 4주 동안'));
  assert.ok(text.includes('1월 3일 주 AI 답') && !text.includes('12월 27일'));
  assert.match(visible(page('method/registry', out)), /며칠 맡기기 [^/]*?2026년 12월 27일에 시작한 주까지 미용 맡기기 [^/]*?2027년 1월 3일에 시작한 주까지/);
});

test('방법 화면은 두 업종의 기준일, 출처, AI 서비스를 모두 반영한다', () => {
  const html = page('method/registry', out);
  const text = visible(html);
  const boarding = JSON.parse(readFileSync(path.join(tmp, 'pets-boarding/index.json'), 'utf8'));
  const services = new Set([...Object.keys(boarding.services), ...Object.keys(index.services)]);
  assert.ok(text.includes(`질문을 AI ${services.size}곳에 묻고`));
  assert.ok(text.includes('새 AI 1'));
  // 두 업종이 쓴 미용업 파일이 다르면 둘 다 적는다
  const rows = html.match(/<tr[\s\S]*?<\/tr>/g)!.map(visible).filter((r) => r.includes('미용업'));
  assert.ok(rows.some((r) => r.includes('12,345') && r.includes('2027-01-05')) && rows.some((r) => r.includes('2026-12-24')));
  assert.ok(text.includes('미용업은 2027년 1월 5일'));
});

test('두 업종을 함께 만들면 자료가 모두 있는 동네에서만 서로 오간다', () => {
  const slugs = (['boarding', 'grooming'] as const).map((k) => readdirSync(path.join(tmp, `pets-${k}`)).map((f) => f.replace('.json', '')).filter((f) => f !== 'index'));
  for (const slug of new Set(slugs.flat())) {
    const both = slugs.every((s) => s.includes(slug));
    for (const [i, own] of (['boarding', 'grooming'] as const).entries()) {
      if (!slugs[i].includes(slug)) continue;
      for (const k of ['boarding', 'grooming']) assert.equal(page(`${own}/${slug}`, out).includes(`<a class="${k}" href="/any-repo/${k}/${slug}/"`), both, slug);
    }
  }
});
