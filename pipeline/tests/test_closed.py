"""폐업·말소의 위치 확인 표시: 네 값이 모두 같을 때만 견준 것으로 치는지, 만들어 둔 JSON이 표와 맞는지.

화면에 나오는 폐업·말소·휴업 기록이 모두 이름 전체가 같거나 위치를 견줘 맞은 것인지도 본다.
"""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline import closed
from pipeline.build_pets import decide, describe, sure_of_closed
from pipeline.names import build_index, same_name
from pipeline.tests.test_doubt import FACTS, WORDS, near
from pipeline.triage import Triage

DATA = Path(__file__).parents[2] / "data" / "derived"
CHECKS = {("grooming", "jeju", "구름", "1"): "answer", ("grooming", "jeju", "구름 (노형동)", "1"): "name"}


class Check(unittest.TestCase):
    def test_all_four_must_match(self):
        def ask(kind="grooming", slug="jeju", name="구름", ident="1"):
            return closed.check(CHECKS, kind, slug, name, ("나", None, "exact", 1, "미용업", {"관리번호": ident}))

        self.assertEqual(ask(), "answer")
        self.assertEqual(ask(name="구름 (노형동)"), "name")
        for other in ({"kind": "boarding"}, {"slug": "busan"}, {"name": "구름 "}, {"name": "구름살롱"}, {"ident": "2"}):
            self.assertEqual(ask(**other), "none", other)

    def test_one_unchecked_name_makes_the_place_unchecked(self):
        self.assertEqual(closed.join(["answer", "none"]), "none")
        self.assertEqual(closed.join(["name", "answer"]), "answer")
        self.assertEqual(closed.join([]), "none")

    def test_bad_rows_stop(self):
        def read(*rows):
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "c.tsv"
                path.write_text("\n".join("\t".join(r) for r in [closed.FIELDS, *rows]) + "\n", encoding="utf-8")
                return closed.load(path)

        good = ["grooming", "jeju", "구름", "1", "answer", "답은 노형동, 등록도 노형동", "표", "2026-12-27"]
        self.assertEqual(read(good), {("grooming", "jeju", "구름", "1"): "answer"})
        for bad in ([good, good], [[*good[:4], "none", *good[5:]]], [[*good[:3], "", *good[4:]]], [[*good[:5], "", *good[6:]]]):
            with self.assertRaises(ValueError):
                read(*bad)


class SameName(unittest.TestCase):
    def test_whole_name_or_one_of_two_notations(self):
        for name, other in (("구름나라", "(주)구름 나라"), ("구름나라 수원점", "구름나라"), ("구름나라", "구름나라(GUREUM)"), ("구름나라 (Gureum)", "구름나라"),
                            ("구름나라", "GUREUM NARA(구름나라)"), ("구름in", "구름in(구름in#)")):
            self.assertTrue(same_name(name, near(other)), (name, other))
        for name, other in (("구름나라 (애견호텔)", "구름나라"), ("구름나라", "구름나라 애견미용"), ("구름나라", "구름나라(petsalon)"), ("구름나라", "더조은 미용(구름나라)"),
                            ("구름나라", "구름나라(바다)"), ("구름나라 애견미용", "구름나라(GUREUM)"), ("구름나라", "CLOUD 구름나라"), ("구름나라 (A점)", "구름나라")):
            self.assertFalse(same_name(name, near(other)), (name, other))


class SureOfClosed(unittest.TestCase):
    """폐업·말소·휴업 기록은 이름 전체가 같거나, 업종 말을 떼어야 같으면 위치를 견줘 맞았을 때만 남는다."""
    SHUT = {"영업상태명": "폐업", "상세영업상태명": "폐업", "폐업일자": "2025-04-10"}

    def shut(self, name, ident="1", **more):
        return near(name, ident=ident, **{**self.SHUT, **more})

    def say(self, name, *grooming, boarding=(), lodging=(), located=(), start=None):
        books = {}
        for kind, rows in (("미용업", grooming), ("위탁관리업", boarding)):
            rows = {r["관리번호"]: r for r in rows}
            books[kind] = rows, build_index(rows)
        triage = Triage(WORDS, books, "미용업", [("숙박업", r) for r in lodging], {})
        decision = start or decide(name, WORDS, books, "미용업", triage)
        out = describe(name, sure_of_closed(name, decision, WORDS, books, "미용업", triage, lambda r: r["관리번호"] in located), FACTS)
        return out["detail"] or out["class"], (out["record"] or {}).get("name"), [c["name"] for c in out["candidates"]]

    def test_whole_name_stays(self):
        for status in ("폐업", "말소", "휴업"):
            self.assertEqual(self.say("구름나라", self.shut("구름 나라", 상세영업상태명=status)), ("registered_not_open", "구름 나라", []))

    def test_trade_words_need_the_place(self):
        for name, other in (("구름나라 애견미용", "구름나라"), ("숲속애견미용실", "숲속동물병원"), ("포시즌", "포시즌 동물병원")):
            self.assertEqual(self.say(name, self.shut(other)), ("unverified", None, []), name)
            self.assertEqual(self.say(name, self.shut(other), located="1"), ("registered_not_open", other, []), name)

    def test_open_records_are_as_before(self):
        self.assertEqual(self.say("구름나라 애견미용", near("구름나라")), ("registered_open", "구름나라", []))

    def test_the_undecided_follow_the_same_rule(self):
        shut = self.shut("구름나라 광교점")
        self.assertEqual(self.say("구름나라 애견미용", shut), ("unverified", None, []))
        self.assertEqual(self.say("구름나라 애견미용", shut, located="1"), ("ambiguous", None, ["구름나라 광교점"]))
        self.assertEqual(self.say("구름나라 광교점", self.shut("구름나라 광교점")), ("registered_not_open", "구름나라 광교점", []))

    def test_only_the_closed_candidate_is_dropped(self):
        rows = [self.shut("구름나라 애견"), near("구름나라 놀이터", ident="2")]
        both = ("마", None, None, 0, "", rows)
        self.assertEqual(self.say("구름나라", *rows, start=both), ("ambiguous", None, ["구름나라 놀이터"]))
        self.assertEqual(self.say("구름나라", *rows, start=both, located="1"), ("ambiguous", None, ["구름나라 애견", "구름나라 놀이터"]))

    def test_an_open_record_or_lodging_of_the_whole_name_is_used_instead(self):
        shut = self.shut("구름나라 애견미용")
        self.assertEqual(self.say("구름나라", shut, boarding=[near("구름나라", ident="2")]), ("other_pet_license", "구름나라", []))
        self.assertEqual(self.say("구름나라", shut, boarding=[near("구름나라 애견호텔", ident="2")])[0], "unverified")
        self.assertEqual(self.say("구름나라", shut, lodging=[near("구름나라", ident="3")])[0], "human_lodging")
        self.assertEqual(self.say("구름나라", shut, lodging=[near("구름나라 호텔", ident="3")])[0], "unverified")

    def test_a_hand_made_link_is_no_exception(self):
        row = self.shut("구름나라 애견")
        self.assertEqual(self.say("구름나라", row, start=("나", None, "manual", 0, "미용업", row))[0], "unverified")


class Output(unittest.TestCase):
    CUT = {"boarding": (("cheongju", "오마이멍멍 강아지유치원&호텔"), ("cheongju", "청주 VIP 반려견 호텔"), ("gg-dongtan", "런독 애견유치원"), ("gg-ilsan", "메인독(MAINDOG)미용호텔"),
                        ("gg-pyeongtaek", "펫스토리카페&유치원호텔링"), ("gg-yongin", "유토피아 (애견호텔)")),
           "grooming": (("gg-ansan", "뽀독뽀독 안산 강아지미용실"), ("gg-hanam", "쓰담쓰담애견샵"), ("gg-suwon", "코코스 애견미용"), ("gg-yongin", "숲속애견미용실"),
                        ("incheon-songdo", "포시즌"), ("jeju", "놀자개"), ("wonju", "멍뷰티애견미용"))}

    def test_every_closed_record_on_screen_has_the_whole_name_or_the_place(self):
        listed, seen = {key[:3] for key in closed.load()}, 0
        for kind in ("boarding", "grooming"):
            for file in sorted((DATA / f"pets-{kind}").glob("*.json")):
                data = json.loads(file.read_text(encoding="utf-8"))
                for n in data.get("names", []):
                    for r in (n["record"], n["other_region"], *n["candidates"]):
                        if r and not r["open"]:
                            seen += 1
                            row = {"사업장명": r["name"], "도로명주소": r["address"], "지번주소": ""}
                            self.assertTrue(same_name(n["name"], row) or (kind, file.stem, n["name"]) in listed, (kind, file.stem, n["name"], r["name"]))
        self.assertGreater(seen, 100)

    def test_thirteen_unlocated_names_show_nothing(self):
        for kind, names in self.CUT.items():
            for slug, name in names:
                data = json.loads((DATA / f"pets-{kind}" / f"{slug}.json").read_text(encoding="utf-8"))
                n = next(x for x in data["names"] if x["name"] == name)
                self.assertEqual((n["detail"], n["record"], n["candidates"]), ("unverified", None, []), name)

    def test_json_says_checked_only_for_the_listed_names(self):
        listed = {key[:3]: basis for key, basis in closed.load().items()}
        for kind in ("boarding", "grooming"):
            folder, once = DATA / f"pets-{kind}", 0
            index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
            for r in index["regions"]:
                data = json.loads((folder / r["file"]).read_text(encoding="utf-8"))
                names = {n["id"]: n for n in data["names"]}
                for n in data["names"]:
                    if n["class"] != "registered_not_open":
                        self.assertNotIn("location_check", n)
                    elif n["location_check"] != "none":
                        self.assertEqual(n["location_check"], listed[kind, r["slug"], n["name"]])
                for p in data["places"]:
                    if p["class"] == "registered_not_open":
                        self.assertEqual(p["location_check"], closed.join(names[i]["location_check"] for i in p["name_ids"]))
            seen = index["closed_checked"]
            self.assertEqual(seen["checked"] + seen["unchecked"], index["counts"]["registered_not_open"])
            self.assertGreater(seen["checked"], 0)


if __name__ == "__main__":
    unittest.main()
