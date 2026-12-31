# 고지

`LICENSE`는 이 저장소에서 직접 쓴 코드와 문서에만 적용됩니다. 아래의 자료, 글꼴, 라이브러리는 각자의 조건을 따릅니다.

## 자료

| 자료 | 있는 곳 | 출처와 조건 |
|---|---|---|
| AI 답에서 뽑은 이름, 언급 수, 센 수, 인용한 문장 | `data/derived/`, `research/`, `pipeline/word_quotes.tsv`, `trial/imankeum/` | 출처: GenRank.com. 쓰는 조건은 GenRank의 안내를 따릅니다 |
| 업체 이름, 주소, 영업 상태, 전화, 좌표 | `data/derived/`, `research/`, `pipeline/*.tsv` | 행정안전부 지방행정 인허가 데이터(공공데이터포털). 포털에 적힌 이용허락범위는 "제한 없음"입니다 |

두 자료를 맞춘 결과, 분류, 건수는 이 저장소가 계산한 것이고 GenRank나 행정안전부의 수치가 아닙니다.

## 글꼴

글꼴 파일은 저장소에 없습니다. 빌드할 때 npm 꾸러미에서 화면에 나오는 글자만 남겨 만들고, 빌드 결과(`site/dist`)와 공유 이미지에 들어갑니다. 둘 다 SIL Open Font License 1.1이며 전문은 `licenses/`에 있습니다.

| 글꼴 | 저작권 | 전문 |
|---|---|---|
| Jua | Copyright 2018 The BM JUA Project Authors | `licenses/OFL-Jua.txt` |
| IBM Plex Sans KR | Copyright 2018 IBM Corp. | `licenses/OFL-IBM-Plex-Sans-KR.txt` |

## 라이브러리

직접 쓰는 npm 꾸러미와 라이선스는 `site/README.md`의 표에 있습니다. 판은 `site/package-lock.json`에 고정돼 있습니다. 파이썬 코드는 표준 라이브러리만 씁니다.
