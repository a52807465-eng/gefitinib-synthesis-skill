"""접근성 분석에 쓸 반응 중심 표시 구조 그림을 만든다.

scripts/11_accessibility.py 와 같은 기준으로 반응 중심 원자를 찾고,
그 원자에 색을 칠해 assets/ 에 PNG 로 저장한다.
주황 = 실제 반응이 일어나는 자리, 파랑 = 비교군.

출력: assets/accessibility_step1.png, assets/accessibility_step2.png
"""
import os
from rdkit import Chem
from rdkit.Chem import AllChem
from rdkit.Chem.Draw import rdMolDraw2D

ORANGE = (1.00, 0.55, 0.10)
BLUE = (0.20, 0.45, 0.90)

def draw(smiles, highlights, notes, out, legend):
    m = Chem.MolFromSmiles(smiles)
    AllChem.Compute2DCoords(m)
    for idx, label in notes.items():
        m.GetAtomWithIdx(idx).SetProp("atomNote", label)
    d = rdMolDraw2D.MolDraw2DCairo(900, 420)
    o = d.drawOptions()
    o.addStereoAnnotation = False
    o.annotationFontScale = 1.1
    o.highlightRadius = 0.45
    o.legendFontSize = 20
    rdMolDraw2D.PrepareAndDrawMolecule(
        d, m, highlightAtoms=list(highlights.keys()),
        highlightAtomColors=highlights, legend=legend)
    d.FinishDrawing()
    os.makedirs("assets", exist_ok=True)
    open(out, "wb").write(d.GetDrawingText())
    print("저장:", out)

# 1단계 — 알킬 염화물 탄소 (뒷면 공격을 받는 자리)
s1 = "ClCCCN1CCOCC1"
m1 = Chem.MolFromSmiles(s1)
cl = [a for a in m1.GetAtoms() if a.GetSymbol() == "Cl"][0]
c1 = cl.GetNeighbors()[0].GetIdx()
draw(s1, {c1: ORANGE}, {},
     "assets/accessibility_step1.png", "")

# 2단계 — 퀴나졸린 C4(반응 자리)와 C2(비교군)
s2 = "COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1"
m2 = Chem.MolFromSmiles(s2)
c4 = None
c2 = None
for a in m2.GetAtoms():
    if a.GetSymbol() == "Cl" and a.GetNeighbors()[0].GetIsAromatic():
        c4 = a.GetNeighbors()[0].GetIdx()
    if a.GetSymbol() == "C" and a.GetIsAromatic():
        ns = [n.GetSymbol() for n in a.GetNeighbors() if n.GetIsAromatic()]
        if ns.count("N") == 2:
            c2 = a.GetIdx()
if c4 is None or c2 is None:
    raise ValueError("반응 중심을 찾지 못했다")
draw(s2, {c4: ORANGE, c2: BLUE}, {c4: "C4", c2: "C2"},
     "assets/accessibility_step2.png", "")
