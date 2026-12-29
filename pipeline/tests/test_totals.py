"""여러 지역에 함께 나온 곳과 이름을 한 번만 세는지. 광역시(부산)와 그 안의 지역(해운대)을 꾸며 본다."""
import unittest

from pipeline import build_pets as B
from pipeline import places

OPEN, CLOSED = ("registered_open", None), ("registered_not_open", None)
AWAY, LODGE = ("not_in_ledger", "other_region"), ("not_in_ledger", "human_lodging")
UNKNOWN, NOT_SHOP, UNSURE = ("not_in_ledger", "unverified"), ("not_in_ledger", "not_business"), ("ambiguous", None)


def region(area, *rows):
    """rows: (이름, (분류, 세분), 관리번호들[, 일치 단계[, 고침]]). (자료, {이름 ID: 관리번호들})."""
    names, links = [], {}
    for i, (name, (cls, detail), ids, *more) in enumerate(rows):
        ident = f"{area}{i}"
        level, action = [*more, *("exact" if ids else None, None)[len(more):]]
        names.append({"id": ident, "name": name, "class": cls, "detail": detail, "match_level": level, "mentions_4w": 1, "services": ["a"],
                      "record": None, "lodging": None, "other_region": None,
                      "override": action and {"action": action, "reason": "x", "date": "x"}})
        links[ident] = frozenset(ids)
    grouped = places.group(names, {i: frozenset(("", x) for x in ids) for i, ids in links.items()})
    for p in grouped:
        p["also_registered"] = ["grooming"] if p["class"] == "registered_open" else []
    return {"region": {"address_prefixes": [area]}, "names": names, "places": grouped}, links


def whole(**regions):
    built, links = {s: r[0] for s, r in regions.items()}, {s: r[1] for s, r in regions.items()}
    return B.whole(built, links)


HAEUNDAE, BUSAN = "부산광역시 해운대구", "부산광역시"


class Once(unittest.TestCase):
    def check(self, got, names, spots, overlap):
        """이름 수, {분류: 곳 수}, (겹친 이름, 겹친 곳). 분류마다 이름 수의 합은 언제나 전체와 같다."""
        c, pc = got["counts"], got["place_counts"]
        self.assertEqual(c["total"], names)
        self.assertEqual({k: pc[k] for k in places.LINKED if pc[k]}, spots)
        self.assertEqual((got["overlap"]["names"], got["overlap"]["places"]), overlap)
        flat = {**{k: c[k] for k in c if k in places.LINKED}, **c["not_in_ledger_detail"]}
        self.assertEqual(sum(flat.values()) + c["ambiguous"], names)
        self.assertEqual(pc["names"], {k: flat[k] for k in places.LINKED})

    def test_separate_regions_are_a_plain_sum(self):
        got = whole(a=region("경기도 수원시", ("멍", OPEN, "1")), b=region("서울특별시 강남구", ("멍", OPEN, "2"), ("댕", UNKNOWN, "")))
        self.check(got, 3, {"registered_open": 2}, (0, 0))
        for k in ("counts", "place_counts", "overrides"):
            self.assertEqual(got[k], got["simple_sum"][k])

    def test_same_record_and_same_name_count_once(self):
        got = whole(a=region(HAEUNDAE, ("멍 파", OPEN, "1")), b=region(BUSAN, ("멍파", OPEN, "1"), ("다른 곳", OPEN, "2")))
        self.check(got, 2, {"registered_open": 2}, (1, 1))
        self.assertEqual(got["simple_sum"]["counts"]["total"], 3)
        self.assertEqual(got["also_registered"], 2)

    def test_two_names_of_one_record_are_one_place(self):
        got = whole(a=region(HAEUNDAE, ("멍파", OPEN, "1")), b=region(BUSAN, ("멍파 호텔", OPEN, "1")))
        self.check(got, 2, {"registered_open": 1}, (0, 1))

    def test_same_name_of_two_records_are_two(self):
        got = whole(a=region(HAEUNDAE, ("멍파", CLOSED, "1")), b=region(BUSAN, ("멍파", OPEN, "2")))
        self.check(got, 2, {"registered_open": 1, "registered_not_open": 1}, (0, 0))

    def test_record_state_beats_other_region(self):
        for state in (OPEN, CLOSED):
            for order in (1, -1):
                pair = [("a", region(HAEUNDAE, ("춘자네", AWAY, "1"), ("춘자네 스쿨", AWAY, "1"))), ("b", region(BUSAN, ("춘자네", state, "1")))]
                self.check(whole(**dict(pair[::order])), 2, {state[0]: 1}, (1, 1))
        self.check(whole(a=region(HAEUNDAE, ("춘자네", AWAY, "1")), b=region("부산광역시 부산진구", ("춘자네", AWAY, "1"))), 1, {"other_region": 1}, (1, 1))

    def test_unlinked_names_count_once_per_province(self):
        got = whole(a=region(HAEUNDAE, ("새 마을", UNKNOWN, "")), b=region(BUSAN, ("새마을", UNKNOWN, "")), c=region("경기도 수원시", ("새마을", UNKNOWN, "")))
        self.check(got, 2, {}, (1, 0))

    def test_unlinked_reasons_follow_the_decided_order(self):
        for first, second, want in ((UNKNOWN, UNSURE, "ambiguous"), (UNSURE, NOT_SHOP, "not_business"), (UNKNOWN, NOT_SHOP, "not_business")):
            for pair in ((first, second), (second, first)):
                got = whole(a=region(HAEUNDAE, ("이름", pair[0], "")), b=region(BUSAN, ("이름", pair[1], "")))
                self.check(got, 1, {}, (1, 0))
                self.assertEqual({**got["counts"], **got["counts"]["not_in_ledger_detail"]}[want], 1)

    def test_unclear_closed_record_is_undecided_even_if_another_region_calls_it_elsewhere(self):
        home, away = region(BUSAN, ("멍 서면점", UNSURE, "1")), region(HAEUNDAE, ("멍 서면점", AWAY, "1"))
        for pair in ({"a": home, "b": away}, {"b": away, "a": home}):
            got = whole(**pair)
            self.check(got, 1, {}, (1, 1))
            self.assertEqual(got["counts"]["ambiguous"], 1)
        # 다른 이름이 그 기록에 분명히 이어졌으면 곳은 남고, 분명하지 않은 이름만 정하지 못한 것으로 센다
        got = whole(a=region(BUSAN, ("멍", CLOSED, "1"), ("멍 서면점", UNSURE, "1")), b=away)
        self.check(got, 2, {"registered_not_open": 1}, (1, 1))
        # 같은 이름이 다른 지역 질문에서 그 기록에 분명히 이어졌으면 그쪽을 따른다
        got = whole(a=home, b=region(HAEUNDAE, ("멍 서면점", CLOSED, "1")))
        self.check(got, 1, {"registered_not_open": 1}, (1, 0))

    def test_linked_in_one_region_only_stays_two_names(self):
        got = whole(a=region(HAEUNDAE, ("꼬무별", OPEN, "1")), b=region(BUSAN, ("꼬무별", UNSURE, "")))
        self.check(got, 2, {"registered_open": 1}, (0, 0))

    def test_lodging_joins_through_any_shared_record(self):
        got = whole(a=region(HAEUNDAE, ("하늘", LODGE, "12")), b=region(BUSAN, ("하늘", LODGE, "23"), ("바다", LODGE, "4")))
        self.check(got, 2, {"human_lodging": 2}, (1, 1))

    def test_lodging_without_a_record_counts_by_name(self):
        rows = ("아늑", LODGE, "", None, "unlink"), ("아늑 2", LODGE, "5")
        got = whole(a=region(HAEUNDAE, *rows), b=region(BUSAN, *rows))
        self.check(got, 2, {"human_lodging": 2}, (2, 2))

    def test_partial_only_when_every_match_is_partial(self):
        got = whole(a=region(HAEUNDAE, ("멍", OPEN, "1", "partial"), ("댕", OPEN, "2", "partial")), b=region(BUSAN, ("멍", OPEN, "1"), ("댕", OPEN, "2", "partial")))
        self.assertEqual((got["place_counts"]["partial"]["registered_open"], got["counts"]["partial"]["registered_open"]), (1, 1))

    def test_fixed_names_count_once(self):
        cut = "버블", UNKNOWN, "", None, "cut"
        got = whole(a=region(HAEUNDAE, cut), b=region(BUSAN, cut))
        self.assertEqual((got["overrides"]["total"], got["simple_sum"]["overrides"]["total"]), (1, 2))
        self.assertEqual(got["fixed"], [{"name": "버블", "action": "cut", "regions": ["a", "b"]}])


class WholeCity(unittest.TestCase):
    def test_a_metropolitan_question_covers_the_whole_city(self):
        regions = {"busan": {"id": 1, "parent_id": None, "name_ko": "부산광역시"}, "sub": {"id": 2, "parent_id": 1, "name_ko": "해운대구"}}
        rows = [{"도로명주소": f"부산광역시 {gu} 어딘가로 1", "지번주소": ""} for gu in ("해운대구", "수영구")]
        self.assertEqual(B.area_of(regions["busan"], regions, rows), (("부산광역시",), "부산광역시"))
        self.assertEqual(B.area_of(regions["sub"], regions, rows), (("부산광역시 해운대구",), "부산광역시"))


if __name__ == "__main__":
    unittest.main()
