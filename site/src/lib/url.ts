/** 사이트 안 주소. 저장소 이름처럼 앞에 붙는 말(site.config.ts의 url)은 여기서만 붙인다. path는 '/'로 시작한다. */
export const to = (path: string) => `${import.meta.env?.BASE_URL ?? '/'}${path.slice(1)}`;

/** 자료가 나온 GenRank 화면. 질문과 분야의 이름은 자료의 question.slug("분야--지역")에서만 가져온다. */
const GENRANK = 'https://www.genrank.com/ko-kr';
export const questionUrl = (slug: string) => `${GENRANK}/q/${encodeURIComponent(slug)}`;
export const categoryUrl = (slug: string) => `${GENRANK}/c/${encodeURIComponent(slug.split('--')[0])}`;
