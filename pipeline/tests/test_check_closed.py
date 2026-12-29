"""폐업한 뒤 같은 길에 다시 등록한 곳을 찾는 확인 도구."""
import unittest

from pipeline.check_closed import suspects
from pipeline.tests.test_pets_boarding import shop


class Suspects(unittest.TestCase):
    def found(self, *rows, name="구름쉴 반려견호텔", registered="구름쉴 애견유치원"):
        old = shop(registered, state="폐업")
        place = {"class": "registered_not_open", "name": name, "record": {"name": registered, "address": old["도로명주소"]}}
        data = {"region": {"address_prefixes": ["서울특별시 강남구"]}, "places": [place]}
        return [(how, row["사업장명"]) for how, _, row in suspects(data, rows)]

    def test_reopened_on_the_same_road_under_a_changed_name(self):
        self.assertEqual(self.found(shop("구름(구름쉴)")), [("같은 길", "구름(구름쉴)")])
        self.assertEqual(self.found(shop("구름쉴 애견 미용", dong="논현동")), [("이름만", "구름쉴 애견 미용")])

    def test_other_names_closed_records_and_other_areas_are_left_out(self):
        self.assertEqual(self.found(shop("바람쉼터"), shop("구름쉴", state="폐업"), shop("구름쉴", "서울특별시 서초구")), [])
        self.assertEqual(self.found(shop("바람(애견호텔)"), name="구름쉴 (애견호텔)"), [])   # 괄호 안의 업종 말로는 잇지 않는다


if __name__ == "__main__":
    unittest.main()
