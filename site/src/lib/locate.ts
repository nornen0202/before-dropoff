// 내 위치를 한 번 묻는다. 브라우저가 답하지 않는 동안에도 화면이 멈춰 있지 않게, 기다린 시간을 따로 잰다.
import type { Spot } from './filter.ts';

/** none: 위치 기능이 없음, denied: 허용하지 않음, late: 묻는 창에 답이 없거나 오래 걸림, failed: 찾지 못함 */
export type Lost = 'none' | 'denied' | 'late' | 'failed';
/** 위치를 허용할지 묻는 창에 답하지 않으면 브라우저는 아무것도 알려 주지 않는다. 그래서 여기서 잰다 */
export const WAIT = 12000;

/** late를 알린 뒤에도 위치가 오면 found를 부른다(늦게 허용했을 때) */
export function locate(found: (at: Spot) => void, lost: (why: Lost) => void) {
  const geo = navigator.geolocation;
  if (!geo) return lost('none');
  const timer = setTimeout(() => lost('late'), WAIT);
  geo.getCurrentPosition(
    ({ coords }) => { clearTimeout(timer); found([coords.latitude, coords.longitude]); },
    (error) => { clearTimeout(timer); lost(error.code === error.PERMISSION_DENIED ? 'denied' : 'failed'); },
    { timeout: 10000, maximumAge: 600000 },
  );
}
