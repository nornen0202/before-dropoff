import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CHECKLISTS, checklistText } from '../src/lib/checklist.ts';
import { makeIcs } from '../src/lib/ics.ts';
import { byDistance, passes, type Spot } from '../src/lib/filter.ts';
import { candidatesFrom, candidatesTo, openStore } from '../src/lib/picks.ts';
import { KIND_LIST, type Region } from '../src/lib/data.ts';
import { byProvince, cardSummary, cleanQuote, formatDistance, formatPhone, locality, lodgingText, otherGroups, placeQuote, regionLabel, serviceName, strapParts } from '../src/lib/view.ts';

test('전화번호를 읽기 좋게 끊는다', () => {
  for (const [raw, want] of [['025128723', '02-512-8723'], ['0234818080', '02-3481-8080'], ['0517314477', '051-731-4477'], ['07087370707', '070-8737-0707'], ['05069920118', '0506-992-0118'], ['050712345678', '0507-1234-5678'], ['15664508', '1566-4508'], ['12', '12']]) {
    assert.equal(formatPhone(raw), want);
  }
});

test('주소에서 구와 동만 쓴다', () => {
  assert.deepEqual(locality('경기도 수원시 영통구 센트럴파크로***번길 **, *층 (이의동)'), { gu: '영통구', dong: '이의동' });
  assert.deepEqual(locality('인천광역시 연수구 해돋이로***번길 *, 인피니티타워 ***호 (송도동, 상가)'), { gu: '연수구', dong: '송도동' });
  assert.deepEqual(locality('서울특별시 강남구 선릉로***길 *(삼성동)'), { gu: '강남구', dong: '삼성동' });
  // 겹친 괄호, 원본이 숫자를 가린 가(街), 괄호 없는 지번 주소
  assert.deepEqual(locality('제주특별자치도 제주시 아봉로 **-**, *층 ***호 (아라이동, 타임 빌(TIME VILLE))'), { gu: null, dong: '아라이동' });
  assert.deepEqual(locality('전북특별자치도 전주시 완산구 세내로 ***, *층 ***호 (효자동*가, 힐스테이트 효자동)'), { gu: '완산구', dong: '효자동' });
  assert.deepEqual(locality('전북특별자치도 익산시 목천로 ***, *층 (인화동*가)'), { gu: null, dong: '인화동' });
  assert.deepEqual(locality('경기도 화성시 동탄구 반송동  107-3 에이스타운 134호'), { gu: '동탄구', dong: '반송동' });
  assert.deepEqual(locality('경상남도 김해시 외동 ****-**'), { gu: null, dong: '외동' });
  assert.deepEqual(locality('경상남도 창원시 마산합포구 문화동**길 **, 상가*동 ***호'), { gu: '마산합포구', dong: null });
  assert.deepEqual(locality(''), { gu: null, dong: null });
});

test('거리와 이름 표기', () => {
  assert.equal(formatDistance(0), '같은 건물이나 바로 옆');
  assert.equal(formatDistance(172), '172m');
  assert.equal(formatDistance(2048), '2.0km');
  assert.equal(regionLabel('송도 애견호텔 추천해 줘'), '송도');
  assert.equal(serviceName('openai/gpt-7'), 'GPT');
  assert.equal(serviceName('new/thing', { 'new/thing': 'Thing 1' }), 'Thing 1');
});

test('인용은 표시만 떼고 같은 문장에 있던 것만 쓴다', () => {
  assert.equal(cleanQuote('| 허그댕 | 프리미엄 케어 | 개별 돌봄 |'), '허그댕 / 프리미엄 케어 / 개별 돌봄');
  assert.equal(cleanQuote('*   **후추하우스**는 24시간 상주합니다.[3]'), '후추하우스는 24시간 상주합니다.');
  const names = [{ id: '1', quotes: [{ scope: 'block' }] }, { id: '2', quotes: [{ scope: 'same_sentence', text: '남의 말' }] }] as never;
  assert.equal(placeQuote({ name_ids: ['1'] } as never, names), null);
  assert.equal(placeQuote({ name_ids: ['1', '2'] } as never, names)?.text, '남의 말');
});

for (const kind of KIND_LIST) {
  test(`일정 파일(${kind}): 하루 일정, 줄 길이, 특수 문자`, () => {
    const list = CHECKLISTS[kind];
    const ics = makeIcs({ date: '2026-12-31', title: list.event('멍, 하우스; 점'), description: checklistText(kind, ['멍, 하우스']), url: 'https://x.example/?a=1', stamp: new Date('2026-12-26T00:00:00Z'), uid: 'u' });
    assert.match(ics, /DTSTART;VALUE=DATE:20261231\r\nDTEND;VALUE=DATE:20270101\r\n/);
    assert.match(ics, /DTSTAMP:20261226T000000Z/);
    assert.match(ics, kind === 'boarding' ? /SUMMARY:멍\\, 하우스\\; 점에 맡기는 날/ : /SUMMARY:멍\\, 하우스\\; 점 미용 예약일/);
    assert.ok(ics.split('\r\n').every((l) => Buffer.byteLength(l) <= 75), '75바이트를 넘는 줄이 없다');
    const text = ics.replaceAll('\r\n ', '');
    for (const q of list.questions) assert.ok(text.includes(q.text), q.text);
  });
}

test('확인 목록: 업종마다 다섯 질문이고 모든 줄에 조문이 있다', () => {
  for (const kind of KIND_LIST) {
    const { questions, onTheDay } = CHECKLISTS[kind];
    assert.equal(questions.length, 5);
    const items = [...questions, ...onTheDay];
    assert.equal(new Set(items.map((i) => i.id)).size, items.length);
    for (const i of items) assert.match(i.law, /제\d+조|별표 \d+/, i.id);
  }
  // 계약서와 마릿수 기준은 위탁관리업에만 있다
  assert.doesNotMatch(JSON.stringify(CHECKLISTS.grooming), /계약서|20마리|위탁관리업/);
});

test('접힌 카드의 한 줄은 아는 것만 적는다', () => {
  const place = (record: object, services = ['a', 'b'], also: string[] = []) => ({ record, services, also_registered: also }) as never;
  const line = (p: never, kind: 'boarding' | 'grooming' = 'boarding') => cardSummary(p, kind, 6).filter(Boolean).join(' / ').replaceAll('\u00a0', ' ');
  const vet = (distance_m: number) => ({ name: '병원', distance_m });
  assert.equal(line(place({ licensed_on: '2025-01-02', years: 1, nearest_vet: vet(220) })), '등록 2025년(만 1년) / 동물병원 220m · AI 6곳 중 2곳이 부름');
  assert.equal(line(place({ licensed_on: '2026-03-02', years: 0, nearest_vet: vet(3) }, ['a'])), '등록 2026년(1년 미만) / 동물병원 바로 옆 · AI 6곳 중 1곳이 부름');
  assert.equal(line(place({ licensed_on: null, years: null, nearest_vet: null })), 'AI 6곳 중 2곳이 부름');
  // 미용은 병원 거리 대신 위탁관리업 등록이 있는지를 적는다
  const groomed = { licensed_on: '2025-01-02', years: 1, nearest_vet: vet(220) };
  assert.equal(line(place(groomed), 'grooming'), '등록 2025년(만 1년) / AI 6곳 중 2곳이 부름');
  assert.equal(line(place(groomed, ['a'], ['boarding']), 'grooming'), '등록 2025년(만 1년) / 위탁도 등록 · AI 6곳 중 1곳이 부름');
});

test('홈의 지역: 시·도로 묶고 광역시 전체를 앞에, 혼자면 이름만', () => {
  const region = (name: string, ...prefixes: string[]) => ({ region: { slug: name, address_prefixes: prefixes }, question: { text: `${name} 애견미용 추천해 줘` }, place_counts: { registered_open: 3 } }) as unknown as Region;
  const groups = byProvince([
    region('해운대', '부산광역시 해운대구'), region('대전', '대전광역시'), region('수원', '경기도 수원시'), region('부산', '부산광역시'), region('서면', '부산광역시 부산진구'),
    region('분당', '경기도 성남시 분당구'), region('목포', '전남광주통합특별시 목포시'), region('광주', '전남광주통합특별시 동구', '전남광주통합특별시 서구'), region('신규', '새로운도 어떤시'),
  ]);
  assert.deepEqual(groups.map((g) => [g.name, g.regions.map((r) => r.label).join()]), [
    ['경기', '분당,수원'], ['대전', '대전'], ['광주·전남', '광주,목포'], ['부산', '부산 전체,서면,해운대'], ['새로운도', '신규'],
  ]);
});

test('걸러 보기: 경계값, 모르는 값, 두 조건 함께', () => {
  const at = (years: number | null, vet: number | null, also = false) => ({ years, vet, also });
  const both = { years: true, vet: true };
  assert.ok(passes(at(1, 500), both));
  assert.ok(!passes(at(0, 100), both));
  assert.ok(!passes(at(3, 501), both));
  assert.ok(!passes(at(null, 100), { years: true }));
  assert.ok(!passes(at(3, null), { vet: true }));
  assert.ok(passes(at(null, null), {}));
  assert.ok(passes(at(null, null, true), { also: true }));
  assert.ok(!passes(at(3, 10), { also: true }));
  assert.ok(!passes(at(0, null, true), { years: true, also: true }));
});

test('숙소가 없으면 막대에 그 칸이 없고 합은 같다', () => {
  const count = (human_lodging: number) => [{ total: 10, registered_open: 7, not_in_ledger_detail: { human_lodging } }, { registered_open: 6, human_lodging, names: { registered_open: 7, human_lodging } }] as never[];
  for (const [lodging, keys] of [[0, 'ok,rest'], [2, 'ok,lodging,rest']] as const) {
    const parts = strapParts(count(lodging)[0], count(lodging)[1]);
    assert.equal(parts.map((p) => p.key).join(), keys);
    assert.equal(parts.reduce((s, p) => s + p.n, 0), 10);
  }
});

test('지점 기록을 뗀 숙소는 지점을 모른다고 적는다', () => {
  const place = { name: '아늑', names: ['아늑'], class: 'not_in_ledger', detail: 'human_lodging', match_level: null, lodging: null };
  const region = { places: [place], names: [], place_counts: { human_lodging: 1, names: { human_lodging: 1 } } } as unknown as Region;
  const [group] = otherGroups(region, 'boarding');
  assert.match(group.entries[0].note!, /이곳인지는 확인하지 못했어요/);
});

test('지점이 분명하지 않은 폐업 기록은 폐업한 곳이라고 단정하지 않는다', () => {
  const at = (candidate: object, ambiguous_reason: string | null) => {
    const names = [{ name: '구름', class: 'ambiguous', detail: null, ambiguous_reason, candidates: [{ name: '구름 광교점', address: '', open: false, ...candidate }] }];
    return otherGroups({ places: [], names, place_counts: { names: {} } } as unknown as Region, 'boarding')[0].entries[0].note;
  };
  const why = 'closed_branch_unclear';
  assert.equal(at({ status: '폐업', closed_on: '2025-04-10' }, why), '같은 상호의 폐업 기록이 있어요(등록 이름 구름 광교점, 폐업 신고 2025년 4월 10일). 같은 지점인지 전화로 확인하세요');
  assert.equal(at({ status: '말소', closed_on: '2026-07-22' }, why), '같은 상호의 말소 기록이 있어요(등록 이름 구름 광교점, 말소 2026년 7월 22일). 같은 지점인지 전화로 확인하세요');
  assert.equal(at({ status: '휴업', closed_on: null }, why), '같은 상호의 휴업 기록이 있어요(등록 이름 구름 광교점). 같은 지점인지 전화로 확인하세요');
  assert.equal(at({ status: '폐업', closed_on: '2025-04-10' }, null), '이름이 일부만 맞는 등록 기록: 구름 광교점');
});

test('후보가 같은 동에 있으면 도로 이름까지 적어 가를 수 있게 한다', () => {
  const at = (addresses: string[]) => {
    const names = [{ name: '구름', class: 'ambiguous', detail: null, ambiguous_reason: null, override: { action: 'doubt' }, candidates: addresses.map((address) => ({ name: '구름', address, open: true, status: '정상', closed_on: null })) }];
    return otherGroups({ places: [], names, place_counts: { names: {} } } as unknown as Region, 'boarding')[0].entries[0].note;
  };
  assert.equal(at(['경기도 의정부시 호국로****번길 **, *층 (의정부동)', '경기도 의정부시 신흥로 ***, *층 (의정부동)']), '후보가 되는 등록 기록: 구름(영업 중), 의정부동 호국로****번길 / 구름(영업 중), 의정부동 신흥로');
  assert.equal(at(['경기도 의정부시 호국로 ** (의정부동)', '경기도 의정부시 추동로 *** (신곡동)']), '후보가 되는 등록 기록: 구름(영업 중), 의정부동 / 구름(영업 중), 신곡동');
});

test('후보가 하나면 이름이 같을 때만 동네가 다르다고 말한다', () => {
  const at = (name: string) => {
    const names = [{ name: '구름', class: 'ambiguous', detail: null, ambiguous_reason: null, override: { action: 'doubt' }, candidates: [{ name, address: '경기도 수원시 영통구 광교로 ** (이의동)', open: true, status: '정상', closed_on: null }] }];
    return otherGroups({ places: [], names, place_counts: { names: {} } } as unknown as Region, 'boarding')[0].entries[0].note;
  };
  assert.equal(at('구 름'), '같은 이름의 등록 기록이 있지만 AI 답과 동네가 달라요: 구 름(영업 중), 영통구 이의동');
  assert.equal(at('구름 반려견 교육센터'), '이름이 일부만 맞는 등록 기록: 구름 반려견 교육센터(영업 중), 영통구 이의동');
});

test('폐업·말소 묶음은 가게가 아니라 등록 기록의 상태를 동과 날짜와 함께 말한다', () => {
  const at = (names: string[], match_level: string, record: object) => {
    const place = { name: names[0], names, class: 'registered_not_open', detail: null, match_level, record: { name: '구름', address: '경기도 수원시 영통구 광교로 *** (이의동, 구름빌딩)', ...record } };
    return otherGroups({ places: [place], names: [], place_counts: { registered_not_open: 1, names: { registered_not_open: 1 } } } as unknown as Region, 'grooming')[0];
  };
  const spot = '같은 곳인지 위치로 확인하지 못했어요';   // 견준 기록이 없으면 이 말이 기본이다
  const tail = ` ${spot}. 이름이 같은 다른 곳일 수 있으니 맡기기 전에 전화로 확인하세요.`;
  const group = at(['구름'], 'exact', { status: '폐업', closed_on: '2025-04-10' });
  assert.equal(group.title, '같은 이름의 등록 기록이 폐업·말소');
  assert.deepEqual(group.entries[0], { names: ['구름'], checked: false, spot, brief: '구름: 이의동 2025년 4월 10일 폐업', note: `같은 이름의 등록 기록이 폐업 신고됐어요(등록 이름 구름, 이의동, 2025년 4월 10일).${tail}` });
  assert.equal(at(['구름'], 'exact', { status: '말소', closed_on: '2026-07-22' }).entries[0].note, `같은 이름의 등록 기록이 말소됐어요(등록 이름 구름, 이의동, 2026년 7월 22일).${tail}`);
  assert.equal(at(['구름'], 'exact', { status: '휴업', closed_on: null }).title, '같은 이름의 등록 기록이 폐업·말소·휴업');
  assert.equal(at(['구름 광교점'], 'manual', { status: '휴업', closed_on: null, address: '' }).entries[0].note, `이름이 조금 달라 하나씩 대조해 이은 등록 기록이 휴업 상태예요(등록 이름 구름).${tail}`);
});

test('위치를 견줘 맞은 폐업·말소 이름은 근거를 적고, 지금 닫았는지는 전화로 물으라고 한다', () => {
  for (const [location_check, said] of [['answer', 'AI 답의 위치와 등록 주소가 맞아요'], ['name', '이름에 든 위치와 등록 기록이 맞아요']]) {
    const place = { name: '구름', names: ['구름'], class: 'registered_not_open', detail: null, match_level: 'exact', location_check, record: { name: '구름', address: '경기도 수원시 영통구 광교로 *** (이의동)', status: '폐업', closed_on: '2025-04-10' } };
    const [group] = otherGroups({ places: [place], names: [], place_counts: { registered_not_open: 1, names: { registered_not_open: 1 } } } as unknown as Region, 'boarding');
    const { checked, spot, note } = group.entries[0];
    assert.deepEqual([checked, spot], [true, said]);
    assert.ok(note!.endsWith(`${said}. 지금 문을 열었는지는 맡기기 전에 전화로 확인하세요.`));
  }
});

test('찾지 못한 이름 묶음은 등록이 없다는 뜻이 아니라고 말하고, 숙소 설명은 숫자를 따른다', () => {
  const names = [{ name: '구름', class: 'not_in_ledger', detail: 'unverified', ambiguous_reason: null, candidates: [] }];
  const [group] = otherGroups({ places: [], names, place_counts: { names: {} } } as unknown as Region, 'boarding');
  assert.equal(group.meaning, '등록이 없다는 뜻이 아니에요. 표기가 달라 자료에 있는데도 놓친 곳이 많으니 등록번호를 물어보세요.');
  assert.match(lodgingText(0), /미용으로 부른 이름에서는 나오지 않았어요\.$/);
  assert.match(lodgingText(2), /미용으로 부른 이름에서는 2개가 여기에 들어요\.$/);
});

test('폐업·말소 묶음의 설명과 다른 업종 영업 표시가 호텔과 미용에 모두 맞게 나온다', () => {
  for (const [kind, license, other] of [['boarding', '동물위탁관리업', '미용업'], ['grooming', '동물미용업', '위탁관리업']] as const) {
    const at = (other_open_ledgers?: string[]) => {
      const place = { name: '구름', names: ['구름'], class: 'registered_not_open', detail: null, match_level: 'exact', other_open_ledgers, record: { name: '구름', address: '', status: '폐업', closed_on: null } };
      return otherGroups({ places: [place], names: [], place_counts: { registered_not_open: 1, names: { registered_not_open: 1 } } } as unknown as Region, kind)[0];
    };
    assert.equal(at().meaning, `AI가 부른 가게가 문을 닫았다는 뜻은 아니에요. ${license} 기록만 본 것이라, 다시 등록했거나 같은 자리의 다른 업종은 영업 중일 수도 있어요.`);
    assert.deepEqual(at([other, '동물병원']).entries[0].otherOpen, [other, '동물병원']);
    assert.equal(at().entries[0].otherOpen, undefined);
  }
});

test('가까운 순: 좌표가 없는 곳은 뒤에 둔다', () => {
  const items: { id: string; at: Spot | null }[] = [{ id: '모름1', at: null }, { id: '멂', at: [35.2, 126.9] }, { id: '모름2', at: null }, { id: '가까움', at: [37.3, 127] }];
  assert.deepEqual(byDistance(items, [37.27, 127.01]).map((x) => x.item.id), ['가까움', '멂', '모름1', '모름2']);
});

const fakeStorage = (limit = Infinity) => {
  const map = new Map<string, string>();
  return {
    getItem: (k: string) => map.get(k) ?? null,
    removeItem: (k: string) => void map.delete(k),
    setItem: (k: string, v: string) => { if (map.size >= limit) throw new Error('가득 참'); map.set(k, v); },
  } as unknown as Storage;
};

test('후보와 체크는 곳마다 따로, 새로 열어도 남는다', () => {
  const storage = fakeStorage();
  const [a, b, other] = [{ name: '멍', region: 'x' }, { name: '댕', region: 'x' }, { name: '멍', region: 'y' }];
  const first = openStore('boarding', () => storage);
  first.add(a); first.add(b); first.add(a);
  first.setChecks(a, ['number']); first.setChecks(b, ['cctv', 'sick']);
  first.setDate('2027-02-05');
  const again = openStore('boarding', () => storage);
  assert.deepEqual(again.picks(), [b, a]);
  assert.deepEqual([again.checks(a), again.checks(b), again.checks(other), again.has(other)], [['number'], ['cctv', 'sick'], [], false]);
  assert.equal(again.date(), '2027-02-05');
  again.remove(b);
  assert.deepEqual(openStore('boarding', () => storage).picks(), [a]);
  assert.ok(again.saving);
});

test('업종마다 후보와 체크를 따로 담고, 호텔은 전에 저장한 것을 그대로 읽는다', () => {
  const storage = fakeStorage();
  const c = { name: '멍', region: 'x' };
  storage.setItem('before-boarding:picks', JSON.stringify([c]));
  storage.setItem('before-boarding:checks:x/멍', '["cctv"]');
  const [hotel, groom] = [openStore('boarding', () => storage), openStore('grooming', () => storage)];
  assert.deepEqual([hotel.picks(), hotel.checks(c), groom.picks(), groom.checks(c)], [[c], ['cctv'], [], []]);
  groom.add(c); groom.setDate('2027-01-02'); hotel.remove(c);
  assert.deepEqual([hotel.picks(), hotel.date(), groom.picks(), groom.date()], [[], '', [c], '2027-01-02']);
});

test('저장할 수 없으면 기억만 하고 그렇다고 알린다', () => {
  const blocked = openStore('boarding', () => { throw new Error('막힘'); });
  blocked.add({ name: '멍', region: 'x' });
  assert.deepEqual([blocked.saving, blocked.picks().length], [false, 1]);
  const full = openStore('boarding', () => fakeStorage(1));
  full.add({ name: '멍', region: 'x' });
  assert.ok(full.saving);
  full.setChecks({ name: '멍', region: 'x' }, ['number']);
  assert.deepEqual([full.saving, full.checks({ name: '멍', region: 'x' }), full.picks().length], [false, ['number'], 1]);
});

test('망가진 저장 값은 없는 것으로 본다', () => {
  const storage = fakeStorage();
  storage.setItem('before-boarding:picks', '[{"name":"멍"},{"name":"댕","region":"x"},null,3]');
  storage.setItem('before-boarding:checks:x/댕', '{깨짐');
  const store = openStore('boarding', () => storage);
  assert.deepEqual(store.picks(), [{ name: '댕', region: 'x' }]);
  assert.deepEqual(store.checks({ name: '댕', region: 'x' }), []);
});

test('후보를 주소에 싣고 다시 읽는다', () => {
  const list = [{ name: '멍 & 댕', region: 'gg-suwon' }, { name: '직접 적은 곳', region: '' }];
  assert.deepEqual(candidatesFrom(new URLSearchParams(candidatesTo(list))), list);
  assert.deepEqual(candidatesFrom(new URLSearchParams('region=gg-suwon')), []);
  assert.deepEqual(candidatesFrom(new URLSearchParams('place=%20&place=a&place=a')), [{ name: 'a', region: '' }]);
  assert.equal(candidatesTo([]), '');
  assert.match(checklistText('boarding', ['멍', '댕']), /^맡기기 전에 물어볼 것\n후보: 멍, 댕\n1\. /);
});
