import json
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors
from rdkit.Chem.Descriptors import MolWt

# --- load ---
with open("results/route_reactions.json") as f:
    route = json.load(f)

with open("results/askcos_raw.json") as f:
    askcos = json.load(f)

# --- 1순위 온도 (Kelvin) 수집 ---
temp_by_step = {}
for entry in askcos:
    step = entry["step"]
    # response[0]가 1순위
    temp_by_step[step] = entry["response"][0]["temperature"]

# --- 물질 모으기: {smiles: {role, steps, ...}} ---
# Role: reactant / product (route_reactions에서 role 구분)
substances = {}  # key: smiles -> dict

def add_substance(smiles, role, step):
    if smiles not in substances:
        substances[smiles] = {
            "smiles": smiles,
            "role": role,
            "steps": [],
            "name": None,
            "cas": None,
        }
    if step not in substances[smiles]["steps"]:
        substances[smiles]["steps"].append(step)

# Step 1
for r in route["steps"][0]["reactants"]:
    add_substance(r, "reactant", 1)
add_substance(route["steps"][0]["product"], "product", 1)

# Step 2
for r in route["steps"][1]["reactants"]:
    add_substance(r, "reactant", 2)
add_substance(route["steps"][1]["product"], "product", 2)

# --- RDKit 분자식, 분자량 ---
for smi, info in substances.items():
    mol = Chem.MolFromSmiles(smi)
    if mol is not None:
        info["molecular_formula"] = rdMolDescriptors.CalcMolFormula(mol)
        info["molecular_weight"] = round(MolWt(mol), 4)
    else:
        info["molecular_formula"] = None
        info["molecular_weight"] = None

# --- 온도 정보 붙이기 (각 물질이 등장하는 step별 온도) ---
for smi, info in substances.items():
    temps = []
    for s in info["steps"]:
        tk = temp_by_step[s]
        temps.append({
            "step": s,
            "temperature_K": tk,
            "temperature_C": round(tk - 273.15, 4),
        })
    info["temperatures"] = temps

# --- JSON 출력용: steps 배열을 포함하도록 정렬 ---
output_list = sorted(substances.values(), key=lambda x: (x["steps"][0], x["role"]))
for item in output_list:
    # steps 배열을 명확히 순서대로
    item["steps"] = sorted(item["steps"])

with open("results/episuite_input.json", "w", encoding="utf-8") as f:
    json.dump(output_list, f, ensure_ascii=False, indent=2)

print("Wrote results/episuite_input.json")
print(f"Total unique substances: {len(output_list)}")
