"""EPI Suite 웹(episuite.dev)에서 조회한 녹는점·끓는점으로
조건 모델 추천 온도에서의 물질 상태를 판정한다.

물성값은 자동 조회가 불가능하므로 사람이 episuite.dev 에서 읽어 아래 표에 적는다.
조회 절차는 SKILL.md 7.1절을 따른다. 2026-12-17 조회분이다.
출력: results/episuite_states.json
"""
import json, os

T = {1: {"K": 370.67, "C": 97.52}, 2: {"K": 311.13, "C": 37.98}}
C = [
 {"smiles":"ClCCCN1CCOCC1","name":"4-(3-클로로프로필)모르폴린","cas":"7357-67-7",
  "role":"reactant","steps":[1],"mp_est":31.44,"mp_exp":None,"bp_est":241.0,"bp_exp":None},
 {"smiles":"COc1cc2c(Cl)ncnc2cc1O","name":"4-클로로-7-메톡시퀴나졸린-6-올","cas":"574745-97-4",
  "role":"reactant","steps":[1],"mp_est":138.0,"mp_exp":None,"bp_est":357.0,"bp_exp":None},
 {"smiles":"COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1","name":"4-클로로-7-메톡시-6-(3-모르폴리노프로폭시)퀴나졸린",
  "cas":"199327-59-8","role":"product(1)/reactant(2)","steps":[1,2],
  "mp_est":191.0,"mp_exp":None,"bp_est":453.0,"bp_exp":None},
 {"smiles":"Nc1ccc(F)c(Cl)c1","name":"3-클로로-4-플루오로아닐린","cas":"367-21-5",
  "role":"reactant","steps":[2],"mp_est":35.37,"mp_exp":45.50,"bp_est":231.0,"bp_exp":228.0},
 {"smiles":"COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1","name":"게피티닙","cas":"184475-35-2",
  "role":"product","steps":[2],"mp_est":239.0,"mp_exp":None,"bp_est":556.0,"bp_exp":None},
]

def state(t, mp, bp):
    if mp is not None and t < mp: return "고체"
    if bp is not None and t > bp: return "기체"
    return "액체"

def main():
    out = {"source":"EPI Suite web (episuite.dev)","queried_on":"2026-12-17",
           "input_mode":"SMILES (raw) / CAS","step_temperatures":T,"compounds":[]}
    for c in C:
        mp = c["mp_exp"] if c["mp_exp"] is not None else c["mp_est"]
        bp = c["bp_exp"] if c["bp_exp"] is not None else c["bp_est"]
        e = dict(c)
        e["mp_used"], e["bp_used"] = mp, bp
        e["value_source"] = "experimental" if c["mp_exp"] is not None else "estimated"
        e["states"] = {}
        for s in c["steps"]:
            t = T[s]["C"]
            e["states"][str(s)] = {"temperature_c": t, "state": state(t, mp, bp),
                "solvent_needed": state(t, mp, bp) == "고체"}
            if c["mp_exp"] is not None:
                e["states"][str(s)]["state_if_estimated_used"] = state(t, c["mp_est"], c["bp_est"])
        out["compounds"].append(e)
    os.makedirs("results", exist_ok=True)
    json.dump(out, open("results/episuite_states.json","w"), ensure_ascii=False, indent=2)
    for c in out["compounds"]:
        for s, v in c["states"].items():
            flip = v.get("state_if_estimated_used")
            note = f'  (추정값 기준이면 {flip})' if flip and flip != v["state"] else ""
            print(f'{s}단계 {v["temperature_c"]:6.2f}°C  {v["state"]:4s}  {c["name"]}{note}')

if __name__ == "__main__":
    main()
