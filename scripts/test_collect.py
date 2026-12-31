"""가짜 로컬 서버로 수집·집계 스크립트를 점검한다. 실제 API는 부르지 않는다.

    python -m unittest discover -s scripts -v
"""
import contextlib
import copy
import io
import json
import re
import tempfile
import threading
import unittest
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import genrank_collect as col
import genrank_shape

FAKE_KEY = "grk_test_not_a_real_key"
WEEK = "2026-12-20"


class Fake(BaseHTTPRequestHandler):
    seen = []          # (path, params, authorization)
    fail_next = []     # (status, code, retry_after)
    fail_at = {}       # {답변 요청의 차례(1부터): (status, code, 차감 여부)}. status 0은 답 없이 끊는다
    quota = 1000
    week = WEEK        # 답의 측정 주
    version = "7.3"    # 질문별 결과의 방법론 버전
    change = staticmethod(lambda body: body)   # 답변 응답을 바꿔 본다

    def log_message(self, *args):
        pass

    def send(self, status, payload, extra=None):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        for k, v in {"Content-Type": "application/json", "X-Quota-Remaining": str(Fake.quota), **(extra or {})}.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parts = urllib.parse.urlsplit(self.path)
        params = dict(urllib.parse.parse_qsl(parts.query))
        path = parts.path
        Fake.seen.append((path, params, self.headers.get("Authorization")))
        if Fake.fail_next:
            status, code, after = Fake.fail_next.pop(0)
            return self.send(status, {"code": code, "error": code}, {"Retry-After": str(after)})
        if path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://localhost.invalid/steal")
            self.end_headers()
            return
        if path == "/runs":
            Fake.quota -= 1
            if params.get("scope") == "regional":
                return self.send(200, {"runs": [{"week_start": Fake.week, "status": "completed"}]})
            return self.send(200, {"runs": [{"week_start": WEEK, "status": "completed"},
                                            {"week_start": "2026-12-27", "status": "running"}]})
        if path == "/regions":
            Fake.quota -= 1
            leaf = {"key": "places-kids-cafe", "published": True, "weeks_measured": 4}
            return self.send(200, {"meta": META, "regions": [{"slug": "seoul", "id": "1", "level": "sido", "parent_id": None, "name_ko": "서울",
                                                              "name_en": None, "name_ja": None, "aliases": [], "leaves": [leaf]}]})
        if path == "/categories":
            return self.send(200, {"categories": [{"key": "products", "parent_key": None},
                                                  {"key": "products-toys", "parent_key": "products"}]})
        if path == "/categories/products/questions":
            questions = [{"slug": f"toy-{i}", "text": f"아기 장난감 {i}", "status": "active", "rank": {"score": i}}
                         for i in range(3)]
            return self.send(200, {"category": {"key": "products"}, "total": 3, "questions": questions})
        if path == "/questions/results":
            slugs = params["slugs"].split(",")
            turn = sum(p == path for p, _, _ in Fake.seen)
            status, code, charged = Fake.fail_at.get(turn, (200, None, True))
            Fake.quota -= len(slugs) if charged else 0
            if status == 0:
                return self.connection.close()
            if status != 200:
                return self.send(status, {"code": code}, {"Retry-After": "1"})
            gone = [s for s in slugs if s.startswith("gone")]
            return self.send(200, Fake.change({"meta": META, "results": [result(s) for s in slugs if s not in gone],
                                               "missing": gone, "unchanged": []}))
        if path == "/categories/products-toys/history":   # test_old_collect.py가 쓴다
            return self.send(200, {"points": [{"week_start": WEEK, "entity_id": "e1", "rank": 1},
                                              {"week_start": WEEK, "entity_id": "gone", "rank": 2}]})
        if path == "/entities/gone":
            return self.send(404, {"code": "NOT_FOUND", "error": "없음"})
        return self.send(200, {"ok": True, "models": [], "domains": []})


META = {"api_version": "v2", "generated_at": "x", "language": "ko", "measured_at": None, "methodology_version": "7.3",
        "region_id": None, "scope": "national", "week_start": None}


def result(slug):
    def answer(model, status, text, *domains):
        return {"model_id": model, "status": status, "response_text": text, "week_start": Fake.week, "measured_at": "x", "route": "direct",
                "search_location": None, "entities": [{"id": "e", "name": "멍", "rank": 1, "role": None, "slug": "e"}],
                "citations": [{"domain": d, "title": None, "type": "x", "url": "https://" + d} for d in domains]}

    return {"question": {"slug": slug, "id": slug, "text": slug, "status": "active", "replaced_by": None, "region_id": None, "intent": None,
                         "topic": None, "categories": []},
            "week_start": Fake.week, "methodology_version": Fake.version, "models": [], "entities": [{"id": "e", "name": "멍", "slug": "e"}],
            "cells_4w": {"from_week": WEEK, "to_week": WEEK, "cells": [{"cited": None, "entity_id": "e", "mean_rank": 1.5, "mentions": 1,
                                                                        "model_id": "a", "trials": 4}]},
            "responses": [answer("a", "ok", "가격은 3만원이고 KC 인증을 확인하세요", "example.com"), answer("b", "ok", "예약이 필요합니다"),
                          answer("c", "failed", "")]}


class Server(unittest.TestCase):
    main = staticmethod(col.main)

    def setUp(self):
        Fake.seen, Fake.fail_next, Fake.fail_at, Fake.quota, Fake.week, Fake.version, Fake.change = [], [], {}, 1000, WEEK, "7.3", lambda body: body
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.server.serve_forever, args=(.01,), daemon=True).start()   # 끝낼 때 오래 기다리지 않게
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "raw"
        self.env = Path(self.tmp.name) / ".env"
        self.env.write_text(f"GENRANK_API_KEY={FAKE_KEY}\n", encoding="utf-8")
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.groups = Path(self.tmp.name) / "groups.json"   # 실제 설정과 무관하게 시험한다
        self.groups.write_text(json.dumps({"groups": [
            {"name": "kids", "budget": 10, "text_regex": "아기", "leaves": ["places-kids-cafe"],
             "regions": ["seoul", "nowhere"]}]}, ensure_ascii=False), encoding="utf-8")
        self.slept = []

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def run_cmd(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.main([*argv, "--data-root", str(self.root), "--env-file", str(self.env),
                             "--base-url", self.base, "--groups", str(self.groups)], sleep=self.slept.append)
        return code, out.getvalue() + err.getvalue()

    def pipeline(self):
        for command in ("map", "catalog", "select", "results"):
            code, out = self.run_cmd(command)
            self.assertEqual(code, 0, out)


class CollectTest(Server):
    def test_rerun_uses_saved_responses(self):
        self.pipeline()
        first = len(Fake.seen)
        self.pipeline()
        self.assertEqual(len(Fake.seen), first)
        self.assertEqual(sum(1 for p, _, _ in Fake.seen if p == "/questions/results"), 1)

    def test_key_is_sent_but_never_stored(self):
        self.pipeline()
        self.assertTrue(all(auth == f"Bearer {FAKE_KEY}" for _, _, auth in Fake.seen))
        for file in self.root.rglob("*"):
            if file.is_file():
                self.assertNotIn(FAKE_KEY.encode(), file.read_bytes(), file)

    def test_week_is_latest_completed_and_bulk_costs_per_question(self):
        self.pipeline()
        self.assertTrue((self.root / WEEK / "selection.json").exists())
        client = col.Client(self.root, self.env, self.base)
        bulk = [r for r in client.entries_today() if r["path"] == "/questions/results"]
        self.assertEqual(bulk[0]["cost"], 4)   # 전국 3개 + 지역 1개

    def test_rate_limit_waits_retry_after(self):
        Fake.fail_next = [(429, "RATE_LIMITED", 7)]
        code, out = self.run_cmd("map")
        self.assertEqual(code, 0, out)
        self.assertIn(8, self.slept)

    def test_quota_exceeded_stops(self):
        Fake.fail_next = [(429, "QUOTA_EXCEEDED", 3600)]
        code, out = self.run_cmd("map")
        self.assertEqual(code, 2)
        self.assertEqual(len(Fake.seen), 1)

    def test_reserve_stops_before_quota_runs_out(self):
        code, out = self.run_cmd("catalog")
        self.assertEqual(code, 0, out)
        self.run_cmd("select")
        Fake.quota = 0
        client = col.Client(self.root, self.env, self.base, sleep=self.slept.append)
        client.get(WEEK, "/models")   # 잔여 0 헤더를 장부에 남긴다
        before = len(Fake.seen)
        code, out = self.run_cmd("results")
        self.assertEqual(code, 2, out)
        self.assertEqual(len(Fake.seen), before)

    def test_empty_key_makes_no_request(self):
        self.env.write_text("GENRANK_API_KEY=\n", encoding="utf-8")
        code, out = self.run_cmd("map")
        self.assertEqual(code, 2)
        self.assertIn("키 필요", out)
        self.assertEqual(Fake.seen, [])

    def test_bad_key_and_connection_error_do_not_leak_key(self):
        self.env.write_text(f"GENRANK_API_KEY={FAKE_KEY}\x01\n", encoding="utf-8")
        code, out = self.run_cmd("map")
        self.assertEqual(code, 2)
        self.assertNotIn(FAKE_KEY, out)
        self.env.write_text(f"GENRANK_API_KEY={FAKE_KEY}\n", encoding="utf-8")
        self.base = "http://127.0.0.1:1"   # 아무것도 듣지 않는 포트
        code, out = self.run_cmd("map")
        self.assertEqual(code, 2)
        self.assertIn("연결 실패", out)
        self.assertNotIn(FAKE_KEY, out)

    def test_cross_host_redirect_and_foreign_base_refused(self):
        client = col.Client(self.root, self.env, self.base, sleep=self.slept.append)
        status, _, _ = client.request("/redirect", {})
        self.assertEqual(status, 302)
        with self.assertRaises(col.Stop):
            col.Client(self.root, self.env, "https://example.com/api/v2")

    def test_max_today_stops_before_sending(self):
        code, out = self.run_cmd("map", "--max-today", "2")
        self.assertEqual(code, 2, out)
        self.assertEqual(len(Fake.seen), 2)

    def test_fetch_saves_per_folder_and_charges_bulk_per_question(self):
        requests = Path(self.tmp.name) / "req.json"
        requests.write_text(json.dumps([
            {"path": "/regions", "params": {"language": "ja"}, "folder": f"{WEEK}/ja"},
            {"path": "/questions/results", "params": {"slugs": "a,b,c"}, "folder": f"{WEEK}/ja"}]), encoding="utf-8")
        for _ in range(2):
            code, out = self.run_cmd("fetch", "--requests", str(requests))
            self.assertEqual(code, 0, out)
        self.assertEqual([p for p, _, _ in Fake.seen], ["/runs", "/regions", "/questions/results", "/questions/results"])
        self.assertEqual([p.get("slugs") for _, p, _ in Fake.seen[2:]], ["a", "b,c"])   # 하나로 확인한 뒤 나머지
        self.assertEqual([p["language"] for _, p, _ in Fake.seen[1:]], ["ja", "ko", "ko"])
        used = col.Client(self.root, self.env, self.base).used_today()
        self.assertEqual(used, 5)   # runs 1 + regions 1 + 질문 3
        self.assertEqual(col.have_results(self.root, WEEK), set())   # ko 집계에 섞이지 않는다

    # ---- 일요일 수집: 확인한 뒤에만 나머지를, 받은 것은 다시 부르지 않고 -------------------
    NEW = "2026-12-27"

    def sunday(self, *requests, refresh=()):
        """일요일 한도(하루 100, 자체 상한 80)로 fetch를 돌린다. (종료 코드, 출력)."""
        file = Path(self.tmp.name) / "sunday.json"
        file.write_text(json.dumps(requests), encoding="utf-8")
        with mock.patch.object(col, "now_kst", lambda: datetime(2026, 12, 27, 9, tzinfo=col.KST)):
            return self.run_cmd("fetch", "--requests", str(file), *refresh)

    def new_week(self):
        """새 주로 바뀐 서버와, 실제 요청 목록과 같은 크기의 목록."""
        Fake.quota, Fake.week = 100, self.NEW
        code, out = self.sunday(refresh=("--refresh-runs", "--runs-scope", "regional"))
        self.assertEqual((code, (self.root / self.NEW).is_dir()), (0, True), out)
        return [{"path": "/regions", "params": {}}] + [
            {"path": "/questions/results", "params": {"slugs": ",".join(f"{kind}--{i}" for i in range(39))}} for kind in ("hotel", "groom")]

    @staticmethod
    def asked():
        return [p["slugs"].split(",") for path, p, _ in Fake.seen if path == "/questions/results"]

    def used(self):
        with mock.patch.object(col, "now_kst", lambda: datetime(2026, 12, 27, 9, tzinfo=col.KST)):
            return col.Client(self.root, self.env, self.base).used_today()

    def test_sunday_list_fits_exactly_and_probes_with_one_question(self):
        code, out = self.sunday(*self.new_week())
        self.assertEqual(code, 0, out)
        asked = self.asked()
        self.assertEqual([len(a) for a in asked], [1, 10, 10, 10, 8, 1, 10, 10, 10, 8])
        self.assertEqual(len({s for a in asked for s in a}), 78)
        self.assertEqual((self.used(), Fake.quota), (80, 20))
        self.assertIn("질문별 방법론 7.3, 필드 구성 같음", out)
        self.assertEqual(len(col.have_results(self.root, self.NEW)), 78)

    def test_changed_format_stops_after_one_question_and_is_not_bought_again(self):
        requests = self.new_week()

        def change(body):
            for r in body["results"]:
                r["mentions_8w"] = r.pop("cells_4w")
            return body

        Fake.change = change
        code, out = self.sunday(*requests)
        self.assertEqual((code, self.asked()), (2, [["hotel--0"]]), out)
        for text in ("형식이 달라졌다(방법론 7.3)", ".results[].cells_4w: 없어짐", ".results[].mentions_8w: 새로 생김"):
            self.assertIn(text, out)
        before = len(Fake.seen)
        self.assertEqual(self.sunday(*requests)[0], 2)   # 저장된 응답을 다시 보고 멈춘다
        self.assertEqual(len(Fake.seen), before)
        shape = copy.deepcopy(genrank_shape.SHAPES)       # 기준을 고치면 받은 것부터 이어서 간다
        shape["/questions/results"][".results[]"]["mentions_8w"] = shape["/questions/results"][".results[]"].pop("cells_4w")
        with mock.patch.object(genrank_shape, "SHAPES", shape):
            self.assertEqual(self.sunday(*requests)[0], 0)
        self.assertEqual((sum(s == "hotel--0" for a in self.asked() for s in a), self.used()), (1, 80))

    def test_changed_type_or_regions_stop_too(self):
        requests = self.new_week()
        Fake.change = lambda body: {**body, "results": [{**r, "week_start": 20261227} for r in body["results"]]}
        code, out = self.sunday(requests[1])
        self.assertEqual((code, len(self.asked())), (2, 1))
        self.assertIn(".results[].week_start: str가 아니라 number", out)
        with mock.patch.dict(META, {"new_field": 1}):
            code, out = self.sunday(*requests)
        self.assertEqual((code, len(self.asked())), (2, 1))   # /regions에서 멈춰 답변은 부르지 않는다
        self.assertIn("/regions 응답의 형식이 달라졌다", out)

    def test_other_week_stops_after_one_question_and_does_not_mix(self):
        requests = self.new_week()
        Fake.week = WEEK
        code, out = self.sunday(*requests)
        self.assertEqual((code, self.asked()), (2, [["hotel--0"]]), out)
        self.assertIn(f"측정 주가 {WEEK}이다", out)
        self.assertEqual(col.have_results(self.root, self.NEW), set())
        Fake.week = self.NEW
        self.assertEqual(self.sunday(requests[1])[0], 0)
        self.assertEqual(len(col.have_results(self.root, self.NEW)), 39)

    def test_other_methodology_stops_after_one_question(self):
        requests = self.new_week()
        Fake.version = "7.4"
        code, out = self.sunday(*requests)
        self.assertEqual((code, self.asked()), (2, [["hotel--0"]]), out)
        self.assertIn("답의 방법론이 7.4이다(7.3이어야 한다)", out)
        self.assertEqual((self.sunday(*requests)[0], len(self.asked())), (2, 1))   # 저장된 응답을 다시 보고 멈춘다
        self.assertEqual(self.sunday(*requests, refresh=("--methodology", "7.4"))[0], 0)   # 확인하고 정하면 받은 것부터 이어서 간다
        self.assertEqual((sum(s == "hotel--0" for a in self.asked() for s in a), self.used()), (1, 80))

    def test_methodology_changed_since_the_saved_answers_costs_one_question(self):
        requests = self.new_week()
        self.assertEqual(self.sunday({**requests[1], "params": {"slugs": "hotel--0,hotel--1"}})[0], 0)
        Fake.version = "7.4"
        code, out = self.sunday(requests[1])
        self.assertEqual((code, self.asked()), (2, [["hotel--0"], ["hotel--1"], ["hotel--2"]]), out)

    def test_other_methodology_on_the_envelope_is_only_told(self):
        requests = self.new_week()
        with mock.patch.dict(META, {"methodology_version": "7.4"}):
            code, out = self.sunday(*requests)
        self.assertEqual((code, len(col.have_results(self.root, self.NEW))), (0, 78), out)
        self.assertIn("응답 겉면의 방법론은 7.4이고 질문별 결과는 7.3이다", out)

    def test_failure_midway_keeps_answers_and_does_not_ask_twice(self):
        for status, charged, left in ((500, True, 10), (500, False, 0), (0, True, 10), (0, False, 0)):
            with self.subTest(status=status, charged=charged):
                self.tearDown()
                self.setUp()
                requests = self.new_week()
                Fake.fail_at = {3: (status, "INTERNAL", charged)}
                code, out = self.sunday(*requests)
                self.assertEqual(code, 2, out)
                self.assertEqual(len(col.have_results(self.root, self.NEW)), 11)
                code, out = self.sunday(*requests)
                # 서버가 실패한 10개도 차감했으면 상한 때문에 10개가 남고, 차감하지 않았으면 모두 받는다
                self.assertEqual(code, 2 if left else 0, out)
                asked = [s for a in self.asked() for s in a]
                self.assertEqual({s for s in asked if asked.count(s) > 1}, {f"hotel--{i}" for i in range(11, 21)})
                self.assertEqual(len(col.have_results(self.root, self.NEW)), 78 - left)
                self.assertEqual((self.used(), Fake.quota), (80, 20))
                if left:
                    self.assertIn("오늘 한도 도달", out)

    def test_busy_server_retry_is_not_counted_twice(self):
        requests = self.new_week()
        Fake.fail_at = {3: (503, "BUSY", False)}
        code, out = self.sunday(*requests)
        self.assertEqual((code, self.used(), len(col.have_results(self.root, self.NEW))), (0, 80, 78), out)

    def test_missing_questions_are_reported_and_not_asked_again(self):
        self.new_week()
        request = {"path": "/questions/results", "params": {"slugs": "gone--1,gone--2,hotel--1,hotel--2,hotel--3"}}
        code, out = self.sunday(request)
        self.assertEqual((code, self.asked()), (0, [["gone--1"], ["gone--2"], ["hotel--1"], ["hotel--2", "hotel--3"]]), out)
        self.assertIn("측정이 없는 질문 2개: gone--1, gone--2", out)
        self.sunday(request)
        self.assertEqual(len(self.asked()), 4)

    def test_half_written_file_is_not_taken_as_an_answer(self):
        requests = self.new_week()
        with mock.patch.object(col.os, "replace", side_effect=OSError("끊김")), self.assertRaises(OSError):
            self.sunday(requests[1])
        self.assertEqual(col.have_results(self.root, self.NEW), set())


class Readme(unittest.TestCase):
    """공개 README의 "쓴 GenRank API 경로" 표. 저장소에서는 public/에, 공개 묶음에서는 맨 위에 있다."""

    def test_paths_in_the_table_are_the_ones_called(self):
        root = Path(__file__).resolve().parents[1]
        text = next(f for f in (root / "public/README.md", root / "README.md") if f.exists()).read_text(encoding="utf-8")
        part = text.partition("## 쓴 GenRank API 경로")[2]
        self.assertIn(f"`{col.API_BASE}`", part)
        paths = re.findall(r"^\| `(/[^`]*)` \|", part, re.M)
        self.assertEqual(paths, ["/runs", "/regions", "/questions/results", "/questions/{slug}/results", "/methodology"])
        code = Path(col.__file__).read_text(encoding="utf-8") + (root / "trial/imankeum/fetch_weeks.py").read_text(encoding="utf-8")
        for path in paths:
            self.assertIn(path, code)
        asked = [r for f in ("2026-12-27-new-week.json", "2026-12-28-grooming-rest.json") for r in json.loads((root / "research/requests" / f).read_text(encoding="utf-8"))]
        self.assertLessEqual({r["path"] for r in asked}, set(paths))
        # 화면의 지역 질문은 모두 이 목록으로 받은 것이다
        slugs = {s for r in asked if "slugs" in r["params"] for s in r["params"]["slugs"].split(",")}
        shown = {json.loads(f.read_text(encoding="utf-8"))["question"]["slug"] for k in ("boarding", "grooming")
                 for f in (root / f"data/derived/pets-{k}").glob("*.json") if f.name != "index.json"}
        self.assertEqual(shown, slugs)


if __name__ == "__main__":
    unittest.main()
