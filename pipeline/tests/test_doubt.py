"""조심하는 쪽 규칙: 다른 업종·다른 지역은 이름 전체가 같을 때만 잇고, 지역 낱말만 남은 상호는 잇지 않는다."""
import json
import unittest
from pathlib import Path

from pipeline.build_pets import Facts, decide, describe, namesakes
from pipeline.names import build_index
from pipeline.places import record_keys
from pipeline.tests.test_pets_boarding import shop
from pipeline.triage import Triage

WORDS = {"수원", "수원시", "영통"}
FACTS = Facts({"동물병원": [], "위탁관리업": []}, "2026-12-24", "미용업")


def near(name, **more):
    return shop(name, "경기도 수원시 영통구", "이의동", **more)


def away(name, **more):
    return shop(name, "경기도 시흥시", "대야동", **more)


def judge(name, grooming=(), boarding=(), lodging=(), elsewhere=()):
    books = {}
    for kind, rows in (("미용업", grooming), ("위탁관리업", boarding)):
        rows = {r["관리번호"]: r for r in rows}
        books[kind] = rows, build_index(rows)
    triage = Triage(WORDS, books, "미용업", [("숙박업", r) for r in lodging], {r["관리번호"]: r for r in elsewhere})
    return decide(name, WORDS, books, "미용업", triage)


def say(name, **books):
    return describe(name, judge(name, **books), FACTS)


def linked(name, **books):
    return bool(record_keys(judge(name, **books)))


class WholeNameElsewhere(unittest.TestCase):
    """다른 업종과 다른 지역은 이름 전체가 같을 때만 잇는다. 아니면 후보로도 보이지 않는다."""

    def nothing(self, name, **books):
        out = say(name, **books)
        self.assertEqual((out["class"], out["detail"], out["candidates"], out["record"], out["other_region"]), ("not_in_ledger", "unverified", [], None, None), name)

    def test_part_of_the_name_is_not_even_a_candidate(self):
        self.nothing("구름펫", boarding=[near("구름나라 놀이터")])
        self.nothing("구름펫", elsewhere=[away("구름나라 놀이터")])

    def test_trade_words_make_a_different_name(self):
        for name, other in (("에이스애견미용학원", "에이스동물병원"), ("코코그루밍", "코코 살롱"), ("펫토피아 애견샵", "펫토피아미용실"),
                            ("그루밍살롱 강아지미용실", "강아지미용실"), ("바닐라애견미용학원", "바닐라 애견샵"), ("날다펫 애견미용학원", "날다펫")):
            self.nothing(name, boarding=[near(other)])
            self.nothing(name, elsewhere=[away(other)])

    def test_a_weaker_step_does_not_look_further(self):
        """업종 말을 떼야 같은 다른 업종 기록이 있으면 다른 지역이나 더 느슨한 단계로 넘어가지 않는다."""
        self.nothing("구름애견미용학원", boarding=[near("구름동물병원")], elsewhere=[away("구름애견미용학원")])

    def test_spaces_marks_company_and_region_words_do_not_count(self):
        for name, other in (("구름나라", "구름나라"), ("수원 구름나라", "(주)구름-나라"), ("구름나라 수원점", "구름나라")):
            self.assertEqual(say(name, boarding=[near(other)])["class"], "other_pet_license", (name, other))
        self.assertEqual(say("구름나라", elsewhere=[away("구름 나라")])["detail"], "other_region")

    def test_two_places_in_other_regions_are_not_told_apart(self):
        self.nothing("구름나라", elsewhere=[away("구름나라"), shop("구름나라", "경기도 광명시", "하안동", ident="2")])
        self.nothing("구름나라 애견", elsewhere=[away("구름나라 애견미용"), shop("구름나라 애견살롱", "경기도 광명시", "하안동")])

    def test_a_school_and_a_salon_of_the_same_trade(self):
        self.nothing("에이스애견미용학원", grooming=[near("에이스 애견살롱")])   # 가르치는 곳과 해 주는 곳
        self.assertEqual(say("에이스 강아지미용실", grooming=[near("에이스 애견살롱")])["class"], "registered_open")


class Unlinked(unittest.TestCase):
    """흔한 말만 겹친 다른 업체의 기록에 이어졌다고 검수에서 나온 이름들. 만들어 둔 자료에서 끊어져 있어야 한다."""
    FOUND = (("grooming", "gg-ansan", "에이스애견미용학원 안산점"), ("grooming", "gangneung", "날다펫 애견미용학원 강릉점"), ("grooming", "cheonan", "코코그루밍"),
             ("grooming", "incheon-bupyeong", "그루밍살롱 강아지미용실"), ("grooming", "incheon", "그루밍살롱 강아지미용실"), ("grooming", "seoul-nowon", "펫토피아 애견샵"),
             ("grooming", "suncheon", "바닐라애견미용학원 순천점"), ("boarding", "gg-gimpo", "김포 뮤즈"))
    SUSPECTED = (("grooming", "gg-uijeongbu", "에이스애견미용학원 의정부점"), ("grooming", "gg-ilsan", "에이스애견미용학원 일산점"), ("grooming", "mokpo", "오즈애견미용학원"),
                 ("grooming", "gg-ansan", "크라운애견미용학원"), ("grooming", "gwangju", "바닐라애견미용학원"), ("grooming", "mokpo", "바닐라애견미용학원 목포점"))
    LODGING = {("boarding", "iksan", "익산 마리"): "익산마리호텔", ("boarding", "daegu", "이시아호텔"): "이시아호텔", ("boarding", "cheongju", "코코호텔"): "코코호텔"}

    def now(self, kind, slug, name):
        file = Path(__file__).parents[2] / "data" / "derived" / f"pets-{kind}" / f"{slug}.json"
        return next(n for n in json.loads(file.read_text(encoding="utf-8"))["names"] if n["name"] == name)

    def test_nothing_is_shown_for_them(self):
        for key in self.FOUND + self.SUSPECTED:
            n = self.now(*key)
            self.assertEqual((n["class"], n["detail"], n["record"], n["other_region"], n["candidates"]), ("not_in_ledger", "unverified", None, None, []), key)

    def test_three_are_the_lodging_of_that_name(self):
        for key, lodging in self.LODGING.items():
            n = self.now(*key)
            self.assertEqual((n["detail"], n["match_level"], n["lodging"]["names"]), ("human_lodging", "manual", [lodging]), key)


class Namesakes(unittest.TestCase):
    """같은 읍면동에 이름이 맞는 영업 기록이 자리만 달리 있으면 빌드가 알린다."""
    ROAD = {"도로명주소": "경기도 수원시 영통구 다른로 * (이의동)"}

    def found(self, name, *rows, manual=False):
        rows = {r["관리번호"]: r for r in rows}
        books = {"미용업": (rows, build_index(rows))}
        triage = Triage(WORDS, books, "미용업", [], {})
        decision = decide(name, WORDS, books, "미용업", triage)
        self.assertEqual(decision[0], "가")
        return len(namesakes(name, WORDS, (*decision[:2], "manual", *decision[3:]) if manual else decision, books, "미용업", triage))

    def test_same_dong_other_address(self):
        a = near("구름나라")
        for other in ("구름 나라", "구름나라 광교점"):
            self.assertEqual(self.found("구름나라", a, near(other, ident="2", **self.ROAD)), 1, other)
        self.assertEqual(self.found("구름나라펫", near("구름나라월드 놀이터"), near("구름나라월드 놀이터", ident="2", **self.ROAD)), 1)   # 일부만 맞은 이름
        self.assertEqual(self.found("구름나라", a, near("구름나라", ident="2", **self.ROAD), manual=True), 0)   # 하나씩 보고 이은 것

    def test_one_place_or_another_name_is_not_told(self):
        a = near("구름나라")
        self.assertEqual(self.found("구름나라", a, near("구름나라", ident="2")), 0)   # 주소까지 같으면 한 곳
        self.assertEqual(self.found("구름나라", a, near("구름나라", ident="2", state="폐업", **self.ROAD), near("구름동산", **self.ROAD)), 0)


class Partial(unittest.TestCase):
    def test_open_place_and_lodging_by_part_of_the_name_stay(self):
        self.assertEqual(say("구름나라펫", grooming=[near("구름나라월드 놀이터")])["class"], "registered_open")
        self.assertEqual(say("구름펫", grooming=[near("구름나라 놀이터")])["class"], "ambiguous")   # 겹친 말이 두 글자뿐이면 후보로만 보인다
        self.assertEqual(say("구름호텔", lodging=[near("구름나라 스테이")])["detail"], "human_lodging")


class OnlyRegionWords(unittest.TestCase):
    def test_region_word_alone_links_nothing(self):
        for name in ("그루밍 수원", "수원애견미용", "수원 애견미용학원", "영통애견", "애견미용 (수원)"):
            self.assertFalse(linked(name, grooming=[near("수원동물병원")]), name)
            self.assertFalse(linked(name, boarding=[near("수원애견호텔", state="폐업")]), name)
        self.assertFalse(linked("수원영통애견", grooming=[near("수원영통 동물병원")]))
        self.assertFalse(linked("이의동 애견미용", grooming=[near("이의동물병원"), near("이의애견")]))
        self.assertFalse(linked("시흥애견", elsewhere=[away("시흥동물병원")]))
        self.assertFalse(linked("수원모텔", lodging=[near("영통모텔")]))

    def test_whole_name_may_still_match(self):
        for name in ("수원애견미용", "수원애견미용 (영통)"):
            self.assertTrue(linked(name, grooming=[near("수원애견미용")]), name)
        self.assertTrue(linked("수원애견미용", grooming=[near("(주)수원 애견미용")]))
        self.assertTrue(linked("수원호텔", lodging=[near("수원 호텔")]))

    def test_names_with_something_left_are_not_touched(self):
        self.assertTrue(linked("수원 구름애견", grooming=[near("구름동물병원")]))
        self.assertTrue(linked("애견미용", grooming=[near("애견미용")]))


class OnlyBranchWords(unittest.TestCase):
    """겹친 말이 지점 이름이나 몇 호점뿐이면 잇지도, 후보로 보이지도 않는다."""

    def empty(self, name, **books):
        out = say(name, **books)
        self.assertEqual((out["class"], out["detail"], out["candidates"]), ("not_in_ledger", "unverified", []), name)

    def test_only_the_number_overlaps(self):
        self.empty("썸바디독스 (2호점)", elsewhere=[away("댕버드스쿨(2호점)", state="폐업")])
        self.empty("썸바디독스 (2호점)", grooming=[near("댕버드스쿨(2호점)")])
        self.empty("썸바디독스 2호점", boarding=[near("댕버드스쿨 2호점")])
        self.empty("썸바디독스 (본점)", grooming=[near("댕버드스쿨(본점)")])

    def test_only_the_branch_name_overlaps(self):
        self.empty("포항여객터미널점", lodging=[near("에이치에비뉴호텔 포항여객터미널점(H·AVENUE HOTEL)")])
        self.empty("퍼피짱 문덕점", lodging=[near("호텔여기어때(포항문덕점)")])
        self.empty("퍼피짱 문덕점", lodging=[near("호텔여기어때(문덕점)")])
        self.empty("퍼피짱 배곧점", grooming=[near("배곧애견")])
        self.empty("배곧애견", grooming=[near("퍼피짱 배곧점")])
        self.empty("퍼피짱 (배곧 1호점)", grooming=[near("구름살롱 (배곧 1호점)")])

    def test_same_trade_name_with_a_branch_still_links(self):
        self.assertTrue(linked("썸바디독스 (2호점)", grooming=[near("썸바디독스 애견유치원(2호점)")]))
        self.assertTrue(linked("구름살롱 배곧점", grooming=[near("구름살롱 애견미용 배곧점")]))
        self.assertTrue(linked("구름나라 문덕점", lodging=[near("호텔구름나라(문덕점)")]))
        self.assertTrue(linked("구름언니 애견", grooming=[near("구름언니 뷰티샵 구름언니점")]))
        self.assertTrue(linked("구름용품점 애견", grooming=[near("멋진 구름용품점")]))   # 지점이 아닌 "…점"
        self.assertTrue(linked("독점", grooming=[near("Dog.(독점)")]))


if __name__ == "__main__":
    unittest.main()
