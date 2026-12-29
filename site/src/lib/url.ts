/** 사이트 안 주소. 저장소 이름처럼 앞에 붙는 말(site.config.ts의 url)은 여기서만 붙인다. path는 '/'로 시작한다. */
export const to = (path: string) => `${import.meta.env?.BASE_URL ?? '/'}${path.slice(1)}`;
