"""상호 없이 사람을 부르는 이름만 있어 적지 않기로 한 것(withheld.tsv). 이름은 빼고 수만 남긴다.

목록에는 이름을 적지 않고 GenRank의 이름 ID만 적는다. 이름을 해시로 적으면 흔한 이름을 하나씩 넣어 되찾을 수 있어서다.
세는 일은 모두 이름이 있을 때와 같게 끝낸 뒤에 뺀다. 그래서 counts에는 들어 있고 names[]에는 없다.
"""
import csv
import json
from pathlib import Path

from . import places
from .totals import plain, sido

FILE = Path(__file__).with_name("withheld.tsv")
FIELDS = ["kind", "region", "id", "reason", "date"]


def load(path=FILE):
    """{(업종, 이름 ID)}. region은 처음 본 지역이고 적용 범위가 아니다. 형식이 틀리면 멈춘다."""
    with Path(path).open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"{path}: 열은 {FIELDS}이어야 합니다.")
        out = set()
        for row in reader:
            key = row["kind"], row["id"]
            if not all(row.values()) or key in out:
                raise ValueError(f"{path}: 고칠 줄이 있습니다: {row['kind']} {row['region']} {row['id']}")
            out.add(key)
    return out


def strip(built, ids):
    """지역마다 그 이름들을 빼고 withheld에 수를 적는다. (여러 지역에 나온 이름은 한 번만 센 전체 수, 이번에 나오지 않은 ID들).

    등록 기록에 이어진 이름은 상호이므로 빼지 않고 멈춘다. 뺀 이름이 인용문 같은 다른 자리에 남아도 멈춘다.
    """
    once, seen, gone = set(), set(), set()
    for slug, data in built.items():
        hidden = [n for n in data["names"] if n["id"] in ids]
        for n in hidden:
            if places.kind_of(n):
                raise ValueError(f"{slug} {n['id']}: 등록 기록에 이어진 이름은 뺄 수 없습니다.")
            once.add((plain(n["name"]), sido(data)))
            seen.add(n["id"])
            gone.add(n["name"])
        data["names"] = [n for n in data["names"] if n["id"] not in ids]
        data["withheld"] = len(hidden)
    for slug, data in built.items():
        if any(name in json.dumps(data, ensure_ascii=False) for name in gone):
            raise ValueError(f"{slug}: 뺀 이름이 다른 자리에 남아 있습니다.")
    return len(once), sorted(ids - seen)
