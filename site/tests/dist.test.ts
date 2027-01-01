// 빌드 결과(dist/)를 JSON과 견준다. 먼저 npm run build를 돌려야 한다.
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { SITE } from '../site.config.ts';
import { CHECKLISTS } from '../src/lib/checklist.ts';
import { KIND_LIST, KINDS, loadIndex, loadRegions, loadWords, SHOWN } from '../src/lib/data.ts';
import { byProvince, closedTitle, formatDate, locality, lodgingText, placesAndNames, sameName, spotText } from '../src/lib/view.ts';
import { categoryUrl, questionUrl } from '../src/lib/url.ts';
import { badLinks, dist, facts, page, site, visible } from './helpers.ts';

const ADDRESS = SITE.url + SITE.base;
process.chdir(path.join(dist, '..'));
// 애견호텔은 자료와 판정 기록만 남기고 빌드에서 뺐다. 화면은 kinds, 자료와 판정 표는 stored로 본다. 두 업종을 함께 만드는 빌드는 edge.test.ts가 본다
const stored = KIND_LIST.map((kind) => ({ kind, ...KINDS[kind], index: loadIndex(kind), regions: loadRegions(kind) }));
const kinds = stored.filter((k) => SHOWN.includes(k.kind));
const recorded = stored.flatMap((k) => k.regions.map((r) => ({ kind: k.kind, r })));
const words = loadWords();
const everywhere = kinds.flatMap((k) => k.regions.map((r) => ({ ...k, r, url: `${k.slug}/${r.region.slug}` })));
const htmlFiles = readdirSync(dist, { recursive: true, encoding: 'utf8' }).filter((f) => f.endsWith('.html'));
const count = (text: string, part: string) => text.split(part).length - 1;
/** "12월 27일 주" */
const weekOf = (iso: string) => `${formatDate(iso).replace(/^\d+년 /, '')} 주`;
/** "12월 27일 주까지 4주" */
const spanOf = (iso: string) => `${weekOf(iso)}까지 4주`;
/** 폐업·말소 묶음에서 접혀 있어도 보이는 줄. details 바로 뒤에 둔다 */
const briefsOf = (block: string) => block.match(/<\/details>\s*(<div class="briefs"[^>]*>[\s\S]*?<\/div>)/)?.[1] ?? '';
const meta = (html: string, key: string) => html.match(new RegExp(`<meta (?:name|property)="${key}" content="([^"]*)"`))?.[1] ?? '';

test('새 화면과 등록 확인 화면이 있고, 애견호텔 화면은 없다', () => {
  assert.deepEqual([kinds.map((k) => k.kind), kinds[0].regions.length, words.regions.length], [['grooming'], 49, 49]);
  for (const url of ['', 'method', 'method/registry', 'grooming', 'checklist/grooming', ...words.regions.map((r) => `town/${r.slug}`), ...everywhere.map((x) => x.url)]) {
    assert.ok(existsSync(path.join(dist, url, 'index.html')), url);
  }
  assert.ok(!existsSync(path.join(dist, 'boarding')) && !existsSync(path.join(dist, 'checklist/boarding')) && !readdirSync(path.join(dist, 'og')).some((f) => f.includes('boarding')));
  assert.doesNotMatch(readFileSync(path.join(dist, 'sitemap-0.xml'), 'utf8'), /<loc>[^<]*\/boarding/);
});

test('호텔 1694(단순 합 1729), 미용 2509(단순 합 2567). 지역의 합에서 겹친 수를 빼면 전체와 같다', () => {
  assert.deepEqual(stored.map((k) => k.index.counts.total), [1694, 2509]);
  assert.deepEqual(stored.map((k) => k.index.simple_sum.counts.total), [1729, 2567]);
  for (const { index, regions } of stored) {
    assert.equal(regions.reduce((s, r) => s + r.counts.total, 0), index.counts.total + index.overlap.names);
    assert.equal(regions.reduce((s, r) => s + r.names.length + r.withheld, 0), index.simple_sum.counts.total);
    assert.equal(regions.reduce((s, r) => s + r.place_counts.registered_open, 0), index.simple_sum.place_counts.registered_open);
  }
});

test('등록 확인의 지역 고르기 숫자가 index.json과 같고, 모든 지역으로 이어진다', () => {
  for (const { kind, noun, index, regions } of kinds) {
    const part = page(kind).match(/<main[\s\S]*<\/main>/)![0];
    const text = visible(part);
    assert.ok(text.includes(`AI가 부른 ${noun} 이름은 ${index.counts.total}개, 등록·영업이 확인된 곳은 ${placesAndNames(index.place_counts, 'registered_open')}이에요`));
    assert.equal(text.includes(`사람이 묵는 숙소 ${placesAndNames(index.place_counts, 'human_lodging')}`), index.place_counts.human_lodging > 0);
    assert.ok(text.includes('여러 지역 질문에 함께 나온 곳은 한 번만 셌어요'));
    const links = byProvince(regions).flatMap((p) => p.regions);
    assert.equal(links.length, regions.length);
    for (const r of links) {
      const link = part.match(new RegExp(`<a href="${SITE.base}${kind}/${r.slug}/"[\\s\\S]*?</a>`))![0];
      assert.equal(visible(link).trim().replace(/\s+/g, ' '), `${r.label} ${r.open}곳`);
    }
  }
});

for (const { kind, r, url } of everywhere) {
  test(`${url}: 건수, 카드, 묶음이 JSON과 같다`, () => {
    const html = page(url);
    const text = visible(html);
    // 원 질문 링크는 위쪽에 하나, 카드의 '부른 AI' 줄마다 하나다. 다른 질문으로 가는 것은 없다
    const origin = `href="https://www.genrank.com/ko-kr/q/${encodeURIComponent(r.question.slug)}"`;
    assert.equal(count(html, origin), 1 + r.place_counts.registered_open);
    assert.equal(count(html, 'genrank.com/ko-kr/'), count(html, origin));
    for (const card of html.match(/<article class="card"[\s\S]*?<\/article>/g) ?? []) assert.ok(card.match(/<dt[^>]*>부른 AI<\/dt>[\s\S]*?<\/dd>/)![0].includes(origin));
    assert.ok(text.includes('에 시작한 주까지 4주 동안 측정'));
    const c = r.counts;
    assert.ok(text.includes(`AI가 부른 이름 ${c.total}개 중 등록·영업이 확인된 곳 ${placesAndNames(r.place_counts, 'registered_open').replace('(', ' (')}`));
    const cards = html.match(/<article class="card"[\s\S]*?<\/article>/g) ?? [];
    assert.equal(cards.length, r.place_counts.registered_open);

    // 접힌 묶음마다 줄 수와 적힌 수
    const sizes: Record<string, [entries: number, size: string]> = {};
    for (const k of ['registered_not_open', 'other_pet_license', 'human_lodging', 'other_region'] as const) sizes[k] = [r.place_counts[k], placesAndNames(r.place_counts, k)];
    for (const [k, n] of [['ambiguous', c.ambiguous], ['unverified', c.not_in_ledger_detail.unverified], ['not_business', c.not_in_ledger_detail.not_business]] as const) sizes[k] = [n, `이름 ${n}개`];
    for (const [key, [entries, size]] of Object.entries(sizes)) {
      const block = html.split('<details').find((d) => d.includes(`data-group="${key}"`));
      if (!entries) { assert.equal(block, undefined, key); continue; }
      const hidden = key === 'unverified' ? r.withheld : 0;
      assert.equal(count(block!, '<li'), entries - hidden, key);
      assert.equal(visible(block!).includes(`사람 이름으로 보여 적지 않은 이름 ${hidden}개`), hidden > 0, key);
      assert.ok(visible(block!).includes(size), `${key} ${size}`);
    }

    // 모든 이름이 화면에 있고, 부분 일치는 등록 이름과 함께 나온다
    for (const n of r.names) assert.ok(text.includes(n.name.replace(/\s+/g, ' ')), n.name);
    for (const p of r.places.filter((x) => x.class === 'registered_open')) {
      // 다른 카드가 인용한 AI 문장에도 이 이름이 나올 수 있어, 담기 단추의 이름으로 그 카드를 고른다
      const own = cards.filter((h) => visible(h.match(/data-name="([^"]*)"/)![1]) === visible(p.name));
      const card = own.map(visible).find((t) => t.includes(p.record!.name.replace(/\s+/g, ' ')) || t.includes('등록 이름도 같아요'));
      assert.ok(card, p.name);
      // 부분 일치의 등록 이름은 접힌 곳(details) 밖에 있어야 한다
      const closed = own.map((h) => visible(h.replace(/<details[\s\S]*?<\/details>/, ''))).find((t) => p.match_level !== 'partial' || t.includes(p.record!.name))!;
      assert.equal(closed.includes(`이름이 일부만 맞는 등록 기록이에요. 등록 이름: ${p.record!.name}`), p.match_level === 'partial', p.name);
      for (const n of p.names) assert.ok(card.includes(n), n);
    }

    // 접힌 카드에는 이름, 동, 요약, 담기 단추만 있고 나머지 단추는 펼친 안쪽에 있다
    const asked = Object.keys(loadIndex(kind).services).length;
    for (const h of cards) {
      const closed = h.replace(/<\/summary>[\s\S]*<\/details>/, '');
      assert.ok(!closed.includes('물어볼 것 챙기기') && !closed.includes('지도에서 찾기') && closed.includes('data-pick'));
      assert.match(visible(closed).replaceAll('\u00a0', ' '), new RegExp(`AI ${asked}곳 중 [1-${asked}]곳이 부름`));
      assert.ok(visible(h).includes('물어볼 것 챙기기') && visible(h).includes('지도에서 찾기'));
    }

    // 전화는 있을 때만
    assert.equal(count(html, 'href="tel:'), r.places.filter((p) => p.class === 'registered_open' && p.record!.phone).length);
    assert.ok(!text.includes('번호가 없어요'));

    // 걸러 보기의 근거가 자료와 같고, 스크립트가 꺼져 있어도 목록이 보인다
    const open = r.places.filter((p) => p.class === 'registered_open').map((p) => p.record!);
    const tags = html.match(/<li data-place[^>]*>/g)!;
    assert.equal(tags.length, open.length);
    assert.ok(tags.every((t) => !t.includes('hidden')));
    const sum = (list: (number | undefined)[]) => list.reduce<number>((s, v) => s + (v ?? 0), 0);
    assert.equal(sum(tags.map((t) => Number(t.match(/data-years="(\d+)"/)?.[1] ?? 0))), sum(open.map((o) => o.years ?? 0)));
    assert.equal(sum(tags.map((t) => Number(t.match(/data-vet="(\d+)"/)?.[1] ?? 0))), sum(open.map((o) => o.nearest_vet?.distance_m)));

    // 다른 업종 등록은 있을 때만 말한다
    const also = r.places.filter((p) => p.also_registered.length > 0);
    for (const k of KIND_LIST) assert.equal(count(text, KINDS[k].also), also.filter((p) => p.also_registered.includes(k)).length, k);
    assert.equal(tags.filter((t) => t.includes('data-also')).length, also.length);
    const filters = [...html.matchAll(/data-filter="(\w+)"/g)].map((m) => m[1]);
    assert.deepEqual(filters, kind === 'boarding' ? ['years', 'vet'] : ['years', 'also']);

    // AI 답에 나온 말
    const { answers, 등록: said } = r.answer_terms;
    const week = weekOf(r.week);
    assert.ok(text.includes(said ? `${week} AI 답 ${answers}편 중 ‘등록’이라는 낱말이 든 답은 ${said}편이에요. 낱말만 센 것이라 업체의 등록을 확인해 줬다는 뜻은 아니에요. `
      : `${week} AI 답 ${answers}편에는 ‘등록’이라는 낱말이 없었어요. 아래에서 곳을 고른 뒤, 맡기기 전에 직접 물어보세요. `));
    assert.deepEqual(Object.keys(r.answer_terms), kind === 'boarding' ? ['answers', '등록', '계약서', 'CCTV'] : ['answers', '등록', 'CCTV', '요금표', '자격']);
    for (const [t, n] of Object.entries(r.answer_terms).slice(1)) {
      assert.ok(text.includes(`${t} ${n ? `${r.answer_terms.answers}편 중 ${n}편이 말함` : `${r.answer_terms.answers}편 모두 말하지 않음`}`), t);
    }
  });

  test(`${url}: 이름 아래 줄 문장은 쓰지 않는다`, () => {
    const text = visible(page(url)).replace(/\s/g, '');
    for (const q of r.names.flatMap((n) => n.quotes).filter((q) => q.scope === 'block')) {
      assert.ok(!text.includes(q.text.replace(/\*\*|\s/g, '')), q.text);
    }
  });
}

test('이름표 바로 뒤에 할 일 묶음이 한 번만 있고, 단추 둘이 목록과 확인 목록으로 간다', () => {
  for (const { r, kind, url } of everywhere) {
    const html = page(url), n = r.place_counts;
    const { tag, todo } = facts(html);
    assert.match(tag, new RegExp(`^AI가 부른 이름 ${r.counts.total}개 중 등록·영업이 확인된 곳 ${n.registered_open}곳 \\(이름 ${n.names.registered_open}개\\) `), url);
    assert.ok(n.registered_open > 1, `${url}: 0곳과 1곳은 edge.test.ts에서 본다`);
    assert.deepEqual(todo, [
      ['button solid', '#open', `확인된 ${n.registered_open}곳에서 고르기`],
      ['button', `${SITE.base}checklist/${KINDS[kind].slug}/?region=${r.region.slug}`, '직접 물어볼 다섯 가지'],
    ], url);
    for (const once of ['‘등록’이라는 낱말이', '맡기기 전에 직접 물어보세요.', '낱말만 센 것이라', 'class="todo"', 'id="open"']) assert.ok(count(html, once) <= 1, `${url} ${once}`);
  }
});

test('지점이 분명하지 않은 폐업 기록은 정하지 못한 이름에 등록 이름과 함께 나온다', () => {
  let seen = 0;
  for (const { r, url } of everywhere) {
    const block = (key: string) => visible(page(url).split('<details').find((d) => d.includes(`data-group="${key}"`)) ?? '');
    for (const n of r.names.filter((x) => x.ambiguous_reason === 'closed_branch_unclear')) {
      seen += 1;
      const name = n.candidates[0].name.replace(/\s+/g, ' ');
      assert.ok(block('ambiguous').includes(`같은 상호의 ${n.candidates[0].status} 기록이 있어요(등록 이름 ${name}`), n.name);
      assert.ok(!block('registered_not_open').includes(name) || r.places.some((p) => p.record?.name === n.candidates[0].name), n.name);
    }
  }
  assert.ok(seen > 0);
  assert.ok(visible(page('method/registry')).includes('폐업 표시는 이름 전체와 지점이 맞을 때만 붙여요. 업종 말을 떼어야 같은 이름이면 위치까지 맞아야 해요.'));
});

test('폐업·말소 묶음은 접혀 있어도 동과 날짜가 보이고, 가게가 폐업했다고 말하지 않는다', () => {
  let seen = 0;
  for (const { r, url } of everywhere) {
    const block = page(url).split('<details').find((d) => d.includes('data-group="registered_not_open"'));
    for (const p of r.places.filter((x) => x.class === 'registered_not_open')) {
      seen += 1;
      const folded = visible(briefsOf(block!));
      const { dong } = locality(p.record!.address);
      // 휴업에는 날짜가 없다. 폐업·말소에는 반드시 있다
      const on = p.record!.closed_on;
      assert.equal(on === null, p.record!.status === '휴업', p.name);
      assert.ok(dong && folded.includes([`${p.name}:`, dong, on && formatDate(on), p.record!.status].filter(Boolean).join(' ')), p.name);
      const tail = p.location_check === 'none' ? '이름이 같은 다른 곳일 수 있으니 맡기기 전에 전화로 확인하세요.' : '지금 문을 열었는지는 맡기기 전에 전화로 확인하세요.';
      assert.ok(visible(block!).includes(`${[dong, on && formatDate(on)].filter(Boolean).join(', ')}). ${spotText(p)}. ${tail}`), p.name);
      // 견주지 못한 이름은 접혀 있어도 그 이름 바로 뒤에서 말한다
      const line = briefsOf(block!).split('<span').map((x) => visible(`<span${x}`));
      const at = line.findIndex((x) => x.trim().startsWith(`${p.name.replace(/\s+/g, ' ')}:`));
      assert.ok(line[at + 1]?.trim().startsWith(spotText(p)), p.name);
    }
    assert.ok(!visible(page(url)).includes('폐업·말소 기록이 나온 곳'), url);
  }
  assert.ok(seen > 0);
  const method = visible(page('method/registry'));
  for (const said of ['같은 이름의 등록 기록이 폐업·말소·휴업', '같은 시·군·구의 다른 동에 같은 상호의 폐업 기록만 있으면 그 기록이 나와요.']) assert.ok(method.includes(said), said);
});

test('폐업·말소의 위치 확인은 세 가지 말로만 하고, 견준 기록이 없으면 확인하지 못했다고 한다', () => {
  assert.equal(spotText({}), spotText({ location_check: 'none' }));
  assert.equal(spotText({}), '같은 곳인지 위치로 확인하지 못했어요');
  const names = everywhere.flatMap(({ r }) => r.names.filter((n) => n.class === 'registered_not_open'));
  assert.ok(names.every((n) => ['answer', 'name', 'none'].includes((n as any).location_check)));
  const text = visible(page('method/registry'));
  const sum = (key: 'checked' | 'unchecked') => kinds.reduce((s, k) => s + k.index.closed_checked[key], 0);
  assert.equal(sum('checked') + sum('unchecked'), kinds.reduce((s, k) => s + k.index.counts.registered_not_open, 0));
  assert.ok(text.includes(`이름은 ${sum('checked') + sum('unchecked')}개예요. 위치를 견줘 맞은 ${sum('checked')}개와 확인하지 못한 ${sum('unchecked')}개를`));
});

const table = (file: string) => {
  const [head, ...lines] = readFileSync(path.join(site, '../research', file), 'utf8').trim().split(/\r?\n/).map((l) => l.split('\t'));
  // 따옴표로 싼 칸은 벗긴다
  return lines.map((l) => Object.fromEntries(head.map((h, i) => [h, (l[i] ?? '').replace(/^"([\s\S]*)"$/, '$1').replace(/""/g, '"')])));
};
const VERDICTS = ['맞음', '틀림', '확인 못 함'];

test('방법 화면의 폐업·말소 123개와 19개 결과가 판정 표와 같다', () => {
  const rows = ['closed-review-20261227.tsv', 'closed-review-rest-20261227.tsv'].flatMap(table);
  const [right, unknown] = ['맞음', '확인 못 함'].map((v) => rows.filter((r) => r.verdict === v).length);
  const wrong = rows.length - right - unknown;
  const reopened = rows.filter((r) => r.reason.startsWith('다시 등록해 영업 중')).length;
  // 같은 곳의 다른 등록이 아니라 AI가 말한 다른 지점이 영업 중인 것은 따로 센다
  const branch = rows.filter((r) => r.verdict === '틀림' && r.reason.startsWith('다른 곳') && r.reason.includes('영업 중')).length;
  assert.deepEqual([rows.length, right, wrong, unknown, reopened, branch], [123, 50, 10, 63, 6, 1]);
  const text = visible(page('method/registry'));
  assert.ok(text.includes(`첫 시험의 지역에서 폐업·말소로 나온 이름 ${rows.length}개는 표본을 뽑지 않고 모두 같은 방법으로 대조했어요. ${right}개는 위치가 맞았고, ${wrong}개는 틀렸고, ${unknown}개는 위치를 견줄 수 없어 확인하지 못했어요. 틀린 ${wrong}개는 고쳤어요. 그중 ${reopened}개는 같은 곳이 다른 등록으로 영업 중이었고, ${branch}개는 AI가 말한 다른 지점이 영업 중이었어요.`));
  const later = table('closed-review-20261228.tsv');
  const [ok, no, unsure] = VERDICTS.map((v) => later.filter((r) => r.verdict === v).length);
  assert.deepEqual([ok + no + unsure, no], [later.length, 0]);
  assert.ok(text.includes(`둘째 시험의 미용 ${new Set(sample('second').map((r) => r.region)).size}개 지역에서 폐업·말소로 나온 이름 ${later.length}개도 모두 대조했어요. ${ok}개는 위치가 맞았고, 틀린 것은 없었고, ${unsure}개는 확인하지 못했어요.`));
});

test('하나씩 대조하고도 정하지 못한 이름은 후보를 영업 상태와 함께 보여 준다', () => {
  const found = everywhere.flatMap((x) => x.r.names.filter((n) => n.override?.action === 'doubt').map((n) => ({ ...x, n })));
  assert.ok(found.length > 0);
  for (const { url, n } of found) {
    const block = visible(page(url).split('<details').find((d) => d.includes('data-group="ambiguous"'))!);
    const said = n.candidates.length > 1 ? '후보가 되는 등록 기록' : sameName(n.name, n.candidates[0].name) ? '같은 이름의 등록 기록이 있지만 AI 답과 동네가 달라요' : '이름이 일부만 맞는 등록 기록';
    assert.ok(n.candidates.length > 0 && block.includes(`${n.name} ${said}: ${n.candidates[0].name}`), n.name);
    for (const c of n.candidates) assert.ok(block.includes(`${c.name}(${c.open ? '영업 중' : c.status}`), c.name);
  }
});

test('적지 않은 이름은 수만 있고, 인용문과 화면에 휴대전화 번호가 없다', () => {
  const text = visible(page('method/registry'));
  const hidden = kinds.reduce((s, k) => s + k.index.withheld, 0);
  assert.ok(hidden > 0 && text.includes(`사람 이름만 적힌 것으로 보이는 이름 ${hidden}개는 적지 않고 수에만 넣었어요. AI 답에서 옮긴 문장에 휴대전화 번호가 있으면 가렸어요.`));
  const mobile = /(?<![\d.])(?:\+?82[-.()\s]*0?[)\s]*|0)1[016789][-.)\s~]*\d{3,4}[-.\s~]*\d{4}(?!\d)/;
  assert.match('010-1234' + '-5678', mobile);
  const masked = everywhere.filter(({ r }) => r.names.some((n) => n.quotes.some((q) => q.text.includes('○○○○'))));
  assert.ok(masked.some(({ url }) => visible(page(url)).includes('010-○○○○-○○○○')));
  for (const f of htmlFiles) assert.doesNotMatch(visible(readFileSync(path.join(dist, f), 'utf8')), mobile, f);
});

test('방법 화면의 하나씩 대조해 고친 이름이 자료와 같다', () => {
  const text = visible(page('method/registry'));
  const fixed = kinds.flatMap((k) => k.regions).flatMap((r) => r.names.filter((n) => n.override));
  assert.equal(fixed.length, kinds.reduce((s, k) => s + k.index.simple_sum.overrides.total, 0));
  assert.deepEqual(kinds.map((k) => k.index.fixed.length), kinds.map((k) => k.index.overrides.total));
  // 화면은 두 지역에 함께 나온 이름을 한 번만 센다(멍무: 대구, 대구 수성구)
  const once = kinds.flatMap((k) => k.index.fixed);
  assert.equal(once.reduce((s, f) => s + f.regions.length, 0), fixed.length);
  assert.ok(text.includes(`하나씩 대조해 고친 이름 ${once.length}개`));
  assert.ok(text.includes(`${once.filter((f) => f.action === 'cut').length}개는 이은 기록을 끊어`));
  // 목록은 접어 두고, 개수와 설명은 밖에 둔다
  const html = page('method/registry');
  const list = html.match(/<details class="where fixes"[^>]*>[\s\S]*?<\/details>/)![0];
  assert.ok(!/^<details[^>]* open/.test(list) && list.split('<li').length - 1 === once.length);
  for (const n of fixed) assert.ok(visible(list).includes(n.name), n.name);
  const outside = visible(html.replace(list, ''));
  assert.ok(outside.includes(`하나씩 대조해 고친 이름 ${once.length}개`) && outside.includes('모든 이름을 대조한 것은 아니어서'));
});

test('방법 화면에 업종별 숫자, 교차 수, 부분 일치 시험의 경위가 있다', () => {
  const text = visible(page('method/registry'));
  for (const { short, index, regions } of kinds) {
    for (const k of ['registered_open', 'registered_not_open', 'other_pet_license', 'human_lodging', 'other_region'] as const) {
      assert.ok(text.includes(`${short} ${placesAndNames(index.place_counts, k)}`), `${short} ${k}`);
    }
    assert.ok(text.includes(`${short} 이름 ${index.counts.total}개`));
    assert.ok(text.includes(`기준으로는 ${index.also_registered}곳에`));
    assert.ok(index.also_registered <= regions.flatMap((r) => r.places).filter((p) => p.also_registered.length > 0).length);
  }
  assert.ok(text.includes('여러 지역 질문에 함께 나온 곳은 한 번만 셌어요. 같은 곳이 좁은 지역 질문에서는 ‘다른 지역’으로, 넓은 지역 질문에서는 ‘확인된 곳’으로'));
  assert.ok(text.includes('규칙을 멈춘 뒤 표본을 먼저 고정하고') && text.includes('규칙을 만든 AI 도구(Claude)가 AI 답의 동네와 등록 주소를 대조해 판정했어요. 사람이 따로 검수하지는 않았어요.'));
  assert.ok(text.includes('호텔 9개와 미용 4개는 자료에 있는데 놓친 것이었어요.') && text.includes('바꾼 뒤에는 미용만 쟀고, 호텔은 재지 않았어요.'));
  assert.ok(!text.includes('얼마나 맞는지는 재지') && text.includes('두 시험의 차이를 규칙이 좋아졌다는 뜻으로 읽을 수는 없어요.'));
  assert.ok(text.includes('그래서 둘째 시험과 검수 뒤에 두 가지를 더 바꿨고, 그 뒤에는 재지 않았어요.'));
  // 묶음 안의 자료로 셀 수 없는 숫자는 적지 않는다
  for (const gone of ['27개 중', '33개 지역', '31개 지역', '무작위 10곳', '9곳은', '0.9%', '1.0%']) assert.ok(!text.includes(gone), gone);
  assert.ok(!text.includes('시험할 계획') && !text.includes('이름 100개'));
  assert.ok(text.includes('그런 곳이 하나뿐일 때만 잇고, 일부만 맞은 이름으로 적었어요. 그래도 ‘광명점’을 ‘광명소하점’에 잇는 것처럼 다른 지점일 수 있어서, 등록 이름을 함께 보여 줘요.'));
  const groomLodging = kinds.find((k) => k.kind === 'grooming')!.index.place_counts.names.human_lodging;
  assert.ok(text.includes(lodgingText(groomLodging)));
  assert.equal(text.includes('미용으로 부른 이름에서는 나오지 않았어요'), groomLodging === 0);
});

const TRIALS = { first: 'accuracy-sample-20261227.tsv', second: 'accuracy-sample-20261228.tsv', third: 'accuracy-sample-20261230.tsv' };
const sample = (which: keyof typeof TRIALS) => table(TRIALS[which]);

test('방법 화면의 세 시험 결과가 판정해 둔 표본과 같고, 합치지 않는다', () => {
  const tables = page('method/registry').match(/<table class="trial"[\s\S]*?<\/table>/g)!;
  assert.equal(tables.length, 3);
  (['first', 'second', 'third'] as const).forEach((which, i) => {
    const want: string[][] = [];
    for (const [kind, short] of [['boarding', '호텔'], ['grooming', '미용']]) {
      for (const [stage, said] of [['exact', '같은 이름으로 이은'], ['partial', '일부만 맞아 이은'], ['missing', which === 'third' ? '찾거나 정하지 못했다고 한' : '찾지 못했다고 한']]) {
        const rows = sample(which).filter((r) => r.kind === kind && r.stage === stage);
        if (rows.length) want.push([`${short}, ${said} ${rows.length}개`, ...VERDICTS.map((v) => String(rows.filter((r) => r.verdict === v).length))]);
      }
    }
    const shown = tables[i].match(/<tbody[^>]*>[\s\S]*<\/tbody>/)![0].split('</tr>').slice(0, -1).map((tr) => tr.match(/<t[hd][^>]*>[\s\S]*?<\/t[hd]>/g)!.map((c) => visible(c).trim()));
    assert.deepEqual(shown, want, which);
    assert.equal(want.reduce((s, [, ...n]) => s + n.reduce((a, b) => a + Number(b), 0), 0), sample(which).length);
  });
  assert.deepEqual([sample('first').length, sample('second').length, sample('third').length], [160, 60, 90]);
});

test('방법 화면의 두 시험 설명에 적은 수가 표본, 자료와 같다', () => {
  const text = visible(page('method/registry'));
  const wrong = (which: 'first' | 'second') => sample(which).filter((r) => r.verdict === '틀림');
  const now = (r: Record<string, string>) => recorded.find((x) => x.kind === r.kind && x.r.region.slug === r.region)!.r.names.find((n) => n.name === r.name)!;
  // 나중에 규칙이 스스로 잇지 않게 된 것은 고침 없이 찾지 못한 이름으로, 스스로 찾게 된 것은 고침 없이 확인된 곳으로 나온다
  // 잘못 이었던 이름이 나중에 다른 이름의 영업 중 기록을 스스로 찾은 것도 고쳐진 것이다(헬로멍: 헬로멍멍 → Hello멍)
  const settled = (r: Record<string, string>) => now(r).override || (r.stage === 'missing' ? now(r).class === 'registered_open' : now(r).detail === 'unverified' || (now(r).class === 'registered_open' && now(r).record!.name !== r.record_name));
  assert.deepEqual(wrong('first').filter((r) => !settled(r)).map((r) => r.name), []);
  const moved = wrong('first').filter((r) => now(r).override?.action === 'doubt' && now(r).candidates.length === 1 && sameName(r.name, now(r).candidates[0].name));
  assert.ok(moved.every((r) => r.kind === 'grooming'));
  assert.ok(text.includes(`틀린 ${wrong('first').length}개는 모두 고쳤어요. 그중 미용 ${moved.length}개는 같은 이름의 등록 기록이 하나 있지만 AI 답과 동네가 달라서`));
  assert.deepEqual(wrong('second').filter((r) => !settled(r)).map((r) => r.name), []);
  const doubt = wrong('second').filter((r) => now(r).override?.action === 'doubt');
  assert.ok(text.includes(`둘째 시험의 틀린 ${wrong('second').length}개는 모두 고쳤어요. 그중 ${doubt.length}개는 후보가 두 곳이라`));
  assert.ok(text.includes(`새로 받은 미용 ${new Set(sample('second').map((r) => r.region)).size}개 지역에서 ${sample('second').length}개를`));
  assert.ok(text.includes('세 가지를 바꿨어요.') && text.includes('겹친 말이 지점 이름이나 ‘2호점’ 같은 호점뿐이면 잇지 않아요.'));
  const partial = (which: 'first' | 'second') => sample(which).filter((r) => r.kind === 'grooming' && r.stage === 'partial' && r.verdict === '맞음');
  const byName = (which: 'first' | 'second') => partial(which).filter((r) => /^이름(의|에) /.test(r.reason)).length;
  assert.ok(text.includes(`맞음 ${partial('second').length}개 중 ${byName('second')}개는 AI 답에 적힌 위치가 아니라 이름에 든 동네로만 판정했어요. 첫 시험의 미용에도 그런 것이 ${partial('first').length}개 중 ${byName('first')}개 있어요.`));
  const missed = wrong('second').filter((r) => r.stage === 'missing').length;
  assert.ok(text.includes(`찾지 못했다고 한 이름의 틀림 ${missed}개는 자료에 있는데 놓친 것이에요.`));
  // 공개 README에 직접 적은 수. 저장소에서는 public/에, 공개 묶음에서는 맨 위에 있다
  const readme = readFileSync([path.join(site, '../public/README.md'), path.join(site, '../README.md')].find((f) => existsSync(f))!, 'utf8');
  for (const said of [
    `틀린 ${wrong('first').length}개는 모두 고쳤습니다. 그중 미용 ${moved.length}개는 같은 이름의 등록 기록이 하나 있지만 AI 답과 동네가 달라서`,
    '규칙 세 가지를 바꿨습니다.', '겹친 말이 지점 이름이나 "2호점" 같은 호점뿐이면 잇지 않습니다.',
    `맞음 ${partial('second').length}개 중 ${byName('second')}개는 AI 답에 적힌 위치가 아니라 이름에 든 동네로만 판정했습니다. 첫 시험의 미용에도 그런 것이 ${partial('first').length}개 중 ${byName('first')}개 있습니다.`,
    `둘째 시험의 틀린 ${wrong('second').length}개는 모두 고쳤습니다. 그중 ${doubt.length}개는`,
    '바꾼 뒤에는 미용만 쟀고, 호텔은 재지 않았습니다.', '둘째 시험과 검수 뒤에 이 두 가지를 더 바꿨고, 그 뒤에는 재지 않았습니다.',
    `첫 시험과 둘째 시험의 표에서 사람 이름으로 보이는 이름 ${[...sample('first'), ...sample('second')].filter((r) => r.name === '(사람 이름으로 보여 적지 않음)').length}개는 가렸습니다.`,
  ]) assert.ok(readme.includes(said), said);
});

test('셋째 시험의 새 연결과 고친 수가 판정 표, 자료와 같다', () => {
  const text = visible(page('method/registry'));
  const readme = readFileSync([path.join(site, '../public/README.md'), path.join(site, '../README.md')].find((f) => existsSync(f))!, 'utf8');
  const links = table('new-links-20261230.tsv');
  const now = (r: Record<string, string>) => recorded.find((x) => x.kind === r.kind && x.r.region.slug === r.region)!.r.names.find((n) => n.name === r.name)!;
  for (const r of links) assert.equal(now(r).class, 'registered_open', r.name);
  const count = (part: string) => VERDICTS.map((v) => links.filter((r) => r.part === part && r.verdict === v).length);
  const said = (n: number[]) => `맞음 ${n[0]}, 틀림 ${n[1]}, 확인 못 함 ${n[2]}`;
  for (const t of [text, readme]) {
    assert.ok(t.includes(`새로 이은 이름은 모두 ${links.length}개`));
    assert.ok(t.includes(`떼어 둔 지역의 6개는 ${said(count('떼어 둔 지역'))}`) && t.includes(`규칙을 만든 지역의 20개는 Codex가 스스로 판정해 ${said(count('규칙을 만든 지역'))}`));
  }
  const drawn = new Set(sample('third').map((r) => `${r.kind} ${r.region} ${r.name}`));
  assert.ok(links.every((r) => !drawn.has(`${r.kind} ${r.region} ${r.name}`)));
  const wrong = sample('third').filter((r) => r.verdict === '틀림');
  const missed = wrong.filter((r) => r.stage === 'missing');
  const linked = missed.filter((r) => now(r).class === 'registered_open');
  assert.deepEqual([wrong.length - missed.length, missed.length, linked.length], [1, 11, 10]);
  assert.ok(wrong.filter((r) => r.stage !== 'missing').every((r) => now(r).detail === 'unverified'));
  assert.ok(text.includes(`틀림 ${missed.length}개는 자료에 있는데 놓친 것이에요. 지금도 놓치는 이름이 적지 않아요. ${linked.length}개는 하나씩 이었고, 1개는`));
});

test('방법 화면의 지역 이름은 시·도별로 묶어 접어 둔다', () => {
  const html = page('method/registry');
  const folded = html.match(/<details class="where"[\s\S]*?<\/details>/g)!;
  assert.equal(folded.length, kinds.length);
  kinds.forEach(({ regions, choice }, i) => {
    const text = visible(folded[i]);
    assert.ok(!folded[i].startsWith('<details class="where" open') && text.includes(`${choice} 지역 이름 보기`));
    for (const p of byProvince(regions)) assert.ok(text.includes(`${p.name} ${p.regions.map((r) => r.label).join(', ')}`), p.name);
  });
});

test('휴업 기록이 있는 지역만 묶음 제목에 휴업이 들어간다', () => {
  let paused = 0;
  for (const { r, url } of everywhere) {
    const block = page(url).split('<details').find((d) => d.includes('data-group="registered_not_open"'));
    if (!block) continue;
    const has = r.places.some((p) => p.class === 'registered_not_open' && p.record!.status === '휴업');
    paused += Number(has);
    assert.equal(visible(block.split('</summary>')[0]).includes('같은 이름의 등록 기록이 폐업·말소·휴업 '), has, url);
  }
  assert.ok(paused > 0);
});

test('다른 업종과 다른 지역은 이름 전체가 같거나 하나씩 대조한 것만 이어지고, 일부만 맞는 기록은 후보로도 나오지 않는다', () => {
  let linked = 0;
  for (const { r, url } of everywhere) {
    for (const p of r.places) {
      if (p.match_level === 'partial') assert.ok(p.class === 'registered_open' || p.detail === 'human_lodging', p.name);
      linked += Number(p.class === 'other_pet_license' || p.detail === 'other_region');
    }
    const text = visible(page(url));
    assert.ok(!text.includes('이름이 일부만 맞는 다른 업종') && !text.includes('이름이 일부만 맞는 다른 지역'), url);
  }
  assert.ok(linked > 0);
});

test('쓰지 않기로 한 말이 화면, 제목, 설명에 없다', () => {
  const banned = ['미등록', '무허가', '불법', '가짜', 'AI 기반', '한눈에', '스마트한', '인사이트'];
  for (const f of htmlFiles) {
    const html = readFileSync(path.join(dist, f), 'utf8');
    for (const word of banned) assert.ok(!html.includes(word), `${f}: ${word}`);
  }
});

test('AI 도구가 한 판정을 사람이 했다고 적지 않는다', () => {
  // AI 답을 그대로 옮긴 문장은 우리 말이 아니라서 뺀다. 자료의 고친 까닭은 화면에 나오지 않지만 함께 공개하므로 같이 본다
  const quotes = everywhere.flatMap((x) => x.r.names.flatMap((n) => n.quotes.map((q) => visible(q.text)))).sort((a, b) => b.length - a.length);
  const wrong = /사람이 (?:하나씩 |직접 )?(?:고[친쳐]|확인|이은|이었|보고|본 |봤|판정|대조)|눈으[로]|눈 확[인]|보고[서] \d/;
  assert.match('사람이 ' + '고친 이름', wrong);
  for (const f of htmlFiles) {
    let text = visible(readFileSync(path.join(dist, f), 'utf8'));
    if (wrong.test(text)) for (const q of quotes) text = text.replaceAll(q, ' ');
    assert.doesNotMatch(text, wrong, f);
  }
  for (const { r } of everywhere) for (const n of r.names) assert.doesNotMatch(n.override?.reason ?? '', wrong, n.name);
  assert.ok(visible(page('method/registry')).includes('사람이 따로 검수하지는 않았어요.'));
});

test('모든 화면에 출처와 기준일이 있다', () => {
  for (const f of htmlFiles) {
    const html = readFileSync(path.join(dist, f), 'utf8');
    assert.match(html, /<a href="https:\/\/genrank\.com"[^>]*>출처: GenRank\.com<\/a>/, f);
    // 등록 자료를 쓰지 않는 화면에는 그 출처 대신 네 주를 적는다
    if (/^(grooming|checklist|method.registry)/.test(f)) assert.ok(visible(html).includes('행정안전부 지방행정 인허가 데이터'), f);
    else assert.ok(visible(html).includes('출처: GenRank.com , 2026년 12월 6일, 13일, 20일, 27일에 시작한 네 주'), f);
  }
});

test('검색 노출: 제목·설명이 서로 다르고 대표 주소, 사이트맵, 미리보기가 맞다', () => {
  const pages = htmlFiles.filter((f) => f !== '404.html').map((f) => ({ url: `/${f.replaceAll('\\', '/').replace(/index\.html$/, '')}`, html: readFileSync(path.join(dist, f), 'utf8') }));
  const titles = pages.map((p) => p.html.match(/<title>([^<]*)/)![1]);
  assert.equal(new Set(titles).size, pages.length);
  assert.equal(new Set(pages.map((p) => meta(p.html, 'description'))).size, pages.length);
  const map = readFileSync(path.join(dist, 'sitemap-0.xml'), 'utf8');
  for (const p of pages) {
    const url = new URL(p.url.slice(1), ADDRESS).href;
    assert.ok(p.html.includes(`<link rel="canonical" href="${url}"`), url);
    assert.ok(map.includes(`<loc>${url}</loc>`), url);
    const image = readFileSync(path.join(dist, new URL(meta(p.html, 'og:image')).pathname.slice(SITE.base.length)));
    assert.deepEqual([image.readUInt32BE(16), image.readUInt32BE(20)], [1200, 630]);
  }
  for (const { noun, r } of everywhere) assert.ok(titles.some((t) => t.includes(`${noun}, 등록·영업 확인 ${r.place_counts.registered_open}곳`)));
  assert.ok(readFileSync(path.join(dist, 'robots.txt'), 'utf8').includes(`${ADDRESS}sitemap-index.xml`));
});

test('첫 화면과 확인 목록의 GenRank 링크가 자료의 질문과 분야를 가리킨다', () => {
  for (const { kind, short, regions } of kinds) {
    // 분야 이름은 자료의 질문 이름에서 "--" 앞이고, 업종마다 하나뿐이다
    const [category, ...more] = new Set(regions.map((r) => r.question.slug.split('--')[0]));
    assert.deepEqual([category, more], [`services-pets-${kind}`, []]);
    for (const r of regions) assert.equal(r.question.slug, `${category}--${r.region.slug}`);
    const link = `<a href="https://www.genrank.com/ko-kr/c/${category}"`;
    assert.equal(link, `<a href="${categoryUrl(regions[0].question.slug)}"`);

    const home = page(kind);
    const list = page(`checklist/${kind}`);
    for (const html of [home, list]) {
      assert.ok(html.includes(link));
      assert.ok(visible(html).includes(`반려동물 ${short} 분야 에 있는 지역 질문 ${regions.length}개에 AI가 답하면서 부른 것이에요.`));
    }
    // 지역마다 하나씩이고, 어수선하지 않게 접어 둔다
    const folded = home.match(/<details[^>]*>[\s\S]*?<\/details>/)![0];
    assert.ok(!folded.startsWith('<details open'));
    assert.equal(count(home, 'genrank.com/ko-kr/q/'), regions.length);
    for (const r of byProvince(regions).flatMap((p) => p.regions)) assert.ok(visible(folded.split(`href="${questionUrl(`${category}--${r.slug}`)}"`)[1].split('</a>')[0].replace(/^[^>]*>/, '')).startsWith(r.label), r.slug);
  }
});

test('이름과 수 옆에는 4주를, 답의 낱말과 옮긴 말 옆에는 그 한 주를 적는다', () => {
  for (const { r, url } of everywhere) {
    // 4주라고 적으려면 자료가 정말 4주여야 한다
    assert.equal((Date.parse(r.week) - Date.parse(r.from_week)) / 86400000, 21, url);
    const span = spanOf(r.week);
    const html = page(url);
    const text = visible(html);
    assert.ok(text.includes(`등록·영업이 확인된 곳 ${placesAndNames(r.place_counts, 'registered_open').replace('(', ' (')} ${span} 동안 측정한 답에서 센 수예요.`), url);
    const quoted = html.includes('<blockquote');
    if (r.place_counts.registered_open) assert.ok(text.includes(`등록·영업이 확인된 곳 ${r.place_counts.registered_open} ${span} 동안 측정한 답에서 AI가 부른 곳이에요. 동네별 가나다순이고, 순위나 추천이 아니에요.${quoted ? ` 카드에 옮긴 AI의 말은 ${weekOf(r.week)} 답에 있던 것이에요.` : ''}`), url);
    if (r.counts.total > r.counts.registered_open) assert.ok(text.includes(`확인이 필요한 이름 ${r.counts.total - r.counts.registered_open}개 ${span} 동안 측정한 답에서 AI가 부른 이름이에요.`), url);
    // 카드마다 되풀이하지 않는다
    for (const card of html.match(/<article class="card"[\s\S]*?<\/article>/g) ?? []) assert.ok(!visible(card).includes(span), url);
  }
  for (const { kind, noun, index, regions } of kinds) {
    assert.ok(regions.every((r) => r.week === index.week));
    const span = spanOf(index.week);
    const home = visible(page(kind));
    assert.ok(home.includes(`GenRank가 ${span} 동안 측정한 답에서 AI가 부른 ${noun} 이름은 ${index.counts.total}개`));
    assert.ok(home.includes(`숫자는 ${span} 동안 측정한 답에서 AI가 부른 이름 가운데 등록·영업이 확인된 곳이에요.`));
    assert.ok(visible(page(`checklist/${kind}`)).includes(`AI가 답하면서 부른 것이에요. ${span} 동안 측정했어요.`));
    assert.ok(visible(page('method/registry')).includes(`${span} 동안 측정한 답에서 센 수예요.`));
  }
});

test('갱신은 저절로 되지 않는다고 적고, 방법 화면과 README가 같은 순서를 말한다', () => {
  const text = visible(page('method/registry'));
  assert.ok(text.includes(`저절로 바뀌지 않아요.`) && text.includes(`지금은 ${spanOf(kinds[0].index.week)} 자료예요.`));
  assert.ok(text.includes(`같은 지역 질문 ${everywhere.length}개의 답을 받아 저장해요.`));
  const readme = readFileSync([path.join(site, '../public/README.md'), path.join(site, '../README.md')].find((f) => existsSync(f))!, 'utf8');
  const part = readme.split('## 새 측정 주로 갱신하기')[1].split('\n## ')[0];
  assert.deepEqual([...part.matchAll(/^\d\. \*\*([^*]+)\.\*\*/gm)].map((m) => m[1]), ['GenRank 답', '등록 자료', '이름 잇기', '대조', '시험과 빌드', '올리기']);
  for (const t of [text, readme]) assert.ok(!/자동(으로)? ?갱신|자동으로 (바뀌|새로)/.test(t));
  // 심사와 검색에서 앞부분만 읽혀도 실행 방법과 API 경로가 보여야 한다
  const heads = [...readme.matchAll(/^## (.+)$/gm)].map((m) => m[1]);
  assert.deepEqual(heads.slice(0, 2), ['실행 방법', '쓴 GenRank API 경로']);
  const scripts = JSON.parse(readFileSync(path.join(site, 'package.json'), 'utf8')).scripts;
  for (const name of ['build', 'test', 'preview']) assert.ok(scripts[name] && readme.split('## 쓴 GenRank API 경로')[0].includes(name === 'test' ? 'npm test' : `npm run ${name}`), name);
});

test('스크립트를 받지 못했을 때와 꺼져 있을 때의 안내가 있다', () => {
  for (const f of htmlFiles) {
    const html = readFileSync(path.join(dist, f), 'utf8');
    assert.ok(html.indexOf("classList.add('script-failed')") > 0 && html.indexOf("classList.add('script-failed')") < html.indexOf('<body'), f);
    assert.ok(visible(html).includes('화면의 일부를 받지 못해 단추가 눌리지 않을 수 있어요. 연결을 확인하고 새로 고침해 주세요.'), f);
  }
  for (const { kind } of kinds) {
    const html = page(`checklist/${kind}`);
    // 눌리지 않는 단추보다 앞에서 알린다
    assert.ok(html.indexOf('<noscript>') > 0 && html.indexOf('<noscript>') < html.indexOf('<form'), kind);
  }
});

test('지역 화면의 제목, 설명, 공유 그림이 그 지역 것이다', () => {
  const images = new Map<string, string>();
  for (const { kind, noun, r, url, index } of everywhere) {
    const html = page(url);
    const label = r.question.text.split(' ')[0];
    const title = html.match(/<title>([^<]*)/)![1];
    assert.equal(title, `${label} ${noun}, 등록·영업 확인 ${r.place_counts.registered_open}곳 | ${SITE.name}`);
    assert.ok(meta(html, 'description').startsWith(`${spanOf(r.week)} 동안 AI가 ${label} ${noun}로 부른 이름 ${r.counts.total}개를 등록 자료와 맞춰 봤어요. 등록·영업이 확인된 곳 ${placesAndNames(r.place_counts, 'registered_open')}`), url);
    assert.ok(meta(html, 'description').endsWith(`${formatDate(index.as_of)} 기준.`), url);
    assert.deepEqual([meta(html, 'og:title'), meta(html, 'og:description')], [title, meta(html, 'description')]);
    assert.equal(meta(html, 'og:image'), `${ADDRESS}og/${kind}-${r.region.slug}.png`);
    assert.equal(meta(html, 'og:image:alt'), `AI가 ${label} ${noun}로 부른 이름 ${r.counts.total}개 중 등록·영업이 확인된 곳 ${r.place_counts.registered_open}곳`);
    // 그림에 지역 이름과 수를 그리므로 같은 그림이 둘 있으면 어느 하나는 남의 것이다
    const image = readFileSync(path.join(dist, 'og', `${kind}-${r.region.slug}.png`)).toString('base64');
    assert.equal(images.get(image), undefined, url);
    images.set(image, url);
  }
  // 업종마다 하나인 확인 목록도 첫 화면의 그림을 함께 쓰지 않는다
  for (const { kind, choice } of kinds) {
    const html = page(`checklist/${kind}`);
    assert.ok(html.match(/<title>([^<]*)/)![1].startsWith(CHECKLISTS[kind].title) && meta(html, 'description') === CHECKLISTS[kind].description);
    assert.equal(meta(html, 'og:image'), `${ADDRESS}og/checklist-${kind}.png`);
    assert.ok(meta(html, 'og:image:alt').startsWith(choice));
    images.set(readFileSync(path.join(dist, 'og', `checklist-${kind}.png`)).toString('base64'), kind);
  }
  images.set(readFileSync(path.join(dist, 'og/home.png')).toString('base64'), '');
  for (const { slug } of words.regions) images.set(readFileSync(path.join(dist, 'og', `town-${slug}.png`)).toString('base64'), slug);
  assert.equal(images.size, everywhere.length + kinds.length + 1 + words.regions.length);
});

test('걸러서 0곳이 되거나 위치를 쓸 수 없을 때의 안내가 화면에 있다', () => {
  let seen = 0;
  for (const { r, url } of everywhere) {
    const text = visible(page(url));
    if (!r.place_counts.registered_open) { assert.ok(text.includes('등록·영업 기록과 이어진 곳이 없어요'), url); continue; }
    seen += 1;
    assert.match(page(url), /id="none" hidden/);
    assert.ok(text.includes(`이 조건에 맞는 곳이 없어요. 조건 풀고 ${r.place_counts.registered_open}곳 모두 보기`), url);
  }
  assert.ok(seen > 0);
  const script = (url: string) => readFileSync(path.join(dist, page(url).match(/<script type="module" src="[^"]*(\/_astro\/[^"]+)"/)![1]), 'utf8');
  for (const url of ['grooming', everywhere[0].url]) {
    for (const said of ['이 브라우저는 위치를 알려 주지 않아요.', '위치를 쓰지 않도록 되어 있어요.', '지금은 위치를 찾지 못했어요.', '위치를 확인하고 있어요.']) assert.ok(script(url).includes(said), `${url}: ${said}`);
  }
  assert.ok(script(everywhere[0].url).includes('이 브라우저에서는 저장할 수 없어 화면을 닫으면 사라져요.'));
  const lost = readFileSync(path.join(dist, '404.html'), 'utf8');
  assert.ok(visible(lost).includes('주소가 바뀌었거나 아직 다루지 않는 지역이에요. 첫 화면으로') && lost.includes(`href="${SITE.base}"`));
});

test('지역 화면에서 확인 목록으로 가는 이름이 모두 확인 목록의 자료에 있다', () => {
  for (const { kind, r, url } of everywhere) {
    const sources = JSON.parse(page(`checklist/${kind}`).match(/<script type="application\/json" id="sources"[^>]*>([\s\S]*?)<\/script>/)![1]);
    assert.equal(sources[r.region.slug].question, r.question.slug);
    const names = new Set(sources[r.region.slug].names);
    let links = 0;
    for (const [, raw] of page(url).matchAll(/href="([^"]*\/checklist\/[^"]*place=[^"]*)"/g)) {
      links += 1;
      // 주소에서 읽을 때 60자에서 자른다
      const name = new URL(raw.replaceAll('&amp;', '&').replaceAll('&#38;', '&'), ADDRESS).searchParams.get('place')!.trim().slice(0, 60);
      assert.ok(names.has(name), `${url}: ${name}`);
    }
    assert.ok(links >= r.place_counts.registered_open, url);
  }
});

test('사이트 안 주소가 모두 있는 파일을 가리킨다', () => assert.deepEqual(badLinks(dist, ADDRESS), []));

test('바깥에서 불러오는 파일이 없다', () => {
  for (const f of readdirSync(dist, { recursive: true, encoding: 'utf8' }).filter((x) => /\.(html|css|js)$/.test(x))) {
    const text = readFileSync(path.join(dist, f), 'utf8');
    assert.doesNotMatch(text, /<(?:script|img|iframe)[^>]+src="https?:/, f);
    assert.doesNotMatch(text, /url\(["']?https?:|@import|fetch\(|sendBeacon/, f);
  }
});

test('제목 순서가 건너뛰지 않고 확인 목록에 다섯 질문이 있다', () => {
  for (const f of htmlFiles) {
    const levels = [...readFileSync(path.join(dist, f), 'utf8').matchAll(/<h([1-6])/g)].map((m) => Number(m[1]));
    assert.equal(levels.filter((l) => l === 1).length, 1, f);
    levels.reduce((a, b) => { assert.ok(b <= a + 1, `${f}: h${a} 다음 h${b}`); return b; }, 0);
  }
  for (const { kind } of kinds) {
    const text = visible(page(`checklist/${kind}`));
    const { questions, onTheDay } = CHECKLISTS[kind];
    for (const q of [...questions, ...onTheDay]) assert.ok(text.includes(q.text) && text.includes(q.law), q.text);
  }
});

test('다른 업종 영업 표시는 폐업 묶음을 열기 전과 후에 해당 이름에만 붙는다', () => {
  const label = '이름이 비슷한 다른 업종 등록은 영업 중';
  for (const { r, url } of everywhere) {
    const block = page(url).split('<details').find((d) => d.includes('data-group="registered_not_open"'));
    const marked = r.places.filter((p) => p.other_open_ledgers?.length);
    assert.equal(count(page(url), label), marked.length * 2, url);
    for (const p of marked) {
      const folded = visible(briefsOf(block!));
      const start = folded.indexOf(p.name);
      assert.ok(start >= 0 && folded.slice(start).includes(label + ' · ' + p.other_open_ledgers!.join(', ')));
      assert.ok(block!.split(/<li[ >]/).slice(1).some((li) => li.split('</li>')[0].includes(p.name) && li.split('</li>')[0].includes(label)));
    }
  }
});

test('폐업·말소 묶음의 여는 단추 이름은 제목과 개수뿐이고, 목록은 접힌 동안만 밖에 보인다', () => {
  let seen = 0;
  for (const { r, url } of everywhere) {
    const block = page(url).split('<details').find((d) => d.includes('data-group="registered_not_open"'));
    if (!block) continue;
    seen += 1;
    const summary = visible(block.split('</summary>')[0].slice(block.indexOf('>') + 1)).trim();
    assert.equal(summary, `${closedTitle(r.places)} ${placesAndNames(r.place_counts, 'registered_not_open')}`, url);
    assert.equal(count(briefsOf(block), 'class="spot'), r.places.filter((p) => p.class === 'registered_not_open').length, url);
  }
  assert.ok(seen > 0);
  assert.match(styles(), /details(\[[\w-]+\])*\[open\](\[[\w-]+\])*\+\.briefs(\[[\w-]+\])*\{display:none\}/);
});

const styles = () => readdirSync(dist, { recursive: true, encoding: 'utf8' }).filter((f) => f.endsWith('.css')).map((f) => readFileSync(path.join(dist, f), 'utf8')).join('')
  + ['checklist/grooming', 'grooming/gg-suwon'].map((u) => (page(u).match(/<style>[\s\S]*?<\/style>/g) ?? []).join('')).join('');

test('구가 하나뿐인 지역은 구를 모르는 곳이 있어도 동으로 묶는다', () => {
  let seen = 0;
  for (const { r, url } of everywhere) {
    const spots = r.places.filter((p) => p.class === 'registered_open').map((p) => locality(p.record!.address));
    if (new Set(spots.map((s) => s.gu).filter(Boolean)).size !== 1) continue;
    seen += 1;
    const names = [...page(url).matchAll(/<h3 id="hood-\d+"[^>]*>([^<]*)/g)].map((m) => m[1].trim()).sort();
    assert.deepEqual(names, [...new Set(spots.map((s) => s.dong ?? '동네를 알 수 없는 곳'))].sort(), url);
  }
  assert.ok(seen > 0);
  assert.ok(!/<h3 id="hood-\d+"[^>]*>동탄구/.test(page('grooming/gg-dongtan')));
});

test('AI 답의 주는 날짜로 적고 "이번 주"라고 하지 않는다', () => {
  for (const { r, url } of everywhere) {
    // 업체 인용은 AI의 말이라 뺀다
    const text = visible(page(url).replace(/<figure[\s\S]*?<\/figure>/g, ''));
    assert.ok(!text.includes('이번 주'), url);
    assert.ok(text.includes(`대한 ${weekOf(r.week)} AI 답 ${r.answer_terms.answers}편에서 낱말만 세었어요`), url);
  }
});

test('등록 햇수는 기준일과 함께 적고, 거르는 조건은 등록한 지로 부른다', () => {
  for (const { r, url, index } of everywhere) {
    const open = r.places.filter((p) => p.class === 'registered_open');
    if (!open.length) continue;
    const html = page(url);
    const text = visible(html);
    const asOf = formatDate(index.as_of);
    assert.ok(text.includes('등록한 지 1년 넘은 곳만') && !text.includes('운영 1년') && !text.includes('운영 기간'), url);
    assert.ok(text.includes(`등록 햇수는 ${asOf} 기준으로 셌어요.`), url);
    const dated = open.filter((p) => p.record!.licensed_on && p.record!.years !== null).length;
    assert.equal(count(text, `(${asOf} 기준 만 `) + count(text, `(${asOf} 기준 1년 미만)`), dated, url);
  }
});

/** 자료(sources)의 날짜로 화면에 적혀야 할 말을 다시 만든다. view.ts를 쓰지 않는다 */
const datesSaid = (sources: { ledger: string; as_of: string }[]) => {
  const dates = new Map<string, string[]>();
  for (const s of sources) dates.set(s.as_of.slice(0, 10), [...(dates.get(s.as_of.slice(0, 10)) ?? []), s.ledger]);
  const [[main, most], ...others] = [...dates].sort(([, a], [, b]) => b.length - a.length);
  if (!others.length) return formatDate(main);
  if (most.length * 2 <= sources.length) return [...dates.keys()].sort().map(formatDate).join(', ');
  const short = (d: string) => (d.startsWith(main.slice(0, 4)) ? formatDate(d).replace(/^\d+년 /, '') : formatDate(d));
  return [`대부분 ${formatDate(main)}`, ...others.sort(([a], [b]) => a.localeCompare(b)).map(([d, l]) => `${l.join('·')}은 ${short(d)}`)].join(', ');
};

test('등록 자료의 기준일이 다른 것은 아래쪽, 지역 화면, 방법 화면에 따로 적는다', () => {
  for (const { kind, index } of kinds) {
    assert.ok(visible(page(`checklist/${kind}`)).includes(`지방행정 인허가 데이터, ${datesSaid(index.sources)} 기준`), kind);
  }
  // 두 업종을 함께 다루는 화면은 같은 자료를 한 번만 센다
  const all = [...new Map(kinds.flatMap((k) => k.index.sources).map((s) => [`${s.ledger} ${s.as_of.slice(0, 10)}`, s])).values()];
  for (const f of ['method/registry']) assert.ok(visible(page(f)).includes(`지방행정 인허가 데이터, ${datesSaid(all)} 기준`), f);
  assert.ok(visible(page('method/registry')).includes(`이 화면은 ${datesSaid(all)} 기준 파일로 만들었어요.`));
  for (const { url, index } of everywhere) assert.ok(visible(page(url)).includes(`등록 자료는 ${datesSaid(index.sources)} 기준이에요`), url);
});

test('방법 화면의 현재형 숫자에는 기준일이 붙어 있다', () => {
  const text = visible(page('method/registry'));
  const asOf = [...new Set(kinds.map((k) => k.index.as_of))].sort().map(formatDate).join(', ');
  for (const gone of ['지금 화면', '지금 등록', '지금은 호텔', '이번 주']) assert.ok(!text.includes(gone), gone);
  for (const said of [`${asOf} 기준 등록 자료에서 영업 중이 아닌 기록에 이어진 이름은`, `${asOf} 기준 등록 자료에서 등록·영업이 확인된 곳 가운데`, `${asOf} 기준으로는 ${kinds[0].index.also_registered}곳`]) assert.ok(text.includes(said), said);
});

test('확인 목록에서 옮겨 간 초점 표시를 지우지 않는다', () => {
  assert.doesNotMatch(styles(), /\.who[^{}]*h2[^{}]*:focus(?!-visible|:not)[^{}]*\{[^}]*outline:(none|0)/);
});
