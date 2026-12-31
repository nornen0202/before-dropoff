# pipeline

화면이 읽을 데이터 파일을 만든다. 반려동물 호텔·유치원(동물위탁관리업)과 미용(동물미용업)이 있다.

```
python -m pipeline.build_pets --kind boarding             # data/derived/pets-boarding/*.json 전체를 다시 만든다
python -m pipeline.build_pets --kind grooming             # data/derived/pets-grooming/*.json
python -m pipeline.build_pets --kind grooming --sample    # 파일은 쓰지 않고 (라) 세분에서 대조할 표본을 낸다
python -m pipeline.check_closed                           # 폐업·말소로 나온 곳 가운데 같은 길에 비슷한 상호로 다시 등록한 곳을 찾는다. 파일은 쓰지 않는다
python -m pipeline.words                                  # data/derived/grooming-words.json(스타일 이름과 길이)
python -W ignore -m unittest discover -s pipeline -t .    # 원자료 없이 된다
REBUILD=1 python -m unittest pipeline.tests.test_rebuild  # 원자료로 다시 만든 것이 data/derived와 같은지 본다(1~2분). 원자료가 없으면 건너뛴다
```

- 외부 호출은 없다. `--data-root`(기본은 환경 변수 `GENRANK_DATA_ROOT`, 없으면 저장소의 `data/raw`. git 작업 트리에서는 본 저장소의 `data/raw`)의 GenRank 캐시와 인허가 CSV만 읽는다.
- 같은 입력이면 출력이 바이트까지 같다.
- 지역은 캐시에 있는 `services-pets-<업종>--<지역>` 질문에서 정한다. 답이 있는 가장 최근 주를 쓴다. 새 지역 캐시가 생기면 코드 수정 없이 파일이 늘어난다. 주소 범위를 정하지 못한 지역은 `index.json`의 `skipped_regions`에 남는다.
- 캐시에서 빠진 지역의 옛 JSON은 다시 만들 때 지운다.

## 파일

| 파일 | 하는 일 |
|---|---|
| `names.py` | 이름 정규화, 단계별 정합, (가)~(마) 분류, 지점 충돌 검사 |
| `answers.py` | 받아 둔 GenRank 응답에서 질문별 답, 언급 수, 문장, 지역 별칭을 읽는다 |
| `partial.py` | ④단계 부분 일치. 규칙은 파일 앞머리에 적었다 |
| `triage.py` | ①~③단계에서 못 찾은 이름을 업체 아님, 사람 숙소, 부분 일치, 다른 지역, 못 찾음으로 나누는 단계 |
| `places.py` | 같은 등록 기록에 이어진 이름을 한 곳으로 묶고 곳 수를 센다 |
| `totals.py` | 여러 지역 질문에 함께 나온 곳과 이름을 한 번만 세어 `index.json`의 전체 숫자를 만든다 |
| `overrides.py`, `overrides.tsv` | AI 답과 등록 기록을 하나씩 대조해 고친 이름의 목록과, 그것을 규칙의 결과 위에 덮는 단계 |
| `withheld.py`, `withheld.tsv` | 상호 없이 사람 이름만 있어 적지 않기로 한 이름의 목록(이름 대신 ID)과, 그 이름을 빼고 수만 남기는 단계 |
| `closed.py`, `closed_checked.tsv` | 폐업·말소로 나온 이름 가운데 위치를 견줘 맞음으로 본 목록과, 그것을 자료에 붙이는 단계 |
| `spellings.py` | 후보가 없는 이름만 한글·영문 표기와 덧붙은 설명을 다시 견준다 |
| `quotes.py` | 답 본문에서 이름의 구역을 정하고 낱말이 든 문장을 뽑는다 |
| `cross.py` | 확인된 곳의 같은 자리에 이름이 비슷한 다른 업종 등록이 있는지 본다. 좌표가 둘 다 있으면 20m 안, 아니면 주소가 같아야 한다 |
| `check_closed.py` | 폐업·말소로 나온 곳마다 상호가 겹치는 영업 중 기록을 보여 준다. 잇지는 않는다 |
| `geo.py` | EPSG:5174 → WGS84 변환, 최근접 거리 |
| `sources.py` | 인허가 자료 읽기(CSV, 오픈API 응답 변환) |
| `build_pets.py` | 위를 엮어 JSON을 쓴다. 업종마다 다른 것(질문, 기준 자료, 셀 낱말)은 `KINDS`에 있다 |
| `words.py`, `word_quotes.tsv` | `trial/imankeum/`의 규칙과 읽은 뜻으로 스타일 이름과 길이를 답 단위로 세고, 화면에 옮길 문장을 붙인다. 옮긴 문장이 원문에 없으면 멈춘다 |

## 입력

`<data-root>/public/localdata-pets/<slug>/<slug>.csv` 5종(위탁, 미용, 동물병원, 판매, 장묘)과 `<data-root>/public/localdata-lodging/<slug>/<slug>.csv` 5종(숙박, 관광숙박, 관광펜션, 외국인관광도시민박, 농어촌민박). 받는 방법은 저장소 첫 화면의 README에 있다.

환경 변수 `DATA_GO_KR_KEY`가 없으면 CSV를 읽는다. 있으면 오픈API를 쓸 자리지만 내려받기(`sources.fetch_pages`)는 아직 만들지 않아 `NotImplementedError`로 멈춘다. 응답을 CSV와 같은 형식으로 바꾸는 `rows_from_pages`는 화면의 응답 명세로 만들었고 실제 응답으로는 시험하지 않았다. 숙박 업종의 응답 명세는 확인하지 않았다.

## 부분 일치 규칙의 시험

④단계 규칙은 호텔에서 못 찾은 이름을 보고 정했다. 첫 시험은 12월 27일에 처음 받은 지역의 호텔과 미용 이름에서 뽑은 160개로 했다(`research/accuracy-sample-20261227.tsv`). 그 결과를 보고 조심하는 쪽으로만 세 가지를 바꿨다. 셋째는 12월 27일에 더했다.

- ④단계로 이은 다른 동물 업종과 다른 지역은 단정하지 않고 `ambiguous`로 뒀다. 12월 28일부터는 아예 잇지 않는다(아래). 영업 중과 사람 숙소의 부분 일치는 그대로 둔다.
- 업종 말을 떼고 남은 상호가 지역 낱말뿐이면 이름 전체가 같은 기록에만 잇는다(`Triage.guard`). "배방애견"이 "배방동물병원"에 이어지던 것을 막는다.
- 겹친 말이 지점 이름이나 몇 호점뿐이면 잇지도, 후보로 보이지도 않는다(`Partial.branch_words`). "썸바디독스 (2호점)"에 "댕버드스쿨(2호점)"이 후보로 나오던 것을 막는다. 상호에도 같은 말이 있으면 막지 않는다. "독점"처럼 "점" 앞이 한 글자면 지점으로 보지 않는다.

**셋을 모두 바꾼 뒤에는 미용만 쟀고, 호텔은 재지 않았다.** 12월 28일에 처음 받은 미용 10개 지역에서 60개를 뽑았다(`research/accuracy-sample-20261228.tsv`). 맞음/틀림/확인 못 함은 ①~③단계 10/0/10, ④단계 14/1/5, 못 찾음 13/5/2다. 표본이 작아 앞 시험과의 차이를 규칙이 좋아졌다는 뜻으로 읽을 수 없다.

## 다른 업종과 다른 지역은 이름 전체가 같을 때만

12월 28일에 더했다. **둘째 시험과 검수 뒤에 하나를 더 바꾼 것이고, 그 뒤에는 재지 않았다.** 흔한 말만 겹친 다른 업체의 기록에 이어지던 것을 막는다("에이스애견미용학원"과 "에이스동물병원", "코코그루밍"과 "코코 살롱").

- 기호와 빈칸, 법인 표기, 그 등록 주소에 있는 지역 이름만 떼고 견줘 같아야 한다(`names.full_name`). 업종 말을 떼야 같아지면 잇지 않는다. 지역 이름을 떼고 남은 것이 업종 말뿐이면 떼기 전 이름이 같아야 한다.
- 업종 말을 떼야 같은 다른 업종 기록만 있으면 거기서 멈추고 `unverified`로 둔다. 다음 단계에서 더 약하게 맞는 기록을 찾지 않는다.
- ④단계 부분 일치는 기준 업종과 사람 숙소에서만 본다. 다른 업종과 다른 지역의 부분 일치는 후보로도 보이지 않는다.
- 다른 지역은 같은 단계에서 맞는 곳이 하나뿐일 때만 잇는다. 여러 지점 가운데 이름 전체가 같은 하나를 고르지 않는다.
- 같은 곳인데 풀린 이름은 AI 답의 위치·업종과 견줘 `overrides.tsv`의 `link`로 다시 이었다.

## 지점 충돌 검사

12월 26일에 더했다. **두 이름에 모두 지점 이름이 있고 서로 다르면 어느 단계에서도 잇지 않는다.** 주소가 맞아도 잇지 않는다. 문을 연 곳에 다른 지점의 폐업 기록을 붙이는 피해가 못 찾는 피해보다 크기 때문이다.

- 지점 이름은 띄어 쓴 끝 낱말이나 괄호 안의 "…점"에서 읽는다(`names.branch`). 따로 쓴 "광교 1호점"은 "광교1호점"과 같게 읽고, 앞 낱말이 업종이나 숙박 종류로 끝나면 지명으로 보지 않는다. 앞에 붙은 시·도와 시·군·구(그 등록 기록의 주소에 있는 것), 끝의 "역" 따위는 떼고 견준다.
- 본점, 직영점, 백화점, 전문점은 지점 이름으로 보지 않는다. 다만 자리를 말하지 않는 "본점"과 본점이 아닌 지점("스타필드직영점")은 서로 다른 곳이다(12월 29일, `names.main_and_branch`).
- 질문한 지역 이름에 "역"이 붙은 지점은 "역"을 떼지 않는다. 강릉역점은 강릉교동점의 앞부분이 아니다(12월 29일). "1호점"과 "2호점"은 서로 다르다.
- 이름에 지점이 있으면 단계와 영업 상태를 가리지 않고 지점 이름이 똑같은 기록, 앞부분만 같은 기록, 지점 이름이 없는 기록 순으로 본다(`build_pets.decide`).
- 한쪽 지점 이름이 다른 쪽의 앞부분이면(수원점과 수원광교점, 송도점과 송도1호점) 같은 지점일 수 있다고 본다. 지점 이름이 똑같은 기록이 있으면 그쪽을 쓰고, 없고 이런 기록이 하나뿐이면 `partial`로 잇고, 둘 이상이면 `ambiguous`로 둔다(`build_pets.decide`).
- 한쪽에만 지점 이름이 있으면 막지 않는다. 다른 동의 기록에 이어질 위험은 대부분 여기에 남아 있다. 붙여 쓴 "구름살롱역삼점"도 읽지 않는다.

**폐업·말소는 더 확실할 때만 표시한다(`build_pets.closed_unclear`).** 폐업·말소 기록에 이어졌더라도 지점 이름이 한쪽에만 있거나, 앞부분 관계이거나, ④단계 부분 일치이면 `registered_not_open`이 아니라 `ambiguous`로 두고 `ambiguous_reason`에 `closed_branch_unclear`를 적는다. 양쪽 지점이 같거나 양쪽 모두 지점 이름이 없는 `exact`만 폐업·말소다. 영업 중 기록에 이어지는 것은 바뀌지 않는다.

**화면에 나오는 폐업·말소·휴업 기록은 이름 전체가 같거나 위치를 견줘 맞은 것뿐이다(`build_pets.sure_of_closed`).** 12월 28일에 더했다. 업종 말을 떼어야 같거나 일부만 맞는 기록은 `closed_checked.tsv`에 있을 때만 남긴다. `ambiguous`의 후보와 `overrides.tsv`로 이은 기록도 같다.

- 이름 전체가 같다는 것은 `names.same_name`이다. 띄어쓰기·기호·법인 표기와 등록 주소의 지역 이름을 떼고 견주며, "구름(GUREUM)"처럼 괄호로 나란히 적은 한글·영문 표기는 하나만 같아도 된다. 괄호 안이 업종이나 지점이면 떼지 않는다.
- 남는 기록이 없으면 같은 지역에서 이름 전체가 같은 영업 중 기록, 숙박업 기록 순으로 찾고, 없으면 `unverified`다. 영업 중인 후보는 그대로 둔다.
- `tests/test_closed.py`가 만들어 둔 자료 전체에서 이를 확인한다.

## 12월 29일에 바꾼 규칙

공개본을 다른 AI 도구(Gemini)가 훑은 보고서의 지적을 Claude가 하나씩 확인해 고쳤다. 앞의 두 시험 결과는 이 규칙의 값이 아니다. 12월 30일의 셋째 시험이 이 규칙까지 쟀다. 바꾸기 전과 후의 결과를 견줘 달라진 이름을 모두 봤고, 규칙을 만들지 않은 다른 Claude 작업자가 한 번 더 봐서 찾은 틀린 연결도 고쳤다. 사례마다 `tests/test_review.py`에 고치기 전에는 실패하는 시험이 있다.

- **폐업보다 영업 중 기록을 먼저 본다.** 띄어쓰기만 다른 영업 중 기록이 있으면 거기에 잇는다(`build_pets.decide`). "올리스24 양산"처럼 질문한 지역 전체를 부르는 말이 붙은 이름은 그 말을 뗀 상호의 다른 곳이 있으면 `several`로 둔다. 폐업·말소 기록에 이어졌는데 같은 자리에 업종 말만 다른 이름의 영업 중 기록이 있으면 그 기록에 `partial`로 잇고, 이름이 맞는 영업 중 기록이 다른 자리에 있으면 `open_too`로 둔다. 영업 중 기록은 기준 업종에서만 찾는다. 위치를 견줘 맞은 폐업 기록은 그대로 둔다(`build_pets.careful`).
- **이름에 든 동네가 등록 주소와 다르면 `place_differs`로 둔다.** 이 시·도의 등록 주소에 나오는 행정구역 이름만 읽는다. 화이트역삼점처럼 아는 지명으로 나뉘지 않는 말과, 질문한 지역 전체를 부르는 말은 보지 않는다. 사람 숙소는 분류만 두고 기록을 뗀다.
- **④단계에서 두 글자만 겹치면 후보로만 보인다.** AI가 부른 핵심이 등록 이름의 온전한 낱말이거나 지점까지 같으면 잇는다. 애견사, 테마파크, 하우스 같은 흔한 말만 겹치면 후보로도 두지 않는다(`partial.py`).
- **한쪽에만 "학원"이 있으면 기준 업종에서 잇지 않는다**(`names.same_trade`).
- **같은 곳인지는 좌표로 먼저 본다.** 영업 중 기록의 좌표가 둘 다 있으면 30m, 없으면 읍·면·동이고 읍·면이면 리까지다(`names.apart`). 등록 이름에서 지역 이름을 뗀 것과 떼지 않은 것을 모두 찾아서 여러 지점이 있는 상호가 한 지점에 이어지지 않는다.
- **인용문의 구역은 띄어쓰기가 다른 업체 이름에서도 끝난다**(네 글자부터, `quotes.py`).
- 고치지 않고 둔 것: 같은 가게가 서로 다른 등록 기록 둘에 이어지면 두 곳으로 센다(지금 자료에서 세 쌍). 못 찾은 이름은 시·도 단위로 같은 이름을 하나로 센다. 구가 빠진 도로명주소는 자료에 적힌 그대로 보인다.

## 12월 30일에 더한 규칙 (`spellings.py`)

기존 규칙과 고침이 후보를 하나도 찾지 못한 이름만 같은 지역·업종에서 한 번 더 본다. 다른 업종에서 걸렸거나, 폐업 검사로 풀렸거나, `overrides.tsv`가 적용된 이름은 건드리지 않는다. 영업 외 기록까지 넣어 하나뿐일 때만, 그 하나가 영업 중이면 잇는다.

- **표기(`equivalent`).** 한글과 영문을 낱말이나 자모 단위로 끝까지 읽어 전체가 같으면 `exact`로 잇는다. 읽지 못한 부분이 있거나, 업종 말을 뗀 상호가 두 글자 이하이거나, 흔한 말·지역 이름뿐이면 잇지 않는다.
- **설명(`same_title`, `located`).** 업종 설명이나 나란히 적은 영문을 떼어 상호가 같으면, 이름이 적힌 줄이나 바로 아래 주소의 동·리·도로명이 등록 주소와 맞을 때만 `partial`로 잇는다. 학원과 지점은 보지 않는다.

새로 이은 26개와 판정은 `research/new-links-20261230.tsv`에 있다. 떼어 둔 지역의 표본 90개는 `research/accuracy-sample-20261230.tsv`다. 규칙은 Codex가 떼어 둔 지역을 보지 않고 만들었고, 떼어 둔 지역의 판정은 Claude가 했다. 놓친 11개 가운데 영업 중인 10개는 `link`로 잇고, "Pet salon"에 잘못 이어진 1개는 `cut`으로 끊었다.

## 하나씩 대조해 고친 이름 (`overrides.tsv`)

규칙이 이은 결과를 Claude가 AI 답, 등록 기록과 대조해 고친 것이다. 사람이 따로 검수하지 않았다.

탭으로 나눈 열: `kind`(`boarding`, `grooming`), `region`(판정한 지역 slug), `name`(AI가 부른 이름), `action`, `wrong`(규칙이 이은, 고칠 관리번호. 둘 이상이면 `;`로 나눈다. 규칙이 아무 기록에도 잇지 않은 이름을 이을 때만 비운다), `record`(새로 이을 관리번호), `reason`, `date`.

**고침은 (업종, 정규화한 이름, 잘못 이어진 등록 기록)의 짝마다 하나이고 모든 지역 질문에 적용한다.** `region`은 어디에서 판정했는지 남기는 기록이며 적용 범위가 아니다. 규칙이 그 이름을 `wrong`의 기록에 이었을 때만 고치고, 같은 이름이 다른 기록에 이어지는 것은 막지 않는다. 다른 지역에서 적용됐거나 이번 자료에서 쓰이지 않은 고침은 빌드가 `정보:`로 알린다.

- `cut`: 이은 기록을 끊고 `unverified`로 둔다. 다음 후보를 새로 찾지 않는다. `record`는 비운다.
- `link`: `record`의 관리번호에 잇는다. 분류는 그 기록이 있는 자료로 정하고 `match_level`은 `manual`이 된다. 그 지역에서 관리번호를 못 찾거나 둘 이상이면 멈춘다. `closed_branch_unclear`인 이름의 폐업이 맞다고 대조해 확인했으면 `wrong`과 `record`에 같은 관리번호를 적어 폐업·말소로 되돌린다.
- `wrong`이 빈 `link`: 규칙이 못 찾았거나(`unverified`) 후보가 여럿이라 정하지 못한(`ambiguous`) 이름을 잇는다. 짝이 없으므로 **`region`에 적은 지역에서만** 적용한다. 답과 등록의 동네나 주소가 맞는 것을 넣는다. 답에 위치가 없으면 이름 전체나 이름에 든 지점·동네를 보고 이었다. 폐업 후보가 빠져 못 찾음이 된 이름은 `wrong`에 그 폐업 기록의 관리번호를 적는다.
- `doubt`: 하나씩 보고도 어느 곳인지 정할 수 없는 이름을 `ambiguous`로 두고, `record`에 `;`로 나눠 적은 관리번호들을 후보로 보여 준다. 후보는 그 지역의 동물 업종 기록이어야 한다. 후보를 하나만 적으면, 이름이 같을 때는 화면이 AI 답과 동네가 다르다고 말하고 이름이 다를 때는 일부만 맞는 기록이라고 말한다. 앞의 것은 실제로 동네가 다를 때만 쓴다.
- `unlink`: 사람 숙소라는 분류는 두고 이어진 지점 기록만 뗀다. `record`는 비운다. `lodging`이 null이 된다.
- 대조해서 틀림으로 판정된 것과, 부분 일치 시험에서 확인하지 못한 것만 넣고 근거를 적는다.
- 쓰이지 않는 고침이 스물넷 있다(지금 자료 기준). 스물둘은 규칙이 먼저 처리한 것이고(`tests/test_overrides.py`의 `UNUSED`), 둘("오십케이 광교 본점", "젤리펫살롱 송도점")은 이름이 이번 4주의 답에 없다. 거기 함께 적은 "멍무"는 판정한 수성구 질문에서만 쓰이지 않고 대구 질문에서는 쓰인다. 지우지 않고 두었고, 고침 없이 나와야 하는 결과를 `tests/test_overrides.py`가 확인한다.

## 공개 전 확인

새 지역이 들어오거나 자료를 다시 만들면 공개하기 전에 본다.

1. **폐업·말소로 표시되는 이름을 AI 답과 하나씩 대조한다.** 지점 이름이 없는 같은 상호는 이름만으로 가를 수 없다.
   - 새로 `registered_not_open`이 된 이름이 60개 이하면 모두 본다. 넘으면 (업종, 지역 slug, 이름) 순으로 줄 세운 목록에서 시드 20261226으로 무작위 40개를 보고 정밀도를 보고한다.
   - AI 답에 적힌 동네·주소·전화를 `record`의 주소·전화와 대조해 `맞음`, `다른 곳으로 보임`, `답에 위치가 없어 확인 못 함`으로 나눈다. 정밀도는 앞의 둘만으로 계산하고, 확인 못 한 수를 따로 적는다.
   - `맞음`은 (업종, 지역, 이름, 관리번호)와 근거를 `closed_checked.tsv`에 적는다. 적지 않은 이름은 이름 전체가 같으면 화면에 "같은 곳인지 위치로 확인하지 못했어요"로 나오고, 아니면 폐업 기록이 나오지 않는다. "정하지 못함"의 폐업 후보도 견줘서 적는다.
   - `다른 곳으로 보임`은 `overrides.tsv`에 짝 단위 `cut`으로 넣는다. 맞는 기록을 찾았으면 `link`로 잇는다.
   - `python -m pipeline.check_closed`가 "같은 길"로 보여 주는 곳은 이름을 바꿔 다시 등록했을 수 있다. 영업 중이면 `link`로 잇는다. 이름만 보고 "맞음"으로 두면 문을 연 곳에 폐업 표시가 남는다.
   - 이름과 주소가 같은 다른 업종 기록이 영업 중인지도 함께 적는다(동물병원의 미용업 기록만 폐업한 경우).
2. 빌드가 `정보:`로 알린, 다른 지역에 적용됐거나 쓰이지 않은 고침을 본다. "같은 읍면동에 이름이 맞는 영업 기록이 2개"로 알린 이름은 AI 답의 도로명으로 가려 `link`로 잇고, 가릴 수 없으면 `doubt`로 두 기록을 함께 보인다.
3. 새로 들어온 못 찾음, 정하지 못함, 업체 아님 이름을 모두 보고, 상호 없이 사람을 부르는 이름만 있는 것은 `withheld.tsv`에 넣는다.

## 적지 않는 이름과 번호 (`withheld.tsv`)

상호 없이 사람 이름만 있는 이름은 화면과 자료에 적지 않고 수만 남긴다. `counts`에는 그대로 들어 있고(모두 `unverified`), `names[]`에서 빠지며, 그 수가 `withheld`다. 그래서 `counts.total`은 `names[]`의 길이에 `withheld`를 더한 것이다.

- 탭으로 나눈 열: `kind`, `region`(처음 본 지역. 적용 범위가 아니다), `id`(GenRank의 이름 ID), `reason`, `date`. **이름은 적지 않는다.** 이름의 해시도 적지 않는다. 흔한 이름은 하나씩 넣어 보면 되찾을 수 있다.
- 등록 기록에 이어진 이름은 사람 이름처럼 보여도 상호이므로 빼지 않는다. 목록에 있으면 빌드가 멈춘다. 뺀 이름이 인용문 같은 다른 자리에 남아도 멈춘다.
- GenRank가 이름에 새 ID를 붙이면 다시 나온다. 목록의 ID가 이번 자료에 없으면 빌드가 `정보:`로 알린다.

AI 답에서 옮긴 문장(`quotes[].text`)의 휴대전화 번호는 `010-○○○○-○○○○`로 가린다(`quotes.hide_mobile`). 원자료는 그대로 둔다. 등록 자료의 전화(`record.phone`)는 공개 자료라 그대로 둔다.

## 폐업·말소의 위치 확인 (`closed_checked.tsv`)

탭으로 나눈 열: `kind`, `region`, `name`, `record`(이어진 관리번호), `basis`, `reason`, `source`, `date`. `basis`는 `answer`(AI 답에 적힌 위치와 등록 주소가 맞음)나 `name`(이름에 든 동네나 지점이 등록 기록과 맞음)이다.

**네 값(업종, 지역, 이름, 관리번호)이 모두 같을 때만 견준 것으로 친다.** 하나라도 다르거나 표에 없으면 `none`이다. 주간 자료가 바뀌어 새 이름이 들어오거나 같은 이름이 다른 기록에 이어지면 저절로 `none`이 된다. 이름 전체가 같지 않은 기록은 이 표에 없으면 화면에 나오지 않는다. `location_check`와 `closed_checked`의 수에는 `registered_not_open`만 들어가고, 표에 있는 `ambiguous`의 후보는 들어가지 않는다. 위치가 맞다는 것은 동네나 도로가 같다는 뜻이고, 지금 문을 닫았는지 확인한 것이 아니다.

## 출력 (`schema` 10)

10에서 바뀐 것: `ambiguous_reason`에 `place_differs`, `open_too`, `several`이 더해졌다. ①~③단계에서 모호한 이름에도 `candidates[]`가 있다.

9에서 바뀐 것: `ambiguous_reason`의 `partial_other_license`와 `partial_other_region`, 그때의 `candidates[].ledger`와 `area`가 없어졌다. `other_pet_license`와 `other_region`은 `exact`나 `manual`뿐이다.

8에서 바뀐 것: `withheld`가 생겼고, 그만큼 `names[]`가 `counts.total`보다 짧다. `doubt`의 후보가 하나일 수 있다. `quotes[].text`의 휴대전화 번호를 가린다.

7에서 바뀐 것: 영업 중이 아닌 `names[]`와 `places[]`에 `location_check`, `index.json`에 `closed_checked`가 생겼고, `override.action`과 `overrides`에 `doubt`가 더해졌다.


6에서 바뀐 것: `ambiguous_reason`에 `partial_other_license`와 `partial_other_region`이 더해졌고, 이때의 `candidates[]`에 `ledger`와 `area`가 있다. `other_pet_license`와 `other_region`에는 `partial`이 없다.

5에서 바뀐 것: `names[].ambiguous_reason`이 생겼고, `candidates[]`에 `status`와 `closed_on`이 더해졌다.

4에 더해진 것(미용을 넣을 때): `places[].also_registered`, `overrides.unlink`, 미용 출력의 `kind`.

4에 더해진 것(지역이 늘기 전): `index.json`의 `simple_sum`, `overlap`, `also_registered`, `fixed`. `index.json`의 `counts`, `place_counts`, `overrides`는 이때부터 여러 지역에 함께 나온 것을 한 번만 센 값이다.

3에서 바뀐 것: `names[].override`와 `overrides`가 생겼고, `match_level`에 `manual`이 더해졌다.

2에서 3으로 바뀐 것: 이름 목록 `places[]`가 `names[]`로 이름이 바뀌었고(내용은 그대로), `places[]`는 등록 기록 단위 묶음이 됐고, `place_counts`가 생겼다.

**이름 수(`counts`)와 곳 수(`place_counts`)는 다르다.** AI가 한 곳을 여러 이름으로 부르기 때문이다. "몇 곳"이라고 쓸 때는 `place_counts`를 쓴다.

### 전체 숫자를 세는 법

지역 파일의 숫자는 그 지역 질문 안에서만 센다. `index.json`의 전체 숫자는 광역시 질문과 그 안의 지역 질문에 함께 나온 것을 한 번만 센다.

- 곳: 이어진 등록 기록(관리번호)마다 한 번. 업종은 따로 센다.
- 이름: 기록에 이어졌으면 (정규화한 이름, 그 기록), 이어지지 않았으면 (정규화한 이름, 시·도)마다 한 번.
- 같은 기록의 분류가 지역마다 다르면 그 기록의 상태를 쓴다(영업 중이면 `registered_open`, 아니면 `registered_not_open`). `other_region`은 그 기록이 어느 질문에서도 자기 지역으로 나오지 않을 때만 센다.
- 폐업 기록의 지점이 분명하지 않아 `ambiguous`인 이름이 다른 지역 질문에서 같은 기록에 `other_region`으로 이어졌으면 `ambiguous` 하나로 센다. 그 기록에 분명히 이어진 질문이 있으면 그쪽을 따른다.
- 이어지지 않은 같은 이름의 까닭이 다르면 `not_business`, `ambiguous`, `unverified` 순으로 앞의 것을 쓴다.
- 한 지역에서는 기록에 이어지고 다른 지역에서는 이어지지 않은 같은 이름은 두 개로 센다. 두 지역에서 다른 기록에 이어진 같은 이름도 두 개, 두 곳이다.

### index.json

| 필드 | 뜻 |
|---|---|
| `kind` | 미용이면 `grooming`. 호텔 출력에는 이 필드가 없다 |
| `week` | GenRank 측정 주 |
| `as_of` | 기준 업종 자료의 기준일(데이터갱신시점의 최댓값) |
| `counts` | 한 번만 센 전체 이름 수. `total`, 분류 코드 다섯 개, `not_in_ledger_detail`. `partial`은 그 가운데 부분 일치만 센 같은 모양의 건수(`total` 없음) |
| `place_counts` | 곳 수(전체는 한 번만 센 값). `registered_open`, `registered_not_open`, `other_pet_license`, `human_lodging`, `other_region`. `partial`은 부분 일치 이름만으로 이은 곳, `names`는 묶인 이름 수(`counts`의 같은 분류와 같다). 못 찾은 이름, 모호한 이름, 업체가 아닌 이름은 같은 곳인지 알 수 없어 없다 |
| `overrides` | 하나씩 대조해 고친 이름 수. `total`, `cut`, `link`, `unlink`, `doubt` |
| `withheld` | 사람 이름으로 보여 적지 않은 이름 수(한 번만 셈). `counts`에는 들어 있다 |
| `closed_checked` | `registered_not_open` 이름(한 번만 셈) 가운데 위치를 견줘 맞은 수 `checked`와 견주지 못한 수 `unchecked` |
| `regions[]` | `slug`, `name`, `file`, `question`, `counts`, `place_counts`, `answer_terms` |
| `simple_sum` | 지역별 숫자를 그대로 더한 `counts`, `place_counts`, `overrides`. 화면에는 쓰지 않는다 |
| `overlap` | 단순 합에서 한 번만 센 값을 뺀 수. `names`, `places` |
| `also_registered` | 다른 업종 등록도 있는 곳 수(한 번만 셈) |
| `fixed[]` | 하나씩 대조해 고친 이름의 `name`, `action`, `regions` |
| `skipped_regions` | 만들지 못한 지역 |
| `classes`, `details`, `services` | 코드 → 설명. `classes.*.mark`는 분류 기호 (가)~(마) |
| `sources[]` | 자료별 `portal_id`, `rows`, `as_of`, `sha256`, `origin`(csv 또는 openapi) |

### <region>.json

| 필드 | 뜻 |
|---|---|
| `region` | `slug`, `name`, `address_prefixes`(이 지역으로 본 주소 앞머리) |
| `question`, `week`, `from_week` | 질문과 측정 주, 4주 합계의 첫 주 |
| `counts`, `place_counts`, `overrides`, `withheld` | index와 같은 모양 |
| `answer_terms` | 이번 주 답 수(`answers`)와 그중 정해 둔 말이 든 답 수. 호텔은 "등록", "계약서", "CCTV", 미용은 "등록", "CCTV", "요금표", "자격". 낱말이 있는지만 봐서 다른 뜻(지도에 등록됨 등)도 센다 |
| `places[]` | 등록 기록 단위 묶음. 분류 순, 이름 순 |
| `names[]` | AI가 부른 이름. 부른 서비스가 많은 순, 언급 합계 순 |

`places[]`:

| 필드 | 뜻 |
|---|---|
| `id`, `name` | 대표 이름. 정확히 맞은 이름, 언급이 많은 이름 순으로 고른다 |
| `name_ids`, `names` | 묶인 이름 전부(대표가 첫째). `name_ids`는 `names[].id`를 가리킨다 |
| `class`, `detail` | `names[]`와 같다. `detail`은 `human_lodging`과 `other_region`만 나온다 |
| `match_level` | 묶인 이름 가운데 `exact`, `manual`, `partial` 순으로 앞의 것 |
| `mentions_4w`, `services` | 묶인 이름의 언급 합계, 부른 서비스의 합집합 |
| `record`, `lodging`, `other_region` | 대표 이름의 것 |
| `also_registered` | 영업이 확인된 곳만. 같은 자리에 이름이 비슷한 영업 중 등록이 또 있는 업종(`boarding` 또는 `grooming`). 없으면 빈 목록이며, 비었다고 등록이 없다는 뜻은 아니다 |
| `other_open_ledgers` | 폐업·말소인 곳만. 등록 이름이 같고 자리가 같은(또는 같은 읍·면·동에 전화가 같은) 다른 동물 업종 등록이 영업 중이면 그 업종 이름들. 등록 이름이 여덟 자 이상으로 똑같고 300m 안에 있거나, 같은 자리에서 이름이 비슷한 것도 넣는다. 두 업종에 똑같이 붙이며, 없으면 필드가 없다 |
| `location_check` | `registered_not_open`만. 묶인 이름이 모두 견준 것이면 `answer`나 `name`, 하나라도 아니면 `none` |

`names[]`:

| 필드 | 뜻 |
|---|---|
| `id`, `name` | GenRank의 이름 ID와 이름 |
| `class` | `registered_open`(가), `registered_not_open`(나), `other_pet_license`(다), `not_in_ledger`(라), `ambiguous`(마) |
| `detail` | (라)일 때만. `human_lodging`, `other_region`, `not_business`, `unverified` |
| `match_level` | `exact`(①~③단계나 정확 비교로 이음), `partial`(④단계 부분 일치), `manual`(하나씩 대조해 이음), 이은 기록이 없으면(`not_business`, `unverified`) null. `ambiguous`에도 붙는다 |
| `mentions_4w`, `services` | 4주 언급 합계, 한 번이라도 부른 서비스 |
| `override` | 하나씩 대조해 고쳤으면 `action`(`cut`, `link`, `unlink`, `doubt`), `reason`, `date`. 아니면 null |
| `location_check` | (나)일 때만. `answer`, `name`, `none`. 위의 "폐업·말소의 위치 확인" |
| `record` | (가)(나)(다)일 때 등록 기록. 아래 표 |
| `ambiguous_reason` | `closed_branch_unclear`: 폐업·말소 기록에 이어졌지만 같은 지점인지 분명하지 않다. `place_differs`: 이름에 든 동네가 등록 주소와 다르다. `open_too`: 폐업·말소 기록과, 이름이 맞는 영업 중 기록이 함께 있다. `several`: 이름이 맞는 기록이 여러 자리에 있다. 이름이 일부만 맞거나 하나씩 보고 정하지 못한 것은 null |
| `candidates` | `ambiguous`일 때 후보의 `name`, `address`, `open`, `status`, `closed_on`(최대 5개). `closed_branch_unclear`이면 그 폐업 기록 하나. `override.action`이 `doubt`이면 고칠 때 적은 후보들. `ambiguous`가 아니면 빈 목록이다 |
| `lodging` | 사람 숙소일 때(지점 기록을 뗐으면 null) `ledgers`, `names`(최대 3개), `matches`(기록 수), `address`(첫 기록) |
| `other_region` | 다른 지역일 때 `area`, `name`, `open`, `status`, `address` |
| `quotes[]` | 이번 주 답에서 정해 둔 낱말(호텔: 24시간, 상주, CCTV, 무인, 대형견, 픽업. 미용: CCTV, 예약제, 1:1, 대형견, 고양이, 픽업)이 든 문장. 최대 3개, 휴대전화 번호만 가리고 나머지는 원문 그대로. `service`, `scope`, `terms`, `text`. `scope`는 이름과 같은 문장이면 `same_sentence`, 이름 줄부터 다음 이름이나 제목 전까지(최대 5줄)에서 찾았으면 `block`. `block`에는 그 업체 얘기가 아닌 일반 안내가 섞인다 |

`record`:

| 필드 | 뜻 |
|---|---|
| `ledger`, `name`, `address` | 자료 이름, 등록된 이름, 주소(번지는 원본에서 `*`로 가려져 있음) |
| `match_step` | 정합 단계 1~4, 하나씩 대조해 이었으면 0. 3은 느슨한 접미까지 뗀 것, 4는 부분 일치 |
| `licensed_on`, `years` | 인허가일, 자료 기준일까지의 만 햇수. 폐업한 곳도 기준일까지 센다 |
| `open`, `status`, `closed_on` | 영업 중인지, 상세영업상태명, 폐업일(없으면 인허가취소일) |
| `phone`, `work_type` | 전화(원본 그대로, 없으면 null), 상세업무구분명(위탁관리업은 원본이 모두 비어 있음) |
| `lat`, `lon` | WGS84. 원본 좌표가 없으면 null |
| `nearest_vet` | 가장 가까운 영업 중 동물병원의 `name`, `distance_m`(직선거리). 좌표가 있는 병원만 보고, 출장진료·산업동물·가축·공공진료처럼 데려가기 어려운 곳은 뺀다(`build_pets.visitable`) |
| `closed_boarding_within_30m` | 반경 30m 안의 폐업한 위탁관리업 기록 수. 자기 기록과 말소는 빼고, 좌표가 없으면 null |

**`unverified`는 "등록 자료에서 같은 이름을 찾지 못함"이라는 뜻이다. 등록하지 않았다는 뜻이 아니다.** 표기가 달라 잇지 못한 등록 업체가 들어 있다. `not_in_ledger`도 마찬가지로 "미등록"으로 표시하면 안 된다.

**`match_level`이 `partial`이면 등록된 이름을 함께 보여 준다.** 등록 이름은 `record.name`, `lodging.names`, `other_region.name`, `candidates[].name`에 있다. 다른 업체나 다른 지점에 이어진 것이 있다.
