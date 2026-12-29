import sitemap from '@astrojs/sitemap';
import { defineConfig } from 'astro/config';
import { SITE } from './site.config.ts';

export default defineConfig({
  site: SITE.url,
  base: SITE.base,
  trailingSlash: 'always',
  // Astro 7의 기본값('jsx')은 글자 사이 빈칸을 지운다. 한글 문장은 빈칸이 뜻을 가르므로 예전 방식을 쓴다.
  compressHTML: true,
  devToolbar: { enabled: false },
  integrations: [sitemap()],
});
