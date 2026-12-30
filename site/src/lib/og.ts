// 공유 미리보기 이미지. 화면과 같은 숫자를 목줄 막대와 이름표로 그린다.
import { readdirSync } from 'node:fs';
import path from 'node:path';
import { Resvg } from '@resvg/resvg-js';
import { SITE } from '../../site.config.ts';
import type { Counts, Kind, PlaceCounts } from './data.ts';
import { strapParts } from './view.ts';

const FILL: Record<string, string> = { ok: '#0f5b4a', lodging: '#ffb9c4', rest: '#c3d3cb' };
// 제목 글꼴에 없는 글자(가운뎃점 등)가 하나라도 있으면 그 줄 전체가 다른 글꼴로 그려진다.
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');

const text = (t: string, x: number, y: number, size: number, more = '') =>
  `<text x="${x}" y="${y}" font-family="Do Hyeon" font-size="${size}" fill="#12302a" ${more}>${esc(t)}</text>`;

/** 목줄에 매달린 이름표. 미용은 아래가 빗살이다. */
function tag(kind: Kind, cx: number, width: number, lines: [text: string, size: number][]): string {
  const [left, right] = [cx - width / 2, cx + width / 2];
  const n = Math.round((width + 14) / 34);
  const teeth = Array.from({ length: n }, (_, i) => `<rect x="${left + (i * (width - 20)) / (n - 1)}" y="540" width="20" height="42" fill="#ffb9c4"/>`);
  const bottom = kind === 'grooming' ? `V548H${left}` : `V550a32 32 0 0 1-32 32H${left + 32}a32 32 0 0 1-32-32`;
  let y = 440 - 86;
  return `<path d="M${left} 400a80 80 0 0 1 80-80H${right - 80}a80 80 0 0 1 80 80${bottom}z" fill="#ffb9c4"/>${kind === 'grooming' ? teeth.join('') : ''}
    <circle cx="${cx}" cy="346" r="15" fill="#e9f1ec"/>
    <rect x="${cx - 23}" y="256" width="46" height="98" rx="23" fill="none" stroke="#12302a" stroke-width="9"/>
    ${lines.map(([t, size]) => text(t, cx, (y += 86), size, 'text-anchor="middle"')).join('')}`;
}

function draw(heading: string, bar: string, tags: string, name: [x: number, y: number]): Uint8Array<ArrayBuffer> {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630">
    <rect width="1200" height="630" fill="#e9f1ec"/>
    ${text(heading, 64, 150, 92)}
    ${bar}
    <path d="M0 224H1200M0 270H1200" stroke="#7d988d" stroke-width="3" stroke-dasharray="14 9"/>
    ${tags}
    ${text(SITE.name, ...name, 46)}
  </svg>`;
  const dir = path.resolve(process.cwd(), '.fonts');
  const png = new Resvg(svg, { font: { loadSystemFonts: false, fontFiles: readdirSync(dir).map((f) => path.join(dir, f)) } }).render().asPng();
  return new Uint8Array(png);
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

/** 홈: 업종마다 이름표 하나. 막대는 비율이 아니라 목줄일 뿐이라 한 색이다. */
export const ogHome = (heading: string, tags: { kind: Kind; choice: string; open: number }[]) =>
  draw(heading, `<rect y="214" width="1200" height="66" fill="${FILL.ok}"/>`,
    tags.map((t, i) => tag(t.kind, 330 + i * 540, 480, [[t.choice, 66], [`확인된 곳 ${t.open}곳`, 50]])).join(''), [980, 80]);
