"""11.2의 ①~③단계에서 (라) "못 찾음"이 된 이름을 더 보는 단계. 정확 일치가 부분 일치(④, partial.py)보다 먼저다.

순서: 업체가 아님(고정 목록) → 사람 숙소(정확) → 같은 지역 기준 업종 ④ → 다른 지역(이름 전체) → 사람 숙소 ④
→ 등록 자료에서 같은 이름을 찾지 못함
다른 업종과 다른 지역은 이름 전체가 같을 때만 잇는다(names.full_name). 일부만 맞는 기록은 후보로도 보이지 않는다.
"""
import re
import unicodedata

from .names import ANIMAL, PUNCT, active, branch_compatible, build_index, compact, full_name, only, parse, place, strip_tail, tiers
from .partial import LODGE, LODGE_TYPE, Partial, whole

# 플랫폼·앱·쇼핑몰. 지점명을 뗀 전체 이름이 같을 때만 쓴다.
NOT_BUSINESS = (
    "네이버", "네이버 예약", "네이버 지도", "네이버 플레이스", "네이버 블로그", "네이버 카페", "카카오맵", "카카오톡",
    "구글", "구글 지도", "인스타그램", "유튜브", "당근", "당근마켓", "숨고", "트립닷컴", "야놀자", "여기어때", "아고다",
    "부킹닷컴", "에어비앤비", "호텔스닷컴", "익스피디아", "반려생활", "스타필드", "롯데몰", "이마트", "홈플러스",
)
NOT_BUSINESS_KEYS = {PUNCT.sub("", n) for n in NOT_BUSINESS}

LODGE_WORD = re.compile(LODGE_TYPE + r"|스테이|stay")
# 이런 말이 든 이름은 반려동물 업체일 수 있으므로 숙박업과 맞추지 않는다.
PET_WORD = re.compile(ANIMAL + r"|유치원|훈련|보육원|펫|독|멍|댕|pet|dog|hund")


def place_words(rows, region_words, units=r"[시군구읍면동]"):
    """지역 낱말: GenRank 지역 별칭 + 자료 주소의 시·도 줄임말, 시·군·구·읍·면·동 이름과 그 줄임말."""
    words = {PUNCT.sub("", w) for w in region_words}
    for row in rows:
        tokens = row["지번주소"].split()
        words.update(t[:2] for t in tokens[:1])
        for token in tokens[1:5]:
            if re.fullmatch(rf"[가-힣]{{2,}}\d*{units}", token):
                words |= {token, re.sub(rf"\d*{units}$", "", token)}
    return sorted((w for w in words if len(w) >= 2), key=lambda w: (-len(w), w))


def trim(text, words):
    """앞뒤의 지역 낱말을 뗀다. 한 번 뗄 때마다 긴 낱말부터 다시 본다. 두 글자 미만이 되면 떼지 않는다."""
    while True:
        cuts = (cut(text, word) for word in words for cut in (str.removeprefix, str.removesuffix))
        shorter = next((c for c in cuts if c != text and len(c) >= 2), None)
        if shorter is None:
            return text
        text = shorter


def lodge_keys(name, words):
    """(지역 낱말을 뗀 이름, 숙박 종류 낱말까지 뗀 이름, 지점 단서)."""
    text = re.sub(r"\([^)]*\)?", " ", unicodedata.normalize("NFKC", name).lower())
    tokens, hints = [t for t in text.split() if compact(t)], []
    while len(tokens) > 1 and tokens[-1].endswith("점"):
        hints.append(re.sub(r"(본점|직영점|지점|점)$", "", tokens.pop()))
    full = trim(compact("".join(tokens)), words)
    core, before = full, None
    while core != before:
        before = core
        core = strip_tail(re.compile(rf"(?:{LODGE_TYPE})$"), core)
        core = re.sub(rf"^(?:{LODGE_TYPE})(?=..)", "", core)
        core = trim(core, words)
    return full, core if len(core) >= 2 else "", [h for h in hints if len(h) >= 2]


def lodge_index(rows, words):
    """영업 중인 숙박업 행만. {키: [(자료 이름, 행)]} 두 단계."""
    index = {}, {}
    for ledger, row in rows:
        if active(row):
            for tier, key in enumerate(lodge_keys(row["사업장명"], words)[:2]):
                if key:
                    index[tier].setdefault(key, []).append((ledger, row))
    return index


def find_lodging(name, words, index, fits=branch_compatible):
    """[(자료 이름, 행)]. 종류 낱말까지 뗀 비교는 이름에 숙박 낱말이 있을 때만 한다."""
    text = unicodedata.normalize("NFKC", name).lower()
    if PET_WORD.search(text):
        return []
    full, core, hints = lodge_keys(name, words)
    steps = index[0].get(full, []), index[1].get(core, []) if core and LODGE_WORD.search(text) else []
    found = next((rows for step in steps if (rows := [f for f in step if fits(name, f[1])])), [])
    if len(found) > 1 and hints:
        found = [f for f in found if any(h in f[1]["사업장명"].lower() + f[1]["지번주소"] for h in hints)] or found
    return found


def find_elsewhere(name, words, rows, index, fits=branch_compatible):
    """같은 시·도의 다른 시·군·구에 이름 전체가 같은 곳이 하나만 있으면 그 행. 같은 단계에서 맞는 곳이 더 있으면 가를 수 없으므로 잇지 않는다."""
    for _, found in tiers(name, words, rows, index, fits):
        if found:
            hits = sorted((rows[i] for i in found), key=lambda r: (active(r), r["인허가일자"]), reverse=True)
            return next((r for r in hits if full_name(name, r)), None) if len({place(r) for r in hits}) == 1 else None
    return None


def not_business(name, words):
    return any(PUNCT.sub("", full) in NOT_BUSINESS_KEYS for full, _ in parse(name, words)[0])


class Triage:
    """한 지역의 (라)를 나눈다. books: {업종: (행, 색인)}, lodging: [(자료 이름, 행)], elsewhere: {관리번호: 행}."""

    def __init__(self, region_words, books, base, lodging, elsewhere):
        self.words, self.books, self.base = region_words, books, base
        near = [r for _, r in lodging]
        self.places = place_words(near, region_words)
        # 이름에 든 동네가 등록 주소와 맞는지 볼 때 쓰는 말들. 북구, 중동처럼 한 글자에 단위가 붙은 이름도 넣는다
        rows = [r for some, _ in books.values() for r in some.values()] + near + list(elsewhere.values())
        lots = [r["지번주소"] for r in rows]
        short = {t for lot in lots for t in lot.split()[1:5] if re.fullmatch(r"[가-힣][구동읍면리]", t)}
        self.areas = {*place_words(rows, ()), *short}
        # 질문한 지역 전체를 부르는 말(수원)이나 주소에 쓰지 않는 말(충남)은 자리를 가르지 못한다
        inside = [r["도로명주소"] + r["지번주소"] for r in books[base][0].values()]
        self.wide = {w for w in map(compact, region_words) if all(w in a for a in inside) or not any(w in a for a in inside)}
        self.lodging = lodge_index(lodging, self.places)
        self.elsewhere, self.elsewhere_index = elsewhere, build_index(elsewhere)
        pets = [r for rows, _ in books.values() for r in rows.values()]
        local = sorted({*place_words(near + pets, region_words), *place_words(elsewhere.values(), (), r"[시군구]")})
        self.partial = Partial(books[base][0], local)
        self.lodges = {str(i): (k, r) for i, (k, r) in enumerate(lodging) if active(r)}
        self.partial_lodging = Partial({i: r for i, (_, r) in self.lodges.items()}, local, LODGE)

    def guard(self, name, fits):
        """업종어를 떼면 지역어만 남는 이름이면, 이름 전체가 같은 기록만 후보로 두는 조건. 아니면 fits 그대로."""
        if not (self.partial.only_places(name) or self.partial_lodging.only_places(name)):
            return fits
        return lambda asked, row: fits(asked, row) and whole(asked) == whole(row["사업장명"])

    def partial_pet(self, name, fits=branch_compatible):
        """기준 업종만 본다. (분류 기호, 업종, 행 또는 None, 후보 행들) 또는 None. 영업 중인 기록이 있으면 그것만 견준다(①~③과 같음)."""
        clear = self.partial.search(name, fits)
        rows = {i: self.partial.rows[i] for i in sorted(clear)}
        if not rows:
            return None
        if any(active(r) for r in rows.values()):
            rows = {i: r for i, r in rows.items() if active(r)}
        if self.partial.spots(rows) > 1 or not any(clear[i] for i in rows):
            return "마", self.base, None, list(rows.values())
        row = max(rows.values(), key=lambda r: (r["인허가일자"], r["관리번호"]))
        return ("가" if active(row) else "나"), self.base, row, []

    def near(self, name, scope):
        """그 범위(pets, human_lodging, other_region)에서 지점 이름이 앞부분 관계인 후보 행 전부. 단계와 영업 상태를 가리지 않는다."""
        fits = only("prefix")
        if scope == "human_lodging":
            rows = [r for _, r in find_lodging(name, self.places, self.lodging, fits)]
            return rows + [self.lodges[i][1] for i in self.partial_lodging.find(name, fits)]
        books = [(self.elsewhere, self.elsewhere_index)] if scope == "other_region" else [b for kind, b in self.books.items() if kind != self.base]
        found = [rows[i] for rows, index in books for i in sorted(set().union(*(found for _, found in tiers(name, self.words, rows, index, fits)))) if full_name(name, rows[i])]
        if scope == "pets":
            rows, index = self.books[self.base]
            found += [rows[i] for i in sorted(set(self.partial.find(name, fits)).union(*(found for _, found in tiers(name, self.words, rows, index, fits))))]
        return found

    def resolve(self, name, fits=branch_compatible):
        """(분류 기호, 세분, match_level, 업종, 근거). 근거는 분류에 따라 행, 숙박 기록 목록, 후보 행 목록이다."""
        if not_business(name, self.words):
            return "라", "not_business", None, "", None
        lodging = find_lodging(name, self.places, self.lodging, fits)
        if lodging:
            return "라", "human_lodging", "exact", "", lodging
        pet = self.partial_pet(name, fits)
        if pet:
            mark, kind, row, options = pet
            return mark, None, "partial", kind, row or options
        row = find_elsewhere(name, self.words, self.elsewhere, self.elsewhere_index, fits)
        if row:
            return "라", "other_region", "exact", "", row
        if not PET_WORD.search(unicodedata.normalize("NFKC", name).lower()):
            found = self.partial_lodging.search(name, fits)
            if self.partial_lodging.spots(sorted(found)) == 1:
                if not any(found.values()):   # 두 글자만 겹친 숙소는 그 기록에 잇지 않는다. 이름이 숙소를 말할 때만 사람 숙소로 둔다
                    lodge = LODGE_WORD.search(unicodedata.normalize("NFKC", name).lower())
                    return ("라", "human_lodging", None, "", None) if lodge else ("라", "unverified", None, "", None)
                return "라", "human_lodging", "partial", "", [self.lodges[i] for i in sorted(found)]
        return "라", "unverified", None, "", None
