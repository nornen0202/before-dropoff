"""두 등록 자료의 교차: 같은 자리와 비슷한 이름."""
import unittest

from pipeline import build_pets as B
from pipeline import cross, sources
from pipeline.tests.test_pets_boarding import shop

HERE, NEAR, FAR = ("200000", "450000"), ("200020", "450000"), ("200021", "450000")


class Alike(unittest.TestCase):
    def test_trade_words_and_spacing_do_not_matter(self):
        for a, b in (("멈무미용실", "멈무유치원"), ("미미펫 그루밍샵", "미미펫 그루밍 샵"), ("도그유토피아 살롱", "도그유토피아"),
                     ("(주)가나독", "가나독 애견호텔")):
            self.assertTrue(cross.alike(a, b), (a, b))

    def test_other_names_and_one_letter_cores(self):
        for a, b in (("멈무미용실", "가나독 유치원"), ("독 미용실", "독스 애견호텔")):
            self.assertFalse(cross.alike(a, b), (a, b))


class SameSpot(unittest.TestCase):
    def test_coordinates_decide_when_both_have_them(self):
        self.assertTrue(cross.same_spot(shop("a", spot=HERE), shop("b", dong="논현동", spot=NEAR)))
        self.assertFalse(cross.same_spot(shop("a", spot=HERE), shop("b", spot=FAR)))

    def test_address_is_used_only_without_coordinates(self):
        self.assertTrue(cross.same_spot(shop("a", spot=HERE), shop("b")))
        self.assertFalse(cross.same_spot(shop("a"), shop("b", dong="논현동")))
        blank = {"도로명주소": "", "지번주소": ""}
        self.assertFalse(cross.same_spot(shop("a", **blank), shop("b", **blank)))


class Twins(unittest.TestCase):
    def test_needs_open_and_same_spot_and_alike(self):
        me = shop("가나독 미용실", spot=HERE)
        good = shop("가나독 유치원", spot=HERE)
        others = [good, shop("가나독 호텔", spot=HERE, state="폐업"), shop("가나독 호텔", spot=FAR), shop("다라독 호텔", spot=HERE)]
        self.assertEqual(cross.twins(me, others), [good])

    def test_both_directions(self):
        groom, board = shop("가나독 미용실", spot=HERE), shop("가나독 유치원", spot=HERE)
        ledgers = {"위탁관리업": [board], "미용업": [groom]}
        self.assertEqual(B.also_registered(groom, "grooming", ledgers), ["boarding"])
        self.assertEqual(B.also_registered(board, "boarding", ledgers), ["grooming"])
        self.assertEqual(B.also_registered(shop("다라독", spot=HERE), "grooming", ledgers), [])



class ClosedOther(unittest.TestCase):
    def test_new_region_and_controls(self):
        def entry(name="달빛 별관", dong="신동", phone="063-123-4567", state="영업/정상", spot=FAR):
            return shop(name, "전북특별자치도 익산시", dong, state=state, spot=spot, 전화번호=phone)
        row = entry("달빛별관", state="폐업", spot=HERE)
        for alt, ok in [(entry(), True), (entry(phone="", spot=NEAR), True), (entry(state="폐업"), False),
                        (entry(dong="모현동"), False), (entry(phone=""), False),
                        (entry(name="달빛별관 본점", spot=HERE), False)]:
            self.assertEqual(cross.same_registration_name(row, alt), ok)
        vet, groom, board, shut = ({k: [entry(state=state), entry(state=state)]} for k, state in (
            ("동물병원", "영업/정상"), ("미용업", "영업/정상"), ("위탁관리업", "영업/정상"), ("동물병원", "폐업")))
        for kind, status, ledgers, expected in [
                ("grooming", "폐업", {**vet, **groom}, ["동물병원"]), ("grooming", "말소", {**vet, **groom}, ["동물병원"]),
                ("grooming", "휴업", {**vet, **groom}, []), ("grooming", "폐업", board, ["위탁관리업"]),
                ("boarding", "폐업", vet, ["동물병원"]), ("boarding", "폐업", groom, ["미용업"]),
                ("boarding", "말소", {**vet, **groom, **board}, [k for k in sources.PET if k in ("동물병원", "미용업")]),
                ("boarding", "휴업", {**vet, **groom}, []),
                ("boarding", "폐업", board, []),   # 자기 업종의 다른 영업 기록은 다른 업종이 아니다
                ("grooming", "폐업", groom, []),
                ("boarding", "폐업", shut, []), ("boarding", "폐업", {}, []),
                ("boarding", "폐업", {"미용업": [entry(name="달빛별관 본점", spot=HERE)]}, ["미용업"]),   # 이름이 조금 달라도 같은 자리면 알린다
                ("boarding", "폐업", {"미용업": [entry(name="달빛별관 본점", phone="")]}, [])]:
            with self.subTest(kind=kind, status=status, ledgers=list(ledgers)):
                p = {"class": "registered_not_open", "record": {"status": status}}
                B.annotate_closed(p, row, kind, ledgers)
                self.assertEqual(p.pop("other_open_ledgers", []), expected)
                self.assertEqual(p, {"class": "registered_not_open", "record": {"status": status}})
        for other in ("registered_open", "other_pet_license"):
            p = {"class": other, "record": {"status": "폐업"}}
            B.annotate_closed(p, row, "boarding", vet)
            self.assertNotIn("other_open_ledgers", p)


if __name__ == "__main__":
    unittest.main()
