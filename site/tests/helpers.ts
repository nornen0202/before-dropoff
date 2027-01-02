import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';

export const site = path.resolve(import.meta.dirname, '..');
export const dist = path.join(site, 'dist');

export const page = (url: string, root = dist) => readFileSync(path.join(root, url, 'index.html'), 'utf8');

/** 화면에 보이는 글자만. 스크립트와 스타일은 뺀다. */
export const visible = (html: string) =>
  html
    .replace(/<(script|style)\b[\s\S]*?<\/\1>/g, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;|\u00a0/g, ' ').replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ');

/** 지역 화면 위쪽: 이름표의 글과, 바로 뒤 할 일 묶음의 단추 [모양, 가는 곳, 글] */
export function facts(html: string) {
  const [, tag, after] = html.match(/<div class="tag"[^>]*>([\s\S]*?)<\/div>\s*<\/div>\s*(<div class="todo"[\s\S]*?<\/div>)/) ?? [];
  if (!after) throw new Error('이름표 바로 뒤에 할 일 묶음이 없다');
  return {
    tag: visible(tag).trim(), said: visible(after.match(/<p class="unsaid"[\s\S]*?<\/p>/)![0]).trim(),
    todo: [...after.matchAll(/<a class="([^"]*)" href="([^"]*)"[^>]*>([^<]*)<\/a>/g)].map((m) => m.slice(1).map((s) => s.replaceAll('&amp;', '&'))),
  };
}

/** 빌드 결과의 사이트 안 주소 가운데 앞부분(address)이 다르거나 가리키는 파일이 없는 것. 화면의 링크, 글꼴, 공유 이미지, 사이트맵, robots를 모두 본다. */
export function badLinks(root: string, address: string): string[] {
  const { origin, pathname: base } = new URL(address);
  const bad: string[] = [];
  let seen = 0;
  const check = (from: string, raw: string) => {
    const url = new URL(raw.replaceAll('&amp;', '&').replaceAll('&#38;', '&'), new URL(from.replace(/index\.html$/, ''), address));
    if (url.origin !== origin) { if (/before-boarding\.example/.test(url.href)) bad.push(`${from}: ${raw}`); return; }
    seen += 1;
    const file = decodeURI(url.pathname.slice(base.length));
    const target = path.join(root, file || 'index.html', file.endsWith('/') ? 'index.html' : '');
    if (!url.pathname.startsWith(base) || !existsSync(target)) { bad.push(`${from}: ${raw}`); return; }
    const id = url.hash.slice(1);
    if (id && target.endsWith('.html') && !readFileSync(target, 'utf8').match(new RegExp(`(?:id|value)="?${id}["\\s>]`))) bad.push(`${from}: ${raw} (자리 없음)`);
  };
  for (const f of readdirSync(root, { recursive: true, encoding: 'utf8' }).map((x) => x.replaceAll('\\', '/'))) {
    if (!/\.(html|css|js|xml|txt)$/.test(f)) continue;
    const text = readFileSync(path.join(root, f), 'utf8');
    if (f.endsWith('.html')) {
      for (const [, raw] of text.matchAll(/<(?!meta)[^>]*?\s(?:href|src)="([^"]*)"/g)) if (!/^(tel|data|mailto):/.test(raw)) check(f, raw);
      for (const [, raw] of text.matchAll(/<meta property="og:(?:url|image)" content="([^"]*)"/g)) if (f !== '404.html' || raw.endsWith('.png')) check(f, raw);
      for (const [, raw] of text.matchAll(/&quot;href&quot;:&quot;([^&]*)&quot;/g)) check(f, raw);
    }
    if (/\.(html|css)$/.test(f)) for (const [, raw] of text.matchAll(/url\(["']?((?!["']?data:)[^"')]+)/g)) check(f, raw);
    if (f.endsWith('.xml')) for (const [, raw] of text.matchAll(/<loc>([^<]*)/g)) check(f, raw);
    if (f === 'robots.txt') check(f, text.match(/Sitemap: (\S+)/)![1]);
    // 스크립트가 만드는 주소는 앞부분을 붙이는 함수(url.ts의 to, 줄인 이름은 한두 글자)를 거쳐야 한다
    if (f.endsWith('.js')) for (const [, call, raw] of text.matchAll(/([\w$.]*\(?)[`"'](\/(?:checklist|boarding|grooming|method|town|style)\/[^`"']*)/g)) if (!/^[\w$]{1,2}\($/.test(call)) bad.push(`${f}: ${raw}`);
  }
  if (!seen) bad.push('본 주소가 없음');
  return bad;
}

export const astroBuild = (outDir: string, env: Record<string, string>) =>
  execFileSync(process.execPath, [path.join(site, 'node_modules/astro/bin/astro.mjs'), 'build', '--outDir', outDir], {
    cwd: site, env: { ...process.env, ASTRO_TELEMETRY_DISABLED: '1', ...env }, stdio: 'pipe',
  });
