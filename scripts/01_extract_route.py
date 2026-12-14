"""aizynthcli 출력(routes.json.gz)에서 경로를 꺼내 정방향 반응식으로 바꾼다.

AiZynthFinder의 트리는 역합성 방향(생성물 -> 반응물)이다. 보고서와 조건·수율
모델은 정방향(반응물 >> 생성물)을 쓰므로 여기서 뒤집는다.

사용법:
  python scripts/01_extract_route.py --list
  python scripts/01_extract_route.py --target 0 --route 0 --name "게피티닙"
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest as M

import pandas as pd


def load_output(path):
    return pd.read_json(path, orient="table")


def walk(tree, depth=0, acc=None):
    """트리를 훑어 (깊이, 생성물, 반응물목록)을 모은다.

    mol 노드의 자식은 reaction 노드, reaction 노드의 자식은 전구체 mol 노드다.
    """
    if acc is None:
        acc = []
    if tree.get("type") == "mol":
        product = tree["smiles"]
        for rxn in tree.get("children", []) or []:
            reactants = [c["smiles"] for c in (rxn.get("children") or [])
                         if c.get("type") == "mol"]
            if reactants:
                acc.append((depth, product, reactants))
            for c in (rxn.get("children") or []):
                walk(c, depth + 1, acc)
    return acc


def tree_to_steps(tree):
    """깊은 단계가 먼저 일어나므로 깊이 내림차순으로 번호를 매긴다."""
    found = walk(tree)
    found.sort(key=lambda x: -x[0])
    steps = []
    for i, (_d, product, reactants) in enumerate(found, 1):
        steps.append({
            "step": i,
            "reaction_smiles": ".".join(reactants) + ">>" + product,
            "reactants": reactants,
            "product": product,
            "reaction_type": None,   # 구조 변화를 보고 직접 채운다
        })
    return steps


def count_steps(tree):
    return len(walk(tree))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="results/routes.json.gz")
    ap.add_argument("--list", action="store_true", help="경로 요약만 출력")
    ap.add_argument("--target", type=int, default=0, help="몇 번째 물질인지 (0부터)")
    ap.add_argument("--route", type=int, default=0, help="몇 번째 경로인지 (0부터)")
    ap.add_argument("--name", help="물질명 (보고서에 쓸 한글 이름)")
    ap.add_argument("--out", default="results/route_reactions.json")
    a = ap.parse_args()

    if not os.path.exists(a.input):
        print(f"[오류] 출력 파일이 없다: {a.input}")
        M.record("경로 추출", "failed", model="aizynthfinder",
                 failure_category="설정 오류", note=f"입력 없음: {a.input}")
        sys.exit(1)

    df = load_output(a.input)

    if a.list:
        for ti, row in df.iterrows():
            print(f"\n[물질 {ti}] {row['target']}")
            print(f"  해결됨(is_solved) : {row.get('is_solved')}")
            print(f"  탐색 시간          : {row.get('search_time'):.2f} s"
                  if row.get("search_time") is not None else "")
            trees = row.get("trees") or []
            print(f"  경로 개수          : {len(trees)}")
            for ri, t in enumerate(trees[:10]):
                print(f"    경로 {ri}: {count_steps(t)}단계")
            if len(trees) > 10:
                print(f"    ... 외 {len(trees)-10}개")
        print("\n경로를 고르려면:")
        print('  python scripts/01_extract_route.py --target 0 --route 0 --name "물질명"')
        return

    row = df.iloc[a.target]
    trees = row.get("trees") or []
    if a.route >= len(trees):
        print(f"[오류] 경로 {a.route} 가 없다. 이 물질의 경로는 {len(trees)}개다.")
        sys.exit(1)

    steps = tree_to_steps(trees[a.route])
    route = {
        "target": {"name": a.name, "smiles": row["target"]},
        "source": "aizynthfinder",
        "route_index": a.route,
        "is_solved": bool(row.get("is_solved")),
        "n_steps": len(steps),
        "steps": steps,
    }
    os.makedirs("results", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(route, f, ensure_ascii=False, indent=2)

    M.record("경로 추출", "success", model="aizynthfinder",
             note=f"{a.name or row['target']} / 경로 {a.route} / {len(steps)}단계",
             files=[a.out, a.input])

    print(f"{a.name or row['target']} · 경로 {a.route} · {len(steps)}단계\n")
    for s in steps:
        print(f"  {s['step']}단계")
        print(f"    반응물 : {' + '.join(s['reactants'])}")
        print(f"    생성물 : {s['product']}")
        print(f"    반응식 : {s['reaction_smiles']}\n")
    print(f"저장: {a.out}")
    print("\n다음: 각 단계의 reaction_type 을 채우고, 구조 그림을 그린다")
    print("  python scripts/07_render_structures.py")


if __name__ == "__main__":
    main()
