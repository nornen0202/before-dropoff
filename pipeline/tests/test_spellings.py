"""미연결 이름의 표기를 다시 보더라도 지역·업종·지점과 영업 상태는 그대로 지킨다."""
import unittest

from pipeline.spellings import located
from pipeline.tests.test_pets_boarding import shop
from pipeline.tests.test_review import GONE, row, said


class WholeName(unittest.TestCase):
    def test_spelled_out_in_either_direction(self):
        for asked, found in [("파란별독", "파란별 DOG"), ("Hello 달빛", "헬로달빛"),
                             ("하늘더도그", "하늘TheDog"), ("나무리", "NAMURI")]:
            with self.subTest(asked=asked):
                self.assertEqual(said(asked, row(found)), ("registered_open", None, found))

    def test_short_common_or_incomplete(self):
        for asked, found in [("나무", "NAMU"), ("해피도그", "Happy Dog"), ("도그펫", "Dog Pet"),
                             ("블루밍독", "블루밍DogXYZ"), ("우리별독", "우리별Dog 호텔")]:
            with self.subTest(asked=asked):
                self.assertEqual(said(asked, row(found)), GONE)

    def test_one_record_only(self):
        self.assertEqual(said("하늘빛독", row("하늘빛 DOG"), row("하늘빛dog", "좌동")), GONE)
        self.assertEqual(said("하늘빛독", row("하늘빛 DOG"), row("하늘빛dog", "좌동", shut="2026-01-01")), GONE)

    def test_never_replaces_an_existing_link(self):
        self.assertEqual(said("하늘빛독", row("하늘빛 DOG"), row("하늘빛독 미용실")), ("registered_open", None, "하늘빛독 미용실"))

    def test_only_here_open_and_same_trade(self):
        self.assertEqual(said("하늘빛독", row("하늘빛 DOG", shut="2026-01-01")), GONE)
        self.assertEqual(said("하늘빛독", boarding=[row("하늘빛 DOG")]), GONE)
        self.assertEqual(said("하늘빛독", shop("하늘빛 DOG")), GONE)
        self.assertEqual(said("하늘빛독 좌동점", row("하늘빛 DOG 우동점")), GONE)
        self.assertEqual(said("부산도그", row("부산 DOG")), GONE)

    def test_no_link_from_trade_place_or_branch_alone(self):
        self.assertEqual(said("에이스애견미용학원", vets=[row("에이스동물병원")]), GONE)
        self.assertEqual(said("배방애견", vets=[row("배방동물병원", "배방읍")]), GONE)
        self.assertEqual(said("썸바디독스 (2호점)", row("댕버드스쿨(2호점)")), GONE)


class LocatedTitle(unittest.TestCase):
    def test_description_needs_a_location(self):
        for asked, found in [("하늘빛스쿨", "하늘빛"), ("노을빛트레이닝센터", "노을빛(NOEL)"),
                             ("하늘빛독 애견미용실", "하늘빛 DOG"), ("달빛꼬리별&작은도서관", "달빛꼬리별")]:
            with self.subTest(asked=asked):
                self.assertEqual(said(asked, row(found), text=asked), GONE)
                self.assertEqual(said(asked, row(found), text=f"{asked} (우동)"), ("registered_open", None, found))

    def test_no_selection_by_address_among_several(self):
        for second in [row("하늘빛", "좌동"), row("하늘빛 좌동점", "좌동"), row("하늘빛", "좌동", shut="2025-07-01")]:
            with self.subTest(second=second["사업장명"]):
                self.assertEqual(said("하늘빛스쿨", row("하늘빛"), second, text="하늘빛스쿨 (우동)"), GONE)

    def test_does_not_cross_status_trade_or_location(self):
        text = "하늘빛스쿨 (우동)"
        self.assertEqual(said("하늘빛스쿨", row("하늘빛", shut="2025-07-01"), text=text), GONE)
        self.assertEqual(said("하늘빛스쿨", boarding=[row("하늘빛")], text=text), GONE)
        self.assertEqual(said("하늘빛스쿨", row("하늘빛", "좌동"), text=text), GONE)
        self.assertEqual(said("하늘빛스쿨", row("하늘빛 학원"), text=text), GONE)
        self.assertEqual(said("하늘빛스쿨", row("하늘빛 본점"), text=text), GONE)

    def at(self, text, entry=None):
        return located("하늘빛스쿨", entry or row("하늘빛"), {"responses": [{"response_text": text}]}, ["하늘빛스쿨", "별빛친구"])

    def test_answer_context(self):
        self.assertTrue(self.at("### 하늘빛 스쿨\n- **위치:** 해운대구 어딘가로 23"))
        self.assertTrue(self.at("- [하늘빛스쿨](지도)\n\n해운대구 우동에서 운영합니다."))
        for text in ("밤하늘빛스쿨 (우동)", "하늘빛스쿨 (우동이 아닌 좌동)", "하늘빛스쿨 옆 별빛친구 (우동)",
                     "### 하늘빛스쿨\n- 별빛친구 (우동)", "### 하늘빛스쿨\n### 다른 곳 (우동)", "하늘빛스쿨 (어딘가로15길)"):
            with self.subTest(text=text):
                self.assertFalse(self.at(text))

    def test_village_and_masked_road(self):
        entry = row("하늘빛", "기장읍 대라리", "기장군", 도로명주소="부산광역시 기장군 기장읍 산책로**번길 **, 구름빌딩")
        self.assertTrue(self.at("하늘빛스쿨 (기장읍 대라리)", entry))
        self.assertTrue(self.at("하늘빛스쿨 (산책로12번길 7 구름빌딩)", entry))
        self.assertFalse(self.at("하늘빛스쿨 (기장읍 청강리)", entry))
        self.assertFalse(self.at("하늘빛스쿨 (산책로12번길 7)", entry))
