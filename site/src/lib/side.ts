// 털 옆모습. 피부 선 위에 남는 털을 곧게 세워 그린다. 자르는 길이가 아니라 남는 길이가 보이게 한다.
import { COATS } from './fur.ts';

function noise(n: number) { let s = (n * 48271 + 11) % 2147483647; return () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646; }
/** x0~x1 사이에 높이 h의 털. round면 둥글게 다듬은 윗선 */
export function hairs(x0: number, x1: number, base: number, h: number, { round = false, seed = 1, step = 0.95, tones = COATS.brown.side } = {}) {
  const r = noise(seed), out: string[] = [], w = x1 - x0;
  for (let x = x0 + 1; x < x1 - 0.5; x += step) {
    const t = ((x - x0) / w) * 2 - 1, H = (round ? h * Math.sqrt(1 - 0.72 * t * t) : h) * (0.955 + r() * 0.045);
    out.push(`<path d="M${x.toFixed(1)} ${base}q${((r() - 0.5) * 4).toFixed(1)} ${(-H * 0.55).toFixed(1)} ${((r() - 0.5) * 3.4).toFixed(1)} ${(-H).toFixed(1)}" stroke="${tones[Math.floor(r() * 5)]}"/>`);
  }
  return `<g fill="none" stroke-width="1.7" stroke-linecap="round">${out.join('')}</g>`;
}
export const skin = (x0: number, x1: number, y: number) => `<rect x="${x0}" y="${y}" width="${x1 - x0}" height="5" fill="#8c5a3c"/>`;

/** 길이 고르기 한 칸의 털 */
export const step = (mm: number | null, seed: number, tones: string[]) => (mm === null ? hairs(9, 63, 56, 44, { round: true, seed: 9, tones }) : hairs(0, 72, 56, mm * 3.6, { seed, tones }));

/** 남길 털은 실선, 깎을 털은 점선. 깎을 털은 훨씬 길어서 가운데를 물결로 끊어 줄였다고 알린다. labels를 끄면 글자 없이 그린다 */
export function keepFigure(h: number, label: string, { labels = true, tones = COATS.brown.side } = {}) {
  const gone = 74, base = h + gone + 12, top = base - h, dash: string[] = [], mid = top - gone * 0.55;
  for (let x = 8; x < 200; x += 7) dash.push(`M${x} ${top - 3}V${top - gone + ((x * 7) % 5)}`);
  let wave = `M0 ${mid}`;
  for (let x = 0; x < 206; x += 26) wave += `q6.5 -8 13 0t13 0`;
  const text = labels ? `<text x="234" y="${Math.min(base, (base + top) / 2 + 6)}">${label} 남기기</text><text x="214" y="${mid - 6}">깎을 털</text><text x="214" y="${mid + 13}" class="thin">길어서 줄여 그림</text>` : '';
  return { width: 346, height: base + 8, top, mid, svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 346 ${base + 8}" width="346" height="${base + 8}" role="img" aria-label="피부에서 ${label}까지 털이 남고 그 위의 긴 털은 깎는 그림. 긴 털은 줄여 그림">
<path d="${dash.join('')}" stroke="#647a78" stroke-width="1.6" stroke-dasharray="3 4" fill="none"/><path d="${wave}" stroke="#fff" stroke-width="13" fill="none"/><path d="${wave}" transform="translate(0 -6)" stroke="#17302e" stroke-width="1.6" fill="none"/><path d="${wave}" transform="translate(0 6)" stroke="#17302e" stroke-width="1.6" fill="none"/>${hairs(4, 202, base, h, { seed: 5, tones })}${skin(0, 206, base)}
<path d="M214 ${base}H226M214 ${top}H226M220 ${base}V${top}" stroke="#17302e" stroke-width="2.5" fill="none"/>${text}</svg>` };
}
