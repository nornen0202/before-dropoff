"""화면이 읽을 data/derived/pets-<업종>/*.json을 만든다(GenRank 호출 0건).

python -m pipeline.build_pets --kind boarding       # 호텔·유치원(동물위탁관리업)
python -m pipeline.build_pets --kind grooming       # 미용(동물미용업)
python -m pipeline.build_pets --kind grooming --sample   # 파일은 쓰지 않고 (라) 세분에서 대조할 표본을 낸다

캐시에 답이 있는 가장 최근 주로 그 업종 전체를 다시 만든다.
지역은 캐시에 있는 services-pets-<업종>--* 질문에서 정한다. 새 지역 캐시가 생기면 코드 수정 없이 늘어난다.
"""
import argparse
import json
import math
import random
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from genrank_collect import DEFAULT_ROOT

from . import closed, cross, geo, overrides, places, sources, spellings, totals, withheld
from .answers import mention_counts, region_words, sentences, week_items
from .names import (active, address, apart, branch, branch_compatible, branch_in_doubt, build_index, classify, compact, full_name, in_area, match, only, place,
                    regions_of, same_name, settle, tiers)
from .quotes import TERMS, quotes
from .triage import NOT_BUSINESS_KEYS, Triage, find_lodging, not_business


@dataclass(frozen=True)
class Kind:
    question: str        # 지역 질문의 앞부분
    base: str            # 기준 업종(sources.py의 자료 이름)
    out: Path
    answer_terms: dict   # 답에 그 말이 있는지 볼 낱말
    quote_terms: dict    # 업체 문장으로 뽑을 낱말
    extra: dict = field(default_factory=dict)   # 출력에 더할 필드


KINDS = {
    "boarding": Kind("services-pets-boarding", "위탁관리업", Path("data/derived/pets-boarding"),
                     {"등록": r"등록", "계약서": r"계약서", "CCTV": r"cctv|씨씨티비"}, TERMS),
    "grooming": Kind("services-pets-grooming", "미용업", Path("data/derived/pets-grooming"),
                     {"등록": r"등록", "CCTV": r"cctv|씨씨티비", "요금표": r"요금표|가격표", "자격": r"자격"},
                     {"CCTV": r"cctv|씨씨티비", "예약제": r"예약제", "1:1": r"1\s*[:：대]\s*1|일대일", "대형견": r"대형견",
                      "고양이": r"고양이", "픽업": r"픽업"}, {"kind": "grooming"}),
}
SCHEMA = 10
SEED = 20261226
NEARBY_M = 30

CLASSES = {  # 코드 → (기호, 설명). {base}는 기준 업종
    "registered_open": ("가", "{base} 등록, 영업 중"),
    "registered_not_open": ("나", "{base} 등록 기록은 있으나 영업 중이 아님"),
    "other_pet_license": ("다", "{base}에는 없고 다른 동물 업종에만 기록이 있음"),
    "not_in_ledger": ("라", "이 지역의 동물 업종 자료에서 같은 이름을 찾지 못함"),
    "ambiguous": ("마", "이름이 같은 곳이 둘 이상이거나, 폐업 기록의 지점이 분명하지 않거나, AI 답과 등록의 동네가 달라 정하지 못함"),
}
# ambiguous의 까닭
CLOSED_UNCLEAR = "closed_branch_unclear"     # 폐업 기록에 이어졌지만 같은 지점인지 분명하지 않다
PLACE_DIFFERS = "place_differs"              # 이름에 든 동네가 등록 주소의 동네와 다르다
OPEN_TOO = "open_too"                        # 폐업 기록에 이어졌지만, 이름이 맞는 영업 중 기록이 다른 자리에 있다
SEVERAL = "several"                          # 이름이 맞는 기록이 여러 자리에 있다
CODE = {mark: code for code, (mark, _) in CLASSES.items()}
DETAILS = {  # not_in_ledger를 나눈 것
    "human_lodging": "사람 숙소(숙박업 등록)",
    "other_region": "다른 지역의 등록 업체",
    "not_business": "업체가 아님",
    "unverified": "등록 자료에서 같은 이름을 찾지 못함",
}
SERVICES = {  # 모델 ID의 마지막 부분 → 화면 이름
    "claude-haiku-5.5": "Claude Haiku 5.5", "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gpt-6-luna": "GPT-6 Luna", "google-ai-overview": "Google AI Overviews",
    "naver-ai-mode": "Naver AI Tab", "naver-ai-overview": "Naver AI Briefing",
}

# GenRank의 시·도 이름이 인허가 자료와 다른 곳
MERGED = "전남광주통합특별시"
GWANGJU = tuple(f"{MERGED} {gu}" for gu in ("동구", "서구", "남구", "북구", "광산구"))


def load_regions(root, week):
    file = next(f for f in (Path(root) / week).glob("regions__*.json") if not f.name.endswith(".meta.json")
                and json.loads(f.read_text(encoding="utf-8"))["meta"].get("language", "ko") == "ko")
    return {r["slug"]: r for r in json.loads(file.read_text(encoding="utf-8"))["regions"]}


def area_of(region, regions, rows):
    """(지역 주소 앞머리들, 시·도 이름). 시·군·구는 자료 주소에서 그 이름이 나오는 자리까지를 앞머리로 쓴다."""
    parent = next((r for r in regions.values() if r["id"] == region["parent_id"]), None)
    sido = (parent or region)["name_ko"]
    if region["name_ko"] == "광주광역시":
        return GWANGJU, MERGED
    if sido in ("광주광역시", "전라남도"):
        sido = MERGED
    if parent is None:
        return (sido,), sido
    pattern = re.compile(rf"({re.escape(sido)}(?: \S+)?? {re.escape(region['name_ko'])}) ")
    found = {m.group(1) for r in rows for a in (r["도로명주소"], r["지번주소"]) if (m := pattern.match(a))}
    return tuple(sorted(found)), sido


def district(row):
    """주소에서 시·도 다음의 시·군·구만."""
    tokens = address(row).split()
    return " ".join(t for t in tokens[1:3] if re.search(r"[시군구]$", t)) or " ".join(tokens[:1])   # 세종시에는 시·군·구가 없다


def full_years(start, end):
    """만 햇수. 날짜가 비었거나 거꾸로면 None."""
    try:
        a, b = date.fromisoformat(start[:10]), date.fromisoformat(end[:10])
    except ValueError:
        return None
    years = b.year - a.year - ((b.month, b.day) < (a.month, a.day))
    return years if years >= 0 else None


def closed_on(row):
    """폐업일, 없으면 인허가취소일(말소)."""
    return row["폐업일자"][:10] or row.get("인허가취소일자", "")[:10] or None


# 데려가도 진료받기 어려운 동물병원: 출장진료만 하거나 소·돼지·물고기를 보는 곳, 지자체의 공공진료센터
NOT_VISITABLE = re.compile(r"출장|산업동물|가축|양돈|양계|축산|축협|낙농|수생|수산|어류|공공진료|농장동물|말병원")


LARGE = re.compile(r"(?<![가-힣])대동물")   # "현대동물병원", "해운대동물메디컬센터"는 아니다


def visitable(row):
    return not NOT_VISITABLE.search(compact(row["사업장명"] + row.get("상세업무구분명", ""))) and not LARGE.search(row["사업장명"])


class Facts:
    """등록 기록 한 줄에 붙일 정보."""

    def __init__(self, ledgers, as_of, base="위탁관리업"):
        self.as_of, self.base = as_of, base
        self.vets = [(r["사업장명"], p) for r in ledgers["동물병원"] if active(r) and visitable(r) and (p := geo.point(r))]
        self.closed = [(r["관리번호"], p) for r in ledgers["위탁관리업"] if r["영업상태명"] == "폐업" and (p := geo.point(r))]

    def record(self, row, ledger, tier):
        out = {
            "ledger": ledger, "name": row["사업장명"].strip(), "match_step": tier, "address": address(row),
            "licensed_on": row["인허가일자"][:10] or None, "years": full_years(row["인허가일자"], self.as_of),
            "open": active(row), "status": row["상세영업상태명"],
            "closed_on": closed_on(row),
            "phone": row["전화번호"].strip() or None, "work_type": row.get("상세업무구분명", "").strip() or None,
            "lat": None, "lon": None, "nearest_vet": None, "closed_boarding_within_30m": None,
        }
        spot = geo.point(row)
        if spot:
            lat, lon = geo.to_wgs84(*spot)
            vet = geo.nearest(spot, self.vets)
            out.update(lat=round(lat, 6), lon=round(lon, 6),
                       nearest_vet=vet and {"name": vet[0].strip(), "distance_m": round(vet[1])},
                       closed_boarding_within_30m=sum(math.dist(spot, p) <= NEARBY_M and i != row["관리번호"]
                                                      for i, p in self.closed))
        return out


def answer_terms(item, terms):
    texts = [r["response_text"] or "" for r in item["responses"]]
    return {"answers": len(texts), **{t: sum(bool(re.search(p, x, re.I)) for x in texts)
                                      for t, p in terms.items()}}


def shelve(prefixes, sido, base, ledgers, region_words):
    """(동물 업종의 지역 행과 색인, 세분 단계)."""
    books = {}
    for kind in sources.PET:
        rows = {r["관리번호"]: r for r in ledgers[kind] if in_area(r, prefixes)}
        books[kind] = rows, build_index(rows, region_words)
    elsewhere = {r["관리번호"]: r for r in ledgers[base] if in_area(r, (sido,)) and not in_area(r, prefixes)}
    lodging = [(k, r) for k in sources.LODGING for r in ledgers[k] if in_area(r, prefixes)]
    return books, Triage(region_words, books, base, lodging, elsewhere)


def spelling(name):
    return compact(unicodedata.normalize("NFKC", name).lower())


def decide(name, region_words, books, base, triage):
    """(분류 기호, 세분, match_level, 정합 단계, 업종, 근거).

    이름에 지점이 있으면 어느 단계에서든 지점 이름이 똑같은 기록, 앞부분만 같은 기록(수원점과 수원광교점), 지점 이름이 없는
    기록 순으로 본다. 업종어를 떼면 지역어만 남는 이름은 전체가 같은 기록에만 잇는다. 앞부분 후보가 둘 이상이면 정하지 못함, 하나면 부분 일치로 잇는다.
    """
    rows = books[base][0]
    spelled = [i for i, r in rows.items() if active(r) and spelling(r["사업장명"]) == spelling(name)]
    if spelled:   # 띄어쓰기만 다른 영업 중 기록이 먼저다: 독크루 북구점과 "독크루북구점"
        mine, many = settle(spelled, rows)
        # "올리스24 양산"의 양산은 지점이 아니라 지역 전체다. 이런 말이 붙은 이름은 그 말을 뗀 상호의 다른 곳도 있는지 본다
        wide = len(name.split()) > 1 and any(compact(t.lower()) in triage.wide for t in name.split())
        if wide:
            fits = triage.guard(name, only("same", "free"))
            alike = {i for _, some in tiers(name, region_words, rows, books[base][1], fits) for i in some if active(rows[i])}
            alike |= {i for i, clear in triage.partial.search(name, fits).items() if clear and i in rows and active(rows[i])}
            alike, many = settle({*spelled, *alike}, rows)
            if many:
                return "마", None, "exact", 1, base, [rows[i] for i in alike]
        if not many:
            return "가", None, "exact", 1, base, rows[mine[0]]

    def run(*relations):
        return route(name, region_words, books, base, triage, triage.guard(name, only(*relations)))

    def found(decision):
        return decision[0] != "라" or decision[1] in ("human_lodging", "other_region") or decision[3]   # 단계가 있는 못 찾음은 여기서 멈춘다

    if any(branch(name)):
        same = run("same")
        if found(same):
            return same
        mark, detail, _, tier, ledger, proof = prefix = run("prefix")
        if found(prefix):
            near = triage.near(name, detail or "pets")
            if len({(place(r), branch(r["사업장명"], regions_of(r))) for r in near}) > 1:
                return "마", None, "partial", 4, ledger, list({(r["사업장명"], address(r)): r for r in near}.values())
            return mark, detail, "partial", tier, ledger, proof
    return run("same", "free")


def route(name, region_words, books, base, triage, fits):
    """그 지점 조건으로 모든 단계를 차례로 본 결과. ①~③단계가 먼저다."""
    mark, tier, ledger, row = classify(name, region_words, books, base, fits=fits)
    if mark != "라":
        return mark, None, "exact", tier, ledger, row
    if tier and not not_business(name, region_words):   # 업종 말을 떼야 같은 다른 업종 기록만 있다
        return "라", "unverified", None, tier, "", None
    mark, detail, level, ledger, proof = triage.resolve(name, fits)
    return mark, detail, level, 4 if level == "partial" else 0, ledger, proof


def asked_places(name, triage):
    """이름에 든 지점·동네를 이 시·도의 행정구역 이름으로 읽은 것들. 질문한 지역을 부르는 말은 뺀다.

    "기흥동탄점"처럼 두 곳을 붙여 부르면 {기흥, 동탄}이 한 묶음이다. 아는 이름만으로 나뉘지 않는 지점(화이트역삼점)은 읽지 않는다.
    """
    text = unicodedata.normalize("NFKC", name).lower()
    outside = [compact(t) for t in re.sub(r"\([^)]*\)?", " ", text).split()]
    inside = [compact(t) for part in re.findall(r"\(([^)]*)\)", text) if not part.startswith("구 ") for t in re.split(r"[\s/,]+", part)]   # "(구 연희동 미미네)"는 옛 이름
    out = []
    for token in [*outside[1:], *inside]:
        parts = split_places(re.sub(r"(본점|직영점|지점|점|역점)$", "", token), triage.areas) if token.endswith("점") else [token] if token in triage.areas else []
        if rest := set(parts) - triage.wide:
            out.append({re.sub(r"(?<=..)[시군구읍면동]$", "", p) for p in rest})
    return out


def split_places(text, known):
    """붙여 쓴 지점 이름을 아는 지역 이름들로 나눈다: 수원영통 → 수원, 영통. 남는 말이 있으면 빈 목록."""
    if not text:
        return []
    for size in range(len(text), 1, -1):
        if text[:size] in known and (size == len(text) or (rest := split_places(text[size:], known))):
            return [text] if size == len(text) else [text[:size], *rest]
    return []


def elsewhere_than(name, row, triage):
    """이름에 든 동네가 등록 이름에도 주소에도 없는지. 한 묶음에서는 하나라도 있으면 맞는 것으로 본다."""
    where = compact((row["사업장명"] + address(row) + row["지번주소"]).lower())
    return any(all(p not in where for p in parts) for parts in asked_places(name, triage))


def careful(name, decision, words, books, base, triage, located=lambda row: False):
    """규칙이 이은 결과에서 근거가 엇갈리는 것을 "정하지 못함"으로 옮긴다. "마"의 세분 자리에는 까닭을 적는다.

    1. 이름에 든 동네가 등록 주소와 다르면 후보가 하나뿐이어도 잇지 않는다. 사람 숙소는 분류만 두고 그 기록을 뗀다.
    2. 폐업·말소 기록에 이어졌는데 같은 자리에 업종 말만 다른 이름의 영업 중 기록이 있으면 그 기록에 잇는다(다시 등록한 곳).
       이름이 앞부분만 같으면 정하지 않는다. 이름이 맞는 영업 중 기록이 같은 지역의 다른 자리에 있으면, 위치를 견줘 맞은 폐업 기록(located)이 아닌 한 정하지 않는다.
    """
    mark, detail, level, tier, ledger, proof = decision
    rows, index = books[base]

    def still_open():
        """이름이 맞는 영업 중 기록들. 이름에 든 지점이 지역 전체를 부르는 말뿐이면(진주시의 진주점) 떼고 찾는다."""
        words_in = branch(name)[0]
        asked = re.sub(r"\s*\S*점(?=\s|$)", "", name) if words_in and words_in <= triage.wide else name
        found = {i for _, some in tiers(asked, words, rows, index, triage.guard(asked, only("same", "free", "prefix"))) for i in some if active(rows[i])}
        if mark != "나":   # 기준 업종의 폐업 기록도 없으면 이름이 일부만 맞는 것까지 본다
            found |= {i for i, clear in triage.partial.search(name).items() if clear and i in rows and active(rows[i])}
        return sorted((rows[i] for i in found), key=lambda r: r["인허가일자"], reverse=True)

    if mark == "마":
        if proof and not any(map(active, proof)) and not any(map(located, proof)) and (live := still_open()):
            return "마", OPEN_TOO, None, tier, ledger, [*live, *proof]
        if level != "exact":
            return decision
        asked = asked_places(name, triage) if len(re.findall(r"점(?![가-힣])", name)) < 2 else []   # "세종본점 / 연서점"은 두 곳을 함께 부른 이름이다
        here = [r for r in proof if active(r) and not elsewhere_than(name, r, triage)] if asked else []
        if here and ledger == base and not any(apart(r, here[0]) for r in here):   # 여러 곳 가운데 이름에 든 동네에 있는 것은 하나뿐이다
            return "가", None, level, tier, ledger, here[0]
        return mark, SEVERAL, level, tier, ledger, proof
    if detail == "human_lodging" and proof and all(elsewhere_than(name, r, triage) for _, r in proof):
        return mark, detail, None, 0, "", None
    if mark not in "가나다" and detail != "other_region":
        return decision
    if elsewhere_than(name, proof, triage):
        return "마", PLACE_DIFFERS, None, tier, ledger, [proof]
    if mark == "라" or active(proof):
        return decision
    again = sorted(cross.twins(proof, books[base][0].values()), key=lambda r: (r["인허가일자"], r["관리번호"]), reverse=True)
    if again:
        same = [r for r in again if cross.name_keys(r["사업장명"])[0] & cross.name_keys(proof["사업장명"])[0]]
        return ("가", None, "partial", 4, base, same[0]) if same else ("마", OPEN_TOO, None, tier, ledger, [*again, proof])
    if mark in "나다" and not located(proof):
        if live := still_open():
            return "마", OPEN_TOO, None, tier, ledger, [*live, proof]
    return decision


def closed_unclear(name, decision):
    """폐업·말소 기록에 이어졌지만 그렇게 표시할 만큼 확실하지 않은지.

    부분 일치(④단계, 지점 이름의 앞부분만 같음)이거나 지점 이름이 한쪽에만 있으면 그렇다. 하나씩 대조해 이은 것은 믿는다.
    """
    mark, _, level, _, _, row = decision
    return (mark == "나" or mark == "다" and not active(row)) and level != "manual" and (level == "partial" or branch_in_doubt(name, row))


def sure_of_closed(name, decision, words, books, base, triage, located=lambda row: False):
    """화면에 나올 폐업·말소·휴업 기록을 이름 전체가 같거나(same_name) 위치를 견줘 맞은 것(located)만 남긴 결정.

    업종 말을 떼어야 같은 폐업 기록은 흔한 말만 겹친 다른 곳일 수 있다. 하나씩 대조해 이은 것도 같은 조건을 지킨다.
    남는 기록이 없으면 같은 지역에서 이름 전체가 같은 영업 중 기록이나 숙박업 기록을 찾고, 그것도 없으면 못 찾음이다.
    """
    mark, detail, level, tier, ledger, proof = decision
    rows = proof if mark == "마" else [proof] if mark in "가나다" or detail == "other_region" else []
    kept = [r for r in rows or [] if active(r) or same_name(name, r) or located(r)]
    if len(kept) == len(rows or []):
        return decision
    if any(active(r) for r in kept) or kept and mark == "마":
        return mark, detail, level, tier, ledger, kept

    def alike(asked, row):
        return active(row) and branch_compatible(asked, row) and full_name(asked, row)

    mark, tier, ledger, row = classify(name, words, books, base, fits=alike)
    if mark != "라":
        return mark, None, "exact", tier, ledger, row
    lodging = find_lodging(name, triage.places, triage.lodging, alike)
    if lodging:
        return "라", "human_lodging", "exact", 0, "", lodging
    return "라", "unverified", None, 0, "", None


def describe(name, decision, facts):
    """분류 결과를 JSON 필드로."""
    mark, detail, level, tier, ledger, proof = decision
    out = {"class": CODE[mark], "detail": None if mark == "마" else detail, "ambiguous_reason": None, "match_level": level, "record": None,
           "candidates": [], "lodging": None, "other_region": None}
    if closed_unclear(name, decision):
        out.update({"class": "ambiguous", "ambiguous_reason": CLOSED_UNCLEAR, "candidates": [candidate(proof)]})
    elif mark in "가나다":
        out["record"] = facts.record(proof, ledger, tier)
    elif mark == "마" and proof:
        alone = len(proof) == 1 and detail != PLACE_DIFFERS
        out["ambiguous_reason"] = detail if not alone else None if active(proof[0]) else CLOSED_UNCLEAR
        out["candidates"] = [candidate(r) for r in proof[:5]]
    elif detail == "human_lodging" and proof:
        out["lodging"] = {"ledgers": sorted({k for k, _ in proof}),
                          "names": sorted({r["사업장명"].strip() for _, r in proof})[:3], "matches": len(proof),
                          "address": address(proof[0][1])}
    elif detail == "other_region":
        out["other_region"] = {"area": district(proof), "name": proof["사업장명"].strip(), "open": active(proof),
                               "status": proof["상세영업상태명"], "address": address(proof)}
    return out


def candidate(row):
    return {"name": row["사업장명"].strip(), "address": address(row), "open": active(row),
            "status": row["상세영업상태명"], "closed_on": closed_on(row)}


def also_registered(row, kind, ledgers):
    """같은 자리에 다른 화면 업종의 등록도 있으면 그 업종 코드들."""
    return [code for code, other in KINDS.items() if code != kind and cross.twins(row, ledgers[other.base])]


def annotate_closed(p, row, kind, ledgers):
    """짝짓기와 집계가 끝난 폐업·말소 장소에, 같은 이름이거나 같은 자리에서 이름이 비슷한 다른 업종 등록이 영업 중이면 그 업종을 적는다. 자기 업종은 보지 않는다."""
    if p["class"] != "registered_not_open" or p["record"]["status"] not in ("폐업", "말소"):
        return
    found = [k for k in sources.PET if k != KINDS[kind].base
             and (any(cross.same_registration_name(row, other) for other in ledgers.get(k, ())) or cross.twins(row, ledgers.get(k, ())))]
    if found:
        p["other_open_ledgers"] = found


def namesakes(name, words, decision, books, base, triage):
    """규칙이 이은 영업 중 기록과 똑같이 맞으면서, 같은 읍면동의 다른 자리에 있는 영업 중 기록들.

    규칙은 같은 읍면동이면 한 곳으로 보고 최근 등록을 고르므로, 이런 이름은 답의 도로명으로 하나씩 봐야 한다.
    """
    mark, _, level, _, _, row = decision
    if mark != "가" or level == "manual":
        return []
    rows, index = books[base]
    found = match(name, words, rows, index)[0] if level == "exact" else triage.partial.find(name)
    return [r for r in (rows[i] for i in sorted(found)) if active(r) and place(r) == place(row) and not cross.same_spot(r, row)]


def build_region(kind, slug, item, regions, words, ledgers, facts, fixes, checks=None, notes=None):
    """(화면에 쓸 자료, {이름 ID: 이어진 관리번호들}). 주소 범위를 정하지 못하면 (None, None). 하나씩 대조할 이름의 알림은 notes에 더한다.

    폐업 기록의 지점이 분명하지 않아 ambiguous로 둔 이름도 관리번호는 남긴다. 전체 숫자에서 같은 이름을 두 번 세지 않는 데 쓴다.
    """
    setup, region = KINDS[kind], regions[slug]
    prefixes, sido = area_of(region, regions, ledgers[setup.base])
    if not prefixes:
        return None, None
    mine = words.get(slug, set())
    books, triage = shelve(prefixes, sido, setup.base, ledgers, mine)
    counts = mention_counts(item)
    others = [e["name"] for e in item["entities"] if compact(e["name"]) not in NOT_BUSINESS_KEYS]
    names, keys, rows = [], {}, {}
    for entity in item["entities"]:
        total, services = counts.get(entity["id"], (0, set()))
        if total:
            name = entity["name"]
            located = lambda row: (kind, slug, name, row["관리번호"]) in (checks or {})   # noqa: E731, B023
            ruled = decide(name, mine, books, setup.base, triage)
            decision = careful(name, ruled, mine, books, setup.base, triage, located)
            fix = overrides.find(fixes, kind, name, ruled, slug) or overrides.find(fixes, kind, name, decision, slug)
            if fix:   # 폐업 표시 조건(closed_unclear)보다 먼저다. 하나씩 대조해 이은 폐업 기록은 그대로 폐업·말소가 된다
                decision = overrides.apply(fix, decision, books, setup.base, triage)
            elif ruled[1] == "unverified" and not ruled[3]:   # 다른 업종에서 걸렸거나 폐업 검사를 거쳐 풀린 이름은 다시 잇지 않는다
                found = spellings.unique(name, triage, item, others)
                if found and not elsewhere_than(name, found[0], triage):
                    row, exact = found
                    alternate = "가", None, "exact" if exact else "partial", 1 if exact else 4, setup.base, row
                    if not overrides.find(fixes, kind, name, alternate, slug):
                        decision = alternate
            decision = sure_of_closed(name, decision, mine, books, setup.base, triage, located)
            if notes is not None and (same := namesakes(name, mine, decision, books, setup.base, triage)):
                notes.append(f"정보: 같은 읍면동에 이름이 맞는 영업 기록이 {len(same) + 1}개: {slug} {name}")
            rows[entity["id"]] = decision[-1]
            keys[entity["id"]] = places.record_keys(decision)
            names.append({"id": entity["id"], "name": name, "mentions_4w": total, "services": sorted(services),
                          **describe(name, decision, facts), "override": overrides.mark(fix),
                          "quotes": quotes(name, item, others, setup.quote_terms)})
            if names[-1]["class"] == "registered_not_open":
                names[-1]["location_check"] = closed.check(checks or {}, kind, slug, name, decision)
    names.sort(key=lambda p: (-len(p["services"]), -p["mentions_4w"], p["name"]))
    grouped = places.group(names, keys)
    for p in grouped:
        p["also_registered"] = also_registered(rows[p["id"]], kind, ledgers) if p["class"] == "registered_open" else []
        annotate_closed(p, rows[p["id"]], kind, ledgers)
        if p["class"] == "registered_not_open":
            p["location_check"] = closed.join(n["location_check"] for n in names if n["id"] in p["name_ids"])
    data = {"schema": SCHEMA, **setup.extra, "region": {"slug": slug, "name": region["name_ko"], "address_prefixes": list(prefixes)},
            "question": {"slug": item["question"]["slug"], "text": item["question"]["text"]},
            "week": item["week_start"], "from_week": item["cells_4w"]["from_week"], "counts": tally(names),
            "place_counts": places.count(grouped), "overrides": overrides.count(names), "withheld": 0,
            "answer_terms": answer_terms(item, setup.answer_terms), "places": grouped,
            "names": names}
    return data, {i: frozenset(ident for _, ident in found) for i, found in keys.items()}


def tally(names):
    def count(rows):
        kinds, details = Counter(p["class"] for p in rows), Counter(p["detail"] for p in rows if p["detail"])
        return {**{c: kinds[c] for c in CLASSES}, "not_in_ledger_detail": {d: details[d] for d in DETAILS}}

    return {"total": len(names), **count(names),
            "partial": count([p for p in names if p["match_level"] == "partial"])}


def latest_week(root, question):
    weeks = sorted((p.name for p in Path(root).iterdir() if re.fullmatch(r"\d{4}-\d\d-\d\d", p.name)), reverse=True)
    for week in weeks:
        items = {s.partition("--")[2]: i for s, i in week_items(root, week).items() if s.startswith(question + "--")}
        if items:
            return week, items
    raise SystemExit(f"{question} 질문의 캐시가 없습니다.")


def build(root, kind="boarding"):
    setup = KINDS[kind]
    week, items = latest_week(root, setup.question)
    regions, words = load_regions(root, week), region_words(root, week)
    ledgers, infos = {}, []
    for ledger in sources.LEDGERS:
        ledgers[ledger], info = sources.load(ledger, root)
        infos.append(info)
    as_of = next(i["as_of"] for i in infos if i["ledger"] == setup.base)
    facts = Facts(ledgers, as_of, setup.base)
    built, links, skipped, fixes = {}, {}, [], {k: v for k, v in overrides.load().items() if k[0] == kind}
    checks, notes = closed.load(), []
    for slug, item in sorted(items.items()):
        data, found = (build_region(kind, slug, item, regions, words, ledgers, facts, fixes, checks, notes)
                       if slug in regions else (None, None))
        if data:
            built[slug], links[slug] = data, found
        else:
            skipped.append(slug)
    everything = [n for d in built.values() for n in d["names"]]
    numbers = whole(built, links)   # 이름을 빼기 전에 센다
    hidden, unused = withheld.strip(built, {i for k, i in withheld.load() if k == kind})
    index = {
        "schema": SCHEMA, **setup.extra, "week": week, "as_of": as_of[:10], **numbers, "withheld": hidden,
        "regions": [{"slug": s, "name": d["region"]["name"], "file": f"{s}.json", "question": d["question"]["text"],
                     "counts": d["counts"], "place_counts": d["place_counts"], "answer_terms": d["answer_terms"]} for s, d in built.items()],
        "skipped_regions": skipped,
        "classes": {c: {"mark": m, "label": label.format(base=setup.base)} for c, (m, label) in CLASSES.items()}, "details": DETAILS,
        "services": {s: SERVICES.get(s.split("/")[-1], s) for s in sorted({s for p in everything for s in p["services"]})},
        "sources": infos,
    }
    for line in [*notes, *told(fixes, built), *(f"정보: 이번 자료에 나오지 않은 적지 않기로 한 이름: {i}" for i in unused)]:
        print(line)
    return index, built, items


def told(fixes, built):
    """고친 짝이 판정한 지역 밖에서도 적용됐는지, 이번 자료에서 쓰이지 않았는지 알리는 줄들."""
    done = {"cut": "끊은", "link": "이은", "unlink": "지점을 뗀", "doubt": "정하지 못함으로 둔"}
    for fix in {id(f): f for f in fixes.values()}.values():
        where = [s for s, d in built.items() for n in d["names"]
                 if n["override"] == overrides.mark(fix) and totals.plain(n["name"]) == totals.plain(fix["name"])]
        if not where:
            yield f"정보: 이번 자료에서 쓰이지 않은 고침: {fix['region']} {fix['name']}"
        for slug in where:
            if slug != fix["region"]:
                yield f"정보: {done[fix['action']]} 짝이 다른 지역에서 적용됨: {fix['name']} ({fix['region']}에서 판정, {slug}에 적용)"


def whole(built, links):
    """전체 숫자. 여러 지역에 함께 나온 곳과 이름은 한 번만 세고(totals.py), 지역별 단순 합과 겹친 수를 따로 적는다."""
    def numbers(names, spots):
        return {"counts": tally(names), "place_counts": places.count(spots), "overrides": overrides.count(names)}

    names, spots = totals.once(built, links)
    every_name = [n for d in built.values() for n in d["names"]]
    checked = [n["location_check"] for n in names if n["class"] == "registered_not_open"]
    every_spot = [p for d in built.values() for p in d["places"]]
    return {**numbers(names, spots), "simple_sum": numbers(every_name, every_spot),
            "closed_checked": {"checked": len(checked) - checked.count(closed.NONE), "unchecked": checked.count(closed.NONE)},
            "overlap": {"names": len(every_name) - len(names), "places": len(every_spot) - len(spots)},
            "also_registered": sum(bool(p["also_registered"]) for p in spots),
            "fixed": [{"name": n["name"], "action": n["override"]["action"], "regions": n["slugs"]} for n in names if n["override"]]}


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def write(index, built, out):
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        if old.stem not in built and old.name != "index.json":
            old.unlink()
    for slug, data in built.items():
        dump(out / f"{slug}.json", data)
    dump(out / "index.json", index)


def table(index):
    """칸은 "전체(그중 부분 일치)"."""
    def cells(c):
        for source, part, codes in ((c, c["partial"], CLASSES),
                                    (c["not_in_ledger_detail"], c["partial"]["not_in_ledger_detail"], DETAILS)):
            for code in codes:
                yield f"{source[code]}({part[code]})" if part[code] else str(source[code])

    print("| 지역 | " + " | ".join(CLASSES[c][0] for c in CLASSES) + " | (라) " + " | ".join(DETAILS.values()) + " | 합계 |")
    for label, c in [("전체", index["counts"])] + [(r["slug"], r["counts"]) for r in index["regions"]]:
        print(f"| {label} | " + " | ".join(cells(c)) + f" | {c['total']} |")
    print("\n| 곳(이름) | " + " | ".join(places.LINKED) + " |")
    for label, c in [("전체", index["place_counts"])] + [(r["slug"], r["place_counts"]) for r in index["regions"]]:
        print(f"| {label} | " + " | ".join(f"{c[k]}({c['names'][k]})" for k in places.LINKED) + " |")
    print(f"지역별 단순 합: 이름 {index['simple_sum']['counts']['total']}, 겹친 수: {index['overlap']}")
    print("건너뛴 지역:", index["skipped_regions"] or "없음")


def samples(built, items, size=10):
    rng = random.Random(SEED)
    for detail, label in DETAILS.items():
        rows = [(s, p) for s, d in built.items() for p in d["names"] if p["detail"] == detail]
        print(f"\n## {label} {len(rows)}개")
        for slug, p in rng.sample(rows, min(size, len(rows))):
            print(f"- {slug}\t{p['name']}\t{json.dumps(p['lodging'] or p['other_region'], ensure_ascii=False)}")
            for _, text in [s for s in sentences(items[slug]) if p["name"] in s[1]][:2]:
                print(f"\t{text[:200]}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-root", default=DEFAULT_ROOT)
    ap.add_argument("--kind", choices=KINDS, required=True)
    ap.add_argument("--out", type=Path, help="기본은 업종마다 정해진 폴더")
    ap.add_argument("--sample", action="store_true")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if not Path(args.data_root).is_dir():
        raise SystemExit(f"원자료 폴더가 없습니다: {args.data_root}\n받는 방법은 README.md의 '자료를 다시 만들기'에 있습니다. 화면만 만들 때는 필요 없습니다.")
    index, built, items = build(args.data_root, args.kind)
    if args.sample:
        return samples(built, items)
    write(index, built, args.out or KINDS[args.kind].out)
    table(index)


if __name__ == "__main__":
    main()
