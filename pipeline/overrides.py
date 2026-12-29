"""Claude가 AI 답과 등록 기록을 하나씩 대조해 고친 이음(overrides.tsv)을 규칙의 결과 위에 덮는다. 규칙 자체는 바꾸지 않는다.

고침은 (업종, 정규화한 이름, 잘못 이어진 등록 기록)의 짝마다 하나이고 모든 지역 질문에 적용한다. 그 짝이 틀렸다는 판정은
어느 질문에서 나와도 같기 때문이다. 같은 이름이 다른 기록에 이어지는 것은 막지 않는다.
규칙이 아무 기록도 찾지 못했거나 후보가 여럿이라 정하지 못한 이름은 wrong을 비우고 link로 잇는다. 이때는 짝이 없으므로 region에 적은 지역에서만 적용한다.

doubt: 이은 기록이 맞는지 정할 수 없어 "정하지 못함"으로 두고, record에 적은 관리번호들(`;`로 나눔)을 후보로 보여 준다.
       후보가 하나뿐이고 이름이 같으면 AI 답의 동네가 등록 기록의 동네와 다른 것이다. 화면이 그렇게 말하므로 다른 까닭에는 쓰지 않는다.
       후보가 하나뿐이고 이름이 다르면 화면은 이름이 일부만 맞는 기록이라고만 말한다.
cut: 이은 기록을 끊고 "같은 이름을 찾지 못함"으로 둔다. 다음 후보를 새로 찾지 않는다.
unlink: 사람 숙소라는 분류는 두고, 이어진 숙박 기록(지점)만 뗀다.
link: 적어 둔 관리번호의 기록에 잇는다. 분류는 그 기록이 있는 자료로 정한다. 규칙이 이은 폐업 기록이 맞다고 대조해 확인한 것은
      wrong과 record에 같은 관리번호를 적는다. 그러면 지점이 분명하지 않아 정하지 못한 이름이 폐업·말소로 돌아간다.
"""
import csv
from pathlib import Path

from .names import active
from .places import record_keys
from .totals import plain

FILE = Path(__file__).with_name("overrides.tsv")
ACTIONS = ("cut", "link", "unlink", "doubt")
HERE = "region:"   # 못 찾은 이름을 이은 고침의 열쇠: 관리번호 대신 지역
FIELDS = ["kind", "region", "name", "action", "wrong", "record", "reason", "date"]


def load(path=FILE):
    """{(업종, 정규화한 이름, 잘못 이어진 관리번호): 고침}. region은 판정한 지역이며, wrong이 빈 link가 아니면 적용 범위가 아니다. 형식이 틀리면 멈춘다."""
    with Path(path).open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"{path}: 열은 {FIELDS}이어야 합니다.")
        out = {}
        for row in reader:
            idents = [HERE + row["region"]] if row["action"] == "link" and not row["wrong"] else row["wrong"].split(";")
            keys = [(row["kind"], plain(row["name"]), ident) for ident in idents]
            if (row["action"] not in ACTIONS or bool(row["record"]) != (row["action"] in ("link", "doubt")) or not all(k[2] for k in keys)
                    or not row["reason"] or not row["date"] or len(set(keys)) < len(keys) or any(k in out for k in keys)):
                raise ValueError(f"{path}: 고칠 줄이 있습니다: {row['kind']} {row['region']} {row['name']}")
            out.update(dict.fromkeys(keys, row))
    return out


def find(fixes, kind, name, decision, slug):
    """규칙이 이은 기록이 고친 짝이거나, 이 지역에서 아무 기록에도 이어지지 않은 이름을 이은 고침이면 그 고침. 아니면 None."""
    if decision[1] == "unverified" or decision[0] == "마":
        here = fixes.get((kind, plain(name), HERE + slug))
        if here or decision[0] != "마":
            return here
        # 규칙이 정하지 못했어도 후보에 고친 짝이 있으면 그 고침을 쓴다. 끊는 고침은 그 후보뿐일 때만 쓴다
        rows = decision[-1] or []
        found = [fix for r in rows if (fix := fixes.get((kind, plain(name), r["관리번호"])))]
        return next((fix for fix in found if fix["action"] in ("link", "doubt") or fix["action"] == "cut" and len(rows) == 1), None)
    return next((fixes[key] for _, ident in sorted(record_keys(decision)) if (key := (kind, plain(name), ident)) in fixes), None)


def apply(fix, decision, books, base, triage):
    """규칙의 결과(decision)를 고쳐 decide()와 같은 모양으로: (분류 기호, 세분, match_level, 정합 단계, 업종, 근거)."""
    if fix["action"] == "cut":
        return "라", "unverified", None, 0, "", None
    if fix["action"] == "unlink":
        if decision[1] != "human_lodging":
            raise ValueError(f"{fix['region']} {fix['name']}: 사람 숙소로 분류된 이름만 unlink할 수 있습니다.")
        return "라", "human_lodging", None, 0, "", None
    found = [lookup(fix, ident, books, base, triage) for ident in fix["record"].split(";")]
    if fix["action"] == "link":
        if len(found) != 1:
            raise ValueError(f"{fix['region']} {fix['name']}: link에는 관리번호를 하나만 적습니다.")
        return found[0]
    if any(mark not in "가나다" for mark, *_ in found):
        raise ValueError(f"{fix['region']} {fix['name']}: doubt의 후보는 그 지역의 동물 업종 기록이어야 합니다.")
    return "마", None, None, 0, "", [row for *_, row in found]


def lookup(fix, ident, books, base, triage):
    """관리번호의 기록에 이은 결정. 그 지역에 그 기록이 꼭 하나 있어야 한다."""
    found = []
    for kind, (rows, _) in books.items():
        if ident in rows:
            mark = "다" if kind != base else "가" if active(rows[ident]) else "나"
            found.append((mark, None, "manual", 0, kind, rows[ident]))
    lodging = [(k, r) for k, r in triage.lodges.values() if r["관리번호"] == ident]
    if lodging:
        found.append(("라", "human_lodging", "manual", 0, "", lodging))
    if ident in triage.elsewhere:
        found.append(("라", "other_region", "manual", 0, "", triage.elsewhere[ident]))
    if len(found) != 1 or len(lodging) > 1:
        raise ValueError(f"{fix['region']} {fix['name']}: 관리번호 {ident}의 기록이 {max(len(found), len(lodging))}개입니다.")
    return found[0]


def mark(fix):
    """JSON에 남길 표시."""
    return fix and {k: fix[k] for k in ("action", "reason", "date")}


def count(names):
    actions = [n["override"]["action"] for n in names if n["override"]]
    return {"total": len(actions), **{a: actions.count(a) for a in ACTIONS}}
