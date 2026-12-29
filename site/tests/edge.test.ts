// 지금 자료에는 드문 상태를 만들어 빌드한다: 확인된 곳 0, 전화 없음, 좌표 없음, 업종마다 다른 측정 주.
import assert from 'node:assert/strict';
import { cpSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { astroBuild, badLinks, page, site, visible } from './helpers.ts';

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
edit('daejeon', (d) => {
  d.names = d.names.filter((n: any) => n.class !== 'registered_open');
  d.places = d.places.filter((p: any) => p.class !== 'registered_open');
  d.counts.total -= d.counts.registered_open;
  d.counts.registered_open = d.counts.partial.registered_open = 0;
  for (const c of [d.place_counts, d.place_counts.partial, d.place_counts.names]) c.registered_open = 0;
});
let blank = '';
edit('gwangju', (d) => {
  const p = d.places.find((x: any) => x.class === 'registered_open');
  blank = p.name;
  Object.assign(p.record, { phone: null, lat: null, lon: null, nearest_vet: null, years: null, address: '전남광주통합특별시' });
});
// 미용만 새 주로 바뀐 경우
const groom = path.join(tmp, 'pets-grooming');
for (const f of readdirSync(groom)) writeFileSync(path.join(groom, f), JSON.stringify({ ...JSON.parse(readFileSync(path.join(groom, f), 'utf8')), week: '2027-01-03' }));
// GitHub Pages는 저장소 이름이 주소에 붙는다. 끝의 빗금이 없어도 된다
const ADDRESS = 'https://someone.example/any-repo';
astroBuild(out, { DATA_DIR: tmp, SITE_URL: ADDRESS });

test('주소에 저장소 이름이 붙어도 링크, 글꼴, 공유 이미지, 사이트맵이 맞다', () => {
  assert.deepEqual(badLinks(out, `${ADDRESS}/`), []);
  assert.ok(page('', out).includes('href="/any-repo/boarding/daejeon/"') && page('', out).includes(`content="${ADDRESS}/og/home.png"`));
  assert.ok(readFileSync(path.join(out, 'robots.txt'), 'utf8').includes(`Sitemap: ${ADDRESS}/sitemap-index.xml`));
  assert.ok(readFileSync(path.join(out, 'sitemap-0.xml'), 'utf8').includes(`<loc>${ADDRESS}/method/</loc>`));
});

test('확인된 곳이 0인 지역은 빈 칸 대신 할 일을 알려 준다', () => {
  const html = page('boarding/daejeon', out);
  assert.ok(visible(html).includes('등록·영업 기록과 이어진 곳이 없어요'));
  assert.equal(html.includes('<article class="card"'), false);
  assert.equal(html.includes('id="tools"'), false);
  assert.ok(visible(html).includes('확인된 곳 0곳(이름 0개)'));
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
  assert.equal(foot(''), '2026년 12월 27일, 2027년 1월 3일');
  assert.equal(foot('boarding/daejeon'), '2026년 12월 27일');
  assert.equal(foot('grooming/daejeon'), '2027년 1월 3일');
  const text = visible(page('grooming/daejeon', out));
  assert.ok(text.includes('AI 답은 2027년 1월 3일에 시작한 주까지 4주 동안'));
  assert.ok(text.includes('이번 주 AI 답') && !text.includes('12월 27일'));
  assert.match(visible(page('method', out)), /며칠 맡기기 [^/]*?2026년 12월 27일에 시작한 주까지 미용 맡기기 [^/]*?2027년 1월 3일에 시작한 주까지/);
});
