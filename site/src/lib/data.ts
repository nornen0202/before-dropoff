// data/derived/<업종>/ 의 JSON을 빌드 때 읽는다. 필드의 뜻은 pipeline/README.md에 있다.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import type { Words } from './words.ts';

export type PlaceClass = 'registered_open' | 'registered_not_open' | 'other_pet_license' | 'not_in_ledger' | 'ambiguous';
export type Detail = 'human_lodging' | 'other_region' | 'not_business' | 'unverified';

export interface LedgerRecord {
  ledger: string;
  name: string;
  match_step: number;
  address: string;
  licensed_on: string | null;
  years: number | null;
  open: boolean;
  status: string;
  closed_on: string | null;
  phone: string | null;
  lat: number | null;
  lon: number | null;
  nearest_vet: { name: string; distance_m: number } | null;
}

export interface Quote {
  service: string;
  scope: 'same_sentence' | 'block';
  terms: string[];
  text: string;
}

/** 어느 곳인지 정하지 못한 이름의 후보 기록. */
export interface Candidate {
  name: string;
  address: string;
  open: boolean;
  status: string;
  closed_on: string | null;
}

/** AI가 부른 이름 하나. */
export interface Name {
  id: string;
  name: string;
  class: PlaceClass;
  detail: Detail | null;
  /** manual은 AI 답과 등록 기록을 하나씩 대조해 이은 것 */
  match_level: 'exact' | 'manual' | 'partial' | null;
  mentions_4w: number;
  services: string[];
  record: LedgerRecord | null;
  /**
   * ambiguous의 까닭. 나머지는 null.
   * closed_branch_unclear: 폐업 기록에 이어졌지만 같은 지점인지 분명하지 않다. place_differs: 이름에 든 동네가 등록 주소와 다르다.
   * open_too: 폐업 기록과, 이름이 맞는 영업 중 기록이 함께 있다. several: 이름이 맞는 기록이 여러 곳에 있다.
   */
  ambiguous_reason: 'closed_branch_unclear' | 'place_differs' | 'open_too' | 'several' | null;
  candidates: Candidate[];
  lodging: { ledgers: string[]; names: string[]; matches: number; address: string } | null;
  other_region: { area: string; name: string; open: boolean; status: string; address: string } | null;
  /** 하나씩 대조해 고친 이름이면 무엇을 왜 고쳤는지 */
  override: { action: FixAction; reason: string; date: string } | null;
  quotes: Quote[];
}

/** 등록 기록 하나. 같은 기록에 이어진 이름을 묶은 것이다. */
export interface Place extends Omit<Name, 'ambiguous_reason' | 'candidates' | 'quotes' | 'override'> {
  name_ids: string[];
  names: string[];
  /** 같은 자리에 비슷한 이름으로 영업 중인 등록이 또 있는 업종 */
  also_registered: Kind[];
  other_open_ledgers?: string[];
  /** 영업 중이 아닌 기록에만 있다. 위치를 하나씩 견준 근거(AI 답, 이름에 든 위치). 견준 적이 없으면 none */
  location_check?: 'answer' | 'name' | 'none';
}

export type Linked = 'registered_open' | 'registered_not_open' | 'other_pet_license' | 'human_lodging' | 'other_region';
export type PlaceCounts = Record<Linked, number> & { partial: Record<Linked, number>; names: Record<Linked, number> };

export interface Counts extends Record<PlaceClass, number> {
  total: number;
  not_in_ledger_detail: Record<Detail, number>;
  partial: Record<PlaceClass, number> & { not_in_ledger_detail: Record<Detail, number> };
}

/** 하나씩 대조해 고친 이름 수: 이은 기록을 끊은 것, 다른 기록에 이은 것, 숙소 분류는 두고 지점만 뗀 것, 정하지 못함으로 두고 후보를 적은 것 */
export type FixAction = 'cut' | 'link' | 'unlink' | 'doubt';
export type Overrides = Record<'total' | FixAction, number>;

/** 답 수(answers)와, 업종마다 정해 둔 낱말이 든 답 수 */
export type AnswerTerms = { answers: number; 등록: number } & Record<string, number>;

export interface Region {
  region: { slug: string; name: string; address_prefixes: string[] };
  question: { slug: string; text: string };
  week: string;
  from_week: string;
  counts: Counts;
  place_counts: PlaceCounts;
  overrides: Overrides;
  /** 사람 이름으로 보여 적지 않은 이름 수. counts에는 있고 names에는 없다 */
  withheld: number;
  answer_terms: AnswerTerms;
  places: Place[];
  names: Name[];
}

/** 전체 숫자(counts, place_counts, overrides)는 여러 지역 질문에 함께 나온 곳과 이름을 한 번만 센 것이다. */
export interface Index {
  schema: number;
  week: string;
  as_of: string;
  counts: Counts;
  place_counts: PlaceCounts;
  overrides: Overrides;
  /** 사람 이름으로 보여 적지 않은 이름 수 */
  withheld: number;
  /** 지역별 숫자를 그대로 더한 것. 화면에는 쓰지 않는다. */
  simple_sum: { counts: Counts; place_counts: PlaceCounts; overrides: Overrides };
  /** 폐업·말소·휴업 이름 가운데 위치를 견줘 맞은 것과 견주지 못한 것 */
  closed_checked: { checked: number; unchecked: number };
  overlap: { names: number; places: number };
  /** 다른 업종 등록도 있는 곳 수 */
  also_registered: number;
  /** 하나씩 대조해 고친 이름과 그 지역들 */
  fixed: { name: string; action: FixAction; regions: string[] }[];
  regions: { slug: string; name: string; file: string; question: string; counts: Counts; place_counts: PlaceCounts }[];
  services: Record<string, string>;
  sources: { ledger: string; portal_id: string; rows: number; as_of: string }[];
}

/** 업종. 더할 때는 여기에 한 줄을 더하고 checklist.ts에 확인 목록을 붙인다. */
export const KINDS = {
  boarding: {
    slug: 'boarding', dir: 'pets-boarding', noun: '애견호텔', license: '동물위탁관리업',
    choice: '며칠 맡기기', short: '호텔', covers: '호텔·유치원',
    also: '같은 곳에 위탁관리업(호텔·유치원) 등록도 있어요', // 다른 업종 카드에 적는 말
  },
  grooming: {
    slug: 'grooming', dir: 'pets-grooming', noun: '애견미용실', license: '동물미용업',
    choice: '미용 맡기기', short: '미용', covers: '목욕·가위컷',
    also: '같은 곳에 동물미용업 등록도 있어요',
  },
} as const;
export type Kind = keyof typeof KINDS;
export const KIND_LIST = Object.keys(KINDS) as Kind[];
/** 화면으로 만드는 업종. 애견호텔은 자료와 코드를 남겨 두고 빌드에서 뺐다. SITE_KINDS=boarding,grooming이면 함께 만든다 */
export const SHOWN = KIND_LIST.filter((k) => (process.env.SITE_KINDS ?? 'grooming').split(',').includes(k));

const SCHEMA = 10;
const root = () => path.resolve(process.cwd(), process.env.DATA_DIR ?? '../data/derived');
const read = (kind: Kind, file: string) => JSON.parse(readFileSync(path.join(root(), KINDS[kind].dir, file), 'utf8'));

export function loadWords(): Words {
  const words: Words = JSON.parse(readFileSync(path.join(root(), 'grooming-words.json'), 'utf8'));
  if (words.schema !== 1) throw new Error(`스타일 이름 자료의 스키마가 ${words.schema}입니다. 이 화면은 1을 읽습니다.`);
  return words;
}

export function loadIndex(kind: Kind): Index {
  const index: Index = read(kind, 'index.json');
  if (index.schema !== SCHEMA) throw new Error(`데이터 스키마가 ${index.schema}입니다. 이 화면은 ${SCHEMA}를 읽습니다.`);
  return index;
}

export function loadRegions(kind: Kind): Region[] {
  return loadIndex(kind)
    .regions.map((r) => read(kind, r.file) as Region)
    .sort((a, b) => b.counts.total - a.counts.total);
}
