// 걸러 보기와 거리. 화면의 스크립트와 테스트가 같이 쓴다.
import type { Kind } from './data.ts';

export type Spot = [lat: number, lon: number];

export const VET_LIMIT_M = 500;

export type Filter = 'years' | 'vet' | 'also';
export type Conditions = Partial<Record<Filter, boolean>>;

/** 업종마다 쓰는 조건 */
export const FILTERS: Record<Kind, Filter[]> = { boarding: ['years', 'vet'], grooming: ['years', 'also'] };

/** 햇수나 병원 거리를 모르는 곳은 그 조건을 켰을 때 빠진다. */
export const passes = (p: { years: number | null; vet: number | null; also: boolean }, on: Conditions) =>
  (!on.years || (p.years !== null && p.years >= 1)) && (!on.vet || (p.vet !== null && p.vet <= VET_LIMIT_M)) && (!on.also || p.also);

export function km([a, b]: Spot, [c, d]: Spot): number {
  const rad = Math.PI / 180;
  const h = Math.sin(((c - a) * rad) / 2) ** 2 + Math.cos(a * rad) * Math.cos(c * rad) * Math.sin(((d - b) * rad) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

/** 거리순으로 바꾼 뒤에 적는 말. 화면에 보이는 곳의 좌표만 본다. 좌표가 하나도 없으면 null */
export function nearNote(items: { at: Spot | null; hidden: boolean }[], here: Spot): string | null {
  const far = items.flatMap((i) => (!i.hidden && i.at ? [km(here, i.at)] : []));
  if (!far.length) return null;
  const first = Math.min(...far);
  return first > 40 ? `가장 가까운 곳도 ${Math.round(first)}km쯤 떨어져 있어요.` : '가까운 순서로 바꿨어요.';
}

/** 가까운 순. 좌표가 없는 곳은 뒤에 두고 원래 순서를 지킨다. */
export function byDistance<T extends { at: Spot | null }>(items: T[], here: Spot): { item: T; km: number | null }[] {
  return items
    .map((item) => ({ item, km: item.at && km(here, item.at) }))
    .sort((a, b) => (a.km ?? Infinity) - (b.km ?? Infinity) || 0);
}
