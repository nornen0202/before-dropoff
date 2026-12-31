// 화면의 CSS 픽셀이 실물 몇 mm인지. 브라우저의 mm는 실물과 다르므로 카드나 자에 맞춘 값만 쓴다.
export const CARD_MM = 53.98; // ISO/IEC 7810 ID-1의 짧은 변
export const RULER_MM = 50;
/** 맞춘 값과, 맞출 때의 화면 */
export interface Fit { pxPerMm: number; dpr: number; w: number; h: number; turn: boolean }
export type Broken = '' | 'none' | 'zoom' | 'turn';
const KEY = 'imankeum-screen';
export const now = () => ({ dpr: window.devicePixelRatio, w: screen.width, h: screen.height, turn: window.innerWidth > window.innerHeight && window.matchMedia('(pointer: coarse)').matches });
export function save(pxPerMm: number): Fit { try { localStorage.setItem(KEY, JSON.stringify({ pxPerMm, ...now() })); } catch {} return { pxPerMm, ...now() }; }
export function load(): Fit | null { try { return JSON.parse(localStorage.getItem(KEY) ?? 'null'); } catch { return null; } }
export function clear() { try { localStorage.removeItem(KEY); } catch {} }
/** 맞춘 값을 지금도 쓸 수 있는가. 쓸 수 없으면 까닭을 준다 */
export function broken(saved: Fit | null, view: Omit<Fit, 'pxPerMm'> & { scale: number } = { ...now(), scale: window.visualViewport?.scale ?? 1 }): Broken {
  if (!saved) return 'none';
  if (Math.abs(view.scale - 1) > 0.01) return 'zoom';
  if (view.turn !== saved.turn || view.w !== saved.w || view.h !== saved.h) return 'turn';
  if (Math.abs(view.dpr - saved.dpr) > 0.001) return 'zoom';
  return '';
}
/** 기준 길이 refMm를 화면에서 off mm 어긋나게 맞췄을 때 mm짜리 그림이 달라지는 양 */
export const errorMm = (mm: number, off: number, refMm = CARD_MM) => (mm * off) / refMm;
