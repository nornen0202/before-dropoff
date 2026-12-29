"""적지 않기로 한 이름: 목록에는 ID만 있고, 수는 남고, 이름은 자료 어디에도 없는지. 인용문의 휴대전화 번호를 가리는지."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from pipeline import withheld
from pipeline.quotes import MOBILE, hide_mobile, quotes

DATA = Path(__file__).parents[2] / "data" / "derived"


def region(*rows, text=""):
    """rows: (ID, 이름, 세분)."""
    return {"region": {"address_prefixes": ["경상남도 어느시"]}, "names": [{"id": i, "name": n, "class": "not_in_ledger", "detail": d, "quotes": text} for i, n, d in rows]}


class Strip(unittest.TestCase):
    def test_name_goes_and_the_number_stays(self):
        built = {"a": region(("1", "홍길동", "unverified"), ("2", "멍하우스", "unverified")), "b": region(("1", "홍길동", "unverified"))}
        self.assertEqual(withheld.strip(built, {"1", "9"}), (1, ["9"]))   # 두 지역에 나와도 한 이름이고, 나오지 않은 ID는 알린다
        self.assertEqual([(d["withheld"], [n["name"] for n in d["names"]]) for d in built.values()], [(1, ["멍하우스"]), (1, [])])

    def test_linked_name_or_a_leftover_stops(self):
        for built in ({"a": region(("1", "홍길동네", "human_lodging"))}, {"a": region(("1", "홍길동", "unverified"), ("2", "멍", "unverified"), text="홍길동 원장")}):
            with self.assertRaises(ValueError):
                withheld.strip(built, {"1"})

    def test_bad_rows_stop(self):
        good = "grooming\ta\t1\t까닭\t2026-12-28"
        for rows, ok in (([good], True), ([good, good], False), ([good.replace("까닭", "")], False)):
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "w.tsv"
                path.write_text("\n".join(["\t".join(withheld.FIELDS), *rows]) + "\n", encoding="utf-8")
                if ok:
                    self.assertEqual(withheld.load(path), {("grooming", "1")})
                else:
                    with self.assertRaises(ValueError):
                        withheld.load(path)


# 공개 묶음 훑기가 잡지 않게 나눠 적은 가짜 번호
LAST = "5678"


class Mobile(unittest.TestCase):
    def test_mobile_numbers_are_hidden(self):
        for number in ("010-1234-", "0101234", "010 1234 ", "010.1234.", "(010) 1234-", "+82-10-1234-", "+82 (0)10-1234-"):
            got = hide_mobile(f"전화{number}{LAST}번")
            self.assertNotRegex(got, r"\d{4}", number)
            self.assertIn("10-○○○○-○○○○", got)
        self.assertEqual(hide_mobile(f"011-234-{LAST} 예약"), "011-○○○○-○○○○ 예약")

    def test_other_numbers_stay(self):
        for text in ("031-010-1234", "02-1234-5678", "0507-1234-5678", "1588-0101", "2010-12-31", "오전 10시 010호"):
            self.assertEqual(hide_mobile(text), text)

    def test_quotes_hide_but_the_answer_stays(self):
        item = {"responses": [{"model_id": "a", "response_text": f"가나독 픽업 010-1234-{LAST}"}]}
        self.assertEqual(quotes("가나독", item)[0]["text"], "가나독 픽업 010-○○○○-○○○○")
        self.assertIn("1234", item["responses"][0]["response_text"])


class Output(unittest.TestCase):
    def test_json_has_the_number_but_not_the_name(self):
        listed = withheld.load()
        for kind in ("boarding", "grooming"):
            folder, total = DATA / f"pets-{kind}", 0
            index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
            for r in index["regions"]:
                body = (folder / r["file"]).read_text(encoding="utf-8")
                data = json.loads(body)
                self.assertEqual(len(data["names"]) + data["withheld"], data["counts"]["total"], r["slug"])
                left = sum(n["detail"] == "unverified" for n in data["names"])
                self.assertEqual(left + data["withheld"], data["counts"]["not_in_ledger_detail"]["unverified"], r["slug"])
                self.assertFalse([i for _, i in listed if i in body], r["slug"])
                for text in re.findall(r'"text": "(.*)"', body):
                    self.assertIsNone(MOBILE.search(text), r["slug"])
                total += data["withheld"]
            self.assertLessEqual(index["withheld"], total)
            self.assertEqual(index["withheld"] > 0, total > 0)


if __name__ == "__main__":
    unittest.main()
