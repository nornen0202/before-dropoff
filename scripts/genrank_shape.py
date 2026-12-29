"""GenRank 응답의 필드 구성이 알던 것과 같은지 본다. 기준은 2026-12-20 주(방법론 7.2)에 받아 둔 응답 전부이며, 그 안에서는 한 번도 다르지 않았다.

형식이나 질문별 방법론 버전이 바뀌면 수집기가 멈춘다. 달라진 것이 문제없다고 확인하면 이 파일을 고치고 다시 돌린다. 받은 응답은 저장돼 있어 다시 부르지 않는다.
"""
METHODOLOGY = "7.3"   # 질문별 결과의 methodology_version. 2026-12-27 주부터이고, 앞 주는 그 주의 버전이 적혀 있다
META = {"api_version": "str", "generated_at": "str", "language": "str", "measured_at": "any", "methodology_version": "str",
        "region_id": "any", "scope": "str", "week_start": "str?"}
# 경로 → {키: 종류}. 끝의 ?는 null도 됨, any는 null밖에 못 봤거나 쓰지 않는 값
SHAPES = {
    "/questions/results": {
        "": {"meta": "dict", "missing": "list", "results": "list", "unchanged": "list"},
        ".meta": META,
        ".results[]": {"cells_4w": "dict", "entities": "list", "methodology_version": "str", "models": "list", "question": "dict",
                       "responses": "list", "week_start": "str"},
        ".results[].question": {"categories": "list", "id": "str", "intent": "str?", "region_id": "str?", "replaced_by": "any",
                                "slug": "str", "status": "str", "text": "str", "topic": "str?"},
        ".results[].models[]": {"collection": "str?", "model_id": "str", "name": "str", "provider": "str", "web_search": "bool", "weight": "number"},
        ".results[].responses[]": {"citations": "list", "entities": "list", "measured_at": "str?", "model_id": "str", "response_text": "str?",
                                   "route": "str?", "search_location": "any", "status": "str", "week_start": "str"},
        ".results[].responses[].entities[]": {"id": "str", "name": "str", "rank": "number?", "role": "str?", "slug": "str"},
        ".results[].responses[].citations[]": {"domain": "str?", "title": "str?", "type": "str?", "url": "str"},
        ".results[].cells_4w": {"cells": "list", "from_week": "str", "to_week": "str"},
        ".results[].cells_4w.cells[]": {"cited": "any", "entity_id": "str", "mean_rank": "number?", "mentions": "number", "model_id": "str",
                                        "trials": "number"},
        ".results[].entities[]": {"id": "str", "name": "str", "slug": "str"},
    },
    "/regions": {
        "": {"meta": "dict", "regions": "list"},
        ".meta": META,
        ".regions[]": {"aliases": "list", "id": "str", "leaves": "list", "level": "str", "name_en": "str?", "name_ja": "str?", "name_ko": "str",
                       "parent_id": "str?", "slug": "str"},
        ".regions[].leaves[]": {"key": "str", "published": "bool", "weeks_measured": "number"},
    },
}


def kind(value):
    if isinstance(value, bool):
        return "bool"
    return {dict: "dict", list: "list", str: "str", int: "number", float: "number"}.get(type(value), "null")


def differences(path, data):
    """기준과 다른 점들의 설명. 같으면 빈 목록. 기준이 없는 경로는 보지 않는다."""
    shape, found = SHAPES.get(path), {}
    if shape is None:
        return []

    def note(text):
        found[text] = found.get(text, 0) + 1

    def walk(value, at):
        if isinstance(value, list):
            for item in value:
                if at + "[]" in shape and not isinstance(item, dict):
                    note(f"{at}[]: dict가 아니라 {kind(item)}")
                walk(item, at + "[]")
        elif isinstance(value, dict) and at in shape:
            for key in sorted(shape[at].keys() - value.keys()):
                note(f"{at}.{key}: 없어짐")
            for key in sorted(value.keys() - shape[at].keys()):
                note(f"{at}.{key}: 새로 생김")
            for key, want in shape[at].items():
                if key in value:
                    got = kind(value[key])
                    if want != "any" and got != want.rstrip("?") and not (got == "null" and want.endswith("?")):
                        note(f"{at}.{key}: {want.rstrip('?')}가 아니라 {got}")
                    walk(value[key], f"{at}.{key}")

    if not isinstance(data, dict):
        return [f"응답이 dict가 아니라 {kind(data)}"]
    walk(data, "")
    return [f"{text} ({n}곳)" for text, n in found.items()]
