"""받아 둔 GenRank 응답(<data-root>/<측정 주>/)을 읽는다. 호출은 하지 않는다. 받는 것은 scripts/genrank_collect.py다."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

PUNCT = re.compile(r"[\s·ㆍ.,\-_'’`&+]")


def week_items(root, week):
    """{slug: 결과}. 묶음 응답과 질문별 응답을 모두 읽는다."""
    found = {}
    for file in sorted((Path(root) / week).glob("questions_*.json")):
        if file.name.endswith(".meta.json") or "history" in file.name:
            continue
        body = json.loads(file.read_text(encoding="utf-8"))
        for item in body.get("results", [body]):
            if item.get("week_start") == week and "responses" in item:
                found[item["question"]["slug"]] = item
    return found


def region_words(root, week):
    """{지역 slug: 그 지역을 부르는 말들}."""
    file = next(f for f in (Path(root) / week).glob("regions__*.json") if not f.name.endswith(".meta.json")
                and json.loads(f.read_text(encoding="utf-8"))["meta"].get("language", "ko") == "ko")
    words = {}
    for region in json.loads(file.read_text(encoding="utf-8"))["regions"]:
        name = region["name_ko"].split()[-1]
        words[region["slug"]] = {w.lower() for w in region["aliases"] + [name, name[:-1]] if len(w) >= 2}
    return words


def mention_counts(item):
    """{entity_id: (4주 합계, 언급한 서비스 집합)}. 이번 주에 답이 있는 6개 서비스만 센다."""
    current = {r["model_id"] for r in item["responses"]}
    total, services = Counter(), defaultdict(set)
    for cell in item["cells_4w"]["cells"]:
        if cell["mentions"] and cell["model_id"] in current:
            total[cell["entity_id"]] += cell["mentions"]
            services[cell["entity_id"]].add(cell["model_id"])
    return {i: (total[i], services[i]) for i in total}


def sentences(item):
    """(서비스, 문장)들."""
    for response in item["responses"]:
        for line in re.split(r"(?<=[.!?。])\s+|\n", response["response_text"] or ""):
            if line.strip():
                yield response["model_id"], line.strip()
