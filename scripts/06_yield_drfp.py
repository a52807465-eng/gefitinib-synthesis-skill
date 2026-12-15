#!/usr/bin/env python3
"""DRFP 회귀 모델로 경로 각 단계의 수율을 예측한다.

학습 자료 출처: /Users/haneul/tools/drfp/data/az/az-2048-3-true.pkl.gz
입력 조립 방식: reactant_smiles . solvent_smiles . base_smiles >> product_smiles
"""
import argparse
import gzip
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
import pickle
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, mean_absolute_error
from rdkit import Chem
from tqdm import tqdm

from drfp import DrfpEncoder

import manifest as M
import applicability

check_applicability = applicability.check
record = M.record
save = M.save

HERE = Path(__file__).resolve().parent
DATA_DIR = Path("/Users/haneul/tools/drfp/data/az")
TRAINING_DATA_PATH = DATA_DIR / "az-2048-3-true.pkl.gz"
AZ_NO_RDKIT_PATH = DATA_DIR / "az_no_rdkit.csv"
DRFP_PARAMS = {
    "n_folded_length": 2048,
    "min_radius": 0,
    "radius": 3,
    "rings": True,
}


def _split_reaction_smiles(smiles: str):
    left, sep, right = smiles.partition(">>")
    if not sep:
        raise ValueError(f"반응 SMILES에 '>>'가 없다: {smiles}")
    reactants = [s for s in left.split(".") if s]
    products = [s for s in right.split(".") if s]
    return reactants, products


def _build_reaction_smiles(reactants, solvent_smiles, base_smiles, product_smiles):
    reactant_part = ".".join(reactants)
    condition_part = f"{solvent_smiles}.{base_smiles}"
    left = f"{reactant_part}.{condition_part}"
    return f"{left}>>{product_smiles}"


def _most_common_conditions(n_top: int = 3):
    df = pd.read_csv(AZ_NO_RDKIT_PATH)
    counts = (
        df.groupby(["solvent_smiles", "base_smiles"])
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
    )
    return counts.head(n_top).to_dict("records")


def _load_training_split(split_index: int = 0):
    with gzip.open(TRAINING_DATA_PATH, "rb") as f:
        data = pickle.load(f)

    split = data[split_index]
    X_train = np.concatenate((split["train"]["X"], split["valid"]["X"]))
    y_train = np.concatenate((split["train"]["y"], split["valid"]["y"]))
    X_test = split["test"]["X"]
    y_test = split["test"]["y"]

    return X_train, y_train, X_test, y_test, split_index


def _encode_smiles(smiles_list, params=None):
    if params is None:
        params = DRFP_PARAMS
    X = DrfpEncoder.encode(
        np.asarray(smiles_list),
        n_folded_length=params["n_folded_length"],
        min_radius=params["min_radius"],
        radius=params["radius"],
        rings=params["rings"],
        mapping=False,
    )
    return np.asarray(X, dtype=np.float32)


def _predict_one(model, smiles_list):
    X = _encode_smiles(smiles_list)
    preds = model.predict(X)
    return [float(p) for p in preds]


def _load_model(split_index: int = 0):
    X_train, y_train, _, _, _ = _load_training_split(split_index)
    model = RandomForestRegressor(n_estimators=1000, random_state=42)
    model.fit(X_train, y_train)
    return model


def _evaluate(model, split_index: int = 0):
    _, _, X_test, y_test, _ = _load_training_split(split_index)
    y_pred = model.predict(X_test)
    r2 = float(r2_score(y_test, y_pred))
    # MAE 는 퍼센트포인트 단위다 (학습 자료의 수율이 퍼센트 눈금이므로).
    mae = float(mean_absolute_error(y_test, y_pred))
    return r2, mae


def _predict_pathway(route_path, output_path, split_index: int = 0):
    with open(route_path, encoding="utf-8") as f:
        route = json.load(f)

    model = _load_model(split_index)
    r2, mae = _evaluate(model, split_index)

    common_conditions = _most_common_conditions(3)

    steps_out = []
    for step in route["steps"]:
        reaction_smiles = step["reaction_smiles"]
        step_index = step.get("step")
        reaction_type = step.get("reaction_type", "")

        applicability = check_applicability(reaction_smiles)
        applicable = applicability.get("applicable", False)

        reactants, products = _split_reaction_smiles(reaction_smiles)
        raw_smiles = _build_reaction_smiles(
            reactants,
            "[H]",
            "[H]",
            products[0] if products else "",
        )
        raw_preds = _predict_one(model, [raw_smiles])
        raw_percent = raw_preds[0] if raw_preds else None

        condition_substitutions = []
        for cond in common_conditions:
            solvent_smiles = cond.get("solvent_smiles", "")
            base_smiles = cond.get("base_smiles", "")
            occ = int(cond.get("count", 0))
            sub_smiles = _build_reaction_smiles(
                reactants,
                solvent_smiles,
                base_smiles,
                products[0] if products else "",
            )
            sub_preds = _predict_one(model, [sub_smiles])
            predicted_percent = sub_preds[0] if sub_preds else None
            condition_substitutions.append({
                "solvent": solvent_smiles,
                "base": base_smiles,
                "occurrence_count": occ,
                "predicted_percent": predicted_percent,
            })

        steps_out.append({
            "step": step_index,
            "reaction_smiles": reaction_smiles,
            "reaction_type": reaction_type,
            "applicable_as_yield_prediction": applicable,
            "raw_model_output_percent": raw_percent,
            "condition_substitution_from_training_data": condition_substitutions,
        })

    out = {
        "training_data": {
            "path": str(TRAINING_DATA_PATH),
            "n_splits": 10,
            "split_index_used": split_index,
            "yield_scale": "percent (0-100)",
            "yield_range_observed": {
                "min": 0.0,
                "max": 102.97,
                "mean": 40.58,
            },
            "note": (
                "학습 자료에 100% 를 넘는 수율 기록이 포함되어 있다 "
                "(최대 102.97)."
            ),
        },
        "model": {
            "type": "RandomForestRegressor",
            "hyperparameters": {
                "n_estimators": 1000,
                "random_state": 42,
            },
        },
        "metrics": {
            "r2": r2,
            "mae_percentage_points": mae,
        },
        "drfp_params": DRFP_PARAMS,
        "input_includes_conditions": False,
        "steps": steps_out,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    record(
        stage="06_yield_drfp",
        status="success",
        model="RandomForestRegressor",
        version=str(DRFP_PARAMS),
        note="DRFP 회귀 예측 실행 (첫 번째 split 사용)",
        files=[str(output_path)],
    )
    save(load())

    return out


def load():
    return M.load()


def main():
    parser = argparse.ArgumentParser(description="DRFP 수율 예측")
    parser.add_argument(
        "--route",
        type=Path,
        default=HERE.parent / "results" / "route_reactions.json",
        help="경로 반응 JSON 파일 경로",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=HERE.parent / "results" / "drfp_route_results.json",
        help="출력 JSON 파일 경로",
    )
    args = parser.parse_args()

    result = _predict_pathway(args.route, args.output, split_index=0)

    print(f"R2: {result['metrics']['r2']:.4f}")
    print(
        f"MAE (퍼센트포인트): {result['metrics']['mae_percentage_points']:.4f}"
    )
    for step in result["steps"]:
        mark = "적용 가능" if step["applicable_as_yield_prediction"] else "적용 불가"
        print(
            f"[{mark}] step={step['step']} "
            f"raw_model_output_percent={step['raw_model_output_percent']}"
        )
        for cs in step["condition_substitution_from_training_data"]:
            print(
                f"    condition_substitution_from_training_data: "
                f"용매={cs['solvent']} 염기={cs['base']} "
                f"출현횟수={cs['occurrence_count']} "
                f"예측수율={cs['predicted_percent']}"
            )


if __name__ == "__main__":
    main()
