// AI 답에서 센 스타일 이름과 길이. 자료는 data/derived/grooming-words.json(만드는 곳: pipeline/words.py)이고, 화면의 문장은 여기서만 만든다.
import { COATS, type Coat, type Mm, type Part } from './fur.ts';

export interface Style { key: string; name: string; rule: string; also: string; answers: number; by_rule: number; with_length: number }
export interface Said { word: string; region: string; question: string; service: string; weeks: string[]; mm: number; text: string; note: string;
  /** style: 누르면 고를 이름(뜻이 다르면 빈칸), of: 이 길이를 자기 길이로 센 이름들, over: 남긴 길이가 아니라 값이 더 붙는 경계, parts: 그 길이로 깎을 부위 */
  style: string; of: string[]; over: boolean; parts: Part[] }
export interface WordRegion { slug: string; question: { slug: string; text: string }; answers: number; named: number; styles: { name: string; answers: number }[]; part_lengths: string[]; part_length_answers: number }
export interface Read { week: string; region: string; length: string; near: string[]; text: string; why: string }
export interface Length { mm: number; answers: number; over: number }
export interface Words {
  schema: number; weeks: string[]; answers: number; named: number; by_rule: number; with_length: number; length_answers: number; part_lengths: number;
  styles: Style[]; lengths: Length[]; removed: Read[]; added: Read[]; limits: Read[]; quotes: Said[]; regions: WordRegion[];
}

/** 고를 길이. 3과 6은 AI 답에도 있고, 9와 13은 날과 덧빗 규격에서 왔다 */
export const LENGTHS: { mm: Mm; color: string }[] = [
  { mm: 3, color: '#8a4b08' }, { mm: 6, color: '#0b5c8a' }, { mm: 9, color: '#1f6b3a' }, { mm: 13, color: '#6a3b8f' }, { mm: null, color: '#2b3a42' },
];
/** 고르는 칸에 없는 길이(AI 답의 5mm, 2cm)를 눌렀을 때의 색 */
export const OTHER_COLOR = '#17605f';
export const colorOf = (mm: Mm) => LENGTHS.find((l) => l.mm === mm)?.color ?? OTHER_COLOR;
/** 3mm, 2cm, 가위컷 */
export const plain = (mm: Mm) => (mm === null ? '가위컷' : mm >= 20 ? `${mm / 10}cm` : `${mm}mm`);
export const about = (mm: Mm) => (mm === null ? '가위컷' : `약 ${plain(mm)}`);

/** 받침에 맞춘 조사 */
export const josa = (word: string, [closed, open]: [string, string]) => {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  return `${word}${code >= 0 && code % 28 ? closed : open}`;
};
export const title = (mm: Mm) => (mm === null ? '어떤 모양일까요?' : '몇 mm 남길까요?');
/** 제목 아래 문장. 말한 답 가운데 그 길이를 적지 않은 답을 앞에 둔다 */
export function countLine(s: Pick<Style, 'key' | 'name' | 'also' | 'answers' | 'with_length'>) {
  const name = s.also ? `${s.name}(${s.also})` : s.name, none = s.answers - s.with_length;
  const most = `AI 답 ${s.answers}편 ${s.with_length ? `중 ${none}편은` : '모두'} ${name} 길이를 적지 않았어요.`;
  return s.key === 'scissor' ? `${most} 가위컷은 숫자보다 모양으로 말해요.` : `${most} 맡기기 전에 개를 쓸어 정해 보세요.`;
}
/** 고른 길이를 적은 AI 답의 수 */
export function writtenLine(mm: Mm, lengths: Length[], scissor: number) {
  if (mm === null) return scissor ? `가위컷 길이를 적은 AI 답은 ${scissor}편이에요.` : '가위컷 길이를 적은 AI 답은 없었어요.';
  const n = lengths.find((l) => l.mm === mm), said = `${josa(plain(mm), ['을', '를'])} 적은 AI 답은`;
  if (!n?.answers) return `${said} 없었어요. 날 규격에서 온 길이예요.`;
  return n.over ? `${said} ${n.answers}편, ‘${plain(mm)} 초과’는 ${n.over}편이에요.` : `${said} ${n.answers}편이에요.`;
}
/** 이름의 뜻. 스포팅과 가위컷만 적고 나머지는 뜻을 지어내지 않는다 */
export const meaning = (s: Pick<Style, 'key' | 'name'>) => (s.key === 'sporting'
  ? '스포팅은 몸통은 짧게, 다리털은 길게 남기는 모양을 흔히 말해요. 미용실마다 조금 달라요.'
  : s.key === 'scissor' ? '가위컷은 기계로 밀지 않고 가위로 모양을 잡는 미용이에요. 원하는 모양의 사진을 함께 보여 주세요.'
  : `${josa(s.name, ['은', '는'])} 미용실에 어떤 모양인지 물어보세요.`);

/** 그 이름의 길이를 적은 문장 */
export const saidOf = (key: string, quotes: Said[]) => quotes.filter((q) => q.of.includes(key));
/** "6mm 2편, ‘3mm 초과’ 1편". 남긴 길이를 앞에, 값이 더 붙는 경계를 뒤에 둔다 */
export function lengthsOf(key: string, quotes: Said[]) {
  const tally = new Map<string, number>();
  for (const q of saidOf(key, quotes).sort((a, b) => Number(a.over) - Number(b.over) || a.mm - b.mm)) { const name = q.over ? `‘${plain(q.mm)} 초과’` : plain(q.mm); tally.set(name, (tally.get(name) ?? 0) + q.weeks.length); }
  return [...tally].map(([name, n]) => `${name} ${n}편`).join(', ');
}
/** 스타일 쪽의 답: "스포팅은 몇 mm예요?"에 바로 하는 말. 적지 않았다는 말은 그 이름의 길이에만 한다 */
export function answerLines(s: Style, quotes: Said[]): string[] {
  const name = s.name, none = s.answers - s.with_length, ask = s.key === 'scissor' ? '가위컷은 숫자보다 모양으로 말해요.' : '맡기기 전에 미용실에 몇 mm인지 물어보세요.';
  return s.with_length
    ? [`${josa(name, ['을', '를'])} 말한 AI 답 ${s.answers}편 가운데 ${name} 길이까지 적은 답은 ${s.with_length}편이에요.`, `적힌 길이는 ${lengthsOf(s.key, quotes)}이에요.`, `나머지 ${none}편은 ${name} 길이를 적지 않았어요. ${ask}`]
    : [`${josa(name, ['을', '를'])} 말한 AI 답은 ${s.answers}편이고, ${name} 길이를 적은 답은 없어요.`, ask];
}

/** 처음 저절로 쓸 때 나란히 만들 두 자리. 고른 길이가 항상 뒤에 온다 */
export function bands(mm: Mm, was?: Mm): { mm: Mm; name: string }[] {
  if (was !== undefined && was !== mm) return [{ mm: was, name: `지난번 ${plain(was)}` }, { mm, name: `이번 ${plain(mm)}` }];
  const steps = LENGTHS.flatMap((l) => (l.mm === null ? [] : [l.mm]));
  const beside = mm === null ? 6 : steps.findLast((m) => m < mm) ?? steps.find((m) => m > mm)!;
  return [{ mm: beside, name: plain(beside) }, { mm, name: plain(mm) }];
}

export const REST = {
  scissor: { pick: '가위로 다듬기', say: '가위로 다듬어 주세요' },
  same: { pick: '몸통과 똑같이', say: '몸통과 똑같이 해 주세요' },
  keep: { pick: '그대로 두기', say: '그대로 두어 주세요' },
  talk: { pick: '보고 함께 정하기', say: '보고 함께 정해 주세요' },
} as const;
export type Rest = keyof typeof REST;
/** 미용사에게 보여 줄 말 */
export const card = (mm: Mm, rest: Rest) => ({
  body: mm === null ? { label: '몸통', say: '가위컷으로 해 주세요', big: false } : { label: '몸통에 남길 털', say: about(mm), big: true },
  rest: { label: '다리, 얼굴, 귀, 꼬리', say: REST[rest].say },
  last: `${mm === null ? '모양이' : '길이가'} 달라질 것 같으면 먼저 말씀해 주세요.`,
});

export const FEEL = { short: '짧았어요', right: '딱 좋았어요', long: '길었어요' } as const;
export type Feel = keyof typeof FEEL;
export interface Last { mm: Mm; feel?: Feel }
const NOTED = { short: '짧았다고', right: '딱 좋았다고', long: '길었다고' };
/** 지난번 6mm, 짧았다고 적었어요. */
export const noted = (last: Last & { feel: Feel }) => `지난번 ${plain(last.mm)}, ${NOTED[last.feel]} 적었어요.`;
/** 지난번에 적은 것으로 이번에 골라 놓을 길이와 할 말 */
export function next(last: Last & { feel: Feel }): { mm: Mm; say: string } {
  const was = noted(last);
  if (last.feel === 'right') return { mm: last.mm, say: `${was} 이번에도 ${josa(plain(last.mm), ['을', '를'])} 골라 뒀어요.` };
  if (last.mm === null) return { mm: null, say: `${was} 얼마나 다르게 할지 미용사와 상의해 주세요.` };
  const steps = LENGTHS.flatMap((l) => (l.mm === null ? [] : [l.mm])), now = last.mm;
  const to = last.feel === 'short' ? steps.find((m) => m > now) : steps.findLast((m) => m < now);
  if (to === undefined) return { mm: now, say: `${was} 여기서 고를 수 있는 가장 ${last.feel === 'short' ? '긴' : '짧은'} 길이라 그대로 뒀어요. 미용사와 상의해 주세요.` };
  return { mm: to, say: `${was} 한 단계 ${last.feel === 'short' ? '긴' : '짧은'} ${to}mm를 골라 뒀어요.` };
}
/** 저장한 글이 고칠 수 없는 모양이면 없는 것으로 친다 */
export function readLast(raw: string | null): Last | null {
  try {
    const v = JSON.parse(raw ?? 'null');
    if (!v || !(v.mm === null || (typeof v.mm === 'number' && v.mm > 0 && v.mm <= 60))) return null;
    return Object.hasOwn(FEEL, v.feel ?? '') ? { mm: v.mm, feel: v.feel } : { mm: v.mm };
  } catch { return null; }
}

/* 고른 것을 주소에 담는다. 저장하지 않아도 새로 고침, 뒤로 가기, 공유한 주소에서 같은 카드가 나온다 */
export interface Chosen { style: string; mm: Mm; rest: Rest; coat: Coat }
/** AI 답에 있어서 문장을 눌러 고를 수 있는 길이 */
const SAID_MM = [5, 20];
/** 주소에서 읽는다. 모르는 값은 없는 것으로 친다. 이름이 가위컷이면 길이는 없다(null) */
export function readChosen(search: string, keys: string[]): Partial<Chosen> {
  const q = new URLSearchParams(search), out: Partial<Chosen> = {}, style = q.get('style') ?? '', rest = q.get('rest') ?? '', coat = q.get('coat') ?? '', mm = q.get('mm') ?? '';
  if (keys.includes(style)) out.style = style;
  if (style === 'scissor') out.mm = null;
  else if ([...LENGTHS.map((l) => l.mm), ...SAID_MM].some((m) => m !== null && String(m) === mm)) out.mm = Number(mm);
  if (Object.hasOwn(REST, rest)) out.rest = rest as Rest;
  if (Object.hasOwn(COATS, coat)) out.coat = coat as Coat;
  return out;
}
/** 주소에 적혀 있지만 여기서 쓸 수 없는 값의 이름. 보여 줄 카드가 말없이 다른 길이로 열리지 않게 알린다 */
export function unread(search: string, keys: string[]) {
  const q = new URLSearchParams(search), got = readChosen(search, keys);
  return ([['style', '스타일 이름'], ['mm', '길이'], ['rest', '부탁할 말'], ['coat', '털색']] as const).filter(([k]) => q.get(k) && got[k] === undefined).map(([, name]) => name);
}
export const unreadLine = (names: string[]) => (names.length ? `주소에 적힌 ${josa(names.join(', '), ['은', '는'])} 여기서 고를 수 없는 값이라 처음 값으로 열었어요. 다시 골라 주세요.` : '');
/** 다른 매개변수는 그대로 두고 고른 것만 바꾼 주소 뒷부분 */
export function writeChosen(search: string, c: Chosen) {
  const q = new URLSearchParams(search);
  q.set('style', c.style); q.set('rest', c.rest); q.set('coat', c.coat);
  if (c.mm === null) q.delete('mm'); else q.set('mm', String(c.mm));
  return `?${q}`;
}

/** "12월 6일, 13일, 20일, 27일" */
export function weekList(weeks: string[]) {
  let month = '';
  return weeks.map((w) => { const [, m, d] = w.split('-').map(Number); const out = `${m}` === month ? `${d}일` : `${m}월 ${d}일`; month = `${m}`; return out; }).join(', ');
}
