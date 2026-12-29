"""GenRank API v2 수집기 (표준 라이브러리만 사용).

받은 응답은 <data-root>/<측정 주>/ 아래에 본문 바이트 그대로 저장하고, 저장돼 있으면 다시 부르지 않는다.
API 키는 env 파일의 GENRANK_API_KEY에서만 읽고, 어떤 파일이나 화면에도 남기지 않는다.

    python scripts/genrank_collect.py map              # /runs /models /regions /categories /sources
    python scripts/genrank_collect.py catalog          # 최상위 분류별 질문 목록
    python scripts/genrank_collect.py select           # groups.json 조건으로 질문 고르기(호출 없음)
    python scripts/genrank_collect.py results          # 고른 질문의 답변 원문(질문 수만큼 한도 차감)
    python scripts/genrank_collect.py past --week 2026-12-13 --group kids --limit 30
    python scripts/genrank_collect.py fetch --requests 목록.json   # [{"path":..,"params":{..},"folder":..}]
        # 답변은 질문 하나로 측정 주, 필드 구성, 질문별 방법론 버전을 확인한 뒤 10개씩 받는다. 다르면 멈춘다
        # 버전의 기준은 genrank_shape.METHODOLOGY이고, 지난 주를 받을 때는 --methodology 7.2처럼 준다
    python scripts/genrank_collect.py status           # 오늘 쓴 한도(호출 없음)
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from genrank_shape import METHODOLOGY, differences

API_BASE = "https://www.genrank.com/api/v2"


def checkout(root):
    """저장소 폴더. git 작업 트리(worktree)면 원자료와 키가 있는 본 저장소의 폴더다."""
    mark = root / ".git"
    if mark.is_file():   # "gitdir: <본 저장소>/.git/worktrees/<이름>"
        return Path(mark.read_text(encoding="utf-8").partition(":")[2].strip()).parents[2]
    return root


HOME = checkout(Path(__file__).resolve().parents[1])
DEFAULT_ROOT = os.environ.get("GENRANK_DATA_ROOT") or str(HOME / "data" / "raw")   # 받은 응답과 인허가 CSV를 두는 곳
DEFAULT_ENV = str(HOME / ".env")
KST = timezone(timedelta(hours=9))
LANG = "ko"
BULK_SIZE = 50
FETCH_SIZE = 10   # fetch: 한도는 질문 수로 줄어 묶음 크기와 상관없고, 작을수록 실패했을 때 잃는 것이 적다
# (하루에 쓸 최대치, 서버 잔여량에서 남겨 둘 몫, 호출 간격 초)
LIMITS_WEEKDAY = (900, 100, 2.1)   # 참가 키: 분당 30, 하루 1,000
LIMITS_SUNDAY = (80, 20, 6.2)      # 일요일: 분당 10, 하루 100
HEADER_KEEP = ("x-ratelimit-", "x-quota-", "retry-after", "x-genrank-stale", "etag")


class Stop(Exception):
    """한도·키·오류 때문에 더 진행하지 않는다."""


def now_kst():
    return datetime.now(KST)


def limits_for(moment):
    return LIMITS_SUNDAY if moment.weekday() == 6 else LIMITS_WEEKDAY


def read_key(env_file):
    path = Path(env_file)
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "GENRANK_API_KEY":
                value = value.strip().strip("\"'")
                if value:
                    # http.client는 잘못된 헤더 값을 예외 메시지에 그대로 적으므로 미리 거른다.
                    if not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
                        raise Stop("GENRANK_API_KEY에 쓸 수 없는 문자가 있다(값은 표시하지 않음)")
                    return value
    raise Stop(f"키 필요: {env_file}의 GENRANK_API_KEY가 비어 있다")


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """Authorization 헤더가 다른 호스트로 넘어가지 않게 한다."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, root, env_file, base_url=API_BASE, sleep=time.sleep, max_today=None):
        parts = urllib.parse.urlsplit(base_url)
        if base_url != API_BASE and parts.hostname not in ("127.0.0.1", "localhost"):
            raise Stop("키는 genrank.com API와 로컬 시험 서버에만 보낸다")
        self.root = Path(root)
        self.env_file = env_file
        self.base = base_url
        self.sleep = sleep
        self.max_today = max_today
        self.opener = urllib.request.build_opener(SameHostRedirect)
        self.last_sent = 0.0
        self.sent = 0
        self._key = None

    # ---- 한도 장부 -------------------------------------------------------
    @property
    def ledger(self):
        return self.root / "_ledger.jsonl"

    def entries_today(self):
        day = now_kst().date().isoformat()
        if not self.ledger.exists():
            return []
        rows = [json.loads(x) for x in self.ledger.read_text(encoding="utf-8").splitlines() if x]
        return [r for r in rows if r["kst_day"] == day]

    def used_today(self):
        """실패한 호출은 차감됐는지 모르므로 쓴 것으로 치고, 앞뒤 응답의 서버 잔여량으로 알 수 있으면 실제 차감으로 고친다."""
        used = sure = unsure = 0
        left = None
        for row in self.entries_today():
            if row["status"] in (200, 404, 410, 429):
                sure += row["cost"]
            else:
                unsure += row["cost"]
            now = row["headers"].get("x-quota-remaining")
            if now is not None:
                if left is not None:
                    unsure = max(0, min(unsure, left - int(now) - sure))
                used, sure, unsure, left = used + sure + unsure, 0, 0, int(now)
        return used + sure + unsure

    def server_remaining(self):
        for row in reversed(self.entries_today()):
            value = row["headers"].get("x-quota-remaining")
            if value is not None:
                return int(value)
        return None

    def room(self):
        """오늘 더 부를 수 있는 건수."""
        cap, reserve, _ = limits_for(now_kst())
        if self.max_today is not None:
            cap = min(cap, self.max_today)
        room = cap - self.used_today()
        if self.server_remaining() is not None:
            room = min(room, self.server_remaining() - reserve)
        return max(room, 0)

    def check_budget(self, cost):
        cap, reserve, _ = limits_for(now_kst())
        if self.max_today is not None:
            cap = min(cap, self.max_today)
        used = self.used_today()
        if used + cost > cap:
            raise Stop(f"오늘 상한 {cap}건 중 {used}건 사용, {cost}건을 더 부를 수 없다")
        remaining = self.server_remaining()
        if remaining is not None and remaining - cost < reserve:
            raise Stop(f"서버 잔여 {remaining}건, 남겨 둘 {reserve}건 때문에 {cost}건을 부르지 않는다")

    def log(self, path, params, status, cost, headers):
        self.root.mkdir(parents=True, exist_ok=True)
        row = {"at": now_kst().isoformat(timespec="seconds"), "kst_day": now_kst().date().isoformat(),
               "path": path, "params": params, "status": status, "cost": cost, "headers": headers}
        with self.ledger.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # ---- 저장 ------------------------------------------------------------
    @staticmethod
    def file_name(path, params):
        query = urllib.parse.urlencode(sorted(params.items()))
        digest = hashlib.sha1(f"{path}?{query}".encode()).hexdigest()[:10]
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", path.strip("/"))[:80]
        return f"{stem}__{digest}.json"

    def cached(self, week, path, params):
        file = self.root / week / self.file_name(path, params)
        return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None

    def save(self, week, path, params, body, status, headers):
        folder = self.root / week
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / self.file_name(path, params)
        part = file.with_suffix(".part")   # 쓰다가 끊겨도 반쪽 파일을 받은 것으로 읽지 않게 한다
        part.write_bytes(body)
        os.replace(part, file)
        meta = {"path": path, "params": params, "status": status, "headers": headers,
                "fetched_at": now_kst().isoformat(timespec="seconds")}
        file.with_suffix(".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        return file

    # ---- 호출 ------------------------------------------------------------
    def request(self, path, params, cost=1):
        """(status, body, headers). 429 분당 제한과 503은 Retry-After만큼 기다려 다시 부른다."""
        if self._key is None:
            self._key = read_key(self.env_file)
        url = f"{self.base}{path}?{urllib.parse.urlencode(params)}"
        for _ in range(4):
            self.check_budget(cost)
            interval = limits_for(now_kst())[2]
            wait = self.last_sent + interval - time.monotonic()
            if wait > 0:
                self.sleep(wait)
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self._key}",
                                                       "User-Agent": "genrank-recon"})
            self.last_sent = time.monotonic()
            self.sent += 1
            try:
                with self.opener.open(req, timeout=60) as res:
                    status, body, raw_headers = res.status, res.read(), res.headers
            except urllib.error.HTTPError as err:
                status, body, raw_headers = err.code, err.read(), err.headers
            except Exception as err:   # 예외 문자열은 버리고 종류만 알린다(요청 헤더 노출 방지)
                self.log(path, params, 0, cost, {})
                raise Stop(f"연결 실패 {type(err).__name__}: {path}") from None
            headers = {k.lower(): v for k, v in raw_headers.items() if k.lower().startswith(HEADER_KEEP)}
            self.log(path, params, status, 0 if status == 429 else cost, headers)
            if status in (429, 503):
                if b"QUOTA_EXCEEDED" in body:
                    raise Stop(f"한도 소진(429 QUOTA_EXCEEDED), Retry-After={headers.get('retry-after')}")
                self.sleep(int(headers.get("retry-after", 60)) + 1)
                continue
            if status in (401, 403):
                raise Stop(f"키 거부: HTTP {status}")
            return status, body, headers
        raise Stop(f"재시도 4번 실패: {path}")

    def get(self, week, path, params=None, cost=1):
        params = {"language": LANG, **(params or {})}
        hit = self.cached(week, path, params)
        if hit is not None:
            return hit
        status, body, headers = self.request(path, params, cost)
        if status != 200:
            raise Stop(f"HTTP {status} {path}: {body[:200].decode('utf-8', 'replace')}")
        self.save(week, path, params, body, status, headers)
        return json.loads(body)

    def current_week(self, refresh=False, scope="national"):
        """저장된 가장 최근 측정 주. 없거나 refresh면 /runs를 불러 정한다. 지역 측정은 전국보다 몇 시간 늦게 끝난다."""
        national = {"language": LANG, "weeks": "26"}
        regional = {**national, "scope": "regional"}
        saved = sorted(p.parent.name for q in (national, regional) for p in self.root.glob(f"*/{self.file_name('/runs', q)}"))
        params = regional if scope == "regional" else national
        if saved and not refresh:
            return saved[-1]
        status, body, headers = self.request("/runs", params)
        if status != 200:
            raise Stop(f"HTTP {status} /runs")
        done = [r["week_start"] for r in json.loads(body)["runs"] if r["status"] == "completed"]
        if not done:
            raise Stop("/runs에 완료된 주가 없다")
        week = max(done)
        self.save(week, "/runs", params, body, status, headers)
        return week


# ---- 명령 ---------------------------------------------------------------
def cmd_map(client, week, args):
    regional_runs = client.get(week, "/runs", {"scope": "regional", "weeks": "26"})
    client.get(week, "/models")
    client.get(week, "/models", {"scope": "regional"})
    regions = client.get(week, "/regions")
    categories = client.get(week, "/categories", {"limit": "1000"})
    client.get(week, "/sources", {"limit": "100"})
    print(f"측정 주 {week} | 지역 실행 {len(regional_runs['runs'])}건 | 지역 {len(regions['regions'])}곳 | "
          f"카테고리 {len(categories['categories'])}개")


def cmd_catalog(client, week, args):
    categories = client.get(week, "/categories", {"limit": "1000"})["categories"]
    tops = [c["key"] for c in categories if not c.get("parent_key")]
    total = 0
    for key in tops:
        offset = 0
        while True:
            page = client.get(week, f"/categories/{key}/questions", {"limit": "200", "offset": str(offset)})
            total += len(page["questions"])
            offset += 200
            if offset >= page["total"]:
                break
    print(f"측정 주 {week} | 최상위 분류 {len(tops)}개 | 질문 {total}개")


def load_catalog(root, week):
    """저장된 /categories/*/questions 응답에서 {slug: 질문} 을 만든다."""
    catalog = {}
    for file in sorted((Path(root) / week).glob("categories_*_questions__*.json")):
        if file.name.endswith(".meta.json"):
            continue
        page = json.loads(file.read_text(encoding="utf-8"))
        key = page["category"]["key"]
        for q in page["questions"]:
            catalog.setdefault(q["slug"], {**q, "top_category": key})
    return catalog


def select_group(group, catalog, regions):
    """한 묶음의 slug 목록. 손으로 고른 slugs, 정규식에 걸린 전국 질문(지표 순), 지역 질문 순서다.

    지역 질문은 leaves x regions 가운데 /regions에 있는 짝만 쓴다. 전체는 budget에서 자른다.
    """
    explicit = [s for s in group.get("slugs", []) if s in catalog]
    text_re = re.compile(group["text_regex"]) if group.get("text_regex") else None
    matched = [q for q in catalog.values() if text_re and q.get("status", "active") == "active"
               and text_re.search(q["text"]) and q["slug"] not in explicit]
    matched.sort(key=lambda q: (-((q.get("rank") or {}).get("score") or 0), q["slug"]))
    by_slug = {r["slug"]: {x["key"] for x in r.get("leaves", [])} for r in regions}
    regional = [f"{leaf}--{region}" for leaf in group.get("leaves", []) for region in group.get("regions", [])
                if leaf in by_slug.get(region, set())]
    budget = group["budget"]
    regional = regional[: group.get("regional_budget", budget)]
    picked = (explicit + [q["slug"] for q in matched])[: budget - len(regional)] + regional
    exclude = group.get("exclude_regex")
    return [s for s in picked if not (exclude and re.search(exclude, s))]


def cmd_select(client, week, args):
    catalog = load_catalog(client.root, week)
    if not catalog:
        raise Stop("먼저 catalog를 실행한다")
    regions = client.cached(week, "/regions", {"language": LANG}) or {"regions": []}
    groups = json.loads(Path(args.groups).read_text(encoding="utf-8"))["groups"]
    taken, selection = set(), {}
    for group in groups:
        slugs = [s for s in select_group(group, catalog, regions["regions"]) if s not in taken]
        taken.update(slugs)
        selection[group["name"]] = slugs
        for slug in group.get("slugs", []):
            if slug not in catalog:
                print(f"  경고: 목록에 없는 slug {slug}")
        print(f"{group['name']}: {len(slugs)}개")
    out = client.root / week / "selection.json"
    out.write_text(json.dumps(selection, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"합계 {len(taken)}개 → {out}")


def have_results(root, week):
    """이미 저장한 답변(또는 없다고 확인한) slug."""
    have = set()
    for file in (Path(root) / week).glob("questions_*results__*.json"):
        if file.name.endswith(".meta.json"):
            continue
        data = json.loads(file.read_text(encoding="utf-8"))
        for item in data.get("results", [data]):
            if "question" in item:
                have.add(item["question"]["slug"])
        have.update(data.get("missing", []))
    return have


def cmd_results(client, week, args):
    selection = json.loads((client.root / week / "selection.json").read_text(encoding="utf-8"))
    names = args.group or list(selection)
    have = have_results(client.root, week)
    todo = [s for n in names for s in selection[n] if s not in have]
    if args.limit is not None:
        todo = todo[: args.limit]
    print(f"받을 질문 {len(todo)}개 (저장됨 {len(have)}개), 오늘 사용 {client.used_today()}건")
    for i in range(0, len(todo), BULK_SIZE):
        chunk = todo[i:i + BULK_SIZE]
        chunk = chunk[: client.room()]   # 남은 한도가 묶음보다 작으면 되는 만큼만 부른다
        if not chunk:
            raise Stop(f"오늘 한도 도달. 남은 질문 {len(todo) - i}개")
        client.get(week, "/questions/results", {"slugs": ",".join(chunk)}, cost=len(chunk))
    print(f"완료. 오늘 사용 {client.used_today()}건, 서버 잔여 {client.server_remaining()}")


def cmd_past(client, week, args):
    selection = json.loads((client.root / week / "selection.json").read_text(encoding="utf-8"))
    slugs = [s for n in (args.group or list(selection)) for s in selection[n]][: args.limit]
    done = 0
    for slug in slugs:
        params = {"language": LANG, "week": args.week}
        path = f"/questions/{slug}/results"
        if client.cached(args.week, path, params) is not None:
            continue
        status, body, headers = client.request(path, params)
        if status in (200, 404):   # 404(그 주에 측정 없음)도 저장해 다시 부르지 않는다
            client.save(args.week, path, params, body, status, headers)
            done += 1
        else:
            raise Stop(f"HTTP {status} {path}")
    print(f"{args.week}: 새로 받은 {done}개, 오늘 사용 {client.used_today()}건")


def get_optional(client, week, path, params=None, cost=1):
    """200·404·410은 저장해 다시 부르지 않는다. 200이 아니면 None."""
    params = {"language": LANG, **(params or {})}
    file = client.root / week / client.file_name(path, params)
    if not file.exists():
        status, body, headers = client.request(path, params, cost)
        if status not in (200, 404, 410):
            raise Stop(f"HTTP {status} {path}: {body[:200].decode('utf-8', 'replace')}")
        client.save(week, path, params, body, status, headers)
    data = json.loads(file.read_text(encoding="utf-8"))
    return None if "code" in data else data


def verify(path, data, week, methodology=METHODOLOGY):
    """필드 구성, 측정 주, 질문별 방법론 버전이 다르면 멈춘다. 응답 겉면(meta)의 버전은 지금 서버의 것이라 달라도 알리기만 한다."""
    found = differences(path, data)
    if found:
        version = (data.get("meta") or {}).get("methodology_version") if isinstance(data, dict) else None
        raise Stop(f"{path} 응답의 형식이 달라졌다(방법론 {version}). 나머지는 부르지 않았다. 받은 것은 {week}에 있다\n  "
                   + "\n  ".join(found))
    weeks = {r["week_start"] for r in data.get("results", [])} - {week}
    if weeks:
        raise Stop(f"답의 측정 주가 {', '.join(sorted(weeks))}이다({week}이어야 한다). 나머지는 부르지 않았다")
    versions = {r["methodology_version"] for r in data.get("results", [])} - {methodology}
    if versions:
        raise Stop(f"답의 방법론이 {', '.join(sorted(versions))}이다({methodology}이어야 한다). 나머지는 부르지 않았다. "
                   "/methodology의 변경 이력을 보고, 문제가 없으면 genrank_shape.METHODOLOGY를 고친다")
    outer = data["meta"]["methodology_version"] if data.get("results") else methodology
    if outer != methodology:
        print(f"알림: 응답 겉면의 방법론은 {outer}이고 질문별 결과는 {methodology}이다")


def saved_answers(client, folder, week, wanted, methodology):
    """저장된 질문(측정이 없다고 확인한 것 포함). 저장된 응답도 다시 확인한다."""
    have = set()
    for file in sorted((client.root / folder).glob("questions_results__*.json")):
        if file.name.endswith(".meta.json"):
            continue
        data = json.loads(file.read_text(encoding="utf-8"))
        if not any(slug in file.with_suffix(".meta.json").read_text(encoding="utf-8") for slug in wanted):
            continue
        verify("/questions/results", data, week, methodology)
        have |= {r["question"]["slug"] for r in data["results"]} | set(data["missing"])
    return have


def fetch_answers(client, folder, params, methodology):
    """질문 하나로 주, 형식, 방법론을 확인한 뒤에만 나머지를 묶음으로 받는다. 이어서 받을 때도 하나부터 다시 확인한다. 저장된 질문은 다시 부르지 않는다. (받은 수, 없는 질문들)."""
    week, wanted = folder.split("/")[0], params["slugs"].split(",")
    have = saved_answers(client, folder, week, set(wanted), methodology)
    todo, got, missing = [s for s in dict.fromkeys(wanted) if s not in have], 0, []
    while todo:
        chunk = todo[: min(FETCH_SIZE if got else 1, client.room())]
        if not chunk:
            raise Stop(f"오늘 한도 도달. 이 묶음에서 새로 받은 질문 {got}개, 남은 질문 {len(todo)}개")
        query = {"language": LANG, **params, "slugs": ",".join(chunk)}
        status, body, headers = client.request("/questions/results", query, len(chunk))
        if status != 200:
            raise Stop(f"HTTP {status} /questions/results: {body[:200].decode('utf-8', 'replace')}")
        data = json.loads(body)
        rows = data.get("results") if isinstance(data, dict) else None
        weeks = {r.get("week_start") for r in rows if isinstance(r, dict)} - {None} if isinstance(rows, list) else set()
        # 다른 주의 답은 이 주의 자료로 읽히지 않게 따로 둔다
        client.save(f"{folder}/_other_week" if weeks - {week} else folder, "/questions/results", query, body, status, headers)
        verify("/questions/results", data, week, methodology)
        if rows and not got:
            print(f"확인: 측정 주 {week}, 질문별 방법론 {methodology}, 필드 구성 같음")
        missing += data["missing"]
        got += len(rows)
        todo = todo[len(chunk):]
    return got, missing


def cmd_fetch(client, week, args):
    """요청 목록을 차례로 받는다. folder는 data-root 아래 저장 위치(기본은 현재 측정 주)."""
    requests = json.loads(Path(args.requests).read_text(encoding="utf-8"))
    before = client.used_today()
    print(f"측정 주 {week}")
    for item in requests:
        params, folder = item.get("params", {}), item.get("folder") or week
        if item["path"] == "/questions/results":
            got, missing = fetch_answers(client, folder, params, args.methodology)
            print(f"답변 새로 받음 {got}개" + (f", 측정이 없는 질문 {len(missing)}개: {', '.join(missing)}" if missing else ""))
        else:
            data = get_optional(client, folder, item["path"], params)
            if data is not None:
                verify(item["path"], data, folder)
    print(f"요청 {len(requests)}개 처리, 이번에 {client.used_today() - before}건, 오늘 {client.used_today()}건, "
          f"서버 잔여 {client.server_remaining()}")


def cmd_status(client, week, args):
    cap, reserve, interval = limits_for(now_kst())
    print(f"오늘(KST {now_kst().date()}) 사용 {client.used_today()}/{cap}건, 서버 잔여 {client.server_remaining()}, "
          f"예비 {reserve}, 호출 간격 {interval}초")


COMMANDS = {"map": cmd_map, "catalog": cmd_catalog, "select": cmd_select,
            "results": cmd_results, "past": cmd_past, "fetch": cmd_fetch, "status": cmd_status}


def main(argv=None, sleep=time.sleep):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=COMMANDS)
    ap.add_argument("--data-root", default=DEFAULT_ROOT)
    ap.add_argument("--env-file", default=DEFAULT_ENV)
    ap.add_argument("--base-url", default=API_BASE)
    ap.add_argument("--groups", default=str(Path(__file__).with_name("groups.json")))
    ap.add_argument("--group", action="append")
    ap.add_argument("--requests", help="fetch: 요청 목록 JSON")
    ap.add_argument("--methodology", default=METHODOLOGY, help="fetch: 질문별 결과에 적혀 있어야 하는 방법론 버전")
    ap.add_argument("--max-today", type=int, help="오늘 장부 누적이 이 값을 넘기 전에 멈춘다")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--week", help="past: 지난 측정 주(일요일 YYYY-MM-DD)")
    ap.add_argument("--refresh-runs", action="store_true", help="새 측정 주가 났는지 /runs를 다시 부른다")
    ap.add_argument("--runs-scope", choices=("national", "regional"), default="national", help="--refresh-runs가 볼 측정. 지역 질문은 regional")
    args = ap.parse_args(argv)
    if args.command == "past" and not args.week:
        ap.error("past에는 --week가 필요하다")
    try:
        client = Client(args.data_root, args.env_file, args.base_url, sleep, args.max_today)
        week = None if args.command == "status" else client.current_week(args.refresh_runs, args.runs_scope)
        COMMANDS[args.command](client, week, args)
    except Stop as stop:
        print(f"중단: {stop}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
