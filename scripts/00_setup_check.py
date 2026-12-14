"""0단계 - 입력 확인과 실행 기록 시작."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest as M

from rdkit import Chem, RDLogger
RDLogger.DisableLog("rdApp.*")


def resolve(text):
    """SMILES로 읽히면 그대로, 아니면 이름으로 보고 PubChem 조회를 안내한다."""
    mol = Chem.MolFromSmiles(text)
    if mol is not None:
        return {"name": None, "smiles": Chem.MolToSmiles(mol), "input_was": "smiles"}
    return {"name": text, "smiles": None, "input_was": "name"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="화합물명 또는 SMILES")
    ap.add_argument("--name", help="--input 이 SMILES일 때 함께 적을 물질명")
    a = ap.parse_args()

    os.makedirs("results", exist_ok=True)
    info = resolve(a.input)
    if a.name:
        info["name"] = a.name

    if info["smiles"] is None:
        print(f"[확인 필요] '{a.input}' 을 SMILES로 읽지 못했다.")
        print("  화합물명으로 보인다. PubChem에서 SMILES를 찾아 아래처럼 다시 실행한다:")
        print(f'  python scripts/00_setup_check.py --input "<SMILES>" --name "{a.input}"')
        M.record("입력 확인", "failed", failure_category="설정 오류",
                 note=f"SMILES 미확정: {a.input}")
        sys.exit(1)

    m = M.load()
    m["input"] = info
    M.save(m)
    M.record("입력 확인", "success", note=f"{info['name'] or '(이름 미기재)'} / {info['smiles']}")

    print(f"물질명 : {info['name'] or '(미기재)'}")
    print(f"SMILES : {info['smiles']}")
    print(f"기록    : results/manifest.json")


if __name__ == "__main__":
    main()
