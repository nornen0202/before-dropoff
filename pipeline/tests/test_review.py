"""12월 29일 외부 검토에서 확인한 사례. 고치기 전 규칙으로는 모두 실패한다. 상호는 검토에 나온 모양을 그대로 옮긴 것이다."""
import unittest

from pipeline import build_pets as B
from pipeline import cross, sources
from pipeline.names import place
from pipeline.quotes import quotes
from pipeline.tests.test_pets_boarding import shop

HERE, BESIDE, AWAY = ("200000", "450000"), ("200010", "450000"), ("203000", "450000")
REGIONS = {"busan": {"id": 1, "slug": "busan", "parent_id": None, "name_ko": "부산광역시"}}


def row(name, dong="우동", gu="해운대구", spot=HERE, shut="", **more):
    return shop(name, f"부산광역시 {gu}", dong, "폐업" if shut else "영업/정상", spot, ident=f"{name}/{dong}/{shut}", **{"폐업일자": shut, **more})


def read(name, *grooming, boarding=(), lodging=(), vets=(), text=""):
    """부산 미용 질문 하나에 그 이름이 나왔을 때 화면에 쓰는 결과."""
    ledgers = {k: [] for k in (*sources.PET, *sources.LODGING)}
    ledgers.update({"미용업": list(grooming), "위탁관리업": list(boarding), "숙박업": list(lodging), "동물병원": list(vets)})
    item = {"question": {"slug": "busan", "text": "x"}, "week_start": "2026-12-27", "responses": [{"model_id": "a", "response_text": text}],
            "entities": [{"id": "1", "name": name}], "cells_4w": {"from_week": "x", "cells": [{"entity_id": "1", "model_id": "a", "mentions": 1}]}}
    data, _ = B.build_region("grooming", "busan", item, REGIONS, {"busan": {"부산"}}, ledgers, B.Facts(ledgers, "2026-12-24"), {})
    return data


def said(name, *grooming, **more):
    """(분류, 까닭, 이은 등록 이름 또는 후보 이름들)."""
    n = read(name, *grooming, **more)["names"][0]
    return n["detail"] or n["class"], n["ambiguous_reason"], n["record"]["name"] if n["record"] else sorted(c["name"] for c in n["candidates"])


GONE = ("unverified", None, [])


class OpenShopIsNotClosed(unittest.TestCase):
    """영업 중인 가게가 폐업으로 보이지 않는다."""

    def test_registered_again_at_the_same_spot_with_a_trade_word(self):
        self.assertEqual(said("뽀독", row("뽀독", shut="2021-01-26"), row("뽀독 애견 미용")), ("registered_open", None, "뽀독 애견 미용"))

    def test_registered_again_without_the_branch(self):
        self.assertEqual(said("벨르시앙 우동점", row("벨르시앙 우동점", shut="2022-02-22"), row("벨르시앙")), ("registered_open", None, "벨르시앙"))

    def test_an_open_record_elsewhere_leaves_it_undecided(self):
        closed = row("모모", "우동", shut="2026-06-01")
        self.assertEqual(said("모모", closed, row("모모 애견미용", "좌동", spot=AWAY)), ("ambiguous", "open_too", ["모모", "모모 애견미용"]))

    def test_closed_records_of_another_trade_do_not_hide_an_open_one(self):
        self.assertEqual(self.sold("둘리애견", row("둘리애견 동물미용업", "중동", spot=AWAY)), ("ambiguous", "open_too", ["둘리애견", "둘리애견", "둘리애견 동물미용업"]))

    def sold(self, name, *grooming):
        ledgers = {k: [] for k in (*sources.PET, *sources.LODGING)}
        ledgers.update({"미용업": list(grooming), "판매업": [row(name, d, spot=("", ""), shut="2018-01-02") for d in ("우동", "좌동")]})
        item = {"question": {"slug": "busan", "text": "x"}, "week_start": "2026-12-27", "responses": [{"model_id": "a", "response_text": ""}],
                "entities": [{"id": "1", "name": name}], "cells_4w": {"from_week": "x", "cells": [{"entity_id": "1", "model_id": "a", "mentions": 1}]}}
        n = B.build_region("grooming", "busan", item, REGIONS, {"busan": {"부산"}}, ledgers, B.Facts(ledgers, "2026-12-24"), {})[0]["names"][0]
        return n["class"], n["ambiguous_reason"], sorted(c["name"] for c in n["candidates"])

    def test_the_city_name_is_not_a_branch(self):
        closed, open_ = row("야옹아 멍멍해봐", shut="2020-10-22"), row("야옹아 멍멍해봐 좌동점", "좌동", spot=AWAY)
        self.assertEqual(said("야옹아멍멍해봐 부산점", closed, open_)[:2], ("ambiguous", "open_too"))

    def test_other_trade_open_at_the_same_spot_is_told(self):
        place_ = read("맘바이 우동점", row("맘바이 우동점", shut="2025-01-02"), boarding=[row("맘바이 센텀본점")])["places"][0]
        self.assertEqual((place_["class"], place_.get("other_open_ledgers")), ("registered_not_open", ["위탁관리업"]))

    def test_the_same_long_name_a_short_walk_away(self):
        near, far = (row("달빛별관 강아지유치원", dong, spot=s) for dong, s in (("좌동", ("200200", "450000")), ("중동", AWAY)))
        old = row("달빛별관 강아지 유치원", shut="2025-01-02")
        self.assertTrue(cross.same_registration_name(old, near))
        self.assertFalse(cross.same_registration_name(old, far))

    def test_spacing_only(self):
        """띄어쓰기만 다른 영업 중 기록이 지점 이름을 뗀 다른 구의 기록보다 먼저다."""
        self.assertEqual(said("독크루 북구점", row("독크루", "수완동", "강서구", AWAY), row("독크루북구점", "매곡동", "북구")), ("registered_open", None, "독크루북구점"))


class NotAnotherShop(unittest.TestCase):
    """다른 가게라고 볼 근거가 있거나 이름이 조금만 겹치면 잇지 않는다."""

    def test_two_letters_in_front_are_only_a_candidate(self):
        self.assertEqual(said("제이펫살롱", row("제이앤독 애견샵")), ("ambiguous", None, ["제이앤독 애견샵"]))

    def test_a_common_word_is_not_a_name(self):
        self.assertEqual(said("부산애견사", row("산곡 애견사랑", "산곡동")), GONE)

    def test_the_place_in_the_name_differs_from_the_address(self):
        self.assertEqual(said("모모펫살롱 (우동)", row("모모", "좌동"), row("다른집")), ("ambiguous", "place_differs", ["모모"]))
        self.assertEqual(said("모모펫살롱 (우동)", row("모모"), row("다른집", "좌동"))[0], "registered_open")

    def test_main_shop_is_not_the_mall_branch(self):
        self.assertEqual(said("오십케이 본점", row("오십케이 스타필드직영점")), GONE)

    def test_station_branch_is_not_the_town_branch(self):
        self.assertEqual(said("브라운독 부산역점", row("브라운독 부산우동점"))[0], "unverified")

    def test_a_school_is_not_a_salon(self):
        self.assertEqual(said("벨라루시 애견미용학원", row("벨라루시 펫살롱")), GONE)

    def test_several_branches(self):
        both = row("옐레드 부산우동점"), row("옐레드 부산 좌동점", "좌동", spot=AWAY)
        self.assertEqual(said("옐레드", *both), ("ambiguous", "several", ["옐레드 부산 좌동점", "옐레드 부산우동점"]))

    def test_the_city_name_after_the_shop_does_not_pick_one(self):
        both = row("올리스24 부산"), row("올리스24 펫호텔", "좌동", spot=AWAY)
        self.assertEqual(said("올리스24 부산", *both)[:2], ("ambiguous", "several"))
        both = both[0], row("올리스24 셀프워시엔호텔", "좌동", spot=AWAY)   # 일부만 맞는 이름이라도 같다
        self.assertEqual(said("올리스24 부산", *both)[:2], ("ambiguous", "several"))

    def test_villages_in_one_town_are_different_places(self):
        one, two = (row("구름살롱", f"기장읍 {ri}", "기장군", ("", "")) for ri in ("대라리", "청강리"))
        self.assertNotEqual(place(one), place(two))
        self.assertEqual(said("구름살롱", one, two)[:2], ("ambiguous", "several"))

    def test_same_dong_but_far_apart(self):
        self.assertEqual(said("구름살롱", row("구름살롱"), {**row("구름살롱", spot=AWAY), "관리번호": "2"})[:2], ("ambiguous", "several"))


class Around(unittest.TestCase):
    def test_a_name_spaced_differently_ends_the_block(self):
        item = {"responses": [{"model_id": "a", "response_text": "- 하이멍: 가위컷을 해요.\n- 컴피포우 (야당동): 대형견도 받아요."}]}
        self.assertEqual(quotes("하이멍", item, ["하이멍", "컴피 포우"]), [])

    def test_nearest_vet_is_one_you_can_visit(self):
        vets = row("부산가축병원", spot=BESIDE), row("바다 출장진료 동물병원", spot=BESIDE), row("하늘동물병원", spot=AWAY)
        self.assertEqual(read("구름살롱", row("구름살롱"), vets=vets)["names"][0]["record"]["nearest_vet"]["name"], "하늘동물병원")

    def test_a_vet_whose_name_only_looks_like_a_large_animal_clinic(self):
        self.assertTrue(all(B.visitable(row(n)) for n in ("현대동물병원", "해운대동물메디컬센터", "김영대 동물병원")))
        self.assertFalse(B.visitable(row("건국 대동물병원")))

    def test_a_record_without_a_lot_address_is_still_the_same_place(self):
        a, b = row("둘리애견", spot=("", "")), row("둘리애견", spot=("", ""), 지번주소="")
        self.assertEqual(place(a), place(b))

    def test_sejong_has_no_district(self):
        self.assertEqual(B.district({"도로명주소": "세종특별자치시 한누리대로 1 (나성동)", "지번주소": ""}), "세종특별자치시")


if __name__ == "__main__":
    unittest.main()
