"""화면에 쓰는 스타일 이름과 길이의 수(data/derived/grooming-words.json)."""
import json
import os
import unittest
from pathlib import Path

from pipeline import words

DERIVED = json.loads((words.HERE.parent / "data/derived/grooming-words.json").read_text(encoding="utf-8"))
COUNTS = json.loads((words.TRIAL / "counts/summary.json").read_text(encoding="utf-8"))
RAW = Path(os.environ.get("GENRANK_DATA_ROOT", "data/raw"))


def item(text, region="x", week="2026-12-20"):
    slug = words.count.PREFIX + region
    return week, slug, {"question": {"slug": slug, "text": f"{region} 애견미용"}, "responses": [{"model_id": "m", "response_text": text, "citations": [], "status": "ok"}]}


def reading(line, length, region="x", kind=words.KEPT):
    return {"주": "2026-12-20", "지역": region, "서비스": "m", "줄": str(line), "길이": length, "판독": kind}


def quote(text, spot="2026-12-20:1", length="6mm"):
    return {"말": "스포팅", "지역": "x", "서비스": "m", "길이": length, "주:줄": spot, "옮긴 말": text, "덧붙인 말": "", "부위": "몸통"}


class Words(unittest.TestCase):
    def test_removed_length_is_not_counted_but_kept_in_the_rule_count(self):
        items = [item("5mm 기본, 짧은 클리핑은 지양"), item("클리핑 3mm", "y")]
        out = words.build(items, [reading(1, "5mm"), reading(1, "3mm", "y")], [], {("2026-12-20", "x", 1, "5mm"): ("5mm 기본", "까닭")}, {}, {})
        clip = next(s for s in out["styles"] if s["key"] == "clipping")
        self.assertEqual((clip["answers"], clip["by_rule"], clip["with_length"]), (2, 2, 1))
        self.assertEqual([r["text"] for r in out["removed"]], ["5mm 기본"])

    def test_quote_must_be_in_the_answer(self):
        items, read = [item("예: 6mm 스포팅, 가위컷 등")], [reading(1, "6mm")]
        self.assertEqual(words.build(items, read, [quote("6mm 스포팅")], {}, {}, {})["quotes"][0]["mm"], 6)
        with self.assertRaises(ValueError):
            words.build(items, read, [quote("6mm로 스포팅")], {}, {}, {})

    def test_length_of_a_second_name_is_added_only_where_a_reason_is_written(self):
        items, read, spot = [item("6mm 스포팅·테디베어컷 사례")], [reading(1, "6mm")], ("2026-12-20", "x", 1, "6mm")
        bear = lambda added: next(s for s in words.build(items, read, [], {}, added, {})["styles"] if s["key"] == "bear")
        self.assertEqual((bear({})["by_rule"], bear({})["with_length"]), (0, 0))
        fixed = {spot: ("곰돌이컷·테디베어컷", "6mm 스포팅·테디베어컷 사례", "까닭")}
        self.assertEqual((bear(fixed)["by_rule"], bear(fixed)["with_length"]), (0, 1))
        with self.assertRaises(ValueError):   # 규칙이 이미 붙인 이름은 더하지 않는다
            bear({spot: ("스포팅", "6mm 스포팅·테디베어컷 사례", "까닭")})

    def test_limit_is_counted_apart_but_stays_in_the_fixed_counts(self):
        items, read = [item("스포팅 기장 추가(3mm 초과 등)")], [reading(1, "3mm")]
        out = words.build(items, read, [quote("스포팅 기장 추가(3mm 초과 등)", length="3mm")], {}, {}, {("2026-12-20", "x", 1, "3mm"): ("3mm 초과", "까닭")})
        self.assertEqual(out["lengths"], [{"mm": 3, "answers": 0, "over": 1}])
        self.assertEqual((out["with_length"], out["length_answers"], out["styles"][0]["with_length"], out["quotes"][0]["over"]), (1, 1, 1, True))

    def test_what_a_new_week_leaves_undone_is_told(self):
        items, read = [item("6mm 스포팅")], [reading(1, "6mm")]
        with self.assertRaisesRegex(ValueError, "readings.tsv에 적지 않은 줄: 2026-12-20 x m 1 6mm"):
            words.build(items, [], [], {}, {}, {})
        with self.assertRaisesRegex(ValueError, "word_quotes.tsv에서 뺀다"):
            words.build(items, read, [quote("6mm 스포팅", "2026-12-13:1")], {}, {}, {})
        with self.assertRaisesRegex(ValueError, "바로잡은 목록에서 뺀다"):
            words.build(items, read, [], {}, {}, {("2026-12-13", "x", 1, "6mm"): ("6mm 스포팅", "까닭")})

    def test_each_quote_names_every_style_whose_length_it_is(self):
        items, read, spot = [item("6mm 스포팅·테디베어컷 사례")], [reading(1, "6mm")], ("2026-12-20", "x", 1, "6mm")
        added = {spot: ("곰돌이컷·테디베어컷", "6mm 스포팅·테디베어컷 사례", "까닭")}
        of = lambda more: words.build(items, read, [quote("6mm 스포팅·테디베어컷 사례")], {}, more, {})["quotes"][0]["of"]
        self.assertEqual((of({}), of(added)), (["sporting"], ["sporting", "bear"]))
        with self.assertRaises(ValueError):   # 길이를 적은 답을 옮기지 않고 빠뜨리면 멈춘다
            words.build(items + [item("3mm 스포팅", "y")], read + [reading(1, "3mm", "y")], [quote("6mm 스포팅·테디베어컷 사례")], {}, {}, {})
        for s in DERIVED["styles"]:
            self.assertEqual(sum(len(q["weeks"]) for q in DERIVED["quotes"] if s["key"] in q["of"]), s["with_length"], s["name"])

    def test_part_length_is_left_out(self):
        out = words.build([item("귀툭튀 1cm 스포팅")], [reading(1, "1cm", kind="부위 길이(귀, 얼굴 등)")], [], {}, {}, {})
        self.assertEqual((out["with_length"], out["part_lengths"], out["styles"][0]["with_length"]), (0, 1, 0))

    def test_numbers_are_the_ones_counted_by_the_fixed_rules(self):
        total = COUNTS["주별"]["합계"]
        self.assertEqual([DERIVED[k] for k in ("answers", "named", "by_rule", "with_length")],
                         [total[k] for k in ("답", "스타일 이름이 있는 답", "핵심1 스타일 이름과 길이가 함께 있는 답(읽기 전)", "핵심1 스타일 이름과 남기는 길이가 함께 있는 답")])
        for (key, _, rule, _), s in zip(words.CHOICES, DERIVED["styles"]):
            self.assertEqual((s["key"], s["answers"], s["by_rule"]), (key, total["스타일별 답"][rule], sum(COUNTS["스타일별"][rule]["붙은 길이(적힌 글: 답 수)"].values())))
            self.assertEqual(sum(t["answers"] for r in DERIVED["regions"] for t in r["styles"] if t["name"] == rule), s["answers"])
        self.assertEqual((len(DERIVED["regions"]), sum(r["answers"] for r in DERIVED["regions"]), sum(r["named"] for r in DERIVED["regions"])), (49, 1175, 714))
        self.assertEqual(len({(q["region"], w) for q in DERIVED["quotes"] for w in q["weeks"]}), DERIVED["length_answers"])   # 길이를 적은 답을 모두 옮겼다

    def test_made_again_from_the_saved_answers(self):
        if not (RAW / "2026-12-06").exists():
            self.skipTest("원자료가 없음")
        items = []
        for week in words.count.RULES["주"]:
            have = words.count.week_items(RAW, week)
            items += [(week, s, have[s]) for s in sorted(have) if s.startswith(words.count.PREFIX)]
        self.assertEqual(words.build(items, words.table(words.TRIAL / "readings.tsv"), words.table(words.HERE / "word_quotes.tsv")), DERIVED)


if __name__ == "__main__":
    unittest.main()
