// 공유 미리보기 이미지. 화면과 같은 숫자를 목줄 막대와 이름표로 그린다.
import { readdirSync } from 'node:fs';
import path from 'node:path';
import { Resvg } from '@resvg/resvg-js';
import { SITE } from '../../site.config.ts';
import type { Counts, Kind, PlaceCounts } from './data.ts';
import { BANDS, Dog, WORLD } from './fur.ts';
import { strapParts } from './view.ts';
import { colorOf } from './words.ts';

const FILL: Record<string, string> = { ok: '#0b5c8a', lodging: '#efc793', rest: '#bccccb' };
// 제목 글꼴에 없는 글자(가운뎃점 등)가 하나라도 있으면 그 줄 전체가 다른 글꼴로 그려진다.
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');

const text = (t: string, x: number, y: number, size: number, more = '') =>
  `<text x="${x}" y="${y}" font-family="Jua" font-size="${size}" fill="#17302e" ${more}>${esc(t)}</text>`;

/** 목줄에 매달린 이름표. 미용은 아래가 빗살이다. */
function tag(kind: Kind, cx: number, width: number, lines: [text: string, size: number][]): string {
  const [left, right] = [cx - width / 2, cx + width / 2];
  const n = Math.round((width + 14) / 34);
  const teeth = Array.from({ length: n }, (_, i) => `<rect x="${left + (i * (width - 20)) / (n - 1)}" y="540" width="20" height="42" fill="#efc793"/>`);
  const bottom = kind === 'grooming' ? `V548H${left}` : `V550a32 32 0 0 1-32 32H${left + 32}a32 32 0 0 1-32-32`;
  let y = 440 - 86;
  return `<path d="M${left} 400a80 80 0 0 1 80-80H${right - 80}a80 80 0 0 1 80 80${bottom}z" fill="#efc793"/>${kind === 'grooming' ? teeth.join('') : ''}
    <circle cx="${cx}" cy="346" r="15" fill="#eaf1f0"/>
    <rect x="${cx - 23}" y="256" width="46" height="98" rx="23" fill="none" stroke="#17302e" stroke-width="9"/>
    ${lines.map(([t, size]) => text(t, cx, (y += 86), size, 'text-anchor="middle"')).join('')}`;
}

function draw(heading: string, bar: string, tags: string, name: [x: number, y: number]): Uint8Array<ArrayBuffer> {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630">
    <rect width="1200" height="630" fill="#eaf1f0"/>
    ${text(heading, 64, 150, 92)}
    ${bar}
    <path d="M0 224H1200M0 270H1200" stroke="#7f9896" stroke-width="3" stroke-dasharray="14 9"/>
    ${tags}
    ${text(SITE.name, ...name, 46)}
  </svg>`;
  return render(svg);
}

function render(svg: string): Uint8Array<ArrayBuffer> {
  const dir = path.resolve(process.cwd(), '.fonts');
  return new Uint8Array(new Resvg(svg, { font: { loadSystemFonts: false, fontFiles: readdirSync(dir).map((f) => path.join(dir, f)) } }).render().asPng());
}

/** 화면과 같은 가닥으로 그린, 등을 3mm와 6mm로 나란히 깎은 개. 스크립트가 없을 때의 그림이고 공유 그림에도 들어간다 */
let once: Uint8Array<ArrayBuffer> | null = null;
export function dogPicture(): Uint8Array<ArrayBuffer> {
  if (once) return once;
  const dog = new Dog(null);
  dog.beside([3, 6]);
  const tag = (i: number, mm: number) => { const [x, y] = BANDS.tags[i]; return `<rect x="${x - 22}" y="${y - 12}" width="44" height="24" rx="6" fill="${colorOf(mm)}"/><text x="${x}" y="${y + 5.5}" text-anchor="middle" font-family="Jua" font-size="16" fill="#fff">${mm}mm</text>`; };
  return (once = render(`<svg xmlns="http://www.w3.org/2000/svg" width="${WORLD.w * 2}" height="${WORLD.h * 2}" viewBox="0 0 ${WORLD.w} ${WORLD.h}">${dog.svg()}${tag(0, 3)}${tag(1, 6)}</svg>`));
}
/** 새 화면의 공유 그림: 왼쪽에 말, 오른쪽 미용대 위에 개 */
export function ogDog(lines: [text: string, size: number][]) {
  let y = 96;
  const dog = Buffer.from(dogPicture()).toString('base64');
  return render(`<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630"><rect width="1200" height="630" fill="#cfe0de"/><rect y="560" width="1200" height="70" fill="#54716e"/>
    <image x="548" y="36" width="648" height="540" href="data:image/png;base64,${dog}"/>
    ${lines.map(([t, size]) => { y += size * 1.24; const out = text(t, 60, y - size * .24, size); return out; }).join('')}
    <text x="60" y="608" font-family="Jua" font-size="40" fill="#fff">${esc(SITE.name)}</text></svg>`);
}

export function ogImage(kind: Kind, heading: string, counts: Counts, places: PlaceCounts) {
  let x = 0;
  const bar = strapParts(counts, places).map((p) => {
    const w = (1200 * p.n) / counts.total;
    const out = `<rect x="${x}" y="214" width="${w}" height="66" fill="${FILL[p.key]}"/>`;
    x += w;
    return out;
  });
  return draw(heading, bar.join(''), tag(kind, 778, 716, [[`AI가 부른 이름 ${counts.total}개 중`, 58], [`등록과 영업 확인 ${places.registered_open}곳`, 74]]), [64, 572]);
}

/** 업종마다 하나인 확인 목록. 수를 적지 않으므로 막대는 한 색이다. */
export const ogChecklist = (kind: Kind, heading: string) =>
  draw(heading, `<rect y="214" width="1200" height="66" fill="${FILL.ok}"/>`, tag(kind, 778, 716, [['전화로 물어볼', 58], ['다섯 가지', 74]]), [64, 572]);
