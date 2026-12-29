"""동물 영업 이름의 정규화, 단계별 정합, (가)~(마) 분류. 지점 충돌 검사는 나중에 더했다."""
import math
import re
import unicodedata
from collections import defaultdict

from . import geo
from .answers import PUNCT

ANIMAL = r"애견|애완견|애완동물|애완|반려견|반려동물|반려묘|강아지|고양이|펫"
KIND = (r"동물병원|동물의료원|동물의료센터|호텔링|호텔|유치원|데이케어|놀이방|놀이터|카페|미용실|미용샵|미용학원|미용"
        r"|그루밍샵|그루밍|목욕|스파|훈련소|학원")
LOOSE = r"펫살롱|살롱|쌀롱|펫샵|샵|숍|스튜디오|센터"
# 2단계: 종별 접미. 앞에 붙은 동물 낱말까지 뗀다. 3단계: 살롱·샵 같은 느슨한 말과 남은 동물 낱말.
KIND_SUFFIX = re.compile(rf"(?:{ANIMAL})?(?:{KIND})$")
LOOSE_SUFFIX = re.compile(rf"(?:{LOOSE}|{ANIMAL})$")
GENERIC_TOKEN = re.compile(rf"^(?:{ANIMAL}|{KIND}|{LOOSE})*$")
CORPORATE = re.compile(r"\((?:주|유|사|재|합|농)\)|주식회사|유한회사|유한책임회사|합자회사|합명회사|농업회사법인|영농조합법인"
                       r"|사단법인|재단법인|협동조합")
NOT_BRANCH = re.compile(r"(?:백화|할인|전문|용품|판매|편의)점$")
# "2호점" 앞에 있어도 지명이 아닌 낱말: 업종이나 숙박 종류로 끝나는 말
NOT_PLACE = re.compile(rf"(?:{ANIMAL}|{KIND}|{LOOSE}|분양|모텔|펜션|빌라|스테이|하우스|호스텔|리조트|민박|house|stay|hotel|hostel)$")


def compact(text):
    return PUNCT.sub("", text)


def strip_tail(pattern, text):
    while True:
        shorter = pattern.sub("", text)
        if shorter == text or not shorter:
            return text
        text = shorter


def keys(full, core):
    """(전체, 종별 접미 제거, 느슨한 접미까지 제거). 뒤의 둘은 두 글자 이상일 때만 쓴다."""
    second = strip_tail(KIND_SUFFIX, core)
    third = second
    while True:
        shorter = strip_tail(KIND_SUFFIX, strip_tail(LOOSE_SUFFIX, third))
        if shorter == third:
            break
        third = shorter
    return full, second if len(second) >= 2 else "", third if len(third) >= 2 else ""


def parse(name, words=(), aliases=False):
    """([(전체, 핵심)], 지점·지역 단서). 핵심은 끝의 업종 낱말·지역명·지점명을 번갈아 뗀 것이다.

    aliases는 참고값용이다. 괄호 안 이름도 후보로 보고, "/"도 빈칸처럼 나눈다.
    """
    text = unicodedata.normalize("NFKC", name).lower()
    hints = re.findall(r"\(([^)]*)\)", text)
    text = re.sub(r"\([^)]*\)?", " ", text)
    out = []
    parts = re.split(r";| / ", text)
    if aliases:
        parts = [p.replace("/", " ") for p in parts + hints]
    for part in parts:
        tokens = [t for t in part.split() if compact(t)]
        while len(tokens) > 1 and (tokens[0] in words or GENERIC_TOKEN.match(compact(tokens[0]))):
            token = tokens.pop(0)
            if token in words:
                hints.append(token)
        while len(tokens) > 1 and (tokens[-1].endswith("점") or tokens[-1] in words):
            hints.append(tokens.pop())
        core = list(tokens)
        while len(core) > 1:
            last = core[-1]
            if last.endswith("점") or last in words:
                hints.append(last)
            elif not GENERIC_TOKEN.match(compact(last)):
                break
            core.pop()
        full = compact("".join(tokens))
        if full:
            out.append((full, compact("".join(core))))
    cleaned = []
    for hint in hints:
        for word in re.split(r"[\s/,·]+", hint):
            word = re.sub(r"(본점|직영점|지점|점)$", "", word)
            if len(word) >= 2:
                cleaned.append(word)
    return out, cleaned


def address(row):
    return row["도로명주소"].strip() or row["지번주소"].strip()


def in_area(row, prefixes):
    return any(a.startswith(p + " ") for a in (row["도로명주소"], row["지번주소"]) for p in prefixes)


def active(row):
    return row["영업상태명"] == "영업/정상"


def place(row):
    """같은 곳인지 볼 때 쓰는 값: 지번주소의 읍면동까지, 읍·면이면 그 뒤의 리까지(번지는 원본에서 가려져 있다)."""
    lot = re.match(r"(.*?[가-힣0-9]+(?:동|리|가|[읍면](?:\s+[가-힣0-9]+리)?))(?=\s|$)", row["지번주소"].strip())
    if lot:
        return lot.group(1)
    road = row["도로명주소"].strip()   # 지번주소가 빈 기록은 도로명주소의 시·군·구와 괄호 안의 동으로 본다
    dong = re.search(r"\(([가-힣0-9]+[동리가])[,)]", road)
    area = re.match(r"(?:\S+[도시군구](?=\s)\s*)+", road)
    return f"{area.group().strip()} {dong.group(1)}" if dong and area else address(row)


SAME_SPOT_M = 30


def apart(a, b):
    """다른 자리인지. 좌표가 둘 다 있으면 거리로, 아니면 읍면동(리)으로 본다."""
    p, q = geo.point(a), geo.point(b)
    return math.dist(p, q) > SAME_SPOT_M if p and q else place(a) != place(b)


def build_index(rows, words=(), aliases=False):
    """words를 주면 지역 이름을 뗀 열쇠와 떼지 않은 열쇠를 모두 넣는다. 한쪽만 넣으면 "옐레드 부천 신중동점"이 "옐레드"의 후보에서 빠진다."""
    index = [defaultdict(set), defaultdict(set), defaultdict(set)]
    for ident, row in rows.items():
        for full, core in {pair for w in ((), words) for pair in parse(row["사업장명"], w, aliases)[0]}:
            for tier, key in enumerate(keys(full, core)):
                if key:
                    index[tier][key].add(ident)
    return index


def numbered(words):
    """따로 쓴 "광교 1호점"의 두 낱말을 "광교1호점"으로 붙인 끝 낱말. words는 상호 다음의 낱말들이다.

    앞 낱말이 "브라비펫"이나 "게스트하우스"처럼 업종을 말하면 지명이 아니므로 붙이지 않는다(NOT_PLACE).
    """
    words = [compact(w) for w in words]
    if not words or not re.fullmatch(r"\d+호점", words[-1]):
        return words[-1] if words else ""
    before = [w for w in words[:-1] if not GENERIC_TOKEN.match(w)][-1:]
    if not before or NOT_PLACE.search(before[0]):
        return words[-1]
    return before[0].removesuffix("점") + words[-1]


def branch(name, regions=()):
    """(지점 이름으로 읽을 수 있는 말들, 몇 호점). 둘 다 비면 지점 이름이 없는 것이다.

    띄어 쓴 끝 낱말(뒤에 붙은 업종 낱말은 건너뛴다)이나 괄호 안의 "…점"만 읽는다. "광교 1호점"은 "광교1호점"과 같게 읽는다. 붙여 쓴 "구름살롱역삼점"은 읽지 않는다.
    본점·직영점처럼 자리를 말하지 않는 것, 백화점처럼 지점이 아닌 것은 비운다. regions는 앞에 붙은 시·도와 시·군·구를 떼는 데 쓴다.
    """
    text = unicodedata.normalize("NFKC", name).lower()
    outside = re.sub(r"\([^)]*\)?", " ", text).split()
    while len(outside) > 1 and GENERIC_TOKEN.match(compact(outside[-1])):
        outside.pop()
    inside = [numbered(part.split()) for part in re.findall(r"\(([^)]*)\)", text)]
    last = next((t for t in [numbered(outside[2 if outside[:1] == ["주식회사"] and len(outside) > 2 else 1:]), *inside] if t.endswith("점") and not NOT_BRANCH.search(t)), "")
    number = re.search(r"(\d+)호점$", last)
    if number:
        last = last[:number.start()] + "점"
    places = set()
    for tail in ("본점", "직영점", "지점", "점"):   # "문지점"은 "문지"의 점일 수도, "문"의 지점일 수도 있다
        if last.endswith(tail) and (tail != "점" or not re.search(r"(본|직영)점$", last)):
            word = last.removesuffix(tail)
            for region in sorted(regions, key=len, reverse=True):
                if len(word) - len(region) >= 2:
                    word = word.removeprefix(region)
            if word.removesuffix("역") not in regions:   # "강릉역"은 강릉 전체가 아니라 역 앞이다
                word = re.sub(r"[시군구읍면동역]$", "", word) if len(word) > 2 else word
            if len(word) >= 2:
                places.add(word)
    return frozenset(places), number and int(number.group(1))


def regions_of(row):
    """등록 주소에 있는 시·도와 시·군·구의 짧은 이름. 지점 이름 앞에 붙은 것을 뗄 때 쓴다."""
    tokens = [t for t in address(row).split()[:4] if re.fullmatch(r"[가-힣]{2,}[시도군구]", t)]
    short = {t[:-1] for t in tokens if len(t) > 2} | {t[:2] for t in tokens[:1]}
    return short | {"광주"} if tokens and tokens[0].startswith("전남광주") else short


def main_and_branch(name, row):
    """한쪽은 자리를 말하지 않는 본점이고, 다른 쪽은 본점이 아닌 지점(역삼점, 스타필드수원직영점)인지."""
    def says(text):
        ends = [t for t in re.split(r"[\s()]+", unicodedata.normalize("NFKC", text).lower()) if t.endswith("점") and not NOT_BRANCH.search(t)]
        return any(t == "본점" for t in ends), any(t.endswith("본점") for t in ends), bool(ends)

    (bare_a, main_a, any_a), (bare_b, main_b, any_b) = says(name), says(row["사업장명"])
    here = any(w in address(row) + row["지번주소"] for w in branch(name)[0])   # 논현점과 논현동에 있는 본점은 같은 곳일 수 있다
    return bare_a and any_b and not main_b or bare_b and any_a and not main_a and not here


def raw(name):
    """지역을 떼지 않고 읽은 지점 이름. 역 앞의 지점은 "역"을 남긴다: 강릉역점은 강릉교동점의 앞부분이 아니다."""
    return {w + "역" if w + "역점" in compact(name) else w for w in branch(name)[0]}


def same_trade(name, row):
    """한쪽에만 "학원"이 있으면 가르치는 곳과 해 주는 곳이다. 기준 업종에서는 잇지 않는다."""
    return ("학원" in compact(name)) == ("학원" in compact(row["사업장명"]))


def branch_relation(name, row):
    """두 이름의 지점 관계.

    same: 같은 지점. free: 한쪽에 견줄 지점 이름이 없다. clash: 서로 다르다.
    prefix: 한쪽이 다른 쪽의 앞부분이라 같은 지점일 수 있다(수원점과 수원광교점, 송도점과 송도1호점).
    한쪽은 자리를 말하지 않는 본점인데 다른 쪽은 본점이 아닌 지점이면 clash다.
    """
    regions = regions_of(row)
    if main_and_branch(name, row):
        return "clash"
    (asked, n), (found, m) = branch(name, regions), branch(row["사업장명"], regions)
    if n and m and n != m:
        return "clash"
    if not asked or not found:
        return "same" if n and n == m and not asked and not found else "free"
    if asked & found:
        return "same" if n == m else "prefix"
    asked, found = asked | raw(name), found | raw(row["사업장명"])
    return "prefix" if any(a.startswith(b) or b.startswith(a) for a in asked for b in found) else "clash"


def branch_in_doubt(name, row):
    """지점 이름이 한쪽에만 있거나 앞부분만 같아 같은 지점이라고 말할 수 없으면 True. 양쪽 모두 없으면 False."""
    regions = regions_of(row)
    named = any(part for text in (name, row["사업장명"]) for part in branch(text, regions))
    return named and branch_relation(name, row) != "same"


def branch_compatible(name, row):
    """기본 규칙: 지점 이름이 양쪽에 있고 서로 다르면 False. 주소가 맞아도 잇지 않는다. 앞부분 관계는 build_pets.decide가 따로 본다."""
    return branch_relation(name, row) in ("same", "free")


def only(*relations):
    """그 지점 관계인 기록만 후보로 두는 조건."""
    return lambda name, row: branch_relation(name, row) in relations


def tiers(name, words, rows, index, fits=branch_compatible, aliases=False):
    """단계마다 (단계 1~3, 후보 식별자들)."""
    fulls = parse(name, words, aliases)[0]
    for tier in range(3):
        found = set()
        for full, core in fulls:
            key = keys(full, core)[tier]
            if key:
                found |= index[tier].get(key, set())
        yield tier + 1, {i for i in found if fits(name, rows[i])}


def match(name, words, rows, index, aliases=False, fits=branch_compatible):
    """(후보 식별자 목록, 맞은 단계 1~3 또는 0). 후보가 둘 이상이면 단서로 한 번 좁힌다."""
    hints = parse(name, words, aliases)[1]
    for tier, found in tiers(name, words, rows, index, fits, aliases):
        if found:
            if len(found) > 1 and hints:
                found = {i for i in found if any(
                    h in (rows[i]["사업장명"] + address(rows[i]) + rows[i]["지번주소"]).lower() for h in hints)} or found
            return sorted(found), tier
    return [], 0


def settle(found, rows):
    """영업 중인 기록이 있으면 그것만 본다. 최근 인허가 순으로 (볼 기록 식별자들, 서로 다른 곳이 섞였는지).

    영업 중인 기록은 좌표가 떨어져 있으면 같은 동이라도 다른 곳이다. 폐업 기록만 있으면 읍면동(리)으로만 가른다.
    """
    live = [i for i in found if active(rows[i])]
    mine = sorted(live or found, key=lambda i: rows[i]["인허가일자"], reverse=True)
    first = rows[mine[0]]
    return mine, any(apart(rows[i], first) if live else place(rows[i]) != place(first) for i in mine)


def bare(text, row):
    """기호와 빈칸, 그 등록 주소에 있는 지역 이름(뒤에 붙은 "점"까지)만 앞뒤에서 뗀 이름. 업종 말과 괄호 안의 말은 이름이므로 남긴다."""
    where = " ".join((row["도로명주소"], row["지번주소"]))
    places = {p for t in re.findall(r"[가-힣]{2,}\d*[시도군구읍면동리]", where) for p in (t, re.sub(r"\d*[시도군구읍면동리]$", "", t))}
    places |= {p[:-1] for p in places if re.search(r"..[동서남북중]$", p)} | {t[:2] for t in where.split()[:1]}   # 일산동구 → 일산
    text = re.sub(r"[\W_]", "", CORPORATE.sub(" ", unicodedata.normalize("NFKC", text)).lower())
    cuts = sorted((p for p in places if len(p) >= 2), key=len, reverse=True)
    while True:
        shorter = next((c for p in cuts for c in (text.removeprefix(p), text.removesuffix(p), text.removesuffix(p + "점")) if c != text and len(c) >= 2), None)
        if shorter is None:
            return text
        text = shorter


def full_name(name, row):
    """이름 전체가 같은지. 다른 업종과 다른 지역은 이때만 잇는다. 업종 말을 떼어야 같아지는 "에이스미용학원"과 "에이스동물병원"은 다른 이름이다.

    지역 이름을 떼고 남은 것이 업종 말뿐이면(배방애견) 떼기 전의 이름이 같아야 한다.
    """
    asked, found = (re.sub(r"[\W_]", "", CORPORATE.sub(" ", unicodedata.normalize("NFKC", t)).lower()) for t in (name, row["사업장명"]))
    core = bare(name, row)
    return asked == found or core == bare(row["사업장명"], row) and not GENERIC_TOKEN.match(core)


TRADE = re.compile(rf"{ANIMAL}|{KIND}|{LOOSE}|용품|분양|hotel|salon|grooming|점$")


def notations(name):
    """이름과, 괄호 안팎에 한글과 영문 표기를 나란히 적었으면 그 각각: 구름(GUREUM) → 구름, GUREUM. 업종이나 지점을 말하는 괄호는 나누지 않는다."""
    text = unicodedata.normalize("NFKC", name).lower()
    parts = [p.strip() for p in (re.sub(r"\([^)]*\)?", " ", text), *re.findall(r"\(([^)]*)\)", text))]
    mixed = len(parts) == 2 and all(parts) and any(re.search("[a-z]", p) for p in parts)
    return [text] + [keep for keep, cut in (parts, parts[::-1]) if not TRADE.search(cut)] if mixed else [text]


def same_name(name, row):
    """폐업·말소·휴업 기록에 쓰는 비교: 이름 전체가 같거나, 괄호로 나란히 적은 한글·영문 표기 가운데 하나가 같다."""
    return any(full_name(a, {**row, "사업장명": b}) for a in notations(name) for b in notations(row["사업장명"]))


def classify(name, words, books, base, aliases=False, fits=branch_compatible):
    """books: {업종: (행, 색인)}. (분류, 단계, 업종, 대표 행. "마"면 후보 행들).

    다른 업종은 이름 전체가 같을 때만 잇는다. 업종 말을 떼야 같은 기록만 있으면 단계만 적은 (라)다. 흔한 말만 겹친 것일 수 있어 더 찾지 않는다.
    """
    rows, index = books[base]
    found, tier = match(name, words, rows, index, aliases, lambda asked, row: fits(asked, row) and same_trade(asked, row))
    if found:
        mine, many = settle(found, rows)
        if many:
            return "마", tier, base, [rows[i] for i in mine]
        return ("가" if active(rows[mine[0]]) else "나"), tier, base, rows[mine[0]]
    hits = []
    for kind, (rows, index) in books.items():
        if kind != base:
            found, tier = match(name, words, rows, index, aliases, fits)
            hits += [(tier, kind, rows[i]) for i in found]
    if not hits:
        return "라", 0, "", None
    best = min(h[0] for h in hits)
    hits = [h for h in hits if full_name(name, h[2])]
    if not hits:
        return "라", best, "", None
    best = min(h[0] for h in hits)
    hits = [h for h in hits if h[0] == best]
    hits = [h for h in hits if active(h[2])] or hits
    if len({place(h[2]) for h in hits}) > 1:
        return "마", best, "+".join(sorted({h[1] for h in hits})), [h[2] for h in hits]
    return "다", best, "+".join(sorted({h[1] for h in hits})), hits[0][2]
