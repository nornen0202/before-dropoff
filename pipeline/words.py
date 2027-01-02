"""애견미용 답에서 센 스타일 이름과 길이를 화면이 읽는 파일로 만든다. 호출은 하지 않는다.

    python -m pipeline.words --data-root <data/raw> [--out data/derived/grooming-words.json]

세는 규칙은 trial/imankeum/의 rules.json과 count.py(자료를 받기 전에 고정), 길이마다 읽은 뜻은 readings.tsv다. 여기서는 바꾸지 않는다.
화면에 옮길 말은 word_quotes.tsv에 있고, 원문에 그대로 있는지 만들 때마다 견준다.
"""
import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRIAL = HERE.parent / "trial" / "imankeum"
sys.path.insert(0, str(TRIAL))
import count  # noqa: E402

KEPT = "남기는 길이"
# 첫 화면에서 고르는 이름: 주소에 쓰는 말, 화면 이름, 세는 규칙의 이름, 함께 센 다른 말
CHOICES = [("sporting", "스포팅", "스포팅", ""), ("clipping", "클리핑", "클리핑", ""), ("shave", "전체 밀기", "빡빡이·전체 밀기", "빡빡이"),
           ("bear", "곰돌이컷", "곰돌이컷·테디베어컷", "테디베어컷"), ("scissor", "가위컷", "가위컷", "")]
# 거리 규칙이 스타일 이름에 붙였지만 읽어 보니 그 스타일의 길이가 아닌 것. (주, 지역, 줄, 길이): (옮긴 말, 뺀 까닭)
NOT_ITS_LENGTH = {
    ("2026-12-20", "gangneung", 19, "5mm"): ("기계 미용은 5mm 기본, 짧은 클리핑·올빡은 지양", "5mm는 기계 미용의 기본 길이이고, 클리핑은 피한다고 적은 말이에요"),
    ("2026-12-20", "gangneung", 39, "5mm"): ("5mm 기본, 올빡 지양", "5mm는 기본 길이이고, 올빡(전체 밀기)은 피한다고 적은 말이에요"),
}

# 거리 규칙은 가장 가까운 이름 하나에만 붙이지만, 읽어 보니 그 이름의 길이이기도 한 것. (주, 지역, 줄, 길이): (스타일, 옮긴 말, 더한 까닭)
ALSO_ITS_LENGTH = {
    ("2026-12-27", "gg-gimpo", 21, "6mm"): ("곰돌이컷·테디베어컷", "6mm 스포팅·테디베어컷 사례", "6mm가 스포팅과 테디베어컷을 나란히 꾸미는 말이에요"),
}
# 남긴 길이가 아니라 값이 더 붙는 경계. 고정한 규칙과 판독의 수에는 그대로 두고, 길이마다 센 수에서만 따로 센다. (주, 지역, 줄, 길이): (옮긴 말, 까닭)
LIMIT = {
    ("2026-12-06", "gg-siheung", 33, "3mm"): ("스포팅 기장 추가(3mm 초과 등)", "남긴 길이가 아니라, 3mm보다 길게 남기면 값이 더 붙는다는 뜻으로 읽었어요"),
}
PARTS = {"몸통": "body", "다리": "legs", "얼굴": "head", "꼬리": "tail"}


def table(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def build(items, readings, quotes, removed=None, added=None, limit=None):
    """items: count.scan이 읽는 [(주, slug, 결과)]."""
    removed = NOT_ITS_LENGTH if removed is None else removed
    added = ALSO_ITS_LENGTH if added is None else added
    limit = LIMIT if limit is None else limit
    answers = count.scan(items)
    source = {(week, slug[len(count.PREFIX):]): item for week, slug, item in items}
    read = {(r["주"], r["지역"], r["서비스"], int(r["줄"]), r["길이"]): r["판독"] for r in readings}
    unread = [f"{a['week']} {a['region']} {a['model']} {h['line']} {h['text']}" for a in answers for h in a["lengths"] if (a["week"], a["region"], a["model"], h["line"], h["text"]) not in read]
    if unread:
        raise ValueError("무엇의 길이인지 readings.tsv에 적지 않은 줄: " + "; ".join(unread))
    lengths = [(a, h, read[a["week"], a["region"], a["model"], h["line"], h["text"]]) for a in answers for h in a["lengths"]]
    kept = [(a, h) for a, h, r in lengths if r == KEPT]
    spot_of = lambda a, h: (a["week"], a["region"], h["line"], h["text"])
    off = lambda a, h: spot_of(a, h) in removed
    more = lambda a, h, rule: added.get(spot_of(a, h), ("",))[0] == rule
    styles = []
    for key, name, rule, also in CHOICES:
        near = [(a, h) for a, h in kept if rule in h["near"]]
        styles.append({"key": key, "name": name, "rule": rule, "also": also, "answers": sum(rule in a["styles"] for a in answers),
                       "by_rule": len({id(a) for a, _ in near}), "with_length": len({id(a) for a, h in kept if (rule in h["near"] and not off(a, h)) or more(a, h, rule)})})
    def listed(spots):
        out = []
        for spot, (*rule, said, why) in spots.items():
            h = next((h for a, h in kept if spot_of(a, h) == spot), None)
            if h is None:
                raise ValueError(f"센 주에 없는 줄: {spot}. 지난 주의 줄이면 words.py의 바로잡은 목록에서 뺀다")
            if said not in h["full"] or (rule and rule[0] in h["near"]):
                raise ValueError(f"원문에 없거나 이미 붙은 말: {said}")
            week, region, _, text = spot
            out.append({"week": week, "region": region, "length": text, "near": rule or h["near"], "text": said, "why": why})
        return out
    # 길이마다: 그 길이를 적은 답 수와, 경계로만 적은 답 수
    by_mm = {}
    for a, h in kept:
        by_mm.setdefault(h["mm"], ([], []))[spot_of(a, h) in limit].append(id(a))
    lengths_said = [{"mm": mm, "answers": len(set(said)), "over": len(set(over))} for mm, (said, over) in sorted(by_mm.items())]
    said = []
    for q in quotes:
        weeks, near, over, of = [], [], False, set()
        for spot in q["주:줄"].split(","):
            week, line = spot.split(":")
            a, h = next(((a, h) for a, h in kept if (a["week"], a["region"], a["model"], h["line"], h["text"]) == (week, q["지역"], q["서비스"], int(line), q["길이"])), (None, None))
            if h is None:
                raise ValueError(f"센 주에 없는 줄: {week} {q['지역']} {line}. 지난 주의 줄이면 word_quotes.tsv에서 뺀다")
            if q["옮긴 말"] not in h["full"] or q["길이"] not in q["옮긴 말"]:
                raise ValueError(f"원문에 없는 말: {q['옮긴 말']}")
            weeks.append(week)
            near += [] if off(a, h) else h["near"]
            over = over or spot_of(a, h) in limit
            of |= {key for key, _, rule, _ in CHOICES if (rule in h["near"] and not off(a, h)) or more(a, h, rule)}
        # 누르면 고를 이름: 규칙이 이 길이에 붙인 이름 가운데 옮긴 말에 그대로 적힌 것. 없으면 이름을 바꾸지 않는다
        style = next((key for key, name, rule, _ in CHOICES if rule in near and name in q["옮긴 말"]), "")
        said.append({"word": q["말"], "region": q["지역"], "question": count.PREFIX + q["지역"], "service": q["서비스"], "weeks": weeks,
                     "mm": count.to_mm(q["길이"]), "text": q["옮긴 말"], "note": q["덧붙인 말"],
                     "style": style, "of": [key for key, *_ in CHOICES if key in of], "over": over, "parts": [PARTS[p] for p in q["부위"].split(",")]})
    # 이름마다 모은 문장의 답 수가 센 수와 같아야 한다. 길이를 적은 답을 빠뜨리거나 다른 이름에 붙이면 멈춘다
    for s in styles:
        if quotes and sum(len(q["weeks"]) for q in said if s["key"] in q["of"]) != s["with_length"]:
            raise ValueError(f"{s['name']}의 길이를 적은 답 {s['with_length']}편과 옮긴 말이 맞지 않음")
    regions = []
    for slug in sorted({a["region"] for a in answers}):
        mine = [a for a in answers if a["region"] == slug]
        tally = Counter(s for a in mine for s in a["styles"])
        last = max(a["week"] for a in mine)
        regions.append({"slug": slug, "question": {k: source[last, slug]["question"][k] for k in ("slug", "text")}, "answers": len(mine),
                        "named": sum(bool(a["styles"]) for a in mine),
                        "part_lengths": sorted({h["text"] for a, h, r in lengths if a["region"] == slug and r.startswith("부위 길이")}),
                        "part_length_answers": len({id(a) for a, _, r in lengths if a["region"] == slug and r.startswith("부위 길이")}), "styles": [{"name": n, "answers": c} for n, c in sorted(tally.items(), key=lambda x: (-x[1], x[0]))]})
    named = [a for a in answers if a["styles"]]
    return {"schema": 1, "weeks": sorted({a["week"] for a in answers}), "answers": len(answers), "named": len(named),
            "by_rule": sum(bool(a["lengths"]) for a in named), "with_length": len({id(a) for a, _ in kept if a["styles"]}), "length_answers": len({id(a) for a, _ in kept}),
            "part_lengths": len({id(a) for a, _, r in lengths if r.startswith("부위 길이")}),
            "lengths": lengths_said, "styles": styles, "removed": listed(removed), "added": listed(added), "limits": listed(limit), "quotes": said, "regions": regions}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-root", default=os.environ.get("GENRANK_DATA_ROOT", "data/raw"))
    ap.add_argument("--out", type=Path, default=HERE.parent / "data/derived/grooming-words.json")
    args = ap.parse_args()
    items = []
    for week in count.RULES["주"]:
        have = count.week_items(args.data_root, week)
        items += [(week, s, have[s]) for s in sorted(have) if s.startswith(count.PREFIX)]
    result = build(items, table(TRIAL / "readings.tsv"), table(HERE / "word_quotes.tsv"))
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"답 {result['answers']}편, 스타일 이름 {result['named']}편, 남기는 길이 {result['with_length']}편, 옮긴 말 {len(result['quotes'])}개, 지역 {len(result['regions'])}곳")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
