import unittest
import count


def answer(text, urls=("https://a.kr/1",), week="2026-12-06", region="x", model="m"):
    item = {"responses": [{"model_id": model, "response_text": text, "citations": [{"url": u} for u in urls], "status": "ok"}]}
    return count.scan([(week, count.PREFIX + region, item)])[0]


class Count(unittest.TestCase):
    def test_length_before_and_after_style(self):
        a = answer("6mm 스포팅·테디베어컷 사례\n전체클리핑 3mm 50,000원, 스포팅 80,000원, 전체 가위컷 90,000원")
        self.assertEqual([(h["mm"], h["near"]) for h in a["lengths"]], [(6, ["스포팅"]), (3, ["빡빡이·전체 밀기", "클리핑"])])
        self.assertEqual([(p["styles"], p["low"]) for p in a["prices"]],
                         [(["빡빡이·전체 밀기", "클리핑"], 50000), (["스포팅"], 80000), (["가위컷"], 90000)])

    def test_length_without_style(self):
        self.assertEqual(answer("체고 30cm 이하")["lengths"][0]["near"], [])

    def test_shop_name_is_not_a_style(self):
        self.assertEqual(answer("테디베어 반려견미용실")["styles"], set())

    def test_price_forms(self):
        a = answer("스포팅 5~7만 원, 가위컷 8만 5천원부터, 썸머컷 60,000~80,000원, 엉킴 추가 10,000원")
        self.assertEqual([(p["low"], p["high"], p["extra"]) for p in a["prices"]],
                         [(50000, 70000, False), (85000, 85000, False), (60000, 80000, False), (10000, 10000, True)])

    def test_table_uses_header(self):
        a = answer("| 견종 | 클리핑 | 가위컷 |\n|---|---|---|\n| 말티즈 | 50,000원 | 90,000 |")
        self.assertEqual([(p["styles"], p["low"]) for p in a["prices"]], [(["클리핑"], 50000), (["가위컷"], 90000)])

    def test_phone_is_not_a_price(self):
        self.assertEqual(answer("가위컷 전문 031-123-4567")["prices"], [])

    def test_groups(self):
        self.assertEqual(count.groups([("a", {"u"}), ("a", {"v"}), ("a", {"u", "v"}), ("b", {"u"})]).count(3), 1)
        self.assertEqual(len(set(count.groups([("a", {"u"}), ("a", {"v"}), ("a", {"u", "v"}), ("b", {"u"})]))), 2)
        self.assertEqual(count.norm("https://m.blog.naver.com/a/1?x=2"), count.norm("http://blog.naver.com/a/1/"))


if __name__ == "__main__":
    unittest.main()
