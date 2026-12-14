"""수율 모델(Yield-BERT, DRFP 회귀)의 적용 범위 판정.

두 모델은 아릴 할라이드 + 아민의 Buchwald-Hartwig C-N 커플링으로 학습되었다.
이 반응군 밖의 반응을 넣으면 숫자는 나오지만 수율이 아니다.
"""
from rdkit import Chem
from rdkit import RDLogger

RDLogger.DisableLog("rdApp.*")

# 방향족 탄소에 붙은 할로젠 (Cl, Br, I). F는 BH 커플링 기질로 거의 쓰이지 않는다.
ARYL_HALIDE = Chem.MolFromSmarts("[c][Cl,Br,I]")
# N-H 를 가진 아민 (1차/2차). 아마이드 질소만 제외한다.
# 아닐린(방향족에 붙은 NH2)도 Buchwald-Hartwig의 정상적인 기질이므로 제외하지 않는다.
NH_AMINE = Chem.MolFromSmarts("[NX3;H1,H2;!$(NC=[O,S,N])]")
# 방향족 탄소에 붙은 질소 (생성물 쪽에서 찾는다)
ARYL_AMINE = Chem.MolFromSmarts("[c][NX3]")


def _parse(smiles):
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        raise ValueError(f"SMILES 해석 실패: {smiles}")
    return m


def _split_reaction(reaction_smiles):
    """'A.B>>C' 또는 'A.B>agents>C' 를 (반응물 리스트, 생성물 리스트)로 나눈다."""
    parts = reaction_smiles.split(">")
    if len(parts) == 3:
        left, _, right = parts
    elif len(parts) == 2:
        left, right = parts
    else:
        raise ValueError(f"반응 SMILES 형식이 아님: {reaction_smiles}")
    reactants = [s for s in left.split(".") if s]
    products = [s for s in right.split(".") if s]
    return reactants, products


def check(reaction_smiles):
    """반응 하나를 판정해 dict 로 돌려준다.

    반환: {applicable: bool, reason: str, evidence: {...}}
    """
    try:
        reactants, products = _split_reaction(reaction_smiles)
        rmols = [_parse(s) for s in reactants]
        pmols = [_parse(s) for s in products]
    except ValueError as e:
        return {"applicable": False, "reason": f"입력 해석 실패: {e}", "evidence": {}}

    has_aryl_halide = any(m.HasSubstructMatch(ARYL_HALIDE) for m in rmols)
    has_nh_amine = any(m.HasSubstructMatch(NH_AMINE) for m in rmols)

    # 생성물의 방향족 C-N 결합 수가 반응물보다 늘었는지 본다.
    n_aryl_n_react = sum(len(m.GetSubstructMatches(ARYL_AMINE)) for m in rmols)
    n_aryl_n_prod = sum(len(m.GetSubstructMatches(ARYL_AMINE)) for m in pmols)
    forms_aryl_cn = n_aryl_n_prod > n_aryl_n_react

    evidence = {
        "aryl_halide_in_reactants": has_aryl_halide,
        "nh_amine_in_reactants": has_nh_amine,
        "aryl_CN_count_reactants": n_aryl_n_react,
        "aryl_CN_count_products": n_aryl_n_prod,
        "new_aryl_CN_bond": forms_aryl_cn,
    }

    if has_aryl_halide and has_nh_amine and forms_aryl_cn:
        return {
            "applicable": True,
            "reason": "아릴 할라이드와 N-H 아민에서 새로운 방향족 C-N 결합이 "
                      "생기므로 Buchwald-Hartwig 커플링으로 판정한다.",
            "evidence": evidence,
        }

    missing = []
    if not has_aryl_halide:
        missing.append("반응물에 아릴 할라이드가 없다")
    if not has_nh_amine:
        missing.append("반응물에 N-H 아민이 없다")
    if not forms_aryl_cn:
        missing.append("생성물에 새로 생긴 방향족 C-N 결합이 없다")
    return {
        "applicable": False,
        "reason": "학습 반응군(Buchwald-Hartwig C-N 커플링) 밖이다: "
                  + ", ".join(missing) + ".",
        "evidence": evidence,
    }


if __name__ == "__main__":
    import json
    import sys

    tests = sys.argv[1:] or [
        # 교수님 예제 1단계: 에터 형성 -> 적용 불가여야 한다
        "ClCC1CO1.Oc1cccc2ccccc12>>C(C1CO1)Oc1cccc2ccccc12",
        # 교수님 예제 2단계: 에폭사이드 개환 -> 적용 불가여야 한다
        "CC(C)N.C(C1CO1)Oc1cccc2ccccc12>>CC(C)NCC(O)COc1cccc2ccccc12",
        # 진짜 Buchwald-Hartwig: 아이오도피리딘 + 톨루이딘 -> 적용 가능이어야 한다
        "Ic1ccccn1.Cc1ccc(N)cc1>>Cc1ccc(Nc2ccccn2)cc1",
    ]
    for t in tests:
        r = check(t)
        mark = "적용 가능" if r["applicable"] else "적용 불가"
        print(f"[{mark}] {t}")
        print(f"    {r['reason']}")
        print(f"    {json.dumps(r['evidence'], ensure_ascii=False)}\n")
