"""지점 이름 읽기와 충돌: 두 이름에 모두 지점이 있고 서로 다르면 어느 단계에서도 잇지 않는다."""
import json
import unittest
from collections import Counter
from pathlib import Path

from pipeline.build_pets import CLOSED_UNCLEAR, OPEN_TOO, PLACE_DIFFERS, SEVERAL, Facts, describe
from pipeline.build_pets import decide as settle
from pipeline.names import branch, branch_compatible, branch_in_doubt, branch_relation, build_index, classify
from pipeline.tests.test_pets_boarding import resolve, shop
from pipeline.triage import Triage


def same(name, registered, area="서울특별시 강남구", dong="역삼동"):
    return branch_compatible(name, shop(registered, area, dong))


def decide(name, *rows):
    rows = {r["관리번호"]: r for r in rows}
    mark, step, _, row = classify(name, (), {"미용업": (rows, build_index(rows))}, "미용업")
    return mark, row and row["사업장명"]


class EveryStep(unittest.TestCase):
    def test_closed_other_branch(self):
        wrong = shop("구름살롱 논현점", state="폐업")
        self.assertEqual(decide("구름살롱 역삼점", wrong), ("라", None))
        self.assertEqual(decide("구름살롱 논현점", wrong), ("나", "구름살롱 논현점"))

    def test_right_branch_is_found_among_others_and_at_a_later_step(self):
        others = shop("구름 논현점", dong="논현동"), shop("구름 펫살롱 미용실 역삼점", dong="역삼동")
        self.assertEqual(decide("구름 역삼점", *others), ("가", "구름 펫살롱 미용실 역삼점"))   # 1단계에는 논현점뿐이다

    def test_other_region(self):
        self.assertEqual(resolve("구름살롱 역삼점", elsewhere=[shop("구름살롱 논현점")])[1], "unverified")
        self.assertEqual(resolve("구름살롱 논현점", elsewhere=[shop("구름살롱 논현점")])[1], "other_region")

    def test_lodge(self):
        self.assertEqual(resolve("구름호텔 역삼점", lodging=[shop("구름호텔 논현점")])[1], "unverified")
        self.assertEqual(resolve("구름호텔 논현점", lodging=[shop("구름호텔 논현점")])[1], "human_lodging")

    def test_partial_even_when_the_address_fits(self):
        self.assertEqual(resolve("구름 역삼점", boarding=[shop("구름하우스 논현점")])[1], "unverified")
        self.assertEqual(resolve("구름 역삼점", boarding=[shop("구름하우스 역삼점")])[:3], ("가", None, "partial"))


def decision(name, *rows, lodging=(), elsewhere=()):
    books = {}
    for kind, mine in (("위탁관리업", ()), ("미용업", rows)):
        mine = {r["관리번호"]: r for r in mine}
        books[kind] = mine, build_index(mine)
    words = {"수원", "경기"}
    triage = Triage(words, books, "미용업", [("숙박업", r) for r in lodging], {r["관리번호"]: r for r in elsewhere})
    return settle(name, words, books, "미용업", triage)


def final(name, *rows, **more):
    """앞부분 관계까지 본 마지막 결과: (분류, 세분, match_level, 이은 등록 이름 또는 후보 이름들)."""
    mark, detail, level, _, _, proof = decision(name, *rows, **more)
    if isinstance(proof, list):
        proof = sorted((r[1] if isinstance(r, tuple) else r)["사업장명"] for r in proof)
    return mark, detail, level, proof["사업장명"] if isinstance(proof, dict) else proof


def shown(name, *rows, **more):
    """화면에 쓸 결과: (분류, 까닭, 이은 등록 이름, 후보 이름들)."""
    empty = {k: [] for k in ("동물병원", "위탁관리업")}
    n = describe(name, decision(name, *rows, **more), Facts(empty, "2026-12-24"))
    return n["class"], n["ambiguous_reason"], n["record"] and n["record"]["name"], [c["name"] for c in n["candidates"]]


def suwon(name, dong="이의동", **more):
    return shop(name, "경기도 수원시 영통구", dong, **more)


class ClosedLabel(unittest.TestCase):
    """폐업·말소라고 표시하는 조건. 영업 중 기록에 이어지는 것은 바뀌지 않는다."""

    def check(self, name, registered, sure):
        closed = ("registered_not_open", None, registered, []) if sure else ("ambiguous", CLOSED_UNCLEAR, None, [registered])
        self.assertEqual(shown(name, suwon(registered, state="폐업")), closed, (name, registered))
        self.assertEqual(shown(name, suwon(registered)), ("registered_open", None, registered, []), (name, registered))

    def test_same_branch_or_no_branch_on_either_side_is_closed(self):
        self.check("구름살롱 광교점", "구름살롱 광교점", True)
        self.check("구름 살롱", "구름살롱", True)
        self.check("구름살롱 본점", "구름살롱", True)   # 본점은 자리를 말하지 않아 지점 이름으로 읽지 않는다

    def test_branch_on_one_side_only(self):
        self.check("구름살롱", "구름살롱 광교점", False)
        self.check("구름살롱 광교점", "구름살롱", False)
        self.check("구름살롱 2호점", "구름살롱", False)

    def test_prefix_and_partial_matches(self):
        self.check("구름살롱 수원점", "구름살롱 수원광교점", False)
        self.assertEqual(shown("구름", suwon("구름하우스", state="폐업")), ("ambiguous", CLOSED_UNCLEAR, None, ["구름하우스"]))
        self.assertEqual(shown("구름", suwon("구름하우스")), ("ambiguous", None, None, ["구름하우스"]))   # 두 글자가 앞부분으로만 겹치면 영업 중이어도 후보로만 보인다
        self.check("구름 광교점", "구름하우스 광교점", False)

    def test_candidate_tells_when_it_closed(self):
        row = {**suwon("구름살롱 광교점", state="폐업"), "상세영업상태명": "폐업", "폐업일자": "2025-04-10"}
        n = describe("구름살롱", decision("구름살롱", row), Facts({"동물병원": [], "위탁관리업": []}, "2026-12-24"))
        self.assertEqual((n["candidates"][0]["status"], n["candidates"][0]["closed_on"], n["candidates"][0]["open"]), ("폐업", "2025-04-10", False))


    def test_every_closed_label_in_the_json(self):
        """만들어 둔 자료의 폐업·말소 이름은 모두 지점까지 맞거나 하나씩 대조해 확인한 것이다."""
        closed, seen = 0, Counter()
        for file in (Path(__file__).parents[2] / "data" / "derived").glob("pets-*/*.json"):
            for n in json.loads(file.read_text(encoding="utf-8"))["names"] if file.name != "index.json" else ():
                if n["class"] == "registered_not_open":
                    closed += 1
                    row = {"사업장명": n["record"]["name"], "도로명주소": n["record"]["address"], "지번주소": n["record"]["address"]}
                    self.assertTrue(n["match_level"] == "manual" or n["match_level"] == "exact" and not branch_in_doubt(n["name"], row), n["name"])
                if n["ambiguous_reason"]:
                    seen[n["ambiguous_reason"]] += 1
                    self.assertEqual((n["class"], n["record"], n["other_region"]), ("ambiguous", None, None), n["name"])
                    self.assertTrue(n["candidates"], n["name"])   # 무엇과 비슷했는지 화면에 보여 준다
                if n["ambiguous_reason"] == CLOSED_UNCLEAR:
                    self.assertFalse(n["candidates"][0]["open"], n["name"])
                if n["match_level"] == "partial":   # 이름이 일부만 맞는 다른 업종·다른 지역은 잇지 않는다
                    self.assertNotEqual((n["class"], n["detail"]), ("other_pet_license", None), n["name"])
                    self.assertNotEqual(n["detail"], "other_region", n["name"])
        self.assertTrue(closed)
        self.assertEqual(set(seen), {CLOSED_UNCLEAR, PLACE_DIFFERS, OPEN_TOO, SEVERAL})


class BranchFirst(unittest.TestCase):
    """이름에 지점이 있으면 같은 지점, 앞부분만 같은 지점, 지점 없는 기록 순으로 본다."""
    NONE = suwon("구름살롱", state="폐업")
    NEAR = suwon("구름살롱 수원광교점", state="폐업")

    def test_a_same_branch_at_a_later_step_beats_a_closed_record_without_branch(self):
        right = suwon("구름 살롱 애견미용실 수원점", "우만동")
        self.assertEqual(final("구름살롱 수원점", self.NONE, self.NEAR, right), ("가", None, "exact", "구름 살롱 애견미용실 수원점"))
        self.assertEqual(final("구름살롱 수원점", self.NONE, right), ("가", None, "exact", "구름 살롱 애견미용실 수원점"))

    def test_b_two_prefix_candidates_stay_undecided(self):
        for dong in ("이의동", "영통동"):
            rows = self.NONE, self.NEAR, suwon("구름살롱 수원영통점", dong, state="폐업")
            self.assertEqual(final("구름살롱 수원점", *rows), ("마", None, "partial", ["구름살롱 수원광교점", "구름살롱 수원영통점"]))
            self.assertEqual(shown("구름살롱 수원점", *rows)[0], "ambiguous")

    def test_c_place_before_the_number_is_read(self):
        wrong = suwon("구름살롱 영통 1호점", "영통동", state="폐업")
        self.assertEqual(final("구름살롱 광교 1호점", wrong), ("라", "unverified", None, None))
        self.assertEqual(final("구름살롱 광교 1호점", wrong, suwon("구름살롱 광교점"))[0], "라")   # 띄어 쓴 "1호점"은 ④단계가 등록 이름에서도 찾는다
        self.assertEqual(final("구름살롱 광교1호점", wrong, suwon("구름살롱 광교점")), ("가", None, "partial", "구름살롱 광교점"))

    def test_place_and_number_against_a_bare_number_is_not_called_closed(self):
        for name in ("구름살롱 수원 1호점", "구름살롱 수원1호점"):
            self.assertEqual(shown(name, suwon("구름살롱 1호점", state="폐업"))[:2], ("ambiguous", CLOSED_UNCLEAR), name)
        self.assertEqual(shown("구름살롱 1호점", suwon("구름살롱 1호점", state="폐업"))[0], "registered_not_open")
        self.assertEqual(final("구름살롱 1호점", suwon("구름살롱 2호점", state="폐업"))[0], "라")

    def test_only_a_record_without_branch(self):
        self.assertEqual(shown("구름살롱 수원점", self.NONE)[:2], ("ambiguous", CLOSED_UNCLEAR))
        self.assertEqual(final("구름살롱 수원점", suwon("구름살롱")), ("가", None, "exact", "구름살롱"))

    def test_branch_goes_before_step_and_state(self):
        """순서의 대가: 지점 없는 영업 중 기록이 상호가 그대로 맞아도, 지점이 맞는 쪽을 먼저 본다."""
        self.assertEqual(shown("구름살롱 수원점", suwon("구름살롱"), self.NEAR)[:2], ("ambiguous", CLOSED_UNCLEAR))
        other = suwon("구름살롱하우스 수원점", "우만동")
        self.assertEqual(final("구름살롱 수원점", suwon("구름살롱"), other), ("가", None, "partial", "구름살롱하우스 수원점"))

    def test_reading_the_number(self):
        for name, want in (("구름살롱 광교 1호점", ({"광교"}, 1)), ("구름살롱 광교1호점", ({"광교"}, 1)), ("구름살롱 광교점 1호점", ({"광교"}, 1)),
                           ("구름살롱(광교 1호점)", ({"광교"}, 1)), ("구름살롱 광교 애견미용 1호점", ({"광교"}, 1)), ("구름살롱 1호점", (set(), 1)),
                           ("부산 강아지분양 브라비펫 2호점", (set(), 2)), ("구름 게스트하우스 2호점", (set(), 2)), ("주식회사 구름 7호점", (set(), 7)),
                           ("송도1호점 구름", (set(), None))):
            self.assertEqual(branch(name), (frozenset(want[0]), want[1]), name)
        self.assertFalse(same("구름살롱 송도1호점", "구름살롱 송도2호점"))
        self.assertFalse(same("구름살롱 송도 1호점", "구름살롱 송도 2호점"))
        self.assertEqual(branch_relation("구름살롱 광교 1호점", suwon("구름살롱 광교점")), "prefix")


class Prefix(unittest.TestCase):
    """한쪽 지점 이름이 다른 쪽의 앞부분일 때."""

    def test_the_only_candidate_is_a_partial_match(self):
        self.assertEqual(final("구름살롱 수원점", suwon("구름살롱 수원광교점")), ("가", None, "partial", "구름살롱 수원광교점"))
        self.assertEqual(final("구름살롱 수원하이츠점", suwon("구름살롱 수원점")), ("가", None, "partial", "구름살롱 수원점"))
        self.assertEqual(final("구름살롱 송도점", suwon("구름살롱 송도1호점")), ("가", None, "partial", "구름살롱 송도1호점"))

    def test_the_same_branch_comes_first_at_any_step(self):
        near = suwon("구름살롱 수원광교점")
        self.assertEqual(final("구름살롱 수원점", near, suwon("구름살롱 수원점", "우만동")), ("가", None, "exact", "구름살롱 수원점"))
        self.assertEqual(final("구름살롱 수원점", near, suwon("구름살롱 수원점", "우만동", state="폐업")), ("나", None, "exact", "구름살롱 수원점"))
        self.assertEqual(final("구름 수원점", near, suwon("구름하우스 수원점", "우만동")), ("가", None, "partial", "구름하우스 수원점"))
        away = shop("구름살롱 수원점", "경기도 화성시", "병점동")
        self.assertEqual(final("구름살롱 수원점", near, elsewhere=[away])[1:], ("other_region", "exact", "구름살롱 수원점"))

    def test_two_candidates_are_left_undecided(self):
        both = ("마", None, "partial", ["구름살롱 수원광교점", "구름살롱 수원영통점"])
        gwanggyo = suwon("구름살롱 수원광교점")
        self.assertEqual(final("구름살롱 수원점", gwanggyo, suwon("구름살롱 수원영통점", "영통동")), both)
        self.assertEqual(final("구름살롱 수원점", gwanggyo, suwon("구름살롱 수원영통점", "영통동", state="폐업")), both)   # 하나가 폐업이어도
        self.assertEqual(final("구름살롱 수원점", gwanggyo, suwon("구름살롱 수원영통점")), both)   # 같은 동이어도
        later = suwon("구름 살롱 애견미용실 수원영통점", "영통동")   # 다음 단계에서 나오는 후보도 센다
        self.assertEqual(final("구름살롱 수원점", gwanggyo, later)[0], "마")

    def test_the_same_place_registered_twice_is_one(self):
        old = suwon("구름살롱 수원광교점", ident="1", state="폐업")
        self.assertEqual(final("구름살롱 수원점", old, suwon("구름살롱 수원광교점", ident="2")), ("가", None, "partial", "구름살롱 수원광교점"))

    def test_lodging(self):
        self.assertEqual(final("구름호텔 유성점", lodging=[suwon("구름호텔 유성온천역점")]),
                         ("라", "human_lodging", "partial", ["구름호텔 유성온천역점"]))

    def test_no_shared_letters_is_still_blocked(self):
        self.assertEqual(final("구름살롱 부산점", shop("구름살롱 해운대점", "부산광역시 해운대구", "우동"))[:2], ("라", "unverified"))
        self.assertEqual(final("구름살롱 역삼점", shop("구름살롱 논현점", state="폐업"))[:2], ("라", "unverified"))

    def test_gwangmyeong_the_one_known_risk(self):
        """등록 자료에서 앞부분 관계인데 다른 곳인 쌍. 둘 다 있으면 똑같은 쪽에 잇고, 하나뿐이면 부분 일치로 잘못 이을 수 있다."""
        one, other = (shop(f"마이뷰티독 {b}점", "경기도 광명시", d) for b, d in (("광명", "철산동"), ("광명소하", "소하동")))
        self.assertEqual(final("마이뷰티독 광명점", one, other)[2:], ("exact", "마이뷰티독 광명점"))
        self.assertEqual(final("마이뷰티독 광명소하점", one, other)[2:], ("exact", "마이뷰티독 광명소하점"))
        self.assertEqual(final("마이뷰티독 광명점", other), ("가", None, "partial", "마이뷰티독 광명소하점"))

    def test_a_name_without_a_branch_is_not_touched(self):
        rows = suwon("구름살롱 수원광교점"), suwon("구름살롱 수원영통점", "영통동")
        self.assertEqual(final("구름살롱", rows[0]), ("가", None, "exact", "구름살롱 수원광교점"))
        self.assertEqual(final("구름살롱", *rows)[:3], ("마", None, "exact"))


class Reading(unittest.TestCase):
    def test_relations(self):
        for asked, found, relation in (("역삼점", "역삼역점", "same"), ("수원점", "수원광교점", "prefix"), ("송도점", "송도1호점", "prefix"),
                                       ("1호점", "논현점", "free"), ("본점", "논현점", "clash"), ("본점", "강남본점", "free"), ("역삼점", "논현점", "clash"),
                                       ("송도1호점", "송도2호점", "clash"), ("1호점", "1호점", "same")):
            self.assertEqual(branch_relation(f"구름살롱 {asked}", suwon(f"구름살롱 {found}")), relation, (asked, found))

    def test_one_side_without_a_branch_is_left_to_the_other_rules(self):
        self.assertTrue(same("구름살롱", "구름살롱 논현점"))
        self.assertTrue(same("구름살롱 논현점", "구름살롱"))

    def test_words_that_do_not_name_a_branch(self):
        for word in ("직영점", "전문점", "백화점", "1호점"):
            self.assertTrue(same(f"구름살롱 {word}", "구름살롱 논현점"), word)
        self.assertEqual(branch("구름살롱 강남본점")[0], {"강남"})

    def test_numbered_branches(self):
        self.assertFalse(same("구름살롱 1호점", "구름살롱 2호점"))
        self.assertFalse(same("구름살롱 송도2호점", "구름살롱 송도1호점"))

    def test_same_branch_written_differently(self):
        self.assertTrue(same("구름살롱 역삼점", "구름살롱 역삼역점"))
        self.assertTrue(same("구름살롱 대전 문지점", "구름살롱 대전문지점", "대전광역시 유성구", "문지동"))   # "문지점"은 "문"의 지점이 아니다
        self.assertTrue(same("구름살롱 금곡점", "구름살롱 수원금곡점", "경기도 수원시 권선구", "금곡동"))
        self.assertTrue(same("구름살롱 광주서구점", "구름살롱 서구점", "전남광주통합특별시 서구", "쌍촌동"))
        self.assertFalse(same("구름살롱 수원금곡점", "구름살롱 금곡점", "부산광역시 북구", "금곡동"))   # 다른 도시의 이름은 떼지 않는다

    def test_brackets_and_trailing_words(self):
        self.assertFalse(same("구름살롱(역삼점)", "구름살롱 논현점 (CLOUD)"))
        self.assertFalse(same("구름살롱 역삼점 애견미용", "구름살롱 논현점"))
        self.assertTrue(same("구름살롱(논현점)", "구름살롱 논현점 애견호텔"))

    def test_known_limits(self):
        """아직 이렇게 동작한다는 기록이다."""
        self.assertEqual(branch("구름살롱역삼점"), (set(), None))   # 붙여 쓴 지점은 읽지 않는다
        self.assertFalse(same("구름살롱 부산점", "구름살롱 해운대점", "부산광역시 해운대구", "우동"))


if __name__ == "__main__":
    unittest.main()
