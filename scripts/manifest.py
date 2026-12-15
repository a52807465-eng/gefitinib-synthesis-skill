"""실행 기록(manifest.json) 관리. 모든 스크립트가 이 모듈로 기록을 남긴다."""
import json
import os
import datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
MANIFEST = os.path.join(ROOT, "results", "manifest.json")


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def load():
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
        return {"created_at": _now(), "input": {}, "stages": [], "generated_files": []}
    return {"created_at": _now(), "input": {}, "stages": [], "generated_files": []}


def save(m):
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)


def record(stage, status, model=None, version=None, note=None,
           failure_category=None, files=None):
    """한 단계의 실행 결과를 기록한다.

    status: "success" | "failed" | "skipped"
    failure_category: "설정 오류" | "탐색 실패" | None
      - 설정 오류: 연결·키·설치·실행환경 문제 (모델이 돌지도 못한 경우)
      - 탐색 실패: 모델은 돌았으나 결과를 내지 못한 경우
    """
    m = load()
    m["stages"].append({
        "stage": stage, "status": status, "model": model, "version": version,
        "failure_category": failure_category, "note": note,
        "timestamp": _now(),
    })
    for p in (files or []):
        if os.path.exists(p) and p not in m["generated_files"]:
            m["generated_files"].append(p)
    m["status"] = "failed" if any(s["status"] == "failed" for s in m["stages"]) else "success"
    m["current_stage"] = stage
    save(m)
    return m
