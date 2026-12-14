"""단계별 반응식과 분자 구조를 PNG로 그린다. 보고서 가독성 배점용.

한글은 RDKit 그림 안에 넣지 않는다. 그림 안의 글자는 SMILES(ASCII)만 쓰고,
한글 물질명은 보고서 마크다운의 캡션으로 단다. 캡션 문구는 captions.md 로 나온다.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest as M

from rdkit import Chem, RDLogger
from rdkit.Chem import Draw, AllChem
from rdkit.Chem.Draw import rdMolDraw2D
RDLogger.DisableLog("rdApp.*")

ASSETS = "assets"


def draw_molecule(smiles, path, width=420, height=340):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return False
    AllChem.Compute2DCoords(mol)
    d = rdMolDraw2D.MolDraw2DCairo(width, height)
    opts = d.drawOptions()
    opts.clearBackground = True
    opts.bondLineWidth = 2
    rdMolDraw2D.PrepareAndDrawMolecule(d, mol)
    d.FinishDrawing()
    with open(path, "wb") as f:
        f.write(d.GetDrawingText())
    return True


def draw_reaction(reaction_smiles, path, width=1100, height=320):
    """반응식 하나를 그린다. 'A.B>>C' 형식을 받는다."""
    try:
        rxn = AllChem.ReactionFromSmarts(reaction_smiles, useSmiles=True)
    except Exception:
        return False
    if rxn is None or rxn.GetNumReactantTemplates() == 0:
        return False
    d = rdMolDraw2D.MolDraw2DCairo(width, height)
    opts = d.drawOptions()
    opts.clearBackground = True
    opts.bondLineWidth = 2
    try:
        d.DrawReaction(rxn)
    except Exception:
        return False
    d.FinishDrawing()
    with open(path, "wb") as f:
        f.write(d.GetDrawingText())
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", default="results/route_reactions.json")
    a = ap.parse_args()

    if not os.path.exists(a.route):
        print(f"[오류] 경로 파일이 없다: {a.route}")
        M.record("구조 이미지", "failed", failure_category="설정 오류",
                 note=f"경로 파일 없음: {a.route}")
        sys.exit(1)

    with open(a.route, encoding="utf-8") as f:
        route = json.load(f)

    os.makedirs(ASSETS, exist_ok=True)
    made, captions = [], []

    tgt = route.get("target", {})
    if tgt.get("smiles"):
        p = os.path.join(ASSETS, "target.png")
        if draw_molecule(tgt["smiles"], p):
            made.append(p)
            captions.append(
                f"![타깃 물질]({p})\n\n"
                f"**그림 1.** 타깃 물질 {tgt.get('name') or ''} · `{tgt['smiles']}`\n")

    fig = len(captions) + 1
    for step in route.get("steps", []):
        n = step["step"]
        rp = os.path.join(ASSETS, f"step{n}_reaction.png")
        if draw_reaction(step["reaction_smiles"], rp):
            made.append(rp)
            captions.append(
                f"![{n}단계 반응식]({rp})\n\n"
                f"**그림 {fig}.** {n}단계 · {step.get('reaction_type') or '반응 유형 미기재'}\n\n"
                f"반응 SMILES: `{step['reaction_smiles']}`\n")
            fig += 1
        else:
            print(f"[경고] {n}단계 반응식을 그리지 못했다: {step['reaction_smiles']}")

        for i, rs in enumerate(step.get("reactants", []), 1):
            p = os.path.join(ASSETS, f"step{n}_reactant{i}.png")
            if draw_molecule(rs, p):
                made.append(p)
        p = os.path.join(ASSETS, f"step{n}_product.png")
        if step.get("product") and draw_molecule(step["product"], p):
            made.append(p)

    cap_path = os.path.join(ASSETS, "captions.md")
    with open(cap_path, "w", encoding="utf-8") as f:
        f.write("<!-- 보고서에 그대로 붙여 넣는다. 한글 캡션은 여기에 있다. -->\n\n")
        f.write("\n".join(captions))
    made.append(cap_path)

    M.record("구조 이미지", "success", note=f"PNG {len(made)-1}개 생성", files=made)
    print(f"생성한 파일 {len(made)}개:")
    for p in made:
        print("  ", p)


if __name__ == "__main__":
    main()
