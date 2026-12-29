"""폐업·말소·휴업으로 나온 곳마다, 같은 업종에서 영업 중이고 상호가 겹치는 기록을 보여 준다(호출 0건). 잇지는 않고 하나씩 대조할 목록만 만든다.

python -m pipeline.check_closed    # PYTHONPATH=scripts, data/derived를 다시 만든 뒤에. 다른 폴더를 보려면 경로를 붙인다
같은 길: 도로 이름과 동이 모두 같다. 이름을 바꾸거나 다시 등록해 영업 중일 수 있으니 답과 견줘 overrides.tsv에 적는다.
이름만: 상호가 겹치지만 다른 길이다. 대부분 다른 곳이다.
"""
import json
import re
import sys
from pathlib import Path

from genrank_collect import DEFAULT_ROOT

from . import sources
from .build_pets import KINDS
from .names import active, address, compact, keys, parse

DATA = Path(__file__).parents[1] / "data" / "derived"


def shop_names(name):
    """견줄 상호들. 괄호 안에 옛 이름을 적은 등록이 있어 그 말도 본다."""
    inside = {compact(t) for t in re.findall(r"\(([^)]*)\)", name.lower()) if not re.search("애견|미용|호텔|dog", t)}
    return {k for forms, core in parse(name, ())[0] for k in keys(forms, core) if k} | {t for t in inside if len(t) >= 3}


def overlaps(a, b):
    return bool(a & b) or any(len(x) >= 3 and len(y) >= 3 and (x in y or y in x) for x in a for y in b)


def road(text):
    """(도로명, 동). 번지는 가려져 있다."""
    return text.split("(")[0].split(",")[0].strip(), re.findall(r"\(([가-힣0-9*]+)", text)


def suspects(data, rows):
    """(가까움, 곳, 영업 중인 기록)들. rows: 그 업종의 등록 기록."""
    near = tuple(data["region"]["address_prefixes"])
    pool = [r for r in rows if active(r) and address(r).startswith(near)]
    for place in data["places"]:
        if place["class"] != "registered_not_open":
            continue
        mine = shop_names(place["name"]) | shop_names(place["record"]["name"])
        for row in pool:
            if overlaps(mine, shop_names(row["사업장명"])):
                yield "같은 길" if road(address(row)) == road(place["record"]["address"]) else "이름만", place, row


def main(folder=DATA):
    seen = 0
    for kind, setup in KINDS.items():
        rows, _ = sources.load(setup.base, DEFAULT_ROOT)
        for file in sorted((Path(folder) / f"pets-{kind}").glob("*.json")):
            if file.name == "index.json":
                continue
            data = json.loads(file.read_text(encoding="utf-8"))
            seen += sum(p["class"] == "registered_not_open" for p in data["places"])
            for how, place, row in suspects(data, rows):
                r = place["record"]
                print("\t".join((how, kind, data["region"]["slug"], place["name"], f"{r['name']} {r['status']} {r['closed_on'] or ''} {r['address']}",
                                 f"{row['사업장명'].strip()} {row['인허가일자'][:10]} {address(row)}", row["관리번호"])))
    print(f"폐업·말소·휴업으로 나온 곳 {seen}곳을 봤다.")


if __name__ == "__main__":
    main(*sys.argv[1:])
