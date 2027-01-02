// 첫 화면, 우리 동네, 세는 방법 화면의 숫자와 문장이 센 파일(data/derived/grooming-words.json)과 같은지 본다. 먼저 npm run build를 돌려야 한다.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { broken, CARD_MM, errorMm } from '../src/lib/calib.ts';
import { loadRegions, loadWords } from '../src/lib/data.ts';
import { COATS, Dog, UNIT_PER_MM } from '../src/lib/fur.ts';
import { keepFigure } from '../src/lib/side.ts';
import { regionLabel } from '../src/lib/view.ts';
import { answerLines, bands, card, countLine, FEEL, LENGTHS, lengthsOf, meaning, next, plain, readChosen, readLast, REST, saidOf, title, unread, unreadLine, weekList, writeChosen, writtenLine, type Rest } from '../src/lib/words.ts';
import { dist, page, visible } from './helpers.ts';

const words = loadWords();
const home = page(''), text = visible(home);
/** 주소 앞에 저장소 이름이 붙은 빌드에서도 같은 시험을 돌린다 */
const to = (p: string) => `${home.match(/<a class="brand" href="([^"]*)"/)![1]}${p.slice(1)}`;
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const style = (key: string) => words.styles.find((s) => s.key === key)!;
const made = ['', 'method', ...words.regions.map((r) => `town/${r.slug}`), ...words.styles.map((s) => `style/${s.key}`)];

test('센 수: 네 주 1,175편, 이름을 말한 714편, 길이까지 적은 10편', () => {
  assert.deepEqual([words.answers, words.named, words.by_rule, words.with_length, words.part_lengths, words.weeks.length], [1175, 714, 13, 10, 3, 4]);
  assert.equal(words.regions.reduce((n, r) => n + r.answers, 0), words.answers);
  assert.equal(words.regions.reduce((n, r) => n + r.named, 0), words.named);
  for (const s of words.styles) {
    assert.equal(words.regions.reduce((n, r) => n + (r.styles.find((x) => x.name === s.rule)?.answers ?? 0), 0), s.answers, s.name);
    // 규칙으로 센 수와 다른 것은 까닭을 적은 줄(뺀 것, 더한 것)만큼이다
    const fixed = (list: typeof words.removed) => list.filter((r) => r.near.includes(s.rule)).length;
    assert.equal(s.with_length, s.by_rule - fixed(words.removed) + fixed(words.added), s.name);
  }
});

test('첫 화면: 고르는 이름 다섯, 처음 값은 스포팅, 아래 줄의 수는 자료에서 온다', () => {
  const select = home.match(/<select id="style"[\s\S]*?<\/select>/)![0];
  assert.deepEqual([...select.matchAll(/<option value="(\w+)"[^>]*>([^<]+)</g)].map((m) => m[2]), ['스포팅', '클리핑', '전체 밀기', '곰돌이컷', '가위컷']);
  assert.ok(text.includes(countLine(words.styles[0])) && text.includes('몇 mm 남길까요?'));
  assert.deepEqual(words.styles.map((s) => countLine(s)), [
    'AI 답 214편 중 211편은 스포팅 길이를 적지 않았어요. 맡기기 전에 개를 쓸어 정해 보세요.',
    'AI 답 205편 중 204편은 클리핑 길이를 적지 않았어요. 맡기기 전에 개를 쓸어 정해 보세요.',
    'AI 답 70편 중 69편은 전체 밀기(빡빡이) 길이를 적지 않았어요. 맡기기 전에 개를 쓸어 정해 보세요.',
    'AI 답 83편 중 82편은 곰돌이컷(테디베어컷) 길이를 적지 않았어요. 맡기기 전에 개를 쓸어 정해 보세요.',
    'AI 답 685편 모두 가위컷 길이를 적지 않았어요. 가위컷은 숫자보다 모양으로 말해요.',
  ]);
  assert.equal(title(null), '어떤 모양일까요?');
  // 스크립트가 이름을 바꿀 때 쓰는 자료도 같은 것이다
  const data = JSON.parse(home.match(/<script type="application\/json" id="words"[^>]*>([\s\S]*?)<\/script>/)![1]);
  assert.deepEqual(data.lengths, words.lengths);
  for (const s of data.styles) assert.deepEqual([s.answers, s.with_length], [style(s.key).answers, style(s.key).with_length], s.key);
});

test('고른 길이를 적은 AI 답의 수: 자료에서 오고, 시흥의 "3mm 초과"는 따로 센다', () => {
  const line = (mm: number | null) => writtenLine(mm, words.lengths, style('scissor').with_length);
  assert.deepEqual([3, 5, 6, 9, 13, 20, null].map(line), [
    '3mm를 적은 AI 답은 3편, ‘3mm 초과’는 1편이에요.', '5mm를 적은 AI 답은 2편이에요.', '6mm를 적은 AI 답은 4편이에요.',
    '9mm를 적은 AI 답은 없었어요. 날 규격에서 온 길이예요.', '13mm를 적은 AI 답은 없었어요. 날 규격에서 온 길이예요.', '2cm를 적은 AI 답은 1편이에요.', '가위컷 길이를 적은 AI 답은 없었어요.']);
  // 옮긴 문장에서 다시 세어도 같다
  for (const l of words.lengths) for (const over of [false, true]) {
    const spots = new Set(words.quotes.filter((q) => q.mm === l.mm && q.over === over).flatMap((q) => q.weeks.map((w) => `${w} ${q.region} ${q.service}`)));
    assert.equal(spots.size, over ? l.over : l.answers, `${l.mm} ${over}`);
  }
  assert.ok(text.includes(line(6)));
});

test('이름의 뜻: 스포팅과 가위컷만 적고 나머지는 물어보라고 한다', () => {
  assert.ok(text.includes('스포팅은 몸통은 짧게, 다리털은 길게 남기는 모양을 흔히 말해요. 미용실마다 조금 달라요.'));
  assert.equal(meaning(style('scissor')), '가위컷은 기계로 밀지 않고 가위로 모양을 잡는 미용이에요. 원하는 모양의 사진을 함께 보여 주세요.');
  for (const s of words.styles.slice(1, 4)) assert.match(meaning(s), /^(클리핑은|전체 밀기는|곰돌이컷은) 미용실에 어떤 모양인지 물어보세요\.$/);
});

test('처음 저절로 만드는 두 자리: 고른 길이가 뒤에 오고, 지난번과 다르면 지난번과 이번을 견준다', () => {
  const names = (...a: Parameters<typeof bands>) => bands(...a).map((b) => b.name);
  assert.deepEqual([names(6), names(3), names(9), names(null), names(9, 6), names(6, 6), names(5)], [['3mm', '6mm'], ['6mm', '3mm'], ['6mm', '9mm'], ['6mm', '가위컷'], ['지난번 6mm', '이번 9mm'], ['3mm', '6mm'], ['3mm', '5mm']]);
});

test('주소에 담은 것을 그대로 읽고, 모르는 값은 없는 것으로 친다', () => {
  const keys = words.styles.map((s) => s.key), read = (q: string) => readChosen(q, keys);
  for (const c of [{ style: 'bear', mm: 9, rest: 'keep', coat: 'white' }, { style: 'scissor', mm: null, rest: 'talk', coat: 'black' }, { style: 'sporting', mm: 20, rest: 'same', coat: 'brown' }] as const) assert.deepEqual(read(writeChosen('?gl=0&mm=3', c)), c);
  assert.match(writeChosen('?gl=0', { style: 'bear', mm: 3, rest: 'keep', coat: 'gray' }), /^\?gl=0&/);
  for (const q of ['', '?mm=900', '?mm=-3', '?mm=6.0', '?mm=1e1', '?mm=', '?style=__proto__&rest=constructor&coat=toString', '?style=%&rest=<b>']) assert.deepEqual(read(q), {}, q);
  assert.deepEqual(read('?mm=6&style=scissor'), { style: 'scissor', mm: null });
});

test('주소에 여기서 쓸 수 없는 값이 있으면 무엇인지 알린다', () => {
  const keys = words.styles.map((s) => s.key);
  for (const q of ['', '?mm=6&style=sporting', '?gl=0', '?mm=', '?style=scissor&mm=6', writeChosen('', { style: 'bear', mm: 20, rest: 'talk', coat: 'gray' })]) assert.deepEqual(unread(q, keys), [], q);
  assert.deepEqual(unread('?style=poodle&mm=7&rest=constructor&coat=<b>', keys), ['스타일 이름', '길이', '부탁할 말', '털색']);
  assert.equal(unreadLine(unread('?mm=7', keys)), '주소에 적힌 길이는 여기서 고를 수 없는 값이라 처음 값으로 열었어요. 다시 골라 주세요.');
  assert.equal(unreadLine([]), '');
});

test('스타일마다 길이를 적은 문장: 모은 답 수가 센 수와 같고, 적지 않았다는 말은 그 이름의 길이에만 한다', () => {
  for (const s of words.styles) assert.equal(saidOf(s.key, words.quotes).reduce((n, q) => n + q.weeks.length, 0), s.with_length, s.name);
  assert.deepEqual(words.styles.map((s) => lengthsOf(s.key, words.quotes)), ['6mm 2편, ‘3mm 초과’ 1편', '3mm 1편', '3mm 1편', '6mm 1편', '']);
  assert.deepEqual(answerLines(style('sporting'), words.quotes), ['스포팅을 말한 AI 답 214편 가운데 스포팅 길이까지 적은 답은 3편이에요.', '적힌 길이는 6mm 2편, ‘3mm 초과’ 1편이에요.', '나머지 211편은 스포팅 길이를 적지 않았어요. 맡기기 전에 미용실에 몇 mm인지 물어보세요.']);
  assert.deepEqual(answerLines(style('scissor'), words.quotes), ['가위컷을 말한 AI 답은 685편이고, 가위컷 길이를 적은 답은 없어요.', '가위컷은 숫자보다 모양으로 말해요.']);
});

test('스타일 다섯 쪽: 수, 문장, 지역, 링크가 자료와 같고 제목, 설명, 공유 그림이 그 쪽의 것이다', () => {
  const seen = { title: new Set(), description: new Set(), image: new Set(), png: new Set() }, sitemap = readFileSync(path.join(dist, 'sitemap-0.xml'), 'utf8'), ask = (slug: string) => `href="https://www.genrank.com/ko-kr/q/${slug}"`;
  for (const s of words.styles) {
    const html = page(`style/${s.key}`), t = visible(html.match(/<main[\s\S]*<\/main>/)![0]), said = saidOf(s.key, words.quotes), url = to(`/style/${s.key}/`);
    const meta = (k: string) => html.match(new RegExp(`<meta (?:name|property)="${k}" content="([^"]*)"`))![1], title = html.match(/<title>([^<]*)/)![1];
    for (const line of answerLines(s, words.quotes)) assert.ok(t.includes(line), line);
    assert.match(title, new RegExp(`^${s.name}[은는] 몇 mm예요\\? AI 답 ${s.answers}편`));
    assert.ok(meta('description').includes(`말한 답은 ${s.answers}편`) && meta('description').includes(s.with_length ? `답은 ${s.with_length}편(${lengthsOf(s.key, words.quotes)})` : '답은 없었어요'), s.key);
    assert.ok(meta('og:image').endsWith(`/og/style-${s.key}.png`) && meta('og:url').endsWith(url));
    seen.title.add(title); seen.description.add(meta('description')); seen.image.add(meta('og:image')); seen.png.add(readFileSync(path.join(dist, 'og', `style-${s.key}.png`)).toString('base64'));
    assert.equal(html.split('<q').length - 1, said.length, s.key);
    for (const q of said) assert.ok(t.includes(`“${q.text}”`) || t.includes(q.text), q.text);
    assert.equal(t.includes(`${s.name} 길이를 적은 문장은 없었어요.`), !said.length);
    assert.ok(t.includes(meaning(s)) && html.includes(`href="${to(`/?style=${s.key}`)}"`) && t.includes('출처: GenRank.com') && t.includes(`${weekList(words.weeks)}에 시작한 네 주`), s.key);
    // 지역마다의 수: 화면에서 다시 읽어 더하면 전체와 같다
    const rows = [...html.matchAll(/class="town" href="([^"]*)"[^>]*>[^<]*<\/a>\s*<span[^>]*>(\d+)편 중 (\d+)편<\/span>\s*<a class="q" href="([^"]*)"/g)].map((m) => m.slice(1));
    assert.equal(rows.reduce((n, r) => n + Number(r[2]), 0), s.answers, s.key);
    for (const r of words.regions) {
      const n = r.styles.find((x) => x.name === s.rule)?.answers ?? 0, row = rows.filter((x) => x[0] === to(`/town/${r.slug}/`));
      assert.deepEqual(row.map((x) => x.slice(1)), n ? [[`${r.answers}`, `${n}`, `https://www.genrank.com/ko-kr/q/${r.question.slug}`]] : [], `${s.key} ${r.slug}`);
      assert.ok(html.includes(`href="${to(`/town/${r.slug}/`)}"`), r.slug);
      assert.equal(page(`town/${r.slug}`).includes(`href="${url}"`), n > 0, `${r.slug}에서 ${s.key}로`);
    }
    for (const q of said) assert.ok(html.includes(ask(q.question)), q.question);
    assert.ok(home.includes(`href="${url}"`) && sitemap.includes(`${url}</loc>`), s.key);
    for (const x of words.styles) assert.equal(html.includes(`href="${to(`/style/${x.key}/`)}"`), x !== s, `${s.key}에서 ${x.key}로`);
  }
  for (const [k, set] of Object.entries(seen)) assert.equal(set.size, 5, k);
});

test('고를 길이는 3, 6, 9, 13mm와 가위컷이고 처음에는 6mm', () => {
  assert.deepEqual(LENGTHS.map((l) => l.mm), [3, 6, 9, 13, null]);
  const steps = home.match(/<div id="steps"[\s\S]*?<\/fieldset>/)![0];
  assert.deepEqual([...steps.matchAll(/aria-label="([^"]*)"/g)].map((m) => m[1]), ['3mm 남기기', '6mm 남기기', '9mm 남기기', '13mm 남기기', '가위컷, 숫자 없음']);
  assert.equal(steps.match(/<input[^>]*checked[^>]*>/g)!.length, 1);
  assert.match(steps, /<input[^>]*checked[^>]*6mm 남기기|<input[^>]*6mm 남기기[^>]*checked/);
});

test('몸통에 남길 길이를 적은 답, 이게 전부예요: 길이를 적은 답을 모두 옮기고, 줄마다 지역과 주와 질문 링크가 있다', () => {
  const part = home.slice(home.indexOf('id="same"'), home.indexOf('id="town"'));
  const items = part.match(/<li[\s\S]*?<\/li>/g)!;
  assert.equal(items.length, words.quotes.length);
  for (const q of words.quotes) {
    const item = items.find((li) => visible(li).includes(q.text) && li.includes(q.question))!;
    assert.ok(item, q.text);
    // 남긴 길이가 아닌 경계("3mm 초과")는 누를 수 없다
    assert.equal(item.includes(`data-mm="${q.mm}"`), !q.over, q.text);
    assert.ok(visible(item).includes(q.over ? `${plain(q.mm)} 초과` : plain(q.mm)), q.text);
    const region = words.regions.find((r) => r.slug === q.region)!;
    assert.ok(visible(item).includes(`${regionLabel(region.question.text)}, ${weekList(q.weeks)} 주의 답.`), q.text);
    assert.ok(item.includes(`href="https://www.genrank.com/ko-kr/q/${q.question}"`));
  }
  assert.ok(visible(part).includes(`애견미용 답 1,175편 가운데 남길 길이를 적은 답은 ${words.length_answers}편이에요.`));
  assert.ok(visible(part).includes('몸통에 남길 길이를 적은 답, 이게 전부예요') && visible(part).includes(`귀툭튀 길이 1cm를 적은 ${words.part_lengths}편은 귀나 얼굴에 쓰는 말이라 뺐어요.`));
  assert.ok(visible(items[0]).includes('6mm 미용을 기본으로 권장') && visible(items[1]).includes('기계 미용은 5mm 기본')); // 같은 "기본"도 다르다는 것이 먼저 보인다
  assert.deepEqual(words.quotes.find((q) => q.mm === 20)!.parts, ['body', 'legs']);
  assert.ok(visible(part).includes('6mm 스포팅') && visible(part).includes('전체클리핑 3mm 50,000원, 스포팅 80,000원, 전체 가위컷 90,000원'));
});

test('새 화면에 업체 이름과 전화번호가 없다', () => {
  const generic = new Set(words.styles.flatMap((s) => [s.name, s.rule, s.also]));
  const names = [...new Set(loadRegions('grooming').flatMap((r) => r.places.flatMap((p) => p.names)))].filter((n) => n.length > 2 && !generic.has(n));
  assert.ok(names.length > 300);
  const own = readFileSync(new URL('../../data/derived/grooming-words.json', import.meta.url), 'utf8');
  for (const n of names) assert.ok(!own.includes(n), n);
  for (const url of made) {
    const t = visible(page(url));
    assert.doesNotMatch(t, /\b0\d{1,2}-\d{3,4}-\d{4}\b/, url);
    for (const n of names) assert.ok(!t.includes(n), `${url} ${n}`);
  }
});

test('우리 동네: 49쪽마다 제목, 설명, 공유 그림, 본문이 다르고 수가 자료와 같다', () => {
  const seen = { title: new Set(), description: new Set(), image: new Set(), body: new Set(), png: new Set() };
  assert.equal(words.regions.length, 49);
  for (const r of words.regions) {
    const html = page(`town/${r.slug}`), t = visible(html.match(/<main[\s\S]*<\/main>/)![0]);
    seen.title.add(html.match(/<title>([^<]*)/)![1]);
    seen.description.add(html.match(/<meta name="description" content="([^"]*)"/)![1]);
    seen.image.add(html.match(/<meta property="og:image" content="([^"]*)"/)![1]);
    seen.body.add(t);
    seen.png.add(readFileSync(path.join(dist, 'og', `town-${r.slug}.png`)).toString('base64'));
    assert.ok(t.includes(`답 ${r.answers}편에서 셌어요. 스타일 이름을 말한 답은 ${r.named}편이에요.`), r.slug);
    for (const s of r.styles) assert.ok(t.includes(`${s.name.replace('·', ', ')} ${r.answers}편 중 ${s.answers}편`), `${r.slug} ${s.name}`);
    const own = words.quotes.filter((q) => q.region === r.slug);
    assert.equal(html.split('<q').length - 1, own.length, r.slug);
    for (const q of own) assert.ok(t.includes(q.text), `${r.slug} ${q.text}`);
    assert.equal(t.includes('몸통에 남길 길이를 적은 답은 없었어요.'), !own.length, r.slug);
    assert.equal(t.includes(`귀툭튀 길이 ${r.part_lengths.join(', ')}를 적은 답이 ${r.part_length_answers}편 있었지만`), r.part_length_answers > 0, r.slug);
    assert.ok(home.includes(`href="${to(`/town/${r.slug}/`)}"`), r.slug);
  }
  for (const [k, set] of Object.entries(seen)) assert.equal(set.size, 49, k);
});

test('세는 방법: 센 표, 뺀 것과 까닭, 그림의 한계', () => {
  const t = visible(page('method'));
  for (const s of words.styles) assert.ok(t.includes(`${s.also ? `${s.also}, ` : ''}${s.name} ${s.answers}편 ${s.with_length}편`), s.name);
  assert.ok(t.includes(`스타일 이름을 말한 답은 ${words.named}편`) && t.includes(`이것까지 넣으면 스타일 이름과 길이가 함께 있는 답은 ${words.by_rule}편`));
  for (const r of [...words.removed, ...words.added, ...words.limits]) assert.ok(t.includes(r.text) && t.includes(r.why), r.text);
  assert.ok(t.includes('클리핑 2편, 전체 밀기 2편이지만, 화면에는 1편, 1편으로') && t.includes('곰돌이컷(테디베어컷)은 규칙으로 0편이지만 1편으로'));
  assert.equal(words.regions.reduce((n, r) => n + r.part_length_answers, 0), words.part_lengths);
  for (const said of ['9mm와 13mm는 AI 답에 없고', '그림은 예시예요.', '미용 결과를 예측하지 않아요', '실제 미용에서 시험하지 않았어요.', '맞추기 전에는 실제 크기가 아니에요']) assert.ok(t.includes(said), said);
  for (const mm of [9, 13]) assert.ok(!words.quotes.some((q) => q.mm === mm));
});

test('보여 줄 말: 부탁하는 말투이고, 가위컷에는 숫자가 없다', () => {
  assert.deepEqual(card(6, 'scissor'), { body: { label: '몸통에 남길 털', say: '약 6mm', big: true }, rest: { label: '다리, 얼굴, 귀, 꼬리', say: '가위로 다듬어 주세요' }, last: '길이가 달라질 것 같으면 먼저 말씀해 주세요.' });
  for (const r of Object.keys(REST) as Rest[]) assert.match(card(3, r).rest.say, /주세요$/);
  assert.doesNotMatch(JSON.stringify(card(null, 'scissor')), /\d/);
  const fig = keepFigure(37, '약 6mm').svg;
  assert.ok(fig.includes('깎을 털') && fig.includes('길어서 줄여 그림') && !fig.includes('밀어 낼'));
  // 보여 줄 화면에는 고르는 칸이 없다
  const show = home.slice(home.indexOf('id="show"'), home.indexOf('id="real"'));
  assert.doesNotMatch(show, /<(select|input|fieldset)\b/);
  assert.ok(!show.includes('여쭤볼 것') && show.includes('그림으로 저장하기') && show.includes('공유하기') && show.includes(`href="${to('/grooming/')}"`));
});

test('다음에 열면: 짧았으면 한 단계 길게, 길었으면 한 단계 짧게, 끝이면 그대로', () => {
  assert.deepEqual(next({ mm: 6, feel: 'short' }), { mm: 9, say: '지난번 6mm, 짧았다고 적었어요. 한 단계 긴 9mm를 골라 뒀어요.' });
  assert.equal(next({ mm: 6, feel: 'long' }).mm, 3);
  assert.equal(next({ mm: 6, feel: 'right' }).mm, 6);
  assert.deepEqual([next({ mm: 13, feel: 'short' }).mm, next({ mm: 3, feel: 'long' }).mm, next({ mm: null, feel: 'short' }).mm], [13, 3, null]);
  assert.deepEqual([next({ mm: 5, feel: 'short' }).mm, next({ mm: 20, feel: 'long' }).mm, next({ mm: 20, feel: 'short' }).mm], [6, 13, 20]);
  for (const mm of [3, 6, 9, 13, null]) for (const feel of Object.keys(FEEL) as (keyof typeof FEEL)[]) assert.doesNotMatch(next({ mm, feel }).say, /자라|주 뒤|달 뒤|개월/);
});

test('저장한 글이 망가졌으면 없는 것으로 친다', () => {
  assert.deepEqual(readLast('{"mm":6,"feel":"short"}'), { mm: 6, feel: 'short' });
  assert.deepEqual(readLast('{"mm":null}'), { mm: null });
  assert.deepEqual(readLast('{"mm":6,"feel":"constructor"}'), { mm: 6 });
  for (const raw of [null, '', '{', '6', '[]', '{}', '{"mm":"6"}', '{"mm":-1}', '{"mm":900}']) assert.equal(readLast(raw), null, String(raw));
});

const canvas = () => ({ getContext: (k: string) => (k === '2d' ? {} : null) }) as unknown as HTMLCanvasElement;
test('빗이 지난 자리만 짧아지고, 이미 짧은 털은 길어지지 않는다', () => {
  const d = new Dog(canvas()), before = Float32Array.from(d.cur);
  assert.ok(d.comb(80, 160, 180, 160, 25, 6).cut > 200);
  d.h.forEach((h, i) => {
    if (d.cur[i] === before[i]) return;
    assert.ok(Math.min(Math.abs(h.y - 160), Math.abs(h.my - 160)) < 25);
    assert.ok(Math.abs(d.cur[i] - 6 * UNIT_PER_MM * h.fore) < 1e-3);
  });
  assert.ok(d.cur.filter((c, i) => c === before[i]).length > d.n / 2);
  d.part('body', 3);
  const short = Float32Array.from(d.cur);
  assert.equal(d.part('body', 9), 0);
  assert.deepEqual(d.cur, short);
  assert.ok(!d.grown('body') && d.grown('legs'));
  assert.equal(d.part('legs', 20), 0); // 2cm는 그림의 다리털보다 길다
  d.regrow(1);
  d.h.forEach((h, i) => assert.ok(Math.abs(d.cur[i] - h.long) < 1e-3));
});
test('고를 길이의 비율을 그대로 그리고, 13mm도 긴 털보다 짧다', () => {
  const d = new Dog(canvas()), body = d.h.filter((h) => h.part === 'body');
  assert.equal(d.target(6, 'body') / d.target(3, 'body'), 2);
  assert.ok(body.every((h) => d.target(13, 'body') * h.fore < h.long));
});
test('가닥을 솎아도 깎은 자리가 남는다', () => {
  const d = new Dog(canvas());
  d.part('body', 3);
  const all = d.n;
  d.thin(3 / 7);
  assert.ok(d.n < all * 0.5 && d.n > all * 0.35);
  d.h.forEach((h, i) => { if (h.part === 'body') assert.ok(d.cur[i] <= 3 * UNIT_PER_MM * h.fore + 1e-3); });
  assert.equal(d.part('body', 3), 0);
});
test('털색은 갈색, 흰색, 검정, 회색', () => assert.deepEqual(Object.values(COATS).map((c) => c.name), ['갈색', '흰색', '검정', '회색']));

test('0.5mm 어긋나게 맞춰도 6mm의 오차는 0.5mm 이하이고, 확대·회전·다른 화면에서는 맞춘 값을 쓰지 않는다', () => {
  assert.ok(errorMm(6, 0.5) < 0.06 && Math.abs(errorMm(6, 0.5) - 3 / CARD_MM) < 1e-12);
  const saved = { pxPerMm: 6, dpr: 3, w: 390, h: 844, turn: false }, view = { dpr: 3, w: 390, h: 844, turn: false, scale: 1 };
  assert.deepEqual([broken(null, view), broken(saved, view), broken(saved, { ...view, scale: 1.5 }), broken(saved, { ...view, dpr: 3.3 }), broken(saved, { ...view, w: 844, h: 390, turn: true })], ['none', '', 'zoom', 'zoom', 'turn']);
});

test('스크립트가 없거나 WebGL2가 없을 때 할 수 있는 일이 첫 HTML에 있다', () => {
  assert.match(home, /<noscript><p class="noscript"[^>]*>자바스크립트가 꺼져 있어/);
  assert.ok(text.includes('몸통에 남길 털 약 6mm') && text.includes('다리, 얼굴, 귀, 꼬리 가위로 다듬어 주세요') && text.includes('이 기기에서는 털을 덜 촘촘하게 그려요.'));
  assert.ok(text.includes('쓸지 않고 버튼으로 깎기'));
});

test('쓰지 않기로 한 말과 noindex가 없고, 맞추기 전에는 실제 크기라고 하지 않는다', () => {
  const files = readdirSync(dist, { recursive: true, encoding: 'utf8' }).filter((f) => f.endsWith('.html'));
  assert.ok(files.length > 100);
  for (const f of files) {
    const html = readFileSync(path.join(dist, f), 'utf8');
    assert.doesNotMatch(html, /정확히 \d+mm|오해 없이|이상이면 안전|미등록|무허가|불법|가짜|업계 표준|한눈에|스마트한|인사이트|AI 기반/, f);
    if (!f.startsWith('404')) assert.doesNotMatch(html, /noindex/, f);
  }
  const script = read('../src/scripts/cut.ts');
  assert.match(script, /real \? '맞춘 화면에서 남길 털을 실제 크기로 그렸어요\.' : '예시 그림이에요\. 실제 크기가 아니에요\.'/);
  assert.doesNotMatch(script + read('../src/lib/words.ts') + read('../src/lib/side.ts'), /정확히 \d|오해 없이|이상이면 안전|밀어 낼/);
});
