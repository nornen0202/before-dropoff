"""동물 업종 데이터 층의 세분, 좌표 변환, 최근접, 자료 읽기, 출력 단위 테스트. 원본 자료 없이 돈다."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import build_pets as B
from pipeline import geo, sources, triage
from pipeline.names import build_index
from pipeline.partial import LODGE, PET, Partial
from pipeline.quotes import blocks, quotes


def shop(name, area="서울특별시 강남구", dong="역삼동", state="영업/정상", spot=("", ""), ident=None, **more):
    return {"관리번호": ident or name, "사업장명": name, "도로명주소": f"{area} 어딘가로 ** ({dong})", "지번주소": f"{area} {dong} ***-*",
            "영업상태명": state, "상세영업상태명": "정상" if state == "영업/정상" else state, "인허가일자": "2020-03-02",
            "폐업일자": "", "인허가취소일자": "", "전화번호": "", "상세업무구분명": "", "좌표정보(X)": spot[0], "좌표정보(Y)": spot[1],
            "데이터갱신시점": "2026-12-24 22:00:00", **more}


def resolve(name, lodging=(), elsewhere=(), boarding=(), grooming=()):
    books = {}
    for kind, rows in (("위탁관리업", boarding), ("미용업", grooming)):
        rows = {r["관리번호"]: r for r in rows}
        books[kind] = rows, build_index(rows)
    t = triage.Triage({"강남", "강남구", "서울"}, books, "위탁관리업", [("숙박업", r) for r in lodging],
                      {r["관리번호"]: r for r in elsewhere})
    return t.resolve(name)


def split(name, lodging=(), elsewhere=()):
    return resolve(name, lodging, elsewhere)[1]


class Trim(unittest.TestCase):
    def test_strips_both_ends_and_terminates(self):
        self.assertEqual(triage.trim("강남호텔", ["강남"]), "호텔")
        self.assertEqual(triage.trim("서울강남하늘호텔강남", ["서울", "강남"]), "하늘호텔")

    def test_longest_word_is_tried_again_after_each_cut(self):
        self.assertEqual(triage.trim("광주백운동ok호텔", ["백운동", "광주", "백운"]), "ok호텔")

    def test_place_words_have_a_fixed_order(self):
        words = triage.place_words([shop("a", "대전광역시 유성구", "봉명동")], {"대전", "유성"})
        self.assertEqual(words, ["봉명동", "유성구", "대전", "봉명", "유성"])

    def test_keeps_at_least_two_letters(self):
        self.assertEqual(triage.trim("강남콕", ["강남"]), "강남콕")
        self.assertEqual(triage.trim("강남", ["강남"]), "강남")


class Split(unittest.TestCase):
    def test_lodging_by_full_name_ignoring_region_words(self):
        self.assertEqual(split("하늘 스위트 서울 강남", [shop("하늘스위트 역삼")]), "human_lodging")

    def test_lodging_type_word_is_dropped_only_when_the_name_says_lodging(self):
        self.assertEqual(split("호텔 하늘", [shop("하늘관광호텔")]), "human_lodging")
        self.assertEqual([resolve(n, [shop("하늘관광호텔")])[2] for n in ("호텔 하늘", "하늘")], ["exact", "partial"])

    def test_closed_lodging_and_pet_names_are_not_lodging(self):
        self.assertEqual(split("하늘 호텔", [shop("하늘호텔", state="폐업")]), "unverified")
        self.assertEqual(split("하늘 애견호텔", [shop("하늘호텔")]), "unverified")

    def test_other_region_needs_exactly_one_place(self):
        seocho = shop("가나독", "서울특별시 서초구", "반포동", ident="1")
        mapo = shop("가나독", "서울특별시 마포구", "합정동", ident="2")
        self.assertEqual(split("가나독", elsewhere=[seocho]), "other_region")
        self.assertEqual(split("가나독 애견호텔", elsewhere=[seocho]), "unverified")   # 업종 말을 떼야 같다
        self.assertEqual(split("가나독", elsewhere=[seocho, mapo]), "unverified")

    def test_other_region_loose_suffix_is_not_linked(self):
        self.assertEqual(resolve("가나펫살롱", elsewhere=[shop("가나", "서울특별시 서초구")])[1:3], ("unverified", None))

    def test_fixed_list_is_exact(self):
        self.assertEqual(split("네이버 예약"), "not_business")
        self.assertEqual(split("스타필드 수원점"), "not_business")
        self.assertEqual(split("네이버펫호텔"), "unverified")


# 기준값: pyproj 3.8.0, 같은 +towgs84 정의로 구한 WGS84 위경도
REFERENCE = {
    (200000, 500000): (38.002745681, 127.000783752),
    (203000, 444000): (37.498203258, 127.034714570),
    (398000, 188000): (35.171709711, 129.174126174),
    (155000, 40000): (33.856093691, 126.514548087),
    (420000, 540000): (38.336119128, 129.516867930),
}


class PartialMatch(unittest.TestCase):
    PLACES = {"강남", "강남구", "서울", "논현", "논현동", "역삼", "역삼동", "서초"}

    def hit(self, name, registered, kinds=PET, **more):
        return bool(Partial({"0": shop(registered, **more)}, self.PLACES, kinds).find(name))

    def test_core_is_the_head_of_a_registered_alias(self):
        self.assertTrue(self.hit("플레이멍", "플레이멍 강남애견유치원&애견호텔"))
        self.assertTrue(self.hit("바우라움", "(주)바우라움 서울 캠퍼스"))
        self.assertTrue(self.hit("멍파 강아지유치원&애견호텔", "멍.파(멍멍이들의 파라다이스)Mung. Pa"))

    def test_core_is_a_word_or_a_bracketed_alias(self):
        self.assertTrue(self.hit("mung", "멍(Mung)"))
        self.assertTrue(self.hit("전설의강아지", "Team MK(전설의 강아지)"))
        self.assertTrue(self.hit("도로시펫", "강아지분양 도로시펫"))
        self.assertFalse(self.hit("로시", "강아지분양 도로시펫"))

    def test_registered_core_is_a_word_of_the_name(self):
        self.assertTrue(self.hit("부엔페로 반려견 교육센터", "부엔 페로"))
        self.assertFalse(self.hit("스누독케어센터", "스누독"))

    def test_short_or_empty_cores_are_skipped(self):
        self.assertFalse(self.hit("독 애견호텔", "독독"))
        self.assertFalse(self.hit("OK 애견호텔", "OK독"))
        self.assertFalse(self.hit("서초·강남 애견호텔", "서초강남점"))
        self.assertTrue(self.hit("서초·강남 애견호텔 (스타몽)", "(주)스타몽", area="서울특별시 강남구 서초"))

    def test_branch_or_dong_must_not_conflict(self):
        self.assertTrue(self.hit("가나독 논현점", "가나독 애견호텔 본점", dong="논현동"))
        self.assertFalse(self.hit("가나독 논현점", "가나독 애견호텔 역삼점", dong="역삼동"))
        self.assertFalse(self.hit("가나독 선릉점", "가나독 애견호텔", dong="역삼동"))

    def test_lodging_words(self):
        self.assertTrue(self.hit("하늘 팰리스 서울 강남", "(주)바다호텔앤리조트 하늘팰리스강남", LODGE))

    def test_one_place_is_partial_and_two_are_ambiguous(self):
        a, b = shop("가나독 강남유치원", ident="1"), shop("가나독 강남호텔점", dong="논현동", ident="2")
        self.assertEqual(resolve("가나독 살롱", boarding=[a])[:3], ("가", None, "partial"))
        mark, _, level, _, options = resolve("가나독 살롱", boarding=[a, b])
        self.assertEqual((mark, level, len(options)), ("마", "partial", 2))
        closed = shop("가나독 강남호텔점", dong="논현동", state="폐업", ident="2")
        self.assertEqual(resolve("가나독 살롱", boarding=[a, closed])[0], "가")
        self.assertEqual(resolve("가나독 살롱", grooming=[a])[:2], ("라", "unverified"))

    def test_same_dong_is_one_place_only_with_same_core_or_coordinates(self):
        p = Partial({"1": shop("하늘 스테이"), "2": shop("바다 하늘"), "3": shop("하늘스테이")}, self.PLACES)
        self.assertEqual((p.spots(["1", "2"]), p.spots(["1", "3"]), p.spots([])), (2, 1, 0))
        at = ("200000", "450000")
        p = Partial({"1": shop("하늘", spot=at), "2": shop("바다", dong="논현동", spot=at)}, self.PLACES)
        self.assertEqual(p.spots(["1", "2"]), 1)

    def test_exact_lodging_goes_before_partial_pet(self):
        self.assertEqual(resolve("하늘 호텔", lodging=[shop("하늘호텔")], boarding=[shop("하늘독 애견호텔")])[1:3],
                         ("human_lodging", "exact"))


class Geo(unittest.TestCase):
    def test_matches_pyproj(self):
        for (x, y), expected in REFERENCE.items():
            self.assertLess(geo.haversine(geo.to_wgs84(x, y), expected), 0.01, (x, y))

    def test_point_ignores_blank_and_broken_values(self):
        self.assertIsNone(geo.point(shop("a")))
        self.assertIsNone(geo.point(shop("a", spot=("x", "1"))))
        self.assertEqual(geo.point(shop("a", spot=("200000.5 ", " 450000"))), (200000.5, 450000.0))

    def test_nearest(self):
        self.assertEqual(geo.nearest((0, 0), [("멀다", (30, 40)), ("가깝다", (3, 4))]), ("가깝다", 5.0))
        self.assertIsNone(geo.nearest((0, 0), []))


class Record(unittest.TestCase):
    def test_vet_and_closed_neighbours(self):
        at = ("200000", "450000")
        me = shop("나", spot=at, ident="me")
        ledgers = {"동물병원": [shop("닫은병원", state="폐업", spot=at), shop("먼병원", spot=("200300", "450400"))],
                   "위탁관리업": [me, shop("옛집", state="폐업", spot=("200020", "450000")),
                             shop("먼옛집", state="폐업", spot=("200031", "450000")),
                             shop("말소", state="취소/말소/만료/정지/중지", spot=at)]}
        out = B.Facts(ledgers, "2026-12-24 22:00:00").record(me, "위탁관리업", 1)
        self.assertEqual(out["nearest_vet"], {"name": "먼병원", "distance_m": 500})
        self.assertEqual(out["closed_boarding_within_30m"], 1)
        self.assertEqual(out["years"], 6)

    def test_closed_record_does_not_count_itself_and_blank_coordinates_stay_empty(self):
        me = shop("나", state="폐업", spot=("200000", "450000"), ident="me")
        self.assertEqual(B.Facts({"동물병원": [], "위탁관리업": [me]}, "2026-12-24").record(me, "위탁관리업", 1)
                         ["closed_boarding_within_30m"], 0)
        bare = B.Facts({"동물병원": [], "위탁관리업": []}, "2026-12-24").record(shop("다"), "위탁관리업", 1)
        self.assertIsNone(bare["lat"])
        self.assertIsNone(bare["closed_boarding_within_30m"])

    def test_full_years(self):
        self.assertEqual(B.full_years("2020-12-25", "2026-12-24"), 5)
        self.assertIsNone(B.full_years("", "2026-12-24"))


class Areas(unittest.TestCase):
    REGIONS = {r["slug"]: r for r in (
        {"slug": "gg", "id": "1", "parent_id": None, "name_ko": "경기도"},
        {"slug": "gg-suwon", "id": "2", "parent_id": "1", "name_ko": "수원시"},
        {"slug": "gg-bundang", "id": "3", "parent_id": "1", "name_ko": "분당구"},
        {"slug": "gwangju", "id": "4", "parent_id": None, "name_ko": "광주광역시"},
        {"slug": "jn", "id": "5", "parent_id": None, "name_ko": "전라남도"},
        {"slug": "suncheon", "id": "6", "parent_id": "5", "name_ko": "순천시"},
        {"slug": "daejeon", "id": "7", "parent_id": None, "name_ko": "대전광역시"})}
    ROWS = [shop("a", "경기도 수원시 팔달구"), shop("b", "경기도 성남시 분당구"), shop("c", "전남광주통합특별시 순천시")]

    def area(self, slug):
        return B.area_of(self.REGIONS[slug], self.REGIONS, self.ROWS)

    def test_prefixes_come_from_region_definition(self):
        self.assertEqual(self.area("gg-suwon"), (("경기도 수원시",), "경기도"))
        self.assertEqual(self.area("gg-bundang"), (("경기도 성남시 분당구",), "경기도"))
        self.assertEqual(self.area("suncheon"), (("전남광주통합특별시 순천시",), "전남광주통합특별시"))
        self.assertEqual(self.area("daejeon"), (("대전광역시",), "대전광역시"))
        self.assertEqual(len(self.area("gwangju")[0]), 5)


    def test_district(self):
        self.assertEqual([B.district(r) for r in self.ROWS[:2] + [shop("d", "부산광역시 수영구")]],
                         ["수원시 팔달구", "성남시 분당구", "수영구"])


class Answers(unittest.TestCase):
    ITEM = {"responses": [
        {"model_id": "a", "response_text": "가나독은 24시간 상주합니다. 가나독 CCTV 있음.\n가나독 상주 직원.\n다라독 픽업."},
        {"model_id": "b", "response_text": "등록 여부와 계약서를 확인하세요."}, {"model_id": "c", "response_text": None}]}

    def test_scope_and_limit(self):
        found = quotes("가나독", self.ITEM, ["다라독"])
        self.assertEqual([(q["scope"], q["terms"]) for q in found],
                         [("same_sentence", ["24시간", "상주"]), ("same_sentence", ["CCTV"]), ("same_sentence", ["상주"])])
        self.assertEqual(len(quotes("가나독", self.ITEM, limit=1)), 1)

    def block(self, text, others=("다라독",)):
        return [t for t, same in blocks("가나독", text, others) if not same]

    def test_block_stops_at_next_name_heading_and_five_lines(self):
        self.assertEqual(self.block("**가나독**\n- 상주\n\n- 픽업\n- 다라독 무인"), ["- 상주", "- 픽업"])
        self.assertEqual(self.block("가나독\n- 상주\n## 선택 팁\n- 픽업"), ["- 상주"])
        self.assertEqual(self.block("1. **가나독**\n- 상주\n2. **고르는 법**\n- 픽업"), ["- 상주"])
        self.assertEqual(self.block("가나독\na\nb\nc\nd\ne"), ["a", "b", "c", "d"])

    def test_line_with_another_name_after_it_has_no_block(self):
        self.assertEqual(self.block("가나독, 다라독이 유명해요.\n24시간 상주"), [])

    def test_name_inside_a_longer_name_is_not_used(self):
        self.assertEqual(self.block("가나독 유치원\n상주", ["가나독 유치원"]), [])

    def test_rest_of_the_name_line_is_in_the_block(self):
        self.assertEqual(self.block("상주 없음. 가나독이 있다. 24시간 상주. 끝"), ["24시간 상주.", "끝"])

    def test_answer_terms(self):
        self.assertEqual(B.answer_terms(self.ITEM, B.KINDS["boarding"].answer_terms), {"answers": 3, "등록": 1, "계약서": 1, "CCTV": 1})
        self.assertEqual(B.answer_terms(self.ITEM, B.KINDS["grooming"].answer_terms),
                         {"answers": 3, "등록": 1, "CCTV": 1, "요금표": 0, "자격": 0})

    def test_each_kind_has_its_own_words(self):
        item = {"responses": [{"model_id": "a", "response_text": "가나독은 1:1 예약제이고 무인입니다.\n가나독 묘한 매력."}]}
        self.assertEqual([q["terms"] for q in quotes("가나독", item, words=B.KINDS["grooming"].quote_terms)], [["예약제", "1:1"]])
        self.assertEqual([q["terms"] for q in quotes("가나독", item)], [["무인"]])


class Command(unittest.TestCase):
    def test_kind_is_required(self):
        with mock.patch.object(sys, "stderr", io.StringIO()), self.assertRaises(SystemExit):
            B.main([])


class Sources(unittest.TestCase):
    ITEM = {"MNG_NO": "1", "BPLC_NM": "가나독", "LCPMT_YMD": "20200302", "DAT_UPDT_PNT": "20261224220252",
            "SALS_STTS_NM": "영업/정상", "CRD_INFO_X": 200000.5, "CLSBIZ_YMD": None}

    def test_api_response_becomes_the_csv_shape(self):
        row, = sources.rows_from_pages([{"response": {"body": {"items": {"item": [self.ITEM]}}}}])
        self.assertEqual((row["사업장명"], row["인허가일자"], row["데이터갱신시점"], row["좌표정보(X)"], row["폐업일자"]),
                         ("가나독", "2020-03-02", "2026-12-24 22:02:52", "200000.5", ""))
        self.assertEqual(sources.rows_from_pages([{"response": {"body": {"items": None}}}]), [])

    def test_csv_without_key_and_no_call_with_key(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "public/localdata-pets/animal_boarding"
            folder.mkdir(parents=True)
            (folder / "animal_boarding.csv").write_bytes("사업장명,데이터갱신시점\r\n가나독,2026-12-24 22:02:52\r\n".encode("cp949"))
            rows, info = sources.load("위탁관리업", root, env={})
            self.assertEqual((rows[0]["사업장명"], info["origin"], info["as_of"]), ("가나독", "csv", "2026-12-24 22:02:52"))
            with self.assertRaises(NotImplementedError):
                sources.load("위탁관리업", root, env={sources.KEY_ENV: "x"})


if __name__ == "__main__":
    unittest.main()
