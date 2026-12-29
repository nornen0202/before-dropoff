// 맡기는 날 일정 파일(RFC 5545).
const escape = (s: string) => s.replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');

/** YYYY-MM-DD이고 달력에 있는 날짜인지. 날짜 칸에는 연도를 다섯 자리 넘게 적을 수도 있다. */
export function isDate(s: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const d = new Date(`${s}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().startsWith(s); // 2월 30일처럼 다음 달로 넘어가는 날은 뺀다
}

/** 한 줄은 75바이트까지. 한글은 3바이트라 글자 경계에서 끊는다. */
function fold(line: string): string {
  const size = (s: string) => new TextEncoder().encode(s).length;
  const out: string[] = [];
  let now = '';
  for (const c of line) {
    if (size(now + c) > (out.length ? 74 : 75)) {
      out.push(now);
      now = '';
    }
    now += c;
  }
  return [...out, now].join('\r\n ');
}

export function makeIcs(o: { date: string; title: string; description: string; url: string; stamp: Date; uid: string }): string {
  const day = o.date.replaceAll('-', '');
  const next = new Date(`${o.date}T00:00:00Z`);
  next.setUTCDate(next.getUTCDate() + 1);
  const compact = (d: Date) => d.toISOString().replace(/[-:]|\.\d{3}/g, '');
  return [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//before-boarding//KO',
    'BEGIN:VEVENT',
    `UID:${o.uid}`,
    `DTSTAMP:${compact(o.stamp)}`,
    `DTSTART;VALUE=DATE:${day}`,
    `DTEND;VALUE=DATE:${compact(next).slice(0, 8)}`,
    `SUMMARY:${escape(o.title)}`,
    `DESCRIPTION:${escape(o.description)}`,
    `URL:${o.url}`,
    'END:VEVENT',
    'END:VCALENDAR',
    '',
  ].map(fold).join('\r\n');
}
