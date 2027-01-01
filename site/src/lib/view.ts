// 데이터를 화면 문장으로 바꾼다. 문구 규칙은 이 파일과 checklist.ts에 모은다.
import { KINDS, type Candidate, type Counts, type Index, type Kind, type LedgerRecord, type Linked, type Name, type Place, type PlaceCounts, type Region } from './data.ts';
import { to } from './url.ts';

const SERVICE_NAMES: [prefix: string, name: string][] = [
  ['anthropic/', 'Claude'],
  ['google/', 'Gemini'],
  ['openai/', 'GPT'],
  ['serpapi/google-ai-overview', '구글 AI 개요'],
  ['serpapi/naver-ai-mode', '네이버 AI 탭'],
  ['serpapi/naver-ai-overview', '네이버 AI 브리핑'],
];

export const serviceName = (id: string, labels: Record<string, string> = {}) =>
  SERVICE_NAMES.find(([prefix]) => id.startsWith(prefix))?.[1] ?? labels[id] ?? id;

/** 질문에 쓴 지역 이름("수원 애견호텔 추천해 줘" → 수원). 행정구역 이름보다 사람들이 부르는 이름에 가깝다. */
export const regionLabel = (question: string) => question.split(' ')[0];

/** 자료를 찾은 범위. "경기도 수원시"처럼 적고, 여러 구에 걸치면 지역 이름만 쓴다. */
export const regionArea = (r: Region) =>
  r.region.address_prefixes.length === 1 ? r.region.address_prefixes[0] : r.region.name;

export function formatDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return `${y}년 ${m}월 ${d}일`;
}

/** 측정 주를 부르는 말. "12월 27일 주". 화면은 언제 읽힐지 몰라서 "이번 주"라고 하지 않는다. */
export const weekLabel = (iso: string) => `${formatDate(iso).replace(/^\d+년 /, '')} 주`;

/** 이름과 수를 센 기간. 이름은 4주를 합친 것이고, 답 문장과 낱말 수는 마지막 한 주(weekLabel)의 것이다. */
export const spanLabel = (iso: string) => `${weekLabel(iso)}까지 4주`;

/** 등록 자료의 기준일. 자료마다 다르면 대부분의 날짜를 적고 다른 자료를 따로 적는다. 뒤에 " 기준"을 붙여 쓴다. */
export function sourceDates(sources: Pick<Index['sources'][number], 'ledger' | 'as_of'>[]): string {
  const dates = new Map<string, Set<string>>();
  for (const s of sources) {
    const day = s.as_of.slice(0, 10);
    dates.set(day, (dates.get(day) ?? new Set()).add(s.ledger));
  }
  const pairs = [...dates.values()].reduce((n, ledgers) => n + ledgers.size, 0);
  const [main, ...others] = [...dates.keys()].sort((a, b) => dates.get(b)!.size - dates.get(a)!.size || a.localeCompare(b));
  if (!others.length) return formatDate(main);
  if (dates.get(main)!.size * 2 <= pairs) return [main, ...others].sort().map(formatDate).join(', ');
  const short = (day: string) => (day.slice(0, 4) === main.slice(0, 4) ? formatDate(day).replace(/^\d+년 /, '') : formatDate(day));
  // 자료 이름은 모두 받침으로 끝난다(…업, 동물병원)
  return [`대부분 ${formatDate(main)}`, ...others.sort().map((d) => `${[...dates.get(d)!].join('·')}은 ${short(d)}`)].join(', ');
}

export function formatPhone(raw: string): string {
  const n = raw.replace(/\D/g, '');
  if (/^1\d{7}$/.test(n)) return `${n.slice(0, 4)}-${n.slice(4)}`;
  const area = n.startsWith('02') ? 2 : /^050\d/.test(n) ? 4 : 3;   // 0506 같은 평생번호·안심번호는 앞이 네 자리다
  if (!n.startsWith('0') || n.length < area + 7 || n.length > area + 8) return raw;
  return `${n.slice(0, area)}-${n.slice(area, -4)}-${n.slice(-4)}`;
}

export function formatDistance(m: number): string {
  if (m < 10) return '같은 건물이나 바로 옆';
  return m < 1000 ? `${m}m` : `${(m / 1000).toFixed(1)}km`;
}

/** 등록 연도와 햇수. 햇수는 자료 기준일(asOf)까지 센 것이라 그 날짜를 함께 적는다. */
export function licensed(r: LedgerRecord, asOf: string): string | null {
  if (!r.licensed_on) return null;
  const [y, m] = r.licensed_on.split('-').map(Number);
  const since = r.years === null ? '' : ` (${formatDate(asOf)} 기준 ${r.years < 1 ? '1년 미만' : `만 ${r.years}년`})`;
  return `${y}년 ${m}월${since}`;
}

/** 접힌 카드의 요약: [동네 옆에 적을 "등록 2025년(만 1년)", 그다음 줄 "동물병원 220m · AI 6곳 중 2곳이 부름"]. 모르는 것은 빼고, 까닭은 펼친 곳에 적는다.
 * 잠깐 다녀오는 미용은 병원 거리 대신 위탁관리업 등록도 있는지를 적는다. */
export function cardSummary(p: Place, kind: Kind, asked: number): [when: string, rest: string] {
  const r = p.record!;
  const age = r.years === null ? '' : r.years < 1 ? '(1년 미만)' : `(만 ${r.years}년)`;
  const line = (items: (string | false | null)[]) => items.filter(Boolean).map((t) => String(t).replaceAll(' ', '\u00a0')).join(' · '); // 항목 안에서는 줄을 바꾸지 않는다
  return [line([r.licensed_on && `등록 ${r.licensed_on.slice(0, 4)}년${age}`]), line([
    kind === 'grooming' && p.also_registered.includes('boarding') && '위탁도 등록',
    kind === 'boarding' && r.nearest_vet && `동물병원 ${r.nearest_vet.distance_m < 10 ? '바로 옆' : formatDistance(r.nearest_vet.distance_m)}`,
    `AI ${asked}곳 중 ${p.services.length}곳이 부름`,
  ])];
}

/** 시·도를 부르는 짧은 이름. 홈에서는 이 순서로 놓는다. */
const PROVINCES: Record<string, string> = {
  서울특별시: '서울', 인천광역시: '인천', 경기도: '경기', 강원특별자치도: '강원', 세종특별자치시: '세종', 대전광역시: '대전',
  충청북도: '충북', 충청남도: '충남', 전북특별자치도: '전북', 전남광주통합특별시: '광주·전남', 대구광역시: '대구', 경상북도: '경북',
  부산광역시: '부산', 울산광역시: '울산', 경상남도: '경남', 제주특별자치도: '제주',
};

export interface RegionLink { slug: string; label: string; open: number; question: string }

/** 홈의 지역 목록. 시·도로 묶고, 광역시 전체를 그 안의 지역 앞에 둔다. 나머지는 가나다순. */
export function byProvince(regions: Region[]): { name: string; regions: RegionLink[] }[] {
  const groups = new Map<string, Region[]>();
  for (const r of regions) {
    const province = r.region.address_prefixes[0].split(' ')[0];
    groups.set(province, [...(groups.get(province) ?? []), r]);
  }
  const order = Object.keys(PROVINCES);
  const rank = (p: string) => (order.includes(p) ? order.indexOf(p) : order.length);
  return [...groups].sort(([a], [b]) => rank(a) - rank(b) || a.localeCompare(b, 'ko')).map(([province, list]) => ({
    name: PROVINCES[province] ?? province,
    regions: list
      .map((r) => ({ r, whole: r.region.address_prefixes[0] === province, label: regionLabel(r.question.text) }))
      .sort((a, b) => Number(b.whole) - Number(a.whole) || a.label.localeCompare(b.label, 'ko'))
      .map(({ r, whole, label }) => ({ slug: r.region.slug, label: whole && list.length > 1 ? `${label} 전체` : label, open: r.place_counts.registered_open, question: r.question.slug })),
  }));
}

/** 주소에서 구·군과 동·읍·면만. 번지는 원본에서 가려져 있다. */
export function locality(address: string): { gu: string | null; dong: string | null } {
  const gu = address.split(' ').slice(1, 4).filter((t) => /^[가-힣]+[구군]$/.test(t)).at(-1) ?? null;
  // 괄호 안에 괄호가 또 있기도 하고(타임 빌(TIME VILLE)), 원본이 가(街)의 숫자를 가리기도 한다(효자동*가). 가린 숫자는 떼고 동만 쓴다
  const inside = address.split(/[(),]/).slice(address.split('(')[0].split(',').length).map((t) => t.trim().replace(/\*+가$/, ''));
  const dong =
    inside.find((t) => /^[가-힣]+\d*(동|\d가|가)$/.test(t)) ??
    address.match(/[시군구]\s+([가-힣]+(?:동|동\d가))\s+[\d*]/)?.[1] ??
    address.split(' ').find((t) => /^[가-힣]+[읍면]$/.test(t)) ?? null;
  return { gu, dong };
}

export const localityText = (address: string) => {
  const { gu, dong } = locality(address);
  return [gu, dong].filter(Boolean).join(' ');
};

const bare = (s: string) => s.normalize('NFKC').toLowerCase().replace(/[\s·.,\-_'’&()]/g, '');
export const sameName = (a: string, b: string) => bare(a) === bare(b);

export const mapUrl = (name: string, area: string) =>
  `https://map.naver.com/p/search/${encodeURIComponent(`${area} ${name}`)}`;

export const checklistUrl = (kind: Kind, name: string, region: string) =>
  to(`/checklist/${KINDS[kind].slug}/?${new URLSearchParams({ place: name, region })}`);

/** 동네별 묶음. 구가 여럿이면 구로, 아니면 동으로 나눈다. 부른 AI 수로 줄 세우지 않고 가나다순으로 둔다. */
export function byNeighborhood(places: Place[]): { name: string; places: Place[] }[] {
  const spots = places.map((p) => ({ p, ...locality(p.record?.address ?? '') }));
  // 주소에 구가 빠진 곳은 구의 가짓수로 치지 않는다
  const wide = new Set(spots.map((s) => s.gu).filter(Boolean)).size > 1;
  const groups = new Map<string, Place[]>();
  for (const s of spots) {
    const key = (wide ? s.gu : s.dong) ?? '동네를 알 수 없는 곳';
    groups.set(key, [...(groups.get(key) ?? []), s.p]);
  }
  const ko = (a: string, b: string) => a.localeCompare(b, 'ko');
  return [...groups].sort(([a], [b]) => ko(a, b)).map(([name, list]) => ({ name, places: list.sort((a, b) => ko(a.name, b.name)) }));
}

/** 표 기호와 굵은 글씨 같은 표시만 떼고 말은 그대로 둔다. */
export function cleanQuote(text: string): string {
  return text
    .replace(/\*\*|__|`/g, '')
    .replace(/\[\d+\]/g, '')
    .replace(/^\s*(?:[*\-]|\d+\.)\s+/, '')
    .replace(/^\s*\|\s*|\s*\|\s*$/g, '')
    .replace(/\s*\|\s*/g, ' / ')
    .replace(/\s+/g, ' ')
    .trim();
}

/** 업체에 붙이는 문장은 그 업체의 이름과 같은 문장에 있던 것만. */
export const placeQuote = (p: Place, names: Name[]) =>
  names.filter((n) => p.name_ids.includes(n.id)).flatMap((n) => n.quotes).find((q) => q.scope === 'same_sentence') ?? null;

/** "122곳(이름 146개)". 곳은 등록 기록 수, 이름은 AI가 부른 이름 수다. */
export const placesAndNames = (c: PlaceCounts, kind: Linked) => `${c[kind]}곳(이름 ${c.names[kind]}개)`;

/** 확인된 곳의 목록으로 내려가는 단추. 0곳이면 고를 것이 없어 두지 않는다. */
export const pickText = (open: number) => (open === 0 ? null : open === 1 ? '확인된 1곳 보기' : `확인된 ${open}곳에서 고르기`);
/** 그 단추 위의 안내. 고를 곳이 여럿일 때만 고르라고 말한다. */
export const askText = (open: number) => `${open > 1 ? '아래에서 곳을 고른 뒤, ' : ''}맡기기 전에 직접 물어보세요.`;

/** 폐업·말소 묶음의 이름. 가게가 아니라 등록 기록의 상태를 말하고, 휴업 기록이 있을 때만 휴업도 적는다. */
export const closedTitle = (places: Place[]) =>
  `같은 이름의 등록 기록이 폐업·말소${places.some((p) => p.class === 'registered_not_open' && p.record!.status === '휴업') ? '·휴업' : ''}`;

/** 방법 화면의 숙소 설명. 미용으로 부른 이름에서도 나왔는지는 그때의 숫자로 말한다. */
export const lodgingText = (groomNames: number) =>
  `숙박업, 관광숙박업, 민박업 자료에서 찾았어요. 미용으로 부른 이름에서는 ${groomNames ? `${groomNames}개가 여기에 들어요` : '나오지 않았어요'}.`;

/** 이름이 어떻게 맞았는지. 부분 일치는 반드시 이 말로 쓴다. */
export const matchPhrase = (p: Place, registered: string) =>
  p.match_level === 'manual' ? (p.names.some((n) => sameName(n, registered)) ? '하나씩 대조해 이은 등록 기록' : '이름이 조금 달라 하나씩 대조해 이은 등록 기록')
    : p.match_level === 'partial' ? '이름이 일부만 맞는 등록 기록'
    : p.names.some((n) => sameName(n, registered)) ? '같은 이름의 등록 기록' : '이름이 거의 같은 등록 기록';

/** 폐업 기록이 있지만 같은 지점인지 분명하지 않을 때. 폐업한 곳이라고 단정하지 않는다. */
const closedNote = ({ name, status, closed_on }: Candidate) => {
  const when = closed_on ? `, ${status === '폐업' ? '폐업 신고' : status} ${formatDate(closed_on)}` : '';
  return `같은 상호의 ${status} 기록이 있어요(등록 이름 ${name}${when}). 같은 지점인지 전화로 확인하세요`;
};

const closedState = (status: string) => ({ 폐업: '폐업 신고됐어요', 말소: '말소됐어요' })[status] ?? `${status} 상태예요`;

/** 폐업·말소 이름의 위치를 견줬는지. 견준 기록이 없으면 언제나 none의 말이 나온다. */
const SPOT = {
  answer: 'AI 답의 위치와 등록 주소가 맞아요',
  name: '이름에 든 위치와 등록 기록이 맞아요',
  none: '같은 곳인지 위치로 확인하지 못했어요',
};
export const spotText = (p: Pick<Place, 'location_check'>) => SPOT[p.location_check ?? 'none'];

/** 폐업·말소 묶음의 한 곳. 부른 가게가 폐업했다고 말하지 않고 등록 기록의 상태를 동과 날짜와 함께 말한다. */
function closedEntry(p: Place): Said {
  const { status, closed_on, name, address } = p.record!;
  const { gu, dong } = locality(address);
  const when = [dong ?? gu, closed_on && formatDate(closed_on)].filter(Boolean).join(', ');
  const checked = spotText(p) !== SPOT.none;
  return {
    checked, spot: spotText(p),
    ...(p.other_open_ledgers?.length ? { otherOpen: p.other_open_ledgers } : {}),
    brief: [p.name, [dong ?? gu, closed_on && formatDate(closed_on), status].filter(Boolean).join(' ')].join(': '),
    note: `${matchPhrase(p, name)}이 ${closedState(status)}(등록 이름 ${name}${when && `, ${when}`}). ${spotText(p)}. ${checked ? '지금 문을 열었는지는 맡기기 전에 전화로 확인하세요.' : '이름이 같은 다른 곳일 수 있으니 맡기기 전에 전화로 확인하세요.'}`,
  };
}

const stateText = ({ open, status, closed_on }: Pick<Candidate, 'open' | 'status' | 'closed_on'>) =>
  open ? '' : `(${status}${closed_on ? ` ${formatDate(closed_on)}` : ''})`;

/** 다른 업종이나 다른 지역의 폐업·말소 기록에 이어진 곳. 하나씩 대조한 것이 아니면 위치를 견주지 않았다고 적는다. */
const unchecked = (p: Place, open: boolean) => (open || p.match_level === 'manual' ? '' : `. ${SPOT.none}`);

/** 후보마다 붙일 동네. 같은 동에 후보가 둘이면 동만으로는 가를 수 없어 도로 이름까지 적는다. */
const spots = (list: Candidate[], where: (address: string) => string) => {
  const at = list.map((c) => where(c.address));
  return at.map((dong, i) => (at.indexOf(dong) === at.lastIndexOf(dong) ? dong : [dong, list[i].address.match(/\s([가-힣]\S*(?:로|길))\s/)?.[1]].filter(Boolean).join(' ')));
};

/** 하나씩 대조하고도 정하지 못한 이름의 후보들. 영업 상태를 함께 적는다. */
const doubtNote = (name: string, list: Candidate[], where: (address: string) => string) =>
  `${list.length > 1 ? '후보가 되는 등록 기록' : sameName(name, list[0].name) ? '같은 이름의 등록 기록이 있지만 AI 답과 동네가 달라요' : '이름이 일부만 맞는 등록 기록'}: ${candidatesText(list, where)}`;

const candidatesText = (list: Candidate[], where: (address: string) => string) =>
  list.map((c, i) => `${c.name}${c.open ? '(영업 중)' : stateText(c)}${spots(list, where)[i]}`).join(' / ');

/** 규칙이 정하지 못한 까닭마다 후보 앞에 적는 말 */
const REASON = {
  place_differs: '비슷한 이름의 등록 기록이 있지만 이름에 든 동네와 달라요',
  open_too: '폐업·말소 기록과 영업 중인 기록이 함께 있어 어느 곳인지 정하지 못했어요',
  several: '이름이 맞는 등록 기록이 여러 곳에 있어요',
};

const undecidedNote = (n: Name, where: (address: string) => string) =>
  n.override?.action === 'doubt' ? doubtNote(n.name, n.candidates, where) :
  n.ambiguous_reason === 'closed_branch_unclear' ? closedNote(n.candidates[0])
    : n.ambiguous_reason && n.candidates.length ? `${REASON[n.ambiguous_reason]}: ${candidatesText(n.candidates, where)}`
    : n.candidates.length ? `이름이 일부만 맞는 등록 기록: ${n.candidates.map((c, i) => `${c.name}${spots(n.candidates, where)[i]}`).join(' / ')}` : null;

export interface Entry {
  /** AI가 부른 이름들 */
  names: string[];
  note: string | null;
  /** 묶음이 접혀 있어도 보이는 한 줄. 폐업·말소 기록은 어느 동의 언제 기록인지 */
  brief?: string;
  /** 폐업·말소 기록의 위치를 견줬는지 적는 말과, 견줘서 맞았는지 */
  spot?: string;
  checked?: boolean;
  otherOpen?: string[];
}
type Said = Omit<Entry, 'names'>;

export interface Group {
  key: string;
  title: string;
  meaning: string;
  /** 기록에 이어진 묶음은 곳과 이름을, 나머지는 이름만 센다. */
  size: string;
  entries: Entry[];
  /** 사람 이름으로 보여 적지 않은 이름 수. size에는 들어 있다 */
  withheld?: number;
  /** 물어볼 것 챙기기로 이어 줄지 */
  ask: boolean;
}

export function otherGroups(r: Region, kind: Kind): Group[] {
  const { license } = KINDS[kind];
  const [others, does] = kind === 'grooming' ? ['위탁관리업, 판매업', '미용해 주는 곳'] : ['미용업, 판매업', '맡아 주는 곳'];
  const school = r.names.some((n) => n.detail === 'unverified' && n.name.includes('학원'));
  const ko = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name, 'ko');
  const where = (address: string) => (localityText(address) ? `, ${localityText(address)}` : '');
  const linked = (group: Linked, note: (p: Place) => string | null | Said) => ({
    size: placesAndNames(r.place_counts, group),
    entries: r.places.filter((p) => (p.detail ?? p.class) === group).sort(ko).map((p): Entry => {
      const said = note(p);
      return { names: p.names, ...(said && typeof said === 'object' ? said : { note: said }) };
    }),
  });
  const loose = (group: string, note: (n: Name) => string | null = () => null, withheld = 0) => {
    const names = r.names.filter((n) => (n.detail ?? n.class) === group).sort(ko);
    return { withheld, size: `이름 ${names.length + withheld}개`, entries: names.map((n) => ({ names: [n.name], note: note(n) })) };
  };
  const groups: Group[] = [
    {
      key: 'registered_not_open',
      title: closedTitle(r.places),
      meaning: `AI가 부른 가게가 문을 닫았다는 뜻은 아니에요. ${license} 기록만 본 것이라, 다시 등록했거나 같은 자리의 다른 업종은 영업 중일 수도 있어요.`,
      ...linked('registered_not_open', closedEntry),
      ask: true,
    },
    {
      key: 'other_pet_license',
      title: '다른 동물 업종 기록만 있는 곳',
      meaning: `${license}에서는 같은 이름을 찾지 못했고 ${others} 같은 다른 업종 기록만 있어요. ${does}인지 등록번호로 확인하세요.`,
      ...linked('other_pet_license', (p) => {
        const { name, address, ledger } = p.record!;
        return `${matchPhrase(p, name)}: ${name}, ${ledger}${stateText(p.record!)}${where(address)}${unchecked(p, p.record!.open)}`;
      }),
      ask: true,
    },
    {
      key: 'human_lodging',
      title: '사람이 묵는 숙소',
      meaning: `${license} 등록은 찾지 못했고 숙박업으로 등록된 곳이에요. 함께 묵는 숙소일 가능성이 커요.`,
      ...linked('human_lodging', (p) => {
        if (!p.lodging) return '숙박업 등록 자료에 이름이 같은 지점이 있지만, 이곳인지는 확인하지 못했어요';
        const registered = p.lodging.names;
        if (p.match_level !== 'exact') return `${matchPhrase(p, registered[0])}: ${registered.join(', ')}`;
        return registered.some((n) => p.names.some((m) => sameName(n, m))) ? null : `등록 이름: ${registered.join(', ')}`;
      }),
      ask: false,
    },
    {
      key: 'other_region',
      title: '다른 지역에 등록된 곳',
      meaning: '이 지역에서는 찾지 못했고 같은 시·도의 다른 곳에 등록 기록이 있어요. 위치를 먼저 확인하세요.',
      ...linked('other_region', (p) => {
        const o = p.other_region!;
        return `${matchPhrase(p, o.name)}: ${o.name}, ${o.area}${o.open ? '' : `(${o.status})`}${unchecked(p, o.open)}`;
      }),
      ask: true,
    },
    {
      key: 'ambiguous',
      title: '어느 곳인지 정하지 못한 이름',
      meaning: '맞는 등록 기록이 둘 이상이거나, 폐업 기록이 있지만 같은 지점인지 알 수 없거나, 등록 기록의 이름이나 동네가 AI 답과 다른 이름이에요. 주소와 등록번호로 어느 곳인지 확인하세요.',
      ...loose('ambiguous', (n) => undecidedNote(n, where)),
      ask: true,
    },
    {
      key: 'unverified',
      title: '같은 이름을 찾지 못한 이름',
      meaning: '등록이 없다는 뜻이 아니에요. 표기가 달라 자료에 있는데도 놓친 곳이 많으니 등록번호를 물어보세요.' + (school ? ' 이름에 ‘학원’이 든 곳은 미용을 가르치는 곳일 수 있어요.' : ''),
      ...loose('unverified', undefined, r.withheld),
      ask: true,
    },
    {
      key: 'not_business',
      title: '업체가 아닌 이름',
      meaning: 'AI 답에 나왔지만 맡기는 곳이 아니라 예약 서비스나 앱, 지도의 이름이에요.',
      ...loose('not_business'),
      ask: false,
    },
  ];
  return groups.filter((g) => g.entries.length > 0 || g.withheld);
}

/** 목줄 막대의 칸. 칸 길이는 이름 수이고 합은 언제나 total과 같다. 숙소가 없으면 그 칸은 없다. */
export function strapParts(c: Counts, p: PlaceCounts) {
  const lodging = c.not_in_ledger_detail.human_lodging;
  const rest = c.total - c.registered_open - lodging;
  return [
    { key: 'ok', label: '등록·영업 확인', n: c.registered_open, text: placesAndNames(p, 'registered_open') },
    { key: 'lodging', label: '사람이 묵는 숙소', n: lodging, text: placesAndNames(p, 'human_lodging') },
    { key: 'rest', label: '확인이 필요한 이름', n: rest, text: `${rest}개` },
  ].filter((x) => x.key !== 'lodging' || x.n > 0);
}

/** 지역의 가운데 자리. 등록 좌표의 평균이며, 가까운 지역을 고를 때만 쓴다. */
export function center(r: Region): [number, number] | null {
  const spots = r.places.map((p) => p.record).filter((x) => x?.lat != null && x.lon != null);
  if (!spots.length) return null;
  const mean = (f: (x: LedgerRecord) => number) => spots.reduce((s, x) => s + f(x!), 0) / spots.length;
  return [Number(mean((x) => x.lat!).toFixed(3)), Number(mean((x) => x.lon!).toFixed(3))];
}
