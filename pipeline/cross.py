"""확인된 곳의 같은 자리에, 이름이 비슷한 다른 동물 업종의 영업 중 등록이 있는지 본다.

같은 자리: 두 기록에 좌표가 다 있으면 20m 안, 하나라도 없으면 적힌 주소가 (빈칸·구두점을 빼고) 같음.
원본 주소는 번지가 "*"로 가려져 있어 주소가 같다는 것만으로는 같은 건물인지 알 수 없다. 그래서 좌표를 먼저 본다.
이름 비슷함: names.py의 정합 열쇠(전체, 업종어를 뗀 것, 느슨한 말까지 뗀 것)가 하나라도 같거나,
한쪽 핵심이 다른 쪽 핵심의 앞부분이다(핵심은 한글 2음절이나 영문 3자 이상).
"""
import math
import re
import unicodedata

from . import geo
from .names import active, address, compact, keys, parse, place
from .partial import CORPORATE, long_enough

SAME_SPOT_M = 20
WALK_M, LONG_NAME = 300, 8   # 이 거리 안에 이만큼 긴 상호가 똑같으면 같은 업체로 본다


def name_keys(name):
    text = CORPORATE.sub(" ", unicodedata.normalize("NFKC", name))
    found = [keys(full, core) for full, core in parse(text)[0]]
    return {k for ks in found for k in ks if len(k) >= 2}, {ks[2] or ks[1] or ks[0] for ks in found}


def alike(a, b):
    (all_a, cores_a), (all_b, cores_b) = name_keys(a), name_keys(b)
    return bool(all_a & all_b) or any(
        long_enough(x) and long_enough(y) and (x.startswith(y) or y.startswith(x)) for x in cores_a for y in cores_b)


def same_spot(a, b):
    p, q = geo.point(a), geo.point(b)
    if p and q:
        return math.dist(p, q) <= SAME_SPOT_M
    key = compact(unicodedata.normalize("NFKC", address(a)))
    return bool(key) and key == compact(unicodedata.normalize("NFKC", address(b)))


def twins(row, others):
    """같은 자리에 있고 이름이 비슷한 영업 중 기록들."""
    return [o for o in others if active(o) and same_spot(row, o) and alike(row["사업장명"], o["사업장명"])]


def same_registration_name(row, other):
    """폐업 안내용. 업종어와 지점을 떼지 않고 등록 상호 전체를 대조한다."""
    def normalized(r):
        return compact(unicodedata.normalize("NFKC", r["사업장명"]).casefold())

    if not active(other) or not normalized(row) or normalized(row) != normalized(other):
        return False
    if same_spot(row, other):
        return True
    # 좌표가 달라도 같은 읍면동의 동일 전화번호나, 걸어갈 거리의 똑같은 긴 상호를 보조 근거로 쓴다. 가까이 옮긴 곳이다.
    phone = re.sub(r"\D", "", row.get("전화번호") or "")
    if len(phone) >= 8 and len(set(phone)) > 1 and phone == re.sub(r"\D", "", other.get("전화번호") or "") and place(row) == place(other) != "":
        return True
    p, q = geo.point(row), geo.point(other)
    return bool(p and q) and len(normalized(row)) >= LONG_NAME and math.dist(p, q) <= WALK_M
