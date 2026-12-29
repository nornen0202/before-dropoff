// 외부 검토에서 확인한 결함의 되풀이를 막는다. 화면의 스크립트가 쓰는 함수를 직접 부른다.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as filter from '../src/lib/filter.ts';
import * as ics from '../src/lib/ics.ts';
import * as picks from '../src/lib/picks.ts';
import * as view from '../src/lib/view.ts';
import type { Place } from '../src/lib/data.ts';

const storageWith = (saved: Record<string, string>) => {
  const map = new Map(Object.entries(saved));
  return { getItem: (k: string) => map.get(k) ?? null, removeItem: (k: string) => void map.delete(k), setItem: (k: string, v: string) => void map.set(k, v) } as unknown as Storage;
};

test('구를 모르는 곳이 섞여 있어도 구가 하나면 동으로 묶는다', () => {
  const place = (name: string, address: string) => ({ name, record: { address } }) as unknown as Place;
  const groups = view.byNeighborhood([
    place('가', '경기도 화성시 동탄구 반송동  107-3'),
    place('나', '경기도 화성시 동탄지성로 ***, *층 (능동)'),
    place('다', '경기도 화성시 동탄구 영천로 ** (영천동)'),
  ]);
  assert.deepEqual(groups.map((g) => g.name), ['능동', '반송동', '영천동']);
});

test('구가 여럿이면 여전히 구로 묶고, 구를 모르는 곳은 따로 둔다', () => {
  const place = (name: string, address: string) => ({ name, record: { address } }) as unknown as Place;
  const groups = view.byNeighborhood([place('가', '경기도 수원시 영통구 광교로 * (이의동)'), place('나', '경기도 수원시 장안구 정자로 * (정자동)'), place('다', '경기도 수원시 어딘가로 *')]);
  assert.deepEqual(groups.map((g) => g.name), ['동네를 알 수 없는 곳', '영통구', '장안구']);
});

test('측정 주는 날짜로 부른다', () => {
  assert.equal(view.weekLabel?.('2026-12-27'), '12월 27일 주');
  assert.equal(view.weekLabel?.('2027-01-03'), '1월 3일 주');
});

test('등록 햇수에는 기준일을 붙인다', () => {
  const record = (licensed_on: string | null, years: number | null) => ({ licensed_on, years }) as never;
  assert.equal(view.licensed(record('2025-03-02', 1), '2026-12-24'), '2025년 3월 (2026년 12월 24일 기준 만 1년)');
  assert.equal(view.licensed(record('2025-12-26', 0), '2026-12-24'), '2025년 12월 (2026년 12월 24일 기준 1년 미만)');
  assert.equal(view.licensed(record('2025-12-26', null), '2026-12-24'), '2025년 12월');
  assert.equal(view.licensed(record(null, null), '2026-12-24'), null);
});

test('저장된 후보는 같은 곳을 한 번만, 체크는 같은 문항을 한 번만 센다', () => {
  const c = { name: '멍', region: 'x' };
  const store = picks.openStore('boarding', () => storageWith({
    'before-boarding:picks': JSON.stringify([c, { name: '댕', region: 'x' }, c, { name: '멍', region: 'y' }]),
    'before-boarding:checks:x/멍': JSON.stringify(['number', 'number', 'cctv', 'number']),
  }));
  assert.deepEqual(store.picks(), [c, { name: '댕', region: 'x' }, { name: '멍', region: 'y' }]);
  assert.deepEqual(store.checks(c), ['number', 'cctv']);
});

test('저장된 날짜는 YYYY-MM-DD이고 달력에 있을 때만 쓴다', () => {
  for (const bad of ['bad-date', '2026-99-99', '2026-02-30', '20266-01-01', '2026-1-5', '']) {
    assert.equal(ics.isDate?.(bad), false, bad);
    assert.equal(picks.openStore('boarding', () => storageWith({ 'before-boarding:date': JSON.stringify(bad) })).date(), '', bad);
  }
  assert.equal(ics.isDate?.('2028-02-29'), true);
  assert.equal(picks.openStore('boarding', () => storageWith({ 'before-boarding:date': '"2027-02-05"' })).date(), '2027-02-05');
});

test('이름이 같은 후보에만 지역을 붙인다', () => {
  const region = (slug: string) => ({ a: '수원', b: '용인' })[slug] ?? '';
  const list = [{ name: '몽이네', region: 'a' }, { name: '몽이네', region: 'b' }, { name: '몽이네', region: '' }, { name: '댕', region: 'a' }];
  assert.deepEqual(picks.candidateLabels?.(list, region), ['몽이네 (수원)', '몽이네 (용인)', '몽이네 (직접 적은 곳)', '댕']);
});

test('거리순 안내는 화면에 보이는 곳의 좌표로만 정하고, 하나도 없으면 없다고 한다', () => {
  const here: filter.Spot = [37.27, 127.01];
  const at = (spot: filter.Spot | null, hidden = false) => ({ at: spot, hidden });
  assert.equal(filter.nearNote?.([at(null), at([37.3, 127], true)], here), null);
  assert.equal(filter.nearNote?.([], here), null);
  assert.equal(filter.nearNote?.([at(null), at([37.3, 127])], here), '가까운 순서로 바꿨어요.');
  assert.match(String(filter.nearNote?.([at([37.3, 127], true), at([35.2, 126.9])], here)), /^가장 가까운 곳도 \d+km쯤 떨어져 있어요\.$/);
});

test('등록 자료의 기준일이 다르면 다른 자료를 따로 적는다', () => {
  const source = (ledger: string, as_of: string) => ({ ledger, as_of: `${as_of} 22:00:00`, portal_id: '1', rows: 1 });
  const same = [source('미용업', '2026-12-24'), source('숙박업', '2026-12-24')];
  assert.equal(view.sourceDates?.(same), '2026년 12월 24일');
  const one = [...same, source('위탁관리업', '2026-12-24'), source('장묘업', '2026-12-02')];
  assert.equal(view.sourceDates?.(one), '대부분 2026년 12월 24일, 장묘업은 12월 2일');
  // 두 업종의 색인에 같은 자료가 또 있어도 한 번만 센다
  assert.equal(view.sourceDates?.([...one, ...one]), '대부분 2026년 12월 24일, 장묘업은 12월 2일');
  assert.equal(view.sourceDates?.([...one, source('미용업', '2027-01-05')]), '대부분 2026년 12월 24일, 장묘업은 12월 2일, 미용업은 2027년 1월 5일');
  // 어느 날짜도 절반을 넘지 않으면 날짜만 늘어놓는다
  assert.equal(view.sourceDates?.([source('미용업', '2026-12-24'), source('미용업', '2027-01-05')]), '2026년 12월 24일, 2027년 1월 5일');
});

test('정하지 못한 까닭과 후보의 영업 상태를 함께 적고, 다른 업종의 폐업 기록에는 위치를 견주지 않았다고 적는다', () => {
  const candidate = (name: string, open: boolean, dong: string) => ({ name, open, address: `부산광역시 해운대구 어딘가로 * (${dong})`, status: open ? '정상' : '폐업', closed_on: open ? null : '2025-01-02' });
  const name = (over: object) => ({ id: '1', name: '모모', class: 'ambiguous', detail: null, override: null, ambiguous_reason: null, candidates: [], ...over });
  const place = (over: object) => ({ id: '2', name: '달빛', names: ['달빛'], class: 'other_pet_license', detail: null, match_level: 'exact', lodging: null, other_region: null,
    record: { name: '달빛', ledger: '위탁관리업', address: '부산광역시 해운대구 어딘가로 * (우동)', open: false, status: '폐업', closed_on: '2025-01-02' }, ...over });
  const notes = (n: object, p: object) => {
    const counts = { registered_open: 0, registered_not_open: 0, other_pet_license: 1, human_lodging: 0, other_region: 0 };
    const region = { names: [n], places: [p], place_counts: { ...counts, partial: counts, names: counts }, withheld: 0 };
    return view.otherGroups(region as never, 'grooming').flatMap((g) => g.entries.map((e) => e.note)).join('\n');
  };
  const both = [candidate('모모 애견미용', true, '좌동'), candidate('모모', false, '우동')];
  assert.match(notes(name({ ambiguous_reason: 'open_too', candidates: both }), place({})), /영업 중인 기록이 함께 있어.*모모 애견미용\(영업 중\).*모모\(폐업 2025년 1월 2일\)/);
  assert.match(notes(name({ ambiguous_reason: 'place_differs', candidates: [both[0]] }), place({})), /이름에 든 동네와 달라요/);
  assert.match(notes(name({ ambiguous_reason: 'several', candidates: both }), place({})), /여러 곳에 있어요/);
  assert.match(notes(name({}), place({})), /같은 곳인지 위치로 확인하지 못했어요/);
  assert.doesNotMatch(notes(name({}), place({ match_level: 'manual' })), /위치로 확인하지 못했어요/);
});
