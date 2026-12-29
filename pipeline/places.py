"""이름을 등록 기록 단위로 묶는다. AI가 같은 곳을 여러 이름으로 부르면 한 곳으로 센다.

기록에 이어진 이름(영업 중, 영업 중 아님, 다른 동물 업종, 사람 숙소, 다른 지역)만 묶는다.
못 찾은 이름, 모호한 이름, 업체가 아닌 이름은 서로 같은 곳인지 알 수 없어 이름 단위로만 센다.
"""
from collections import Counter

LEVELS = ("exact", "manual", "partial", None)  # 묶인 이름 가운데 앞의 것이 그 곳의 match_level이 된다
LINKED = ("registered_open", "registered_not_open", "other_pet_license", "human_lodging", "other_region")


def kind_of(item):
    """기록에 이어진 종류. 이어지지 않았으면 None."""
    kind = item["detail"] or item["class"]
    return kind if kind in LINKED else None


def record_keys(decision):
    """이은 등록 기록들의 (자료, 관리번호). 숙박은 자료 여러 곳에 함께 있을 수 있다."""
    mark, detail, _, _, ledger, proof = decision
    if mark in "가나다":
        return frozenset({(ledger, proof["관리번호"])})
    if detail == "human_lodging" and proof:
        return frozenset((k, r["관리번호"]) for k, r in proof)
    if detail == "other_region":
        return frozenset({("", proof["관리번호"])})
    return frozenset()


def group(names, keys):
    """names: 이름 항목들, keys: {이름 ID: 등록 기록들}. 기록이 하나라도 겹치면 한 곳이다."""
    bundles = []  # [(종류, 기록들, 이름들)]
    for item in names:
        kind = kind_of(item)
        if not kind:
            continue
        same = [b for b in bundles if b[0] == kind and b[1] & keys[item["id"]]]
        merged = (kind, keys[item["id"]].union(*(b[1] for b in same)), [n for b in same for n in b[2]] + [item])
        bundles = [b for b in bundles if b not in same] + [merged]
    out = [place(items) for _, _, items in bundles]
    return sorted(out, key=lambda p: (LINKED.index(kind_of(p)), p["name"], p["id"]))


def place(items):
    """정확히 맞은 이름, 하나씩 대조해 이은 이름, 부분 일치 순, 그 안에서는 많이 나온 이름 순으로 두고 첫 이름을 대표로 쓴다."""
    items = sorted(items, key=lambda n: (LEVELS.index(n["match_level"]), -n["mentions_4w"], n["name"]))
    first = items[0]
    return {
        "id": first["id"], "name": first["name"], "class": first["class"], "detail": first["detail"],
        "match_level": first["match_level"],
        "name_ids": [n["id"] for n in items], "names": [n["name"] for n in items],
        "mentions_4w": sum(n["mentions_4w"] for n in items),
        "services": sorted({s for n in items for s in n["services"]}),
        "record": first["record"], "lodging": first["lodging"], "other_region": first["other_region"],
    }


def count(places):
    """종류마다 곳 수. partial은 부분 일치 이름만으로 이은 곳, names는 묶인 이름 수."""
    def by_kind(rows, weight=lambda p: 1):
        total = Counter()
        for p in rows:
            total[kind_of(p)] += weight(p)
        return {k: total[k] for k in LINKED}

    return {**by_kind(places), "partial": by_kind([p for p in places if p["match_level"] == "partial"]),
            "names": by_kind(places, lambda p: len(p["name_ids"]))}
