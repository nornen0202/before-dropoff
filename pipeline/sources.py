"""인허가 자료를 한 가지 내부 형식으로 읽는다. 내부 형식은 전국 파일(CSV)의 열 이름을 그대로 쓰는 dict 목록이다.

환경 변수 DATA_GO_KR_KEY가 없으면 data/raw/public/ 아래의 CSV를 읽는다.
있으면 오픈API를 쓸 자리지만 아직 부르지 않는다(fetch_pages). 응답을 내부 형식으로 바꾸는 rows_from_pages만 있다.
"""
import csv
import hashlib
import io
import os
from pathlib import Path

KEY_ENV = "DATA_GO_KR_KEY"
API_BASE = "https://apis.data.go.kr/1741000/"
# 이름 → (slug, 폴더, 포털 파일 번호, 포털 오픈API 번호). slug는 파일 서버와 오픈API 주소에 같이 쓰인다.
LEDGERS = {
    "위탁관리업": ("animal_boarding", "localdata-pets", "15107029", "15155055"),
    "미용업": ("pet_grooming", "localdata-pets", "15107032", "15154944"),
    "동물병원": ("animal_hospitals", "localdata-pets", "15045050", "15154952"),
    "판매업": ("animal_sales", "localdata-pets", "15106987", "15155083"),
    "장묘업": ("animal_cremation", "localdata-pets", "15045054", "15155065"),
    "숙박업": ("lodgings", "localdata-lodging", "15044968", "15155124"),
    "관광숙박업": ("tourist_accommodations", "localdata-lodging", "15044967", "15155090"),
    "관광펜션업": ("tourist_pensions", "localdata-lodging", "15044965", "15155103"),
    "외국인관광도시민박업": ("foreigner_city_homestays", "localdata-lodging", "15044966", "15155139"),
    "농어촌민박업": ("rural_homestays", "localdata-lodging", "15113628", "15155113"),
}
PET = ("위탁관리업", "미용업", "동물병원", "판매업", "장묘업")
LODGING = ("숙박업", "관광숙박업", "관광펜션업", "외국인관광도시민박업", "농어촌민박업")

# 오픈API 응답 필드 → CSV 열 이름 (15155055 화면의 응답 명세)
API_FIELDS = {
    "OPN_ATMY_GRP_CD": "개방자치단체코드", "MNG_NO": "관리번호", "LCPMT_YMD": "인허가일자",
    "LCPMT_RTRCN_YMD": "인허가취소일자", "SALS_STTS_NM": "영업상태명", "SALS_STTS_CD": "영업상태코드",
    "DTL_SALS_STTS_NM": "상세영업상태명", "DTL_SALS_STTS_CD": "상세영업상태코드", "CLSBIZ_YMD": "폐업일자",
    "TCBIZ_BGNG_YMD": "휴업시작일자", "TCBIZ_END_YMD": "휴업종료일자", "ROBIZ_YMD": "재개업일자",
    "BPLC_NM": "사업장명", "ROAD_NM_ADDR": "도로명주소", "LOTNO_ADDR": "지번주소", "ROAD_NM_ZIP": "도로명우편번호",
    "LCTN_ZIP": "소재지우편번호", "LCTN_AREA": "소재지면적", "TELNO": "전화번호", "CRD_INFO_X": "좌표정보(X)",
    "CRD_INFO_Y": "좌표정보(Y)", "DTL_TASK_SE_NM": "상세업무구분명", "RGHT_MNBD_SN": "권리주체일련번호",
    "DAT_UPDT_SE": "데이터갱신구분", "DAT_UPDT_PNT": "데이터갱신시점", "LAST_MDFCN_PNT": "최종수정시점",
}


def iso(value):
    """YYYYMMDD, YYYYMMDDHHMMSS를 CSV와 같은 모양으로 바꾼다. 다른 모양은 그대로 둔다."""
    text = str(value or "").strip()
    if not text.isdigit() or len(text) not in (8, 14):
        return text
    day = f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    return day if len(text) == 8 else f"{day} {text[8:10]}:{text[10:12]}:{text[12:]}"


def rows_from_pages(pages):
    """오픈API 응답(JSON을 읽은 dict)들을 내부 형식으로 바꾼다."""
    rows = []
    for page in pages:
        items = ((page["response"]["body"].get("items") or {}).get("item")) or []
        for item in [items] if isinstance(items, dict) else items:
            rows.append({name: iso(item.get(field)) if field.endswith(("_YMD", "_PNT")) else str(item.get(field) or "")
                         for field, name in API_FIELDS.items()})
    return rows


def fetch_pages(slug, key):
    """오픈API에서 전체 쪽을 받는 자리. 인증키가 생긴 뒤에 만든다."""
    raise NotImplementedError(f"{API_BASE}{slug}/info 호출은 아직 만들지 않았습니다. {KEY_ENV}를 지우면 CSV를 읽습니다.")


def load(kind, root, env=os.environ):
    """(행 목록, 자료 정보)."""
    slug, folder, file_no, api_no = LEDGERS[kind]
    key = env.get(KEY_ENV)
    if key:
        rows, info = rows_from_pages(fetch_pages(slug, key)), {"origin": "openapi", "portal_id": api_no}
    else:
        raw = (Path(root) / "public" / folder / slug / f"{slug}.csv").read_bytes()
        rows = list(csv.DictReader(io.StringIO(raw.decode("cp949"), newline="")))
        info = {"origin": "csv", "portal_id": file_no, "sha256": hashlib.sha256(raw).hexdigest()}
    return rows, {"ledger": kind, **info, "rows": len(rows), "as_of": max(r["데이터갱신시점"] for r in rows)}
