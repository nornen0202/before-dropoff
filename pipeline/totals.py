"""여러 지역 질문에 함께 나온 곳과 이름을 한 번만 센다. 광역시 질문과 그 안의 지역 질문은 같은 곳을 부를 수 있다.

곳: 이어진 등록 기록(관리번호)이 하나라도 겹치면 한 곳.
이름: 기록에 이어졌으면 (정규화한 이름, 그 기록), 이어지지 않았으면 (정규화한 이름, 시·도)마다 하나. 업종은 따로 센다.
폐업 기록의 지점이 분명하지 않아 정하지 못한 이름은, 다른 지역 질문에서 같은 기록에 "다른 지역"으로 이어졌어도 정하지 못한 것으로 센다.
다른 지역 질문에서 그 기록에 분명히 이어졌으면 그쪽을 따른다.
지역 화면의 숫자는 이 규칙과 상관없이 그 지역 질문 안에서만 센다.
"""
import unicodedata

from . import closed, places
from .names import compact

# 지역마다 분류가 다를 때 앞의 것을 쓴다(12월 26일 결정). 같은 기록은 그 기록의 상태가 "다른 지역"보다 앞이고,
# 이어지지 않은 이름은 업체 아님(이름 자체의 성질), 정하지 못함, 못 찾음 순이다.
ORDER = (*places.LINKED, "not_business", "ambiguous", "unverified")


def label(item):
    return item["detail"] or item["class"]


def plain(name):
    return compact(unicodedata.normalize("NFKC", name).lower())


def sido(data):
    return data["region"]["address_prefixes"][0].split()[0]


def spots(built, links):
    """{관리번호: 곳 번호}. 한 이름에 이어진 기록들은 같은 곳이다(숙박은 자료 여러 곳에 함께 있다)."""
    bundles = []
    for slug, data in built.items():
        for p in data["places"]:
            ids = frozenset().union(*(links[slug][i] for i in p["name_ids"]))
            same = [b for b in bundles if b & ids]
            bundles = [b for b in bundles if b not in same] + [ids.union(*same)]
    return {ident: n for n, ids in enumerate(bundles) for ident in ids}


def merge(items):
    """같은 것으로 본 이름들(또는 곳들)을 하나로. 부분 일치는 모두 부분 일치일 때만 남는다."""
    first = min(items, key=lambda x: ORDER.index(label(x)))
    return {"name": first["name"], "class": first["class"], "detail": first["detail"],
            "match_level": min((x["match_level"] for x in items), key=places.LEVELS.index)}


def once(built, links):
    """(이름들, 곳들). links: {지역: {이름 ID: 이어진 관리번호들}}."""
    spot, names, found = spots(built, links), {}, {}
    pairs = {"ambiguous": set(), "other_region": set(), "sure": set()}
    for slug, data in built.items():
        for n in data["names"]:
            pairs[label(n) if label(n) in pairs else "sure"].update((plain(n["name"]), ident) for ident in links[slug][n["id"]])
    unsure = pairs["ambiguous"] - pairs["sure"]
    for slug, data in built.items():
        dropped = set()
        for n in data["names"]:
            ids, area = links[slug][n["id"]], sido(data)
            if any((plain(n["name"]), ident) in unsure for ident in ids):
                dropped.add(n["id"])
                n, ids = {**n, "class": "ambiguous", "detail": None}, frozenset()
            # 지점 기록만 뗀 숙소는 기록 없이 곳으로 세므로 이름과 시·도로 가른다
            where = spot[min(ids)] if ids else area
            names.setdefault((plain(n["name"]), where), []).append({**n, "slug": slug})
        for p in data["places"]:
            if dropped.issuperset(p["name_ids"]):
                continue
            ids = links[slug][p["id"]]
            found.setdefault(spot[min(ids)] if ids else (plain(p["name"]), sido(data)), []).append(p)
    kinds = {key: merge(items) for key, items in found.items()}
    out = []
    for (name, where), items in names.items():
        one = merge(items)
        if where in kinds:   # 한 곳에 이어진 이름은 모두 그 곳의 분류를 따른다
            one.update({k: kinds[where][k] for k in ("class", "detail")})
        fixed = [x for x in items if x["override"]]
        if one["class"] == "registered_not_open":
            one["location_check"] = closed.join(x.get("location_check", closed.NONE) for x in items if x["class"] == "registered_not_open")
        out.append({**one, "spot": where if where in kinds else (name, where),
                    "override": fixed[0]["override"] if fixed else None, "slugs": [x["slug"] for x in fixed]})
    for key, place in kinds.items():
        place["name_ids"] = [n["name"] for n in out if n["spot"] == key]
        place["also_registered"] = sorted({k for p in found[key] for k in p["also_registered"]})
    return out, list(kinds.values())
