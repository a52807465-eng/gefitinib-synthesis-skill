"""반응 중심의 3차원 접근성 분석.

친핵체가 다가오는 방향에서 반응 중심 주위가 비어 있는지를 센다.
수업 자료 4.4~4.5절의 절차를 따른다. Discovery Studio Visualizer 는
윈도우 전용이라 맥에서 쓸 수 없으므로 RDKit 으로 같은 계산을 한다.

접근 지점은 반응 중심에서 3.0 A 떨어진 점이다.
1단계는 끊어질 C-Cl 결합의 반대쪽(뒷면 공격),
2단계는 방향족 고리면의 수직 방향(친핵성 방향족 치환)이다.
그 지점에서 3.5 A 이내의 원자 수를 센다. 반응 중심과 직접 결합한 원자는 뺀다.
저에너지 형태 20개의 평균을 적는다.

출력: results/accessibility.json
"""
import json, os
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem

N_CONF, APPROACH, RADIUS = 20, 3.0, 3.5

def embed(smiles):
    m = Chem.AddHs(Chem.MolFromSmiles(smiles))
    ps = AllChem.ETKDGv3()
    ps.randomSeed = 42
    AllChem.EmbedMultipleConfs(m, numConfs=N_CONF, params=ps)
    AllChem.MMFFOptimizeMoleculeConfs(m, maxIters=500)
    return m

def positions(m, cid):
    return np.array(m.GetConformer(cid).GetPositions())

def excluded(m, idx):
    return {idx} | {n.GetIdx() for n in m.GetAtomWithIdx(idx).GetNeighbors()}

def probe(pos, m, idx, direction):
    p = pos[idx] + APPROACH * direction
    ex = excluded(m, idx)
    d = np.linalg.norm(pos - p, axis=1)
    near = [(d[i], m.GetAtomWithIdx(i).GetSymbol()) for i in range(len(d)) if i not in ex]
    n = sum(1 for dist, _ in near if dist <= RADIUS)
    return n, min(near)

def ring_normal(m, pos, idx):
    for ring in m.GetRingInfo().AtomRings():
        if idx in ring and all(m.GetAtomWithIdx(i).GetIsAromatic() for i in ring):
            a, b, c = pos[ring[0]], pos[ring[1]], pos[ring[2]]
            n = np.cross(b - a, c - a)
            return n / np.linalg.norm(n)
    raise ValueError("방향족 고리를 찾지 못했다")

def analyze(label, smiles, finder, mode):
    m = embed(smiles)
    idx, name = finder(m)
    counts, nearest = [], []
    for cid in range(m.GetNumConformers()):
        pos = positions(m, cid)
        if mode == "backside":
            cl = [n for n in m.GetAtomWithIdx(idx).GetNeighbors() if n.GetSymbol() == "Cl"][0]
            u = pos[idx] - pos[cl.GetIdx()]
            dirs = [u / np.linalg.norm(u)]
        else:
            n = ring_normal(m, pos, idx)
            dirs = [n, -n]
        res = [probe(pos, m, idx, d) for d in dirs]
        best = min(res, key=lambda r: r[0])
        counts.append(best[0])
        nearest.append(best[1][0])
    return {"label": label, "atom_name": name, "atom_index": idx, "mode": mode,
            "n_conformers": m.GetNumConformers(),
            "mean_atoms_within_3.5A": round(float(np.mean(counts)), 2),
            "min_atoms": int(np.min(counts)), "max_atoms": int(np.max(counts)),
            "mean_nearest_atom_A": round(float(np.mean(nearest)), 2)}

def c_of_cl(m):
    cl = [a for a in m.GetAtoms() if a.GetSymbol() == "Cl"][0]
    return cl.GetNeighbors()[0].GetIdx(), "C-Cl 탄소"

def aryl_c_of_cl(m):
    for a in m.GetAtoms():
        if a.GetSymbol() == "Cl" and a.GetNeighbors()[0].GetIsAromatic():
            return a.GetNeighbors()[0].GetIdx(), "퀴나졸린 C4 (Cl 결합)"
    raise ValueError("방향족 C-Cl 을 찾지 못했다")

def aryl_c2(m):
    for a in m.GetAtoms():
        if a.GetSymbol() == "C" and a.GetIsAromatic():
            ns = [n.GetSymbol() for n in a.GetNeighbors() if n.GetIsAromatic()]
            if ns.count("N") == 2:
                return a.GetIdx(), "퀴나졸린 C2 (N-CH-N)"
    raise ValueError("C2 를 찾지 못했다")

S1 = "ClCCCN1CCOCC1"
S2 = "COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1"

out = {"method": "RDKit ETKDGv3 + MMFF94", "n_conformers": N_CONF,
       "approach_distance_A": APPROACH, "count_radius_A": RADIUS,
       "note": "Discovery Studio Visualizer 는 윈도우 전용이라 RDKit 으로 같은 절차를 수행했다",
       "centers": [
           analyze("1단계 알킬 염화물 탄소", S1, c_of_cl, "backside"),
           analyze("2단계 퀴나졸린 C4", S2, aryl_c_of_cl, "ring_face"),
           analyze("2단계 퀴나졸린 C2 (비교군)", S2, aryl_c2, "ring_face"),
       ]}

os.makedirs("results", exist_ok=True)
json.dump(out, open("results/accessibility.json", "w"), ensure_ascii=False, indent=2)
for c in out["centers"]:
    print(f'{c["label"]:28s} 3.5A 이내 {c["mean_atoms_within_3.5A"]:5.2f}개  '
          f'가장 가까운 원자 {c["mean_nearest_atom_A"]:.2f}A')
print("\n저장: results/accessibility.json")
