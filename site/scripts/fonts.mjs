// 화면에 나오는 글자만 남긴 글꼴을 만든다. woff2는 화면용, ttf는 공유 이미지용이다.
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import subsetFont from 'subset-font';

const root = path.resolve(import.meta.dirname, '..');
const data = path.resolve(root, process.env.DATA_DIR ?? '../data/derived');
const web = path.join(root, 'src/assets/fonts');
const og = path.join(root, '.fonts');

const files = async (dir, pattern) =>
  (await readdir(dir, { recursive: true })).filter((f) => pattern.test(f)).map((f) => path.join(dir, f));

const sources = [
  path.join(root, 'site.config.ts'),
  ...(await files(path.join(root, 'src'), /\.(astro|ts)$/)),
  ...(await files(data, /\.json$/)),
];
const chars = new Set(Array.from({ length: 95 }, (_, i) => String.fromCharCode(32 + i)));
for (const file of sources) for (const c of await readFile(file, 'utf8')) chars.add(c);
const text = [...chars].join('');

await Promise.all([mkdir(web, { recursive: true }), mkdir(og, { recursive: true })]);
const faces = [['do-hyeon', 400], ['ibm-plex-sans-kr', 400], ['ibm-plex-sans-kr', 700]];
let total = 0;
for (const [family, weight] of faces) {
  for (const script of ['korean', 'latin']) {
    const name = `${family}-${script}-${weight}`;
    const file = await readFile(path.join(root, `node_modules/@fontsource/${family}/files/${name}-normal.woff2`));
    const woff2 = await subsetFont(file, text, { targetFormat: 'woff2' });
    await writeFile(path.join(web, `${name}.woff2`), woff2);
    await writeFile(path.join(og, `${name}.ttf`), await subsetFont(file, text, { targetFormat: 'sfnt' }));
    total += woff2.length;
  }
}
console.log(`글꼴 ${faces.length * 2}개, 글자 ${chars.size}자, 합계 ${Math.round(total / 1024)}KB`);
