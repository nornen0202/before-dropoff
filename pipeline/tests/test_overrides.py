"""하나씩 대조해 고친 이음: 파일 형식, 끊기와 잇기, 만들어 둔 JSON과의 일치."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline import build_pets as B
from pipeline import overrides, sources
from pipeline.names import build_index
from pipeline.tests.test_pets_boarding import shop
from pipeline.totals import plain
from pipeline.triage import Triage

DATA = Path(__file__).parents[2] / "data" / "derived"
KINDS = ("boarding", "grooming")
BASE = "위탁관리업"


def fix(action="link", record="1"):
    return {"kind": "boarding", "region": "r", "name": "n", "action": action, "wrong": "9", "record": record, "reason": "대조", "date": "2026-12-26"}


def run(change, boarding=(), grooming=(), lodging=(), elsewhere=(), decision=("라", "unverified", None, 0, "", None)):
    books = {}
    for kind, rows in ((BASE, boarding), ("미용업", grooming)):
        rows = {r["관리번호"]: r for r in rows}
        books[kind] = rows, build_index(rows)
    triage = Triage({"강남"}, books, BASE, [("숙박업", r) for r in lodging], {r["관리번호"]: r for r in elsewhere})
    return overrides.apply(change, decision, books, BASE, triage)


class Apply(unittest.TestCase):
    def test_cut_becomes_not_found(self):
        self.assertEqual(run(fix("cut", ""), boarding=[shop("멍하우스", ident="1")]), ("라", "unverified", None, 0, "", None))

    def test_link_takes_the_class_of_the_ledger(self):
        self.assertEqual(run(fix(), boarding=[shop("멍하우스", ident="1")])[:3], ("가", None, "manual"))
        self.assertEqual(run(fix(), boarding=[shop("멍하우스", ident="1", state="폐업")])[0], "나")
        self.assertEqual(run(fix(), grooming=[shop("멍살롱", ident="1")])[0], "다")
        self.assertEqual(run(fix(), lodging=[shop("하늘호텔", ident="1")])[:3], ("라", "human_lodging", "manual"))
        self.assertEqual(run(fix(), elsewhere=[shop("멍하우스", ident="1")])[1], "other_region")

    def test_doubt_shows_the_candidates_without_choosing(self):
        old, new = shop("구름", ident="1", state="폐업"), shop("구름 교육센터", ident="2")
        decision = run(fix("doubt", "1;2"), boarding=[old, new], decision=("나", None, "exact", 1, BASE, old))
        self.assertEqual(decision, ("마", None, None, 0, "", [old, new]))
        self.assertEqual(run(fix("doubt", "1"), boarding=[old, new]), ("마", None, None, 0, "", [old]))   # 동네가 다른 등록 하나뿐일 때
        with self.assertRaises(ValueError):
            run(fix("doubt", "1;3"), boarding=[old, new])
        with self.assertRaises(ValueError):
            run(fix("doubt", "1;2"), boarding=[old], elsewhere=[new])
        with self.assertRaises(ValueError):
            run(fix("link", "1;2"), boarding=[old, new])

    def test_unlink_keeps_the_lodging_class_and_drops_the_record(self):
        lodging = "라", "human_lodging", "exact", 0, "", [("숙박업", shop("하늘호텔"))]
        self.assertEqual(run(fix("unlink", ""), decision=lodging), ("라", "human_lodging", None, 0, "", None))
        with self.assertRaises(ValueError):
            run(fix("unlink", ""), decision=("가", None, "exact", 1, BASE, shop("멍하우스")))

    def test_missing_or_doubled_record_stops(self):
        for case in ({}, {"boarding": [shop("가", ident="1")], "grooming": [shop("나", ident="1")]},
                     {"lodging": [shop("가호텔", ident="1"), shop("나호텔", ident="1")]}):
            with self.assertRaises(ValueError):
                run(fix(), **case)


class File(unittest.TestCase):
    def read(self, *rows):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "o.tsv"
            path.write_text("\n".join("\t".join(r) for r in [overrides.FIELDS, *rows]) + "\n", encoding="utf-8")
            return overrides.load(path)

    def test_bad_rows_stop(self):
        def row(action="cut", wrong="9", record="", reason="까닭", region="r", name="멍 파"):
            return ["boarding", region, name, action, wrong, record, reason, "2026-12-26"]

        self.assertEqual(set(self.read(row(wrong="8;9"))), {("boarding", "멍파", "8"), ("boarding", "멍파", "9")})
        self.assertEqual(set(self.read(row("link", "", "1"))), {("boarding", "멍파", "region:r")})   # 못 찾은 이름은 그 지역에서만
        self.assertEqual(len(self.read(row(), row(wrong="8"))), 2)   # 같은 이름이라도 다른 짝이면 따로 적는다
        for bad in ([row(), row()], [row(), row(region="s", name="멍파")], [row("link")], [row("doubt")], [row(record="1")], [row("drop")], [row(reason="")],
                    [row(wrong="")], [row(wrong="9;")], [row(wrong="9;9")]):
            with self.assertRaises(ValueError):
                self.read(*bad)


def spot(name, gu, ident, state="영업/정상"):
    return shop(name, f"부산광역시 {gu}", "어느동", state, ident=ident)


class WholeCity(unittest.TestCase):
    """꾸민 해운대와 부산 질문. 해운대에서 고친 짝이 부산 질문에서도 그대로 적용되는지."""
    REGIONS = {"busan": {"id": 1, "slug": "busan", "parent_id": None, "name_ko": "부산광역시"},
               "haeundae": {"id": 2, "slug": "haeundae", "parent_id": 1, "name_ko": "해운대구"}}
    GROOM = [spot("버블독스 서면점", "부산진구", "900", "폐업"), spot("멍무", "북구", "901"), spot("다른집", "해운대구", "902")]
    LODGE = [spot("넘버25호텔", "해운대구", "800"), spot("넘버25호텔", "해운대구", "801")]

    GONE = ("not_in_ledger", "unverified", None, None)

    @staticmethod
    def pair(name, action, wrong, record="", kind="grooming"):
        row = {"kind": kind, "region": "haeundae", "name": name, "action": action, "wrong": wrong, "record": record, "reason": f"{name} {action}",
               "date": "2026-12-26"}
        return {(kind, plain(name), ident): row for ident in wrong.split(";")}

    LOCATED = {("grooming", "busan", "버블독스", "900"): "answer"}   # 서면점의 위치를 견줘 맞은 것

    def build(self, fixes, *names, groom=(), lodge=(), kind="grooming", checks=None):
        """{지역: {이름: (분류, 세분, 등록 이름, 고침)}}와 알림 줄들."""
        ledgers = {k: [] for k in (*sources.PET, *sources.LODGING)}
        ledgers[B.KINDS["grooming"].base] = [*self.GROOM, *groom]
        ledgers[sources.LODGING[0]] = list(lodge)
        built = {}
        for slug in self.REGIONS:
            item = {"question": {"slug": slug, "text": "x"}, "week_start": "2026-12-27", "responses": [{"model_id": "a", "response_text": ""}],
                    "entities": [{"id": n, "name": n} for n in names],
                    "cells_4w": {"from_week": "x", "cells": [{"entity_id": n, "model_id": "a", "mentions": 1} for n in names]}}
            words = {"haeundae": {"해운대", "부산"}, "busan": {"부산"}}
            built[slug], _ = B.build_region(kind, slug, item, self.REGIONS, words, ledgers, B.Facts(ledgers, "2026-12-24"), fixes, checks)
        got = {slug: {n["name"]: (n["class"], n["detail"], n["record"] and n["record"]["name"], n["override"] and n["override"]["action"])
                      for n in d["names"]} for slug, d in built.items()}
        return got, list(B.told(fixes, built))

    def test_conflicting_branch_needs_no_fix_and_the_unused_fix_is_told(self):
        got, told = self.build(self.pair("버블독스 해운대점", "cut", "900"), "버블독스 해운대점")
        for slug in self.REGIONS:
            self.assertEqual(got[slug]["버블독스 해운대점"], ("not_in_ledger", "unverified", None, None))
        self.assertEqual(told, ["정보: 이번 자료에서 쓰이지 않은 고침: haeundae 버블독스 해운대점"])

    def test_cut_still_works_for_a_name_with_a_branch(self):
        """등록 이름에 지점이 없고 동네가 다르면 규칙은 정하지 못함으로 둔다. 다른 곳이라고 대조한 짝은 끊는다."""
        name = "멍무 해운대점"
        self.assertEqual(self.build({}, name)[0]["busan"][name], ("ambiguous", None, None, None))
        got, _ = self.build(self.pair(name, "cut", "901"), name)
        self.assertEqual(got["busan"][name], ("not_in_ledger", "unverified", None, "cut"))
        self.assertEqual(got["haeundae"][name], self.GONE)   # 다른 지역은 이름 전체가 같을 때만 이으므로 끊을 것이 없다

    def test_without_the_fix_the_wrong_record_comes_back(self):
        got, _ = self.build({}, "버블독스", "멍무")
        self.assertEqual(got["busan"]["버블독스"], self.GONE)   # 이름 전체가 같지 않은 폐업 기록은 위치를 견주기 전에는 보이지 않는다
        self.assertEqual(self.build({}, "버블독스", checks=self.LOCATED)[0]["busan"]["버블독스"], ("ambiguous", None, None, None))   # 견줬어도 폐업한 지점이라고 단정하지 않는다
        self.assertEqual((got["haeundae"]["멍무"][1], got["busan"]["멍무"][0]), ("other_region", "registered_open"))
        self.assertEqual(got["haeundae"]["버블독스"], self.GONE)

    def test_cut_pair_holds_in_every_region_and_is_told(self):
        fixes = {**self.pair("버블독스", "cut", "900"), **self.pair("멍무", "cut", "901")}
        got, told = self.build(fixes, "버블독스", "멍 무")   # 띄어쓰기가 달라도 같은 이름이다
        for slug, name in (("busan", "버블독스"), ("busan", "멍 무"), ("haeundae", "멍 무")):
            self.assertEqual(got[slug][name], ("not_in_ledger", "unverified", None, "cut"), (slug, name))
        self.assertEqual(told, [f"정보: 끊은 짝이 다른 지역에서 적용됨: {n} (haeundae에서 판정, busan에 적용)" for n in ("버블독스", "멍무")])

    def test_another_record_or_another_name_is_not_blocked(self):
        fixes = self.pair("버블독스 해운대점", "cut", "900")
        right = spot("버블독스 해운대점", "해운대구", "903")
        got, told = self.build(fixes, "버블독스 해운대점", "버블독스 서면점", groom=[right])
        for slug in self.REGIONS:
            self.assertEqual(got[slug]["버블독스 해운대점"], ("registered_open", None, "버블독스 해운대점", None))
        self.assertEqual(got["busan"]["버블독스 서면점"], ("registered_not_open", None, "버블독스 서면점", None))
        self.assertEqual(told, ["정보: 이번 자료에서 쓰이지 않은 고침: haeundae 버블독스 해운대점"])
        other_kind = {("boarding", *k[1:]): f for k, f in self.pair("버블독스", "cut", "900").items()}
        self.assertEqual(self.build(other_kind, "버블독스", checks=self.LOCATED)[0]["busan"]["버블독스"], ("ambiguous", None, None, None))

    def test_link_to_the_same_closed_record_confirms_it(self):
        """규칙만으로는 정하지 못한 폐업 기록을, 대조해 확인하고 같은 관리번호로 이으면 폐업·말소가 된다."""
        fixes = self.pair("버블독스", "link", "900", "900")
        self.assertEqual(self.build(fixes, "버블독스", checks=self.LOCATED)[0]["busan"]["버블독스"], ("registered_not_open", None, "버블독스 서면점", "link"))
        self.assertEqual(self.build(fixes, "버블독스")[0]["busan"]["버블독스"][:3], self.GONE[:3])   # 위치 확인 표에 없으면 폐업 기록을 보이지 않는다

    def test_link_pair_goes_to_the_same_record_in_every_region(self):
        got, told = self.build(self.pair("멍무", "link", "901", "902"), "멍무")
        for slug in self.REGIONS:
            self.assertEqual(got[slug]["멍무"], ("registered_open", None, "다른집", "link"))
        self.assertEqual(told, ["정보: 이은 짝이 다른 지역에서 적용됨: 멍무 (haeundae에서 판정, busan에 적용)"])

    def test_a_name_without_any_record_is_linked_only_in_its_region(self):
        row = {"kind": "grooming", "region": "haeundae", "name": "달보드레", "action": "link", "wrong": "", "record": "902", "reason": "x", "date": "2026-12-27"}
        fixes = {("grooming", "달보드레", overrides.HERE + "haeundae"): row}
        got, told = self.build(fixes, "달보드레")
        self.assertEqual(got["haeundae"]["달보드레"], ("registered_open", None, "다른집", "link"))
        self.assertEqual(got["busan"]["달보드레"], ("not_in_ledger", "unverified", None, None))
        self.assertEqual(told, [])
        # 후보가 둘이라 규칙이 정하지 못한 이름도 잇는다
        two = [spot("달보드레 애견", "해운대구", "904"), {**spot("달보드레 미용", "해운대구", "905"), "지번주소": "부산광역시 해운대구 좌동 ***-*"}]
        self.assertEqual(self.build({}, "달보드레", groom=two)[0]["haeundae"]["달보드레"][0], "ambiguous")
        self.assertEqual(self.build(fixes, "달보드레", groom=two)[0]["haeundae"]["달보드레"], ("registered_open", None, "다른집", "link"))
        # 규칙이 기록을 찾았으면 쓰지 않는다
        found = {("grooming", "멍무", overrides.HERE + "busan"): {**row, "region": "busan", "name": "멍무"}}
        self.assertEqual(self.build(found, "멍무")[0]["busan"]["멍무"], ("registered_open", None, "멍무", None))

    def test_unlink_pair_matches_any_of_the_records(self):
        got, _ = self.build(self.pair("넘버25 호텔", "unlink", "801"), "넘버25 호텔", lodge=self.LODGE)
        for slug in self.REGIONS:
            self.assertEqual(got[slug]["넘버25 호텔"], ("not_in_ledger", "human_lodging", None, "unlink"))


class Output(unittest.TestCase):
    AFTER = {"cut": (None, "unverified"), "unlink": (None, "human_lodging"), "doubt": (None, None)}
    # 지점 규칙이 먼저 맞게 이어 쓰이지 않는 고침과, 고침 없이 나와야 하는 결과
    GONE = ("not_in_ledger", "unverified", None)
    UNUSED = {("boarding", "gwangju", "프렌즈도그 호텔 광주 서구점"): ("registered_open", None, "프렌즈도그 유치원·호텔 광주 서구점"),
              ("grooming", "incheon-songdo", "버블독스 송도점"): GONE,
              ("boarding", "jeju", "그루밍 제주"): GONE,   # 지역 낱말만 남은 상호는 규칙이 잇지 않는다
              ("grooming", "pohang", "퍼피짱 문덕점"): ("registered_open", None, "퍼피짱"),   # 지점 이름만 겹친 숙소를 규칙이 막는다
              ("grooming", "seoul-gangnam", "페스츄리 펫살롱 화이트역삼점"): ("registered_open", None, "페스츄리(PET'S TREE)"),
              ("grooming", "seoul-gangnam", "마이뷰티독 강남점"): ("registered_open", None, "마이뷰티독 강남점 애견미용(역삼)"),
              # 아래는 다른 업종·다른 지역을 이름 전체가 같을 때만 잇게 된 뒤로 규칙이 잇지 않는다
              ("boarding", "seoul-gangnam", "독핏 웰니스센터"): GONE,
              ("boarding", "jinju", "하루 집사"): GONE,
              ("boarding", "iksan", "헬로멍"): ("registered_open", None, "Hello멍"),
              ("grooming", "iksan", "헬로멍"): ("registered_open", None, "Hello멍"),
              ("grooming", "daegu-suseong", "더예쁘개미용실& 플레이독 유치원"): GONE,
              ("grooming", "gg-bucheon", "딜라잇펫"): GONE,
              ("grooming", "gg-paju", "컴피 포우"): GONE,
              ("grooming", "gg-dongtan", "동탄에이스애견미용학원"): GONE,
              ("grooming", "gg-ilsan", "컴피 포우"): GONE,
              # 아래는 띄어쓰기만 다른 영업 중 기록을 먼저 보게 되어 규칙이 같은 기록에 바로 잇는다
              ("grooming", "cheonan", "그루밍스튜디오"): ("registered_open", None, "그루밍 스튜디오"),
              ("grooming", "busan", "버블독스 대연푸르지오점"): ("registered_open", None, "버블독스 대연 푸르지오점"),
              ("grooming", "seoul-nowon", "마이뷰티독 이마트월계점"): ("registered_open", None, "마이뷰티독 이마트 월계점"),
              ("grooming", "ulsan", "강아지테마파크"): ("registered_open", None, "강아지 테마파크"),
              ("grooming", "jeju", "그루밍 제주"): ("registered_open", None, "그루밍제주"),
              # 아래는 지역 이름을 뗀 상호도 찾게 되어 규칙이 같은 기록에 바로 잇는다
              ("grooming", "busan-haeundae", "소중하개 (애견미용실)"): ("registered_open", None, "소중하개 해운대 강아지 애견미용"),
              ("boarding", "gg-suwon", "바우스쿨"): ("registered_open", None, "광교 애견유치원 애견호텔 바우스쿨"),
              ("grooming", "daegu-suseong", "멍무"): GONE}   # 대구 질문에서는 이 고침이 쓰인다

    def test_json_marks_only_the_listed_names(self):
        fixes = {}
        for (k, name, _), f in overrides.load().items():
            fixes.setdefault((k, name), {})[f["region"]] = f   # 같은 이름이라도 지역마다 다른 기록에 이어져 따로 고친 것이 있다
        judged = set()
        for kind in KINDS:
            folder, marked = DATA / f"pets-{kind}", {}
            index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
            for r in index["regions"]:
                for n in json.loads((folder / r["file"]).read_text(encoding="utf-8"))["names"]:
                    rows = fixes.get((kind, plain(n["name"])), {})
                    if r["slug"] in rows:
                        judged.add((kind, r["slug"], n["name"]))
                        if (kind, r["slug"], n["name"]) in self.UNUSED:
                            self.assertIsNone(n["override"], n["name"])
                            self.assertEqual((n["class"], n["detail"], n["record"] and n["record"]["name"]), self.UNUSED[kind, r["slug"], n["name"]])
                        else:
                            self.assertIsNotNone(n["override"], n["name"])   # 판정한 지역에서는 반드시 고쳐져 있다
                    if n["override"]:
                        marked[r["slug"], n["name"]] = n
                        fix = next((f for f in rows.values() if overrides.mark(f) == n["override"]), None)
                        self.assertIsNotNone(fix, n["name"])
                        if fix["action"] == "link":
                            self.assertEqual(n["match_level"], "manual")
                        else:
                            self.assertEqual((n["match_level"], n["detail"]), self.AFTER[fix["action"]])
                            self.assertIsNone(n["record"] or n["lodging"] or n["other_region"])
            self.assertTrue(marked)
            self.assertEqual(index["simple_sum"]["overrides"]["total"], len(marked))
        self.assertLessEqual(set(self.UNUSED), judged)


if __name__ == "__main__":
    unittest.main()
