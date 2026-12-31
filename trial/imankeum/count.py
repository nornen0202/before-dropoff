"""애견미용 답에서 스타일 이름, 길이, 가격을 답 단위로 센다. 규칙은 rules.json, 뜻은 README-rules.md. 호출은 하지 않는다."""
import csv
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from pipeline.answers import week_items

RULES = json.loads((HERE / "rules.json").read_text(encoding="utf-8"))
PREFIX = "services-pets-grooming--"
LENGTH = re.compile(RULES["길이"], re.I)
STYLES = {k: re.compile(v, re.I) for k, v in RULES["스타일"].items()}
ADD = re.compile(RULES["추가 요금 표지"])
NEAR = RULES["붙이는 거리(글자)"]
NUM = r"(?:\d{1,3}(?:,\d{3})+|\d+(?:[.]\d+)?)"
UNIT = r"(?:만\s*\d\s*천|만|천)"
PRICE = re.compile(rf"(?:(?P<a>{NUM})\s*(?P<ua>{UNIT})?\s*원?\s*[~∼〜–-]\s*)?"
                   rf"(?:(?P<b>{NUM})\s*(?P<ub>{UNIT})?\s*원|(?P<c>\d{{1,3}}(?:,\d{{3}})+)(?!\d))")
PHONE = re.compile(r"0\d{1,3}[-. )]{0,2}\d{3,4}[-. ]?\d{4}")


def lines(text):
    for i, raw in enumerate(text.splitlines(), 1):
        if re.match(r"^\s*\[\d+\]\s*[:\[]", raw):
            continue
        clean = re.sub(r"https?://[^\s)]+", "", raw)
        clean = re.sub(r"\[([^\]]+)\]\(\)", r"\1", clean).replace("**", "").strip()
        if clean:
            yield i, clean


def won(num, unit):
    value = float(num.replace(",", ""))
    if unit:
        unit = re.sub(r"\s", "", unit)
        value = value * 1000 if unit == "천" else value * 10000 + (1000 * int(unit[1]) if len(unit) == 3 else 0)
    return round(value)


def to_mm(text):
    value = float(re.match(r"\d+(?:[.]\d+)?", text).group())
    return value * 10 if re.search(r"cm|㎝|센티", text, re.I) else value


def style_spans(text):
    return sorted((m.start(), m.end(), name) for name, rx in STYLES.items() for m in rx.finditer(text))


def nearest(spans, start, end, limit, before_only=False):
    """가장 가까운 스타일 이름들. 같은 자리에 두 이름이 걸리면(전체클리핑) 둘 다 준다."""
    best, names = limit + 1, []
    for a, b, name in spans:
        gap = start - b if b <= start else (a - end if a >= end and not before_only else None)
        if gap is None or gap > limit:
            continue
        if gap < best:
            best, names, side = gap, [name], b <= start
        elif gap == best and (b <= start) == side and name not in names:
            names.append(name)
    return names


def prices(line, header):
    """(스타일들, 낮은 값, 높은 값, 추가 요금인가, 적힌 글). header는 표의 첫 줄 칸들."""
    cells = [c.strip() for c in line.strip("| ").split("|")] if "|" in line else [line]
    for n, cell in enumerate(cells):
        spans = style_spans(cell)
        for m in PRICE.finditer(cell):
            high = won(m["b"], m["ub"]) if m["b"] else won(m["c"], None)
            low = won(m["a"], m["ua"] or (m["ub"] if m["b"] and "," not in m["a"] else None)) if m["a"] else high
            names = nearest(spans, m.start(), m.end(), NEAR["가격"], before_only=True)
            if not names and len(cells) > 1:
                names = list(dict.fromkeys(s[2] for s in style_spans(header[n]))) if n < len(header) else []
                names = names or list(dict.fromkeys(s[2] for s in style_spans(cells[0])))
            extra = bool(ADD.search(cell[max(0, m.start() - 8):m.start()] + cell[m.end():m.end() + 5]))
            yield names, low, high, extra, m.group()


def norm(url):
    url = re.sub(r"[?#].*$", "", re.sub(r"^https?://", "", url.lower())).rstrip("/")
    return re.sub(r"^(?:www|m)\.", "", url)


def groups(rows):
    """[(묶는 값, 인용 주소 집합)]을 같은 값이고 주소가 겹치면 한 묶음으로 잇는다. 묶음 번호 목록을 준다."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i, (key, urls) in enumerate(rows):
        for j in range(i):
            if rows[j][0] == key and rows[j][1] & urls:
                parent[find(i)] = find(j)
    return [find(i) for i in range(len(rows))]


def scan(items):
    """items: [(주, slug, 결과)]. 답 목록을 준다."""
    found = []
    for week, slug, item in items:
        for r in item["responses"]:
            if r.get("status", "ok") != "ok" or not (r["response_text"] or "").strip():
                continue
            a = {"week": week, "region": slug[len(PREFIX):], "model": r["model_id"], "styles": set(), "old": set(),
                 "lengths": [], "prices": [], "cuts": Counter(), "urls": {norm(c["url"]) for c in r["citations"] if c.get("url")}}
            header, in_table = [], False
            for i, line in lines(r["response_text"]):
                if "|" in line:
                    if not in_table:
                        header, in_table = [c.strip() for c in line.strip("| ").split("|")], True
                else:
                    in_table, header = False, []
                spans = style_spans(line)
                a["styles"].update(s[2] for s in spans)
                a["cuts"].update(re.findall(r"[가-힣]+컷", line))
                a["old"].update(k for k in ("제안서의 가위", "제안서의 스타일") if re.search(RULES[k], line, re.I))
                for m in LENGTH.finditer(line):
                    a["lengths"].append({"line": i, "text": m.group(), "mm": to_mm(m.group()), "full": line,
                                         "near": nearest(spans, m.start(), m.end(), NEAR["길이"])})
                a["prices"] += [dict(zip(("styles", "low", "high", "extra", "text"), p), line=i) for p in prices(line, header)]
            found.append(a)
    return found


def main(root, out):
    items, missing = [], {}
    slugs = sorted(s for s in week_items(root, RULES["주"][-1]) if s.startswith(PREFIX))
    for week in RULES["주"]:
        have = week_items(root, week)
        items += [(week, s, have[s]) for s in slugs if s in have]
        missing[week] = [s[len(PREFIX):] for s in slugs if s not in have]
    answers = scan(items)
    readings = {}
    file = HERE / "readings.tsv"
    if file.exists():
        for row in csv.DictReader(file.open(encoding="utf-8"), delimiter="\t"):
            readings[row["주"], row["지역"], row["서비스"], int(row["줄"]), row["길이"]] = row["판독"]
    rows = []
    for a in answers:
        for h in a["lengths"]:
            key = (a["week"], a["region"], a["model"], h["line"], h["text"])
            h["read"] = readings.get(key, "아직 읽지 않음")
            rows.append((a, h))
    for (a, h), g in zip(rows, groups([((a["region"], h["mm"]), a["urls"]) for a, h in rows])):
        h["group"] = g
    result = {"없는 지역": missing, "주별": {}}
    for week in RULES["주"] + ["합계"]:
        s = [a for a in answers if week in (a["week"], "합계")]
        styled = [a for a in s if a["styles"]]
        kept = lambda a: any(h["read"] == "남기는 길이" for h in a["lengths"])
        near = lambda a: any(h["near"] for h in a["lengths"])
        result["주별"][week] = {
            "지역": len({a["region"] for a in s}), "답": len(s),
            "스타일 이름이 있는 답": len(styled),
            "길이가 있는 답(읽기 전)": sum(bool(a["lengths"]) for a in s),
            "길이가 있는 답(남기는 길이로 읽음)": sum(map(kept, s)),
            "핵심1 스타일 이름과 길이가 함께 있는 답(읽기 전)": sum(bool(a["lengths"]) for a in styled),
            "핵심1 스타일 이름과 남기는 길이가 함께 있는 답": sum(map(kept, styled)),
            "핵심2 길이가 스타일 이름에 붙은 답": sum(map(near, styled)),
            "핵심2 남기는 길이가 스타일 이름에 붙은 답": sum(any(h["near"] and h["read"] == "남기는 길이" for h in a["lengths"]) for a in styled),
            "제안 단계 정규식 가위": sum("제안서의 가위" in a["old"] for a in s),
            "제안 단계 정규식 스타일": sum("제안서의 스타일" in a["old"] for a in s),
            "스타일별 답": {k: sum(k in a["styles"] for a in s) for k in STYLES}}
    result["길이 묶음(같은 지역·같은 길이·같은 인용)"] = len({h["group"] for _, h in rows})
    by_style = {}
    for name in STYLES:
        lens = [(a, h) for a, h in rows if name in h["near"]]
        ps = [(a, p) for a in answers for p in a["prices"] if name in p["styles"]]
        base = [(a, p) for a, p in ps if not p["extra"]]
        g = groups([((a["region"], p["low"], p["high"]), a["urls"]) for a, p in base])
        first = {}
        for (a, p), n in zip(base, g):
            first.setdefault(n, p)
        lows = sorted(p["low"] for p in first.values())
        by_style[name] = {
            "답": sum(name in a["styles"] for a in answers),
            "붙은 길이(적힌 글: 답 수)": dict(sorted(Counter(t for t, _ in {(h["text"], id(a)) for a, h in lens}).items())),
            "가격이 붙은 답": len({id(a) for a, _ in base}), "가격 묶음": len(first),
            "낮은 값의 최소·중앙·최대": [lows[0], statistics.median(lows), lows[-1]] if lows else None,
            "추가 요금 줄": len(ps) - len(base)}
    result["스타일별"] = by_style
    cuts = Counter()
    for a in answers:
        cuts.update(set(a["cuts"]))
    result["'컷'으로 끝나는 말(답 수, 3편 이상, 참고)"] = {k: v for k, v in sorted(cuts.items(), key=lambda x: (-x[1], x[0])) if v >= 3}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (out / "lengths.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["주", "지역", "서비스", "줄", "길이", "붙은 스타일", "판독", "출처 묶음"])
        for a, h in rows:
            w.writerow([a["week"], a["region"], a["model"], h["line"], h["text"], ",".join(h["near"]), h["read"], h["group"]])
    return result, rows


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    result, rows = main(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GENRANK_DATA_ROOT", "data/raw"),
                        sys.argv[2] if len(sys.argv) > 2 else HERE / "counts")
    print(json.dumps(result["주별"], ensure_ascii=False, indent=1))
    if "--lines" in sys.argv:
        for a, h in rows:
            print("\t".join([a["week"], a["region"], a["model"], str(h["line"]), h["text"], ",".join(h["near"]),
                             PHONE.sub("(번호)", h["full"])]))
