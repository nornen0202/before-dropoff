"""기존 규칙이 후보를 찾지 못한 이름만 같은 지역·업종 안에서 다시 견준다."""
import re
import unicodedata
from functools import lru_cache

from .names import ANIMAL, KIND, LOOSE, active, branch_compatible, same_trade, strip_tail
from .partial import COMMON, pet_tail
from .quotes import finder, spaced


# 영문 낱말을 모두 읽을 수 있을 때만 쓴다. 모르는 부분을 잘라 버리지는 않는다.
WORDS = {
    "dog": "(?:도그|독)", "dogs": "(?:도그스|독스)", "pet": "펫", "happy": "해피",
    "the": "더", "in": "인", "of": "오브", "good": "굿", "plus": "플러스",
    "hi": "하이", "hello": "헬로", "bonjour": "봉[주쥬]르", "style": "스타일",
    "land": "랜드", "stadium": "스타디움", "hot": "핫", "club": "클럽",
}
WORD = re.compile("|".join(sorted(WORDS, key=len, reverse=True)))
COMMON_SOUND = re.compile(r"(?:도그|독스?|펫|해피|더|하우스|랜드|살롱|그루밍|호텔|유치원|미용|애견)+")
INITIAL = dict(zip("bcdghjkmnprsty", "ᄇᄏᄃᄀᄒᄌᄏᄆᄂᄑᄅᄉᄐᄋ"))


def sound(letters):
    words = WORD.findall(letters)
    if "".join(words) == letters:
        return "".join(WORDS[w] for w in words)
    # 받침 없이 자음 하나와 모음 하나씩 규칙적으로 적은 표기만 읽는다.
    if not re.fullmatch(r"(?:[bcdghjkmnprsty][aeiou]){2,}", letters):
        return None
    result = ""
    for consonant, vowel in zip(letters[::2], letters[1::2]):
        medial = ("ᅣᅨᅵᅭᅲ" if consonant == "y" else "ᅡᅦᅵᅩᅮ")["aeiou".index(vowel)]
        result += INITIAL[consonant] + medial
    return unicodedata.normalize("NFC", result)


@lru_cache(maxsize=4096)
def letters(name):
    return re.sub(r"[\s.·_-]", "", unicodedata.normalize("NFKC", name).lower())


@lru_cache(maxsize=4096)
def reading(name):
    if not re.fullmatch("[가-힣a-z]+", letters(name)):
        return None
    chunks = re.findall("[a-z]+|[가-힣]+", unicodedata.normalize("NFKC", name).lower())
    parts = [sound(c) if c.isascii() else c for c in chunks]
    if all(parts):
        return re.compile("".join(parts))


def equivalent(a, b, places):
    """한쪽은 한글, 한쪽은 영문 또는 혼용 표기. 업종을 뗀 뒤에도 상호가 남아야 한다."""
    if not re.search("[a-z]", letters(a)) and not re.search("[a-z]", letters(b)):
        return False
    korean, other = (letters(a), b) if re.fullmatch("[가-힣]+", letters(a)) else (letters(b), a)
    if not re.fullmatch("[가-힣]+", korean):
        return False
    core = pet_tail(korean)
    if len(core) < 3 or COMMON.fullmatch(core) or COMMON_SOUND.fullmatch(core):
        return False
    if re.sub(r"(?:도그|독스?|펫)$", "", core) in places or core.endswith("점"):
        return False
    pattern = reading(other)
    return pattern is not None and pattern.fullmatch(korean) is not None


DESCRIPTION = re.compile(rf"(?:{ANIMAL}|{KIND}|{LOOSE}|스쿨|트레이닝|훈련|\s도그|[\s&/·,])$")


@lru_cache(maxsize=4096)
def title(name):
    """지점이나 시설 종류가 다른 이름을 피하고, 끝에 나열한 업종 설명만 덜어 낸다."""
    text = unicodedata.normalize("NFKC", name).lower().strip()
    if re.search("점|학원|아카데미|병원|캠퍼스|학교|지부|본부", text):
        return ""
    text = strip_tail(DESCRIPTION, text)
    # 한글 상호에 나란히 쓴 영문과 긴 상호 뒤에 &로 덧붙인 설명
    alias = re.fullmatch(r"([가-힣]{3,})(?:\s+([a-z]+)|\([a-z]+\))", text)
    if alias and (not alias[2] or not sound(alias[2])):
        text = alias[1]
    before, separator, _ = text.partition("&")
    if separator and len(letters(before)) >= 5:
        text = before
    return text


def same_title(a, b, places):
    if not a or not b:
        return False
    core = letters(a)
    if core != letters(b):
        return equivalent(a, b, places)
    return (len(core) >= 3 and core not in places and not COMMON.fullmatch(core) and not COMMON_SOUND.fullmatch(core)
            and re.fullmatch(r"[가-힣]{3,}|[가-힣]+\([a-z]{4,}\)", core) is not None)


def address_matches(text, row):
    """동·도로명을 온전히 견준다. 읍·면에 리까지 있으면 읍·면만으로는 부족하다."""
    lot = re.findall(r"(?<!\S)[가-힣0-9]+[동리읍면](?=\s|$)", row["지번주소"].partition("*")[0])
    roads = re.findall(r"(?<!\S)[가-힣0-9]{2,}[로길](?=\s|$)", row["도로명주소"])
    for place in lot[-1:] + roads:
        if re.search(rf"(?<!\w){place}(?:에서?|이|의|\d+가)?(?!\w)", text):
            return True
    # 숫자가 가려진 도로명은 같은 줄에 읍·면 이름이나 건물명도 있어야 한다.
    road = re.search(r"(?<!\S)([가-힣]{2,})\*+([가-힣]*길)(?=\s|$)", row["도로명주소"])
    if road and re.search(rf"(?<!\w){road[1]}\d+{road[2]}(?!\w)", text):
        extra = [p[:-1] for p in lot if p.endswith(("읍", "면")) and len(p) >= 3]
        extra += re.findall(r"(?<=, )[가-힣]{4,}(?=\s|,|$)", row["도로명주소"])
        return any(re.search(rf"(?<!\w){p}(?!\w)", text) for p in extra)
    return False


ADDRESS_LINE = re.compile(r"^(?:[-*] \**(?:주소|위치)\**[:：]|[-*] [가-힣]+ [가-힣0-9]+[로길] \d|[가-힣0-9]+[시도군구동읍면리길로])")


def located(name, row, item, others):
    """상호가 있는 한 줄 또는 제목·지도 링크 바로 아래의 주소만 쓴다."""
    target = re.compile(r"(?<!\w)" + spaced(name) + r"(?!\w)", re.I)
    other = finder([n for n in others if n != name and n not in name])

    def at(text):
        return (not (other and other.search(text)) and not re.search("아닌|아니|이전|제외", text)
                and address_matches(text, row))

    for response in item["responses"]:
        lines = [s.strip() for s in (response["response_text"] or "").splitlines() if s.strip()]
        for i, line in enumerate(lines):
            if not target.search(line) or other and other.search(line):
                continue
            if at(target.sub(" ", line)):
                return True
            if i + 1 < len(lines) and re.match(r"^(?:#{1,6} |[-*] \[|\d+\.)", line):
                after = lines[i + 1]
                if ADDRESS_LINE.match(after) and at(after):
                    return True
    return False


def unique(name, triage, item, others):
    """다른 지점이나 영업하지 않는 기록까지 견준 뒤 하나뿐인 영업 중 기록만 남긴다."""
    partial = triage.partial
    matches = [r for r in partial.rows.values() if equivalent(name, r["사업장명"], partial.places)]
    exact = bool(matches)
    if not matches and (asked := title(name)):
        matches = [r for r in partial.rows.values() if same_title(asked, title(r["사업장명"]), partial.places)]
    if len(matches) == 1:
        row = matches[0]
        if not (active(row) and same_trade(name, row) and triage.guard(name, branch_compatible)(name, row)):
            return None
        # 같은 상호 뒤에 지점명 등이 붙은 다른 기록이 있으면 위치로 하나를 고르지 않는다.
        heads = tuple(letters(t if exact else title(t)) for t in (name, row["사업장명"]))
        if any(r is not row and letters(r["사업장명"]).startswith(heads) for r in partial.rows.values()):
            return None
        if exact or located(name, row, item, others):
            return row, exact
