import json, os
import numpy as np
import pandas as pd
from rxnfp.models import SmilesClassificationModel
from rxn_yields.data import generate_buchwald_hartwig_rxns
from sklearn.metrics import r2_score

REPO = "/work/rxn_yields"
OUT  = "/work/og-final/results"
XLSX = REPO + "/data/Buchwald-Hartwig/Dreher_and_Doyle_input_data.xlsx"
CKPT = REPO + "/trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10"
SHEET, SPLIT = "FullCV_01", 2768
N_VERIFY = int(os.environ.get("N_VERIFY", "200"))

# 1) 학습 때와 동일한 분할로 mean/std 재현
df = pd.read_excel(XLSX, sheet_name=SHEET)
df["rxn"] = generate_buchwald_hartwig_rxns(df)
train_df = df.iloc[:SPLIT-1][["rxn", "Output"]]
test_df  = df.iloc[SPLIT-1:][["rxn", "Output"]]
mean = float(train_df["Output"].mean())
std  = float(train_df["Output"].std())
print("[split] train rows =", len(train_df), "| mean =", round(mean, 4), "| std =", round(std, 4))

model = SmilesClassificationModel(
    "bert", CKPT, num_labels=1,
    args={"regression": True, "use_multiprocessing": False, "silent": True},
    use_cuda=False,
)

def predict(rxns):
    _, raw = model.predict(list(rxns))
    z = np.asarray(raw, dtype=float).reshape(-1)
    return z, z * std + mean

# 2) 검증: 학습에 쓰지 않은 반응으로 R² 확인
sub = test_df.head(N_VERIFY)
z_v, pct_v = predict(sub["rxn"])
r2 = float(r2_score(sub["Output"].values, pct_v))
print("[verify] n =", len(sub), "| R2 =", round(r2, 4))

# 3) 게피티닙 경로 예측
with open(OUT + "/route_reactions.json") as f:
    route = json.load(f)

appl = {}
try:
    with open(OUT + "/drfp_route_results.json") as f:
        for s in json.load(f).get("steps", []):
            appl[s.get("step")] = s.get("applicable_as_yield_prediction")
except Exception as e:
    print("[warn] applicability 참조 실패:", e)

steps_out = []
for s in route["steps"]:
    z, pct = predict([s["reaction_smiles"]])
    steps_out.append({
        "step": s["step"],
        "reaction_smiles": s["reaction_smiles"],
        "reaction_type": s.get("reaction_type"),
        "raw_model_output_standardized": float(z[0]),
        "raw_model_output_percent": float(pct[0]),
        "applicable_as_yield_prediction": appl.get(s["step"]),
        "input_includes_conditions": False,
    })
    print("[step %s] z = %.4f -> %.2f %%" % (s["step"], z[0], pct[0]))

result = {
    "model": "Yield-BERT (rxn_yields)",
    "checkpoint": "trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10",
    "training_set": "Dreher_and_Doyle_input_data.xlsx / sheet FullCV_01 / rows 1-2767",
    "label_transform": "standardized: (yield - mean) / std",
    "train_label_mean_percent": mean,
    "train_label_std_percent": std,
    "destandardization": "percent = standardized_output * std + mean",
    "verification": {"n": len(sub), "r2_on_heldout": r2},
    "steps": steps_out,
}
with open(OUT + "/yieldbert_route_results.json", "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("[done] results/yieldbert_route_results.json")
