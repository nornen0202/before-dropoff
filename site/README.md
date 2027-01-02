# site

"이만큼 남겨요" 사이트. AI가 말한 미용 스타일의 길이를 개를 쓸어 정하고 미용사에게 보여 줄 화면을 만든다. 애견미용실 이름을 등록 자료와 맞춰 본 화면도 있다. Astro와 TypeScript로 만들었고, 빌드한 뒤에는 서버나 API를 부르지 않는다. 분석·추적 스크립트와 외부 글꼴 주소도 없다.

```
npm ci
npm run build     # 글꼴 만들기 → 타입 검사 → dist/ 에 빌드
npm test          # dist/ 의 숫자, 문구, 검색 노출을 검사한다. 먼저 빌드해야 한다
npm run preview   # 빌드 결과를 연다
npm run dev       # 고치면서 볼 때
```

Node 22.23.4 이상이 필요하다.

## 화면

| 주소 | 파일 | 내용 |
|---|---|---|
| `/` | `src/pages/index.astro`, `src/scripts/cut.ts` | 개를 쓸어 길이 정하기, 보여 줄 화면(`#ask`, `#show`), 실제 크기 맞추기(`#real`), 적힌 길이(`#same`), 지역 고르기(`#town`). 고른 것은 주소에 적는다(`?style=<이름>&mm=<길이>&rest=<부탁할 말>&coat=<털색>`, 읽고 쓰는 곳은 `words.ts`의 `readChosen`, `writeChosen`). `?gl=0`은 WebGL2 없는 그림 |
| `/style/<이름>/` | `src/pages/style/[key].astro` | 그 이름을 말한 답 수, 길이를 적은 문장, 지역마다의 수. 문장과 이름의 연결은 자료의 `of`에서 온다 |
| `/town/<지역>/` | `src/pages/town/[region].astro` | 그 지역 답에 나온 스타일 이름 |
| `/method/` | `src/pages/method/index.astro` | 센 방법과 그림의 한계 |
| `/grooming/`, `/grooming/<지역>/`, `/checklist/grooming/`, `/method/registry/` | `src/pages/[kind]/`, `src/pages/checklist/`, `src/pages/method/registry.astro` | 등록 확인. 첫 화면에서는 보여 줄 화면 아래에서만 이어진다 |

털은 `src/lib/fur.ts`가 그린다. WebGL2, 2D 캔버스, SVG(공유 그림)가 같은 가닥을 쓴다. 화면이 자주 늦으면 `cut.ts`의 `LEVELS`대로 해상도와 가닥 수를 낮춘다. 숫자가 든 문장은 `src/lib/words.ts` 한 곳에서 만든다.

애견호텔 화면은 빌드에서 뺐다. 코드와 자료는 남아 있고 `SITE_KINDS=boarding,grooming`으로 빌드하면 나온다. `npm test`가 이렇게도 빌드해 본다. `src/pages/checklist/_index.astro`(업종 고르기)는 이름 앞의 `_` 때문에 빌드되지 않는다.

## 자료

스타일 이름과 길이는 `../data/derived/grooming-words.json`(만드는 곳: `pipeline/words.py`)에서 읽는다. 아래는 등록 확인 화면의 자료다.

`../data/derived/<업종>/*.json`을 빌드 때 읽는다. 필드의 뜻은 `pipeline/README.md`에 있다. 지역은 `index.json`에서 읽으므로 자료가 늘면 다시 빌드하면 된다. 다른 자료로 빌드하려면 환경 변수 `DATA_DIR`을 준다.

자료의 건수는 모두 `counts`(이름 수)와 `place_counts`(곳 수)에서 나온다. 예외는 방법 화면의 세 정확도 시험과 폐업·말소 대조 결과다. 한 번 판정하고 그대로 두는 수라 `method/registry.astro`에 직접 적고, `npm test`가 `../research/`의 판정 표와 견준다. 등록 자료의 기준일은 `index.json`의 `sources`에서 계산해 자료마다 다르면 따로 적는다(`view.ts`의 `sourceDates`). `/grooming/`과 `/method/registry/`는 `index.json`의 한 번만 센 값을 쓰고, 지역 화면은 그 지역 질문 안에서만 센 값을 쓴다. 측정 주도 자료의 `week`에서 나오므로 새 주 자료로 빌드하면 바뀐다.

지역 목록은 시·도로 묶는다(`view.ts`의 `byProvince`). 주소 범위가 시·도 하나 전체인 지역은 같은 묶음에 다른 지역이 있을 때 "부산 전체"처럼 적고 맨 앞에 둔다.

## 바꿀 때 보는 곳

| 바꿀 것 | 파일 |
|---|---|
| 사이트 이름과 주소(임시 주소) | `site.config.ts` |
| 사이트 안 주소와 GenRank 질문·분야 링크 만들기 | `src/lib/url.ts` |
| 업종 추가 | `src/lib/data.ts`의 `KINDS`, `src/lib/checklist.ts`의 `CHECKLISTS`, `src/lib/filter.ts`의 `FILTERS` |
| 등록 상태별 문구, 묶음 | `src/lib/view.ts` |
| 걸러 보기의 조건과 거리 | `src/lib/filter.ts` |
| 확인 목록의 후보와 체크 저장(이 기기의 localStorage) | `src/lib/picks.ts` |
| 첫 화면의 문장, 고를 길이, 다음에 골라 놓을 길이 | `src/lib/words.ts` |
| 털색, 개의 모양, 털 그리기 | `src/lib/fur.ts` |
| 확인 목록 문구와 근거 조문 | `src/lib/checklist.ts` |
| 공유 이미지 | `src/lib/og.ts` |
| 색, 글꼴, 기본 모양 | `src/styles/global.css` |

## 주소

확인 목록의 후보와 체크는 업종마다 따로 저장한다(`before-boarding:`, `before-grooming:`). 확인 목록의 주소에 적힌 지역이나 이름이 자료에 없으면 화면 위쪽에서 알린다. 견줄 이름은 빌드할 때 그 화면에 넣어 둔다(`#sources`).

GenRank 링크는 자료의 `question.slug`(`분야--지역`)로만 만든다. 질문은 `/ko-kr/q/<slug>`, 분야는 `/ko-kr/c/<"--" 앞>`이다.

문구 규칙: 못 찾은 이름을 등록하지 않은 곳처럼 쓰지 않는다. 부분 일치는 등록 이름을 함께 보여 준다. 업체 인용은 `scope`가 `same_sentence`인 것만 쓴다. `npm test`가 금지어와 인용 범위를 검사한다.

`site.config.ts`의 주소는 임시값(`before-boarding.example`)이다. 배포할 때 바꿔야 canonical, 사이트맵, 공유 이미지 주소가 맞는다. 그 줄을 고치거나 빌드와 시험에 같은 `SITE_URL`을 준다.

GitHub Pages처럼 주소에 저장소 이름이 붙으면 앞부분까지 적는다(`https://<계정>.github.io/<저장소>`). 사이트 안 주소는 모두 `src/lib/url.ts`의 `to('/…')`로 만들어 앞부분이 한 곳에서만 붙는다. `npm test`는 임의의 저장소 이름으로 한 번 더 빌드해 링크, 글꼴, 공유 이미지, 사이트맵, robots.txt가 가리키는 파일이 있는지 본다. 저장소 이름이 붙은 주소에서는 검색 로봇이 `robots.txt`를 읽지 않는다(도메인 바로 아래 것만 읽는다). 모두 허용이라 달라지는 것은 없지만, 사이트맵은 검색 엔진의 관리 화면에 따로 알려야 한다.

## 라이선스

직접 쓰는 의존성이다. 판은 `package-lock.json`에 고정돼 있다.

| 이름 | 쓰는 곳 | 라이선스 |
|---|---|---|
| Jua (`@fontsource/jua`) | 제목 글꼴. 빌드 결과에 들어간다 | OFL-1.1 |
| IBM Plex Sans KR (`@fontsource/ibm-plex-sans-kr`) | 본문 글꼴. 빌드 결과에 들어간다 | OFL-1.1 |
| astro, @astrojs/sitemap | 빌드 | MIT |
| @astrojs/check, @types/node | 타입 검사 | MIT |
| typescript | 타입 검사 | Apache-2.0 |
| subset-font | 화면에 나오는 글자만 남긴 글꼴 만들기 | BSD-3-Clause |
| @resvg/resvg-js | 공유 이미지(PNG) 만들기 | MPL-2.0 |

글꼴은 6.0.0이 아니라 5.3.1을 쓴다. 6.0.0에는 한글이 한 파일로 된 것이 없다. TypeScript는 `@astrojs/check`가 지원하는 6까지만 쓴다.

자료 출처: GenRank.com(AI 답), 행정안전부 지방행정 인허가 데이터. 화면 아래에 출처와 기준일을 적는다.
