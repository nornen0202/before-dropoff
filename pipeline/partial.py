"""④단계 부분 일치. ①~③단계(names.py)에서 못 이은 이름만 본다.

1. AI가 부른 이름에서 지역어·업종어·지점어를 뗀 핵심이 한글 2음절 이상이거나 영문 3자 이상일 때만 본다.
2. 앞방향: 핵심이 등록 별칭의 앞부분과 같거나, 별칭의 낱말(이어진 낱말 묶음)과 같다.
   뒷방향: 등록 이름의 핵심이 AI 이름의 낱말(이어진 낱말 묶음)과 같다. 등록 핵심에도 1의 길이 조건을 쓴다.
3. AI 이름에 든 지점·지역 이름은 등록 이름이나 주소에 모두 나와야 한다.
4. 후보가 서로 다른 곳 둘 이상이면 모호하다. 좌표가 둘 다 있으면 30m 안일 때, 없으면 같은 읍·면·동(리)에서 핵심이 같을 때 한 곳으로 본다.
   두 글자가 다른 말의 앞부분으로만 겹치거나(제이와 제이앤독) 등록 이름의 두 글자가 AI 이름에 섞여 있으면 지점까지 같을 때만 잇고, 아니면 후보로 보이기만 한다. 업종이나 시설을 말하는 흔한 말(COMMON)만 겹치면 후보로도 두지 않는다.
5. 겹친 말이 지점 이름이나 몇 호점뿐이면 후보로 두지 않는다. 어느 한쪽에서라도 지점 이름이면 그렇다.
별칭: 전체, 괄호 밖, 괄호 안, 법인 표기를 뗀 것, 각각의 핵심. 낱말끼리 견줄 때는 낱말 끝의 업종어·지역어를 뗀 모양도 같이 본다.
"""
import math
import re
import unicodedata

from . import geo
from .names import ANIMAL, KIND, LOOSE, SAME_SPOT_M, CORPORATE, GENERIC_TOKEN, KIND_SUFFIX, LOOSE_SUFFIX, NOT_BRANCH, address, branch, branch_compatible, branch_relation, same_trade, compact, place, strip_tail

# 이 말만 겹치면 같은 상호라는 근거가 아니다: 부평애견사와 산곡 애견사랑
COMMON = re.compile(rf"(?:{ANIMAL}|{KIND}|{LOOSE}|테마파크|테마|파크|하우스|타운|월드|랜드|마을|나라|세상|이야기|사|the)+")
BRANCH = re.compile(r"(?:본점|직영점|지점|점)$")
ORDINAL = re.compile(r"\d+호점?")
LODGE_TYPE = r"관광호텔|비즈니스호텔|호텔|모텔|펜션|풀빌라|레지던스|게스트하우스|호스텔|리조트|콘도|여관|민박"


def pet_tail(text):
    while True:
        shorter = strip_tail(KIND_SUFFIX, strip_tail(LOOSE_SUFFIX, text))
        if shorter == text:
            return text
        text = shorter


def lodge_tail(text):
    text = strip_tail(re.compile(rf"(?:{LODGE_TYPE})$"), text)
    return re.sub(rf"^(?:{LODGE_TYPE})(?=..)", "", text)


# 업종어 사전: (낱말 전체가 업종어인지, 끝의 업종어 떼기)
PET = GENERIC_TOKEN, pet_tail
LODGE = re.compile(rf"^(?:{LODGE_TYPE})*$"), lodge_tail


def long_enough(text):
    return len(re.findall(r"[가-힣]", text)) >= 2 or len(re.findall(r"[a-z]", text)) >= 3


# 등록 이름에 이 말만 더 붙은 것은 같은 상호로 본다: The 돌봄, pet salon 몽끌, 준독 트레이닝센터
ADDED = re.compile(r"^the|pet|salon|grooming|hotel|트레이닝")


def distinct(text):
    """그 말이 겹친 것만으로 이을 만큼 긴지: 한글·숫자 3자나 영문 5자 이상. 제이, 캐슬, 폼나 같은 두 글자는 다른 상호의 앞부분에도 흔하다."""
    return len(re.findall(r"[가-힣0-9]", text)) >= 3 or len(re.findall(r"[a-z]", text)) >= 5


def tokens_of(text):
    return [t for t in (compact(w) for w in re.split(r"[\s/;,|:()\[\]]+", text)) if t]


def variants(name):
    """[낱말 목록]: 전체, 괄호 밖, 괄호 안들."""
    text = unicodedata.normalize("NFKC", name).lower()
    outside = re.sub(r"\([^)]*\)?", " ", text)
    return tokens_of(text), tokens_of(outside), [tokens_of(t) for t in re.findall(r"\(([^)]*)\)", text)]


def whole(name):
    """법인 표기와 괄호를 뺀 이름 전체. 업종어와 지역어는 떼지 않는다."""
    return "".join(variants(CORPORATE.sub(" ", unicodedata.normalize("NFKC", name)))[1])


def runs(tokens):
    return ["".join(tokens[i:j]) for i in range(len(tokens)) for j in range(i + 1, len(tokens) + 1)]


class Partial:
    """한 지역의 행들에 대한 ④단계. rows: {식별자: 행}, places: 지역어 목록, kinds: PET 또는 LODGE."""

    def __init__(self, rows, places, kinds=PET):
        self.rows, self.places = rows, set(places)
        self.longest = max(map(len, self.places), default=0)
        self.generic, self.tail = kinds
        self.entries = {i: self.entry(r["사업장명"]) for i, r in rows.items()}

    def cut_place(self, text):
        """(앞이나 뒤에서 가장 긴 지역어 하나를 뗀 것, 그 지역어) 또는 None."""
        for size in range(min(self.longest, len(text)), 1, -1):
            if text[:size] in self.places:
                return text[size:], text[:size]
            if text[-size:] in self.places:
                return text[:-size], text[-size:]
        return None

    def trim(self, text):
        """(앞뒤의 업종어·지역어·지점어를 뗀 것, 뗀 지역어들). 다 떼어지면 빈 문자열."""
        hints = []
        while text:
            if self.generic.match(text):
                return "", hints
            before, text = text, self.tail(text)
            branch = BRANCH.sub("", text)
            if branch != text and any(branch.endswith(p) for p in self.places):
                text = branch
            cut = self.cut_place(text)
            if cut:
                text = cut[0]
                hints.append(cut[1])
            if text == before:
                break
        return text, hints

    def core(self, tokens):
        """(핵심, 지점·지역 이름들)."""
        tokens, hints = list(tokens), []

        def drop(at):
            token = tokens[at]
            if self.generic.match(token):
                return True
            if at == -1 and len(tokens) > 1 and token.endswith("점"):
                hints.append(BRANCH.sub("", token))
                return True
            if token in self.places:
                hints.append(token)
                return True
            return False

        while tokens and drop(0):
            tokens.pop(0)
        while tokens and drop(-1):
            tokens.pop()
        text, more = self.trim("".join(tokens))
        return text, [h for h in hints + more if h]

    def only_places(self, name):
        """업종어를 떼면 지역어만 남는 이름인지: 그루밍 제주, 배방애견."""
        core, hints = self.core(variants(name)[1])
        return not core and any(h in self.places for h in hints)

    def branch_words(self, name):
        """지점 이름과 몇 호점으로만 쓰인 말들. "(2호점)", "문덕점"과 거기서 지역어·지점어를 뗀 모양이다. 상호에도 있는 말은 뺀다."""
        text = CORPORATE.sub(" ", unicodedata.normalize("NFKC", name))
        _, outside, inside = variants(text)
        ends = [t for tokens in (outside[1:], *inside) for t in tokens
                if t.endswith("점") and not NOT_BRANCH.search(t) and len(BRANCH.sub("", t)) != 1]   # "독점"은 "독"의 지점이 아니다
        found = {w for t in ends for w in (t, BRANCH.sub("", t))} | branch(text)[0]
        found |= {self.trim(w)[0] for w in found}
        return found - {"", self.core([t for i, t in enumerate(outside) if not i or t not in ends])[0]}

    def words(self, tokens):
        found = runs(tokens)
        return {w for t in found for w in (t, self.trim(t)[0]) if w}

    def entry(self, name):
        """(앞부분을 볼 별칭들, 낱말들, 핵심들)."""
        heads, words, cores = set(), set(), set()
        text = unicodedata.normalize("NFKC", name)
        for form in {text, CORPORATE.sub(" ", text)}:
            whole, outside, inside = variants(form)
            for tokens in (whole, outside, *inside):
                core = self.core(tokens)[0]
                heads |= {"".join(tokens), core}
                words |= self.words(tokens)
                cores.add(core)
        only_branch = self.branch_words(name) | {w for w in heads | words | cores if ORDINAL.fullmatch(w)}
        return heads - only_branch - {""}, words - only_branch, {c for c in cores - only_branch if long_enough(c)}

    def query(self, name):
        """(핵심, 이름의 낱말들, 지점·지역 이름들). 괄호 밖에 핵심이 없으면 괄호 안을 본다."""
        _, outside, inside = variants(name)
        core, hints = self.core(outside)
        words = self.words(outside)
        for tokens in inside:
            inner, more = self.core(tokens)
            hints += more + [t for t in tokens if t not in more and re.fullmatch(r"[가-힣]{2,}[동읍면구점]", t)]
            words |= self.words(tokens)
            core = core or inner
        return core, words, hints

    def pieces(self, hint):
        """지점 이름을 아는 지역어로 나눈다: 수원영통 → 수원, 영통."""
        hint = BRANCH.sub("", re.sub(r"역$", "", hint) if len(hint) > 2 else hint)
        out = []
        while len(hint) >= 2:
            size = next((s for s in range(min(self.longest, len(hint)), 1, -1) if hint[:s] in self.places), len(hint))
            out.append(hint[:size])
            hint = hint[size:]
        return [re.sub(r"[시군구읍면동역]$", "", p) if len(p) > 2 else p for p in out]

    def find(self, name, fits=branch_compatible):
        """후보 식별자 목록."""
        return sorted(self.search(name, fits))

    def search(self, name, fits=branch_compatible):
        """{후보 식별자: 이을 만큼 분명한지}. 분명하지 않은 후보는 보여 주기만 하고 잇지 않는다.

        AI가 부른 핵심이 등록 이름의 온전한 낱말이거나, 겹친 말이 충분히 길거나(distinct), 지점까지 같으면 분명하다.
        """
        core, words, hints = self.query(name)
        only_branch = self.branch_words(name)
        if not long_enough(core) or core in only_branch or ORDINAL.fullmatch(core):
            return {}
        words -= only_branch
        need = {p for h in hints for p in self.pieces(h)}
        out = {}
        for ident, (heads, entry_words, cores) in self.entries.items():
            shared = {w for w in cores & words | ({core} if core in entry_words or any(h.startswith(core) for h in heads) else set())
                      if not COMMON.fullmatch(w)}
            if shared:
                row = self.rows[ident]
                where = compact((row["사업장명"] + address(row) + row["지번주소"]).lower())
                if all(p in where for p in need) and fits(name, row) and same_trade(name, row):
                    out[ident] = core in entry_words or ADDED.sub("", core) in cores or any(distinct(w) for w in shared) or branch_relation(name, row) == "same"
        return out

    def same_spot(self, a, b):
        p, q = geo.point(self.rows[a]), geo.point(self.rows[b])
        if p and q and (math.dist(p, q) <= SAME_SPOT_M or self.generic is GENERIC_TOKEN):
            return math.dist(p, q) <= SAME_SPOT_M   # 숙소는 같은 동의 같은 상호를 한 곳으로 본다(기록이 아니라 숙소라는 것만 쓴다)
        return place(self.rows[a]) == place(self.rows[b]) and bool(self.entries[a][2] & self.entries[b][2])

    def spots(self, idents):
        """서로 다른 곳의 수."""
        groups = []
        for i in idents:
            near = [g for g in groups if any(self.same_spot(i, j) for j in g)]
            groups = [g for g in groups if g not in near] + [[i, *(j for g in near for j in g)]]
        return len(groups)
