// 후보와 확인 목록의 체크를 이 기기에만 저장한다. 저장할 수 없으면 화면을 닫을 때까지만 기억한다.
import type { Kind } from './data.ts';

export interface Candidate {
  name: string;
  /** 지역 주소 조각. 직접 적은 곳은 빈 글자 */
  region: string;
}

/** 업종마다 따로 저장한다. 호텔은 처음부터 쓰던 이름을 그대로 쓴다. */
const prefix = (kind: Kind) => `before-${kind}:`;
const PICKS = 'picks';
const DATE = 'date';
const checksKey = (c: Candidate) => `checks:${c.region}/${c.name}`;
export const same = (a: Candidate, b: Candidate) => a.name === b.name && a.region === b.region;

export function openStore(kind: Kind, storage: () => Storage) {
  const PREFIX = prefix(kind);
  const memory = new Map<string, string>();
  let box: Storage | null = null;
  let saving = true;
  try {
    box = storage();
    box.setItem(`${PREFIX}?`, '1');
    box.removeItem(`${PREFIX}?`);
  } catch {
    saving = false;
  }

  const read = (key: string): unknown => {
    try {
      return JSON.parse(memory.get(key) ?? box?.getItem(PREFIX + key) ?? 'null');
    } catch {
      return null;
    }
  };
  const write = (key: string, value: unknown) => {
    const text = JSON.stringify(value);
    try {
      if (!saving) throw new Error('저장 불가');
      box!.setItem(PREFIX + key, text);
      memory.delete(key);
    } catch {
      saving = false; // 그래도 전에 저장한 것은 계속 읽는다
      memory.set(key, text);
    }
  };
  const strings = (value: unknown) => (Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : []);

  const picks = (): Candidate[] => {
    const saved = read(PICKS);
    if (!Array.isArray(saved)) return [];
    return saved.filter((c) => typeof c?.name === 'string' && c.name && typeof c.region === 'string').map(({ name, region }) => ({ name, region }));
  };
  return {
    /** 기기에 저장되고 있는지. 저장에 한 번 실패하면 거짓이 된다. */
    get saving() { return saving; },
    picks,
    has: (c: Candidate) => picks().some((p) => same(p, c)),
    add: (c: Candidate) => write(PICKS, [...picks().filter((p) => !same(p, c)), { name: c.name, region: c.region }]),
    remove: (c: Candidate) => write(PICKS, picks().filter((p) => !same(p, c))),
    checks: (c: Candidate) => strings(read(checksKey(c))),
    setChecks: (c: Candidate, ids: string[]) => write(checksKey(c), ids),
    date: () => { const d = read(DATE); return typeof d === 'string' ? d : ''; },
    setDate: (d: string) => write(DATE, d),
  };
}

/** 주소에 적힌 후보. place와 region은 같은 순서로 짝을 이룬다. */
export function candidatesFrom(params: URLSearchParams): Candidate[] {
  const regions = params.getAll('region');
  const out: Candidate[] = [];
  params.getAll('place').forEach((raw, i) => {
    const c = { name: raw.trim().slice(0, 60), region: regions[i] ?? '' };
    if (c.name && !out.some((o) => same(o, c))) out.push(c);
  });
  return out;
}

export function candidatesTo(list: Candidate[]): string {
  const params = new URLSearchParams();
  for (const c of list) {
    params.append('place', c.name);
    params.append('region', c.region);
  }
  return params.size ? `?${params}` : '';
}
