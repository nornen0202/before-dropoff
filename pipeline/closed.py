"""폐업·말소로 나온 이름 가운데 Claude가 위치를 하나씩 견줘 같은 곳으로 본 것(closed_checked.tsv).

업종, 지역, AI가 부른 이름, 이어진 관리번호가 모두 같을 때만 견준 것으로 친다. 하나라도 다르거나 표에 없으면 "none"이다.
그래서 주간 자료가 바뀌어 새 이름이나 새 기록이 들어오면, 다시 대조할 때까지 견주지 못한 것으로 나온다.
업종 말을 떼어야 같은 폐업·말소·휴업 기록은 이 표에 있을 때만 화면에 나온다(build_pets.sure_of_closed). "정하지 못함"의 폐업 후보도 같다.
"""
import csv
from pathlib import Path

FILE = Path(__file__).with_name("closed_checked.tsv")
FIELDS = ["kind", "region", "name", "record", "basis", "reason", "source", "date"]
BASES = ("answer", "name")   # 견준 근거: AI 답에 적힌 위치, 이름에 든 동네나 지점
NONE = "none"


def load(path=FILE):
    """{(업종, 지역, 이름, 관리번호): 근거}. 형식이 틀리면 멈춘다."""
    with Path(path).open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"{path}: 열은 {FIELDS}이어야 합니다.")
        out = {}
        for row in reader:
            key = tuple(row[k] for k in FIELDS[:4])
            if not all(row.values()) or row["basis"] not in BASES or key in out:
                raise ValueError(f"{path}: 고칠 줄이 있습니다: {' '.join(key)}")
            out[key] = row["basis"]
    return out


def check(checks, kind, slug, name, decision):
    """영업 중이 아닌 자기 업종 기록에 이어진 이름의 근거. 견준 적이 없으면 "none"."""
    return checks.get((kind, slug, name, decision[-1]["관리번호"]), NONE)


def join(values):
    """여러 이름을 한 곳으로 묶었을 때. 하나라도 견주지 못했으면 견주지 못한 것이다."""
    values = list(values)
    return NONE if NONE in values or not values else min(values, key=BASES.index)
