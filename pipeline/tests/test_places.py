"""이름을 등록 기록 단위로 묶는 규칙과, 만들어 둔 JSON의 이름 수·곳 수가 서로 맞는지."""
import json
import unittest
from pathlib import Path

from pipeline import places

DATA = Path(__file__).parents[2] / "data" / "derived"


def name(ident, cls="registered_open", detail=None, level="exact", mentions=1, services=("a",)):
    return {"id": ident, "name": ident, "class": cls, "detail": detail, "match_level": level, "mentions_4w": mentions,
            "services": list(services), "record": None, "lodging": None, "other_region": None}


class Grouping(unittest.TestCase):
    def test_names_of_one_record_become_one_place(self):
        names = [name("멍파", mentions=2, services="ab"), name("멍파 호텔", mentions=5, services="bc"), name("다른 곳")]
        keys = {"멍파": frozenset({("위탁", 1)}), "멍파 호텔": frozenset({("위탁", 1)}), "다른 곳": frozenset({("위탁", 2)})}
        got = places.group(names, keys)
        self.assertEqual([p["names"] for p in got], [["다른 곳"], ["멍파 호텔", "멍파"]])
        self.assertEqual((got[1]["mentions_4w"], got[1]["services"]), (7, ["a", "b", "c"]))

    def test_exact_name_leads_and_sets_the_level(self):
        names = [name("가", level="partial", mentions=9), name("나", level="exact")]
        keys = dict.fromkeys("가나", frozenset({("위탁", 1)}))
        got, = places.group(names, keys)
        self.assertEqual((got["match_level"], got["name"], got["names"]), ("exact", "나", ["나", "가"]))
        only, = places.group(names[:1], keys)
        self.assertEqual(only["match_level"], "partial")

    def test_lodging_joins_when_any_record_overlaps(self):
        names = [name(i, "not_in_ledger", "human_lodging") for i in "가나다"]
        keys = {"가": frozenset({("숙박", 1)}), "나": frozenset({("관광", 2)}), "다": frozenset({("숙박", 1), ("관광", 2)})}
        self.assertEqual(len(places.group(names, keys)), 1)

    def test_unlinked_names_are_not_places(self):
        names = [name("가", "not_in_ledger", "unverified", None), name("나", "ambiguous"), name("다", "not_in_ledger", "not_business", None)]
        self.assertEqual(places.group(names, dict.fromkeys("가나다", frozenset())), [])

    def test_same_id_in_another_kind_stays_apart(self):
        names = [name("가"), name("나", "not_in_ledger", "other_region")]
        self.assertEqual(len(places.group(names, dict.fromkeys("가나", frozenset({("", 1)})))), 2)


class Output:
    """업종마다 같은 검사를 돌린다."""
    folder = other = None

    def setUp(self):
        self.index = json.loads((DATA / self.folder / "index.json").read_text(encoding="utf-8"))
        self.regions = [json.loads((DATA / self.folder / r["file"]).read_text(encoding="utf-8")) for r in self.index["regions"]]

    def test_place_names_cover_every_linked_name_once(self):
        for d in self.regions:
            linked = sorted(n["id"] for n in d["names"] if places.kind_of(n))
            self.assertEqual(sorted(i for p in d["places"] for i in p["name_ids"]), linked, d["region"]["slug"])
            self.assertEqual(sum(p["mentions_4w"] for p in d["places"]),
                             sum(n["mentions_4w"] for n in d["names"] if places.kind_of(n)))

    def test_counts_agree(self):
        for d in [*self.regions, self.index]:
            c, pc = d["counts"], d["place_counts"]
            names = {k: c[k] if k in c else c["not_in_ledger_detail"][k] for k in places.LINKED}
            self.assertEqual(pc["names"], names)
            rest = c["ambiguous"] + c["not_in_ledger_detail"]["unverified"] + c["not_in_ledger_detail"]["not_business"]
            self.assertEqual(sum(names.values()) + rest, c["total"])
            for k in places.LINKED:
                self.assertLessEqual(pc["partial"][k], pc[k])
                self.assertLessEqual(pc[k], names[k])

    def test_simple_sum_is_the_sum_of_regions(self):
        plain = self.index["simple_sum"]
        for d, r in zip(self.regions, self.index["regions"]):
            self.assertEqual(places.count(d["places"]), d["place_counts"])
            self.assertEqual((d["counts"], d["place_counts"]), (r["counts"], r["place_counts"]))
        for k in places.LINKED:
            self.assertEqual(sum(d["place_counts"][k] for d in self.regions), plain["place_counts"][k])
        self.assertEqual(sum(d["counts"]["total"] for d in self.regions), plain["counts"]["total"])
        self.assertEqual(sum(len(d["names"]) + d["withheld"] for d in self.regions), plain["counts"]["total"])

    def test_whole_is_the_simple_sum_minus_the_overlap(self):
        plain, overlap = self.index["simple_sum"], self.index["overlap"]
        self.assertEqual(plain["counts"]["total"] - self.index["counts"]["total"], overlap["names"])
        spots = [sum(x["place_counts"][k] for k in places.LINKED) for x in (plain, self.index)]
        self.assertEqual(spots[0] - spots[1], overlap["places"])
        self.assertEqual(len(self.index["fixed"]), self.index["overrides"]["total"])

    def test_also_registered_is_only_on_open_places(self):
        marked = [p for d in self.regions for p in d["places"] if p["also_registered"]]
        self.assertTrue(marked)
        self.assertEqual({(p["class"], *p["also_registered"]) for p in marked}, {("registered_open", self.other)})


class Boarding(Output, unittest.TestCase):
    folder, other = "pets-boarding", "grooming"


class Grooming(Output, unittest.TestCase):
    folder, other = "pets-grooming", "boarding"


if __name__ == "__main__":
    unittest.main()
