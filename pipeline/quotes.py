"""답 본문에서 한 이름의 구역을 정하고, 정해 둔 낱말이 든 문장을 뽑는다.

이름이 글자 그대로 나오는 줄부터, 다른 이름이 나오는 줄이나 제목 줄 전까지 최대 5줄(빈 줄은 세지 않음)을 그 이름의 구역으로 본다.
"""
import re

TERMS = {"24시간": r"24\s*시", "상주": r"상주", "CCTV": r"cctv|씨씨티비", "무인": r"무인", "대형견": r"대형견", "픽업": r"픽업"}
# 제목 줄: #, 굵은 글씨만 있는 줄, 번호 항목, 구분선
HEADING = re.compile(r"^\s*(?:#{1,6}\s|\*\*[^*]+\*\*:?\s*$|(?:\*\*)?\d+[.)]\s|-{3,}\s*$|\*{3,}\s*$)")
SENTENCE = re.compile(r"(?<=[.!?。])\s+")
MAX_LINES = 5
# 휴대전화 번호. 유선·안심번호는 업체가 공개한 번호라 두고, 개인 번호일 수 있는 것만 가린다
MOBILE = re.compile(r"(?<!\d)(?:\+?82[-.()\s]*0?[)\s]*|0)(1[016789])[-.)\s~]*\d{3,4}[-.\s~]*\d{4}(?!\d)")


def hide_mobile(text):
    """별표를 쓰면 화면이 굵은 글씨 표시(**)로 알고 지워서 동그라미로 가린다."""
    return MOBILE.sub(r"0\1-○○○○-○○○○", text)


def spaced(name):
    """네 글자가 넘는 이름은 띄어쓰기가 달라도 찾는다("컴피 포우"와 "컴피포우"). 짧은 이름은 다른 말에 걸리므로 그대로 찾는다."""
    letters = "".join(name.split())
    return r"\s*".join(map(re.escape, letters)) if len(letters) >= 4 else re.escape(name)


def first_other(text, others):
    """다른 이름이 처음 나오는 자리. 없으면 글 길이. others는 finder()가 만든 정규식이거나 None."""
    found = others and others.search(text)
    return found.start() if found else len(text)


def finder(others):
    return re.compile("|".join(map(spaced, others))) if others else None


def blocks(name, text, others):
    """[(문장, 이름과 같은 문장인지)]."""
    others = [o for o in others if o != name]
    letters = "".join(name.split())
    rest = finder([o for o in others if "".join(o.split()) not in letters])
    lines = [line for line in text.split("\n") if line.strip()]
    for at, line in enumerate(lines):
        start = line.find(name)
        if start < 0:
            continue
        # 이름이 다른 긴 이름의 일부면 그 이름의 줄이다
        if any(name in o and o in line for o in others):
            continue
        after = start + len(name)
        end = after + first_other(line[after:], rest)
        spot = 0
        for sentence in SENTENCE.split(line):
            begin = line.find(sentence, spot)
            spot = begin + len(sentence)
            if name in sentence:
                yield sentence.strip(), True
            elif after <= begin < end and spot <= end:
                yield sentence.strip(), False
        if end < len(line):
            continue
        for follow in lines[at + 1:at + MAX_LINES]:
            if HEADING.match(follow) or name in follow or first_other(follow, rest) < len(follow):
                break
            for sentence in SENTENCE.split(follow):
                yield sentence.strip(), False


def pool(name, item, others, words=TERMS):
    out, seen = [], set()
    for response in item["responses"]:
        for text, same in blocks(name, response["response_text"] or "", others):
            terms = [t for t, p in words.items() if re.search(p, text, re.I)]
            if terms and (response["model_id"], text) not in seen:
                seen.add((response["model_id"], text))
                out.append({"service": response["model_id"], "scope": "same_sentence" if same else "block",
                            "terms": terms, "text": hide_mobile(text)})
    return out


def quotes(name, item, others=(), words=TERMS, limit=3):
    """새로운 낱말이 많이 든 문장부터, 같으면 이름과 같은 문장부터 고른다."""
    left, chosen, seen = pool(name, item, others, words), [], set()
    while left and len(chosen) < limit:
        best = max(left, key=lambda q: (len(set(q["terms"]) - seen), q["scope"] == "same_sentence"))
        left.remove(best)
        seen |= set(best["terms"])
        chosen.append(best)
    return chosen
