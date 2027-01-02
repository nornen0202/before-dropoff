"""애견미용 49개 지역 질문의 앞선 세 주를 받는다. 이미 있는 것은 부르지 않는다. 키, 한도, 저장은 genrank_collect.Client가 맡는다."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import genrank_collect as col
from pipeline.answers import week_items

PREFIX = "services-pets-grooming--"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default=col.DEFAULT_ROOT)
    ap.add_argument("--env-file", default=col.DEFAULT_ENV)
    ap.add_argument("--base-url", default=col.API_BASE, help="가짜 로컬 서버로 시험할 때만 준다")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    root = Path(args.data_root)
    weeks = json.loads(Path(__file__).with_name("rules.json").read_text(encoding="utf-8"))["주"]
    slugs = sorted(s for s in week_items(root, weeks[-1]) if s.startswith(PREFIX))
    if len(slugs) != 49:
        raise col.Stop(f"{weeks[-1]} 주의 애견미용 답이 {len(slugs)}개 지역뿐이다. 49개를 먼저 받는다")
    client = col.Client(root, args.env_file, args.base_url)
    todo = []
    for week in weeks[:-1]:
        have = week_items(root, week)
        for slug in slugs:
            path, params = f"/questions/{slug}/results", {"language": col.LANG, "week": week}
            if slug not in have and client.cached(week, path, params) is None:
                todo.append((week, path, params))
    print(f"받을 것 {len(todo)}건, 오늘 더 부를 수 있는 것 {client.room()}건", flush=True)
    if args.dry_run or len(todo) > client.room():
        return 0 if args.dry_run else 2
    none = 0
    for week, path, params in todo:
        status, body, headers = client.request(path, params)
        if status not in (200, 404):
            raise col.Stop(f"HTTP {status} {path}")
        none += status == 404
        client.save(week, path, params, body, status, headers)
    print(f"새로 받은 {len(todo)}건(그 주 자료 없음 {none}건), 오늘 사용 {client.used_today()}건")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except col.Stop as stop:
        print(f"중단: {stop}", file=sys.stderr)
        sys.exit(2)
