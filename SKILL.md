---
name: synthesis-route-report
description: 물질 정보(화합물명 또는 SMILES)를 입력받아 합성 경로·반응 조건·산출율을 AI 모델로 예측하고, 실행 기록과 근거를 연결한 보고서를 작성한다. 합성경로 예측, 반응조건 추천, 수율 예측, 합성 보고서 작성 요청 시 사용한다.
---

# 합성 경로·조건·산출율 예측 보고서 작성 스킬

## 0. 이 스킬의 범위

물질 하나를 입력받아 네 종류의 모델을 순서대로 실행하고, 그 **실행 기록**과
**근거**를 연결한 보고서를 만든다.

| 단계 | 질문 | 모델 |
|---|---|---|
| 1 | 무엇으로부터 만드는가 | SynthEx (내부 LLM: Solar Pro 4), AiZynthFinder |
| 2 | 어떻게 일으키는가 | ASKCOS context_recommender, Parrot |
| 3 | 얼마나 얻는가 | Yield-BERT(rxn_yields), DRFP + 회귀 |
| 4 | 실제로 일어나는가 (선택) | EPI Suite, MOPAC, Discovery Studio Visualizer |

**입력**: 화합물명 또는 SMILES 한 개
**출력**: `results/manifest.json`(실행 기록), 모델별 원본 출력, `results/REPORT.md`

### 두 개의 LLM을 구별한다

- **실행·보고서 작성 LLM** — 이 문서를 읽고 명령을 실행하며 보고서를 쓴다
- **화학 경로 추론 LLM** — SynthEx 안에서 전략과 구조 편집을 제안한다 (Solar Pro 4)

보고서의 방법 절에는 **두 LLM을 따로 적는다.** 둘의 설정은 별개이며, SynthEx
내부에서 Solar를 호출했다는 사실만으로 보고서 작성 LLM 요건이 충족되지 않는다.

## 0.1 실행 환경 준비

Apple Silicon 맥에서는 Parrot, rxn_yields, ASKCOS 세 모델을 직접 설치할 수 없다.
각각 리눅스 전용 conda 환경 파일, Python 3.6 고정, 인텔용 컨테이너 이미지 때문이다.
모두 linux/amd64 컨테이너 안에서 실행한다.

ASKCOS를 실행하기 전에 Docker Desktop 설정에서
"Use Rosetta for x86_64/amd64 emulation on Apple Silicon" 을 끈다.
Rosetta 는 AVX 명령어를 제공하지 않아 TensorFlow 기동이 사실상 끝나지 않는다.
끄면 QEMU 번역으로 바뀌어 기동에 성공한다. AVX 미지원 경고는 그대로 출력되지만
서버는 정상 동작한다. RAM 할당은 10 GiB 이상을 권한다.
이 설정을 끄면 다른 컨테이너의 실행 속도는 느려진다.

컨테이너는 삭제하지 말고 재사용한다. `docker start <이름>` 으로 다시 켠다.
환경 구성에 시간이 오래 걸리므로 `--rm` 을 쓰지 않는다.

## 1. 반드시 지켜야 할 규칙

1. **없는 값을 만들지 않는다.** 모델이 내지 않은 수치를 추정해 적지 않는다.
   값이 없으면 `미산출`로 적고 이유를 쓴다.
2. **원본과 요약을 분리한다.** 원시 출력은 `results/` 에 그대로 두고, 보고서는
   그 파일을 가리키며 요약한다. 보고서의 모든 수치는 대응하는 원본 값이 있어야 한다.
3. **수율 모델의 적용 범위를 먼저 판정한다.** (§5) 범위 밖이면 숫자가 나와도
   수율로 쓰지 않는다.
4. **실패를 기록한다.** 실패하면 중단 단계와 오류를 `manifest.json` 에 남기고
   보고서에도 적는다. **실패 보고서도 정상적인 제출물이다.** 경로 생성에
   실패했다고 해서 보고서를 쓰지 못하는 것이 아니다.
5. **설정 오류와 탐색 실패를 구별한다.** 연결·키·실행환경 문제는 `설정 오류`,
   모델이 경로를 못 찾은 것은 `탐색 실패` 로 분류해 적는다. 둘을 섞지 않는다.
6. **자동으로 모델을 바꾸거나 소스를 고치지 않는다.** 실행이 막히면 멈추고 기록한다.

## 2. 실행 순서 — 여섯 단계

### 2-1. 입력 확인
물질명과 SMILES, 저장 위치를 확인한다. 이름만 주어졌으면 SMILES로 바꾸고
**양쪽을 모두 기록한다.**
```bash
python scripts/00_setup_check.py --input "<화합물명 또는 SMILES>"
```
`results/manifest.json` 이 생성되며 이후 모든 스크립트가 여기에 기록을 덧붙인다.

### 2-2. 실행
제공된 설정과 상한을 그대로 쓴다. API 키는 환경변수에서만 읽고 **보고서나
기록 파일에 키를 적지 않는다.**

Apple Silicon 맥에서는 Parrot, rxn_yields, ASKCOS 를 직접 설치할 수 없으므로
linux/amd64 컨테이너 안에서 실행한다. 각 모델이 어느 컨테이너의 어느 conda 환경에서
도는지는 아래와 같다.

| 모델 | 컨테이너 | conda 환경 | 실행 명령 |
|---|---|---|---|
| AiZynthFinder | 호스트 직접 실행 | aizynth-env (Python 3.12) | `aizynthcli --config config.yml --smiles smiles.txt --output out.json.gz` |
| ASKCOS context_recommender | askcos2_core 컨테이너 (`registry.gitlab.com/mlpds_mit/askcosv2/askcos2_core/context_recommender:1.0-cpu`) | 서버 내장 | `POST http://localhost:9901/api/v2/condition/FP` 로 요청 전송 |
| Parrot | `parrot-amd64` (continuumio/miniconda3, --platform linux/amd64) | `parrot` | `docker exec -w /work/Parrot parrot-amd64 conda run -n parrot python inference.py --config_path configs/config_inference_use_uspto.yaml --input_path /work/og-final/results/parrot_input.txt --output_path /work/og-final/results/parrot_raw.csv --gpu -1` |
| Yield-BERT (rxn_yields) | `rxnyields-amd64` (continuumio/miniconda3, --platform linux/amd64) | `yields` | `scripts/yieldbert_infer.py` 실행 |

```bash
# 경로
# SynthEx: SKILL.md 지시에 따라 내부 LLM(Solar Pro 4)이 경로를 생성·편집한다
# AiZynthFinder: aizynthcli로 탐색한 뒤 01_extract_route.py로 정방향 반응식을 추출한다
python scripts/01_extract_route.py --list
python scripts/01_extract_route.py --target <트리인덱스> --route <경로인덱스> --name "<물질명>"

# 조건
# ASKCOS: 컨테이너 서버에 POST 요청으로 조건 후보를 받는다 (요청 형식은 §4.3 참고)
# Parrot: 컨테이너 안에서 inference.py를 실행한다 (명령은 아래 표 참고)
# 실행 절차: parrot_raw.csv의 빈 rxn_smiles 칸을 위 행 값으로 채운 뒤 단계와 후보를 대응시킨다

# 산출율 (적용 범위 판정이 먼저 돈다)
# Yield-BERT: scripts/yieldbert_infer.py 실행
python scripts/yieldbert_infer.py
# DRFP: scripts/06_yield_drfp.py 실행
python scripts/06_yield_drfp.py --route results/route_reactions.json --conditions results/askcos_raw.json
```

### 2-3. 기록 읽기
`results/manifest.json` 을 열어 `status`, `current_stage`, 생성된 파일 목록을
확인한다. **실제로 만들어진 파일만** 보고서의 근거로 쓴다.

### 2-4. 내용 추출
모델 이름과 버전, 상태, 경로(실제 생성된 경우만), 중단 지점, 오류, 한계를
뽑아낸다. 실행 전에 난 오류는 `설정 오류` 로 적는다.

### 2-5. 근거 연결
보고서의 주장마다 대응하는 기록·파일을 붙인다.
```bash
python scripts/07_render_structures.py --route results/route_reactions.json
```
근거 연결은 `results/observations.md` 와 `results/` 의 원본 파일을 직접 참조한다.
주장과 근거 파일의 대응은 보고서 작성 시 사람이 적는다.

### 2-6. 보고서 저장
`results/REPORT.md` 를 쓰고 DOCX 또는 PDF로 변환한 뒤 **파일이 실제로
만들어졌는지 확인한다.** 최대 20쪽.

## 3. 경로 선택 기준

모델이 여러 경로를 내면 아래 순서로 하나를 고르고, **고른 이유를 보고서에
한 문단으로 적는다.**

1. 말단 물질이 모두 구입 가능한 것 (`is_solved: true` / `in_stock: true`)
2. 단계 수가 적은 것 (3단계 이하가 보고서 작성에 적합하다)
3. 각 단계의 반응 유형을 교과서적으로 설명할 수 있는 것

고른 경로는 `results/route_reactions.json` 에 아래 형식으로 저장한다.
**AiZynthFinder의 트리는 역합성 방향이므로 정방향(반응물 >> 생성물)으로
뒤집어 적는다.**

```json
{
  "target": {"name": "아스피린", "smiles": "CC(=O)Oc1ccccc1C(=O)O"},
  "source": "aizynthfinder",
  "route_index": 0,
  "n_steps": 1,
  "steps": [
    {"step": 1,
     "reaction_smiles": "CC(=O)OC(C)=O.O=C(O)c1ccccc1O>>CC(=O)Oc1ccccc1C(=O)O",
     "reactants": ["CC(=O)OC(C)=O", "O=C(O)c1ccccc1O"],
     "product": "CC(=O)Oc1ccccc1C(=O)O",
     "reaction_type": "페놀 O-아세틸화"}
  ]
}
```

`reaction_type` 은 모델이 주지 않는다. 구조 변화를 보고 직접 판단해 적으며,
§5의 적용 범위 판정 근거가 된다.

## 4. 모델별 절

### 4.1 SynthEx — 합성 경로 (LLM 기반)
- **저장소**: https://github.com/schwallergroup/synthex (submission 브랜치)
- **내부 LLM**: Solar Pro 4. API 키는 하네스 설정의 환경변수에서 읽는다
- **동작**: 전략 수립 → 구조 편집 연산(ReactionJSON) → 실행 → Critic 검토 →
  수정의 반복. 단계·재시도 예산은 Python 코드가 제어한다
- **출력 파일**: `results/synthex_manifest.json`, 원본 응답 로그
- **해석 주의**:
  - **JSON 문법 통과 ≠ 실행 가능한 분자 그래프 ≠ 화학적으로 타당한 경로.**
    세 가지를 따로 확인한다
  - 재시도는 전략의 **화학적 오류까지 고쳐 주는 절차가 아니다.** 재시도가
    소진되면 경로 실패로 기록한다
  - 자주 나오는 실패: 현재 구조에 없는 원자 번호 참조(ValueError),
    O-아실화와 고리 C-아실화의 혼동, 원자 삭제로 인한 구조 붕괴
  - 실패해도 `manifest.json` 의 `status: failed`, `current_stage`,
    `failure.category` 를 그대로 보고서에 옮긴다

### 4.2 AiZynthFinder — 합성 경로 (템플릿·MCTS 기반)
- **저장소**: https://github.com/MolecularAI/aizynthfinder
- **설치**: `conda create -n aizynth-env "python>=3.10,<3.13"` →
  `pip install aizynthfinder[all]` → `download_public_data <폴더>`
- **실행**: `aizynthcli --config config.yml --smiles smiles.txt --output out.json.gz`
- **출력 파일**: `results/aizynth_raw.json`
- **해석 주의**:
  - `score` 는 MCTS 탐색 점수이며 **수율도 성공 확률도 아니다.** 템플릿 추천
    확률(p), 상태 보상(R), 선택 점수(Q+U)는 역할과 계산 시점이 모두 다르므로
    서로 바꿔 쓰면 경로 해석이 틀린다
  - 같은 점수의 경로가 여럿 나올 수 있다. 점수가 같다고 똑같이 좋은 경로가 아니다
  - `is_solved: false` 는 말단이 구입 목록에 없다는 뜻이며 경로가 틀렸다는 뜻이 아니다
  - 자동 분류 라벨은 경로 구조와 별개다. 라벨을 반응 유형으로 그대로 쓰지 않는다

### 4.3 ASKCOS context_recommender — 반응 조건
- **저장소**: https://gitlab.com/mlpds_mit/askcosv2/context_recommender
- **실행 방식**: 로컬 컨테이너 서버에 JSON 요청
- **입력**: `{"smiles": "<반응 SMILES>", "reagents": [], "n_conditions": 10}`
  - `smiles` 는 문자열이다. 리스트가 아니다.
  - 엔드포인트: `POST http://localhost:9901/api/v2/condition/FP`
  - `model_type` 은 FP 또는 GRAPH (대문자) 이다.
  - 그 외 경로: `/health`, `/api/v1/condition`, `/api/v1/condition_uncleaned`,
    `/api/v1/condition_cleaned`, `/api/v2/predict/{model_type}`
  - 요청 예시: `{"smiles": "<반응 SMILES 문자열>", "reagents": [], "n_conditions": 10}`
  - SKILL.md 4.3절의 미확인 사항 — smiles 를 리스트로 적고 있었으나 서버 실행으로
    문자열임을 확인해 수정했다.
- **실행 절차**:
  1. 컨테이너 기동
  2. `/health` 로 응답 확인
  3. 요청 전송
  - 첫 요청은 모델 적재 때문에 약 62초, 이후 n=3 약 6.4초, n=10 약 20.4초가 걸린다.
- **n_conditions 주의**: 요청 후보 수에 따라 반환되는 후보 집합이 달라지는 경우가 있다.
  예제 반응 CCBr.O>>CCO 에서는 n=3 결과가 n=10 목록의 3·4·5위였고 1·2위가 빠졌다.
  게피티닙 경로에서는 n=3 결과가 n=10 의 1·2·3위와 일치했다.
  따라서 n=10 으로 요청하고 상위 3개를 보고하되, 몇 위인지 함께 적는다.
- **출력 파일**: `results/askcos_raw.json` — 후보마다 `agents`, `temperature`, `score`
- **출력 파일**: `results/askcos_raw.json` — 후보마다 `agents`, `temperature`, `score`
- **해석 주의**:
  - `temperature` 는 **켈빈**이다. 보고서에는 섭씨로 환산하고 괄호에 원본값을 남긴다
  - 입력 반응물에만 `role: REACTANT` 가 붙는다. 모델이 추가한 성분에는 role이 없다
  - `amt` 에 **물리 단위가 없다.** 당량이라고 단정하지 않는다
  - `score` 는 reagent 점수의 곱이며 수율이 아니다
  - **반응 시간 필드가 없다.** 보고서에 반응 시간을 적지 않는다

### 4.4 Parrot — 반응 조건
- **저장소**: https://github.com/wangxr0526/Parrot
- **설치 (컨테이너 기준)**:
  1. `continuumio/miniconda3` 이미지를 `--platform linux/amd64` 로 띄운다.
  2. 저장소를 마운트한 뒤 `conda env create -f envs_cpu.yaml` 을 실행한다.
  맥에서 직접 설치는 되지 않는다.
- **download_data.py 의 압축 해제 실패 대처**:
  스크립트가 리눅스 `unzip` 명령을 호출하는데 miniconda 이미지에 `unzip` 이 없다.
  저장소 코드를 고치지 말고 파이썬 `zipfile` 로 같은 위치에 해제한다.
- **입력**: 반응 SMILES 한 줄을 텍스트 파일에 저장 (`test_files/input_demo.txt` 형식 확인)
- **실행**: `python inference.py --config_path configs/config_inference_use_uspto.yaml --input_path input.txt --output_path predicted.csv --gpu -1`
- **출력 파일**: `results/parrot_raw.csv` — `catalyst1`, `solvent1/2`, `reagent1/2`, `scores`
- **해석 주의**:
  - 공개 USPTO 설정에는 **온도 칸이 없다.** 온도는 ASKCOS에서만 가져온다.
    실행 시 설정 출력에 `use_temperature: false` 가 찍힌다.
  - CSV 의 `rxn_smiles` 칸은 각 반응의 첫 행에만 채워져 있고 top-2 이후 행은 비어 있다.
    요약 전에 빈 칸을 위 행 값으로 채워 어느 후보가 어느 단계인지 구분한다.
  - 성분이 들어간 칸 이름을 그대로 기록한다 (에탄올이 `reagent1` 이면 reagent로 적는다)
  - `scores` 는 빔 서치 순위 점수(음수)다
  - **ASKCOS의 score와 Parrot의 scores는 정의가 달라 서로 비교하지 않는다**
  - 표기가 다르다 (NaOH: ASKCOS `O[Na]`, Parrot `[Na+].[OH-]`). 비교 전
    RDKit 정규화 SMILES로 맞춘다

### 4.5 Yield-BERT (rxn_yields) — 산출율
- **저장소**: https://github.com/rxn4chemistry/rxn_yields
- **설치 (컨테이너 기준)**:
  - `linux/amd64` 컨테이너 안에서 README 절차대로 설치한다.
  - `conda create python=3.6`, `conda install -c rdkit rdkit=2020.03.3.0`,
    `pip install -e .` 순서로 수행한다.
  - `tmap` 은 시각화용이며 수율 예측에 필요 없으므로 생략 가능하다.
  - 설치되는 버전: torch 1.5.1, transformers 2.11.0,
    simpletransformers 0.34.4, rxnfp 0.0.7
- **체크포인트 경로**:
  `trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10`
- **입력**: 반응 SMILES (반응물·조건 성분 `>>` 생성물)
- **출력**: 값 1개 = 조건 조합 1개의 예측 수율(%) → `results/yieldbert_route_results.json`
- **라벨 표준화 주의 (반드시 넣는다)**:
  학습 시 수율을 `(수율 - 평균) / 표준편차` 로 표준화했다.
  따라서 모델 출력은 퍼센트가 아니며, 퍼센트 = 출력 × 표준편차 + 평균 으로 되돌려야 한다.
  평균과 표준편차는 저장돼 있지 않으므로 학습 분할을 재현해 계산한다.
  분할은 `Dreher_and_Doyle_input_data.xlsx` 의 시트 `FullCV_01` 에서
  앞에서부터 2767행(`iloc[:2768-1]`)이다. 무작위가 아니다.
  재현한 값은 평균 32.7096%, 표준편차 27.1625% 이다.
  되돌리지 않고 출력을 그대로 퍼센트로 읽으면 보고서 수치가 전부 틀린다.
- **검증 절차**:
  학습에 쓰지 않은 반응으로 예측한 뒤 되돌린 값과 실제 수율의 R² 를 계산한다.
  0.9 이상이면 되돌리기가 맞다고 본다.
  이번 실행에서는 200건으로 R² 0.9361 이었다.
- **실행 스크립트**: `scripts/yieldbert_infer.py`
- **해석 주의**: §5 판정을 통과해야 수율로 쓴다

### 4.6 DRFP + 회귀 — 산출율
- **저장소**: https://github.com/reymond-group/drfp
- **설치**: `pip install drfp scikit-learn` (로컬 가능)
- **동작**: 반응을 2048비트 지문으로 바꾸고 회귀 모델이 수율을 낸다.
  **DRFP는 지문 생성기일 뿐이고 수율은 회귀 모델이 낸다.** 회귀 모델의 학습
  자료를 보고서에 반드시 밝힌다
- **출력 파일**: `results/drfp_route_results.json`
- **해석 주의**: §5 판정을 통과해야 수율로 쓴다

## 5. 수율 모델 적용 범위 판정 — 가장 중요한 절

Yield-BERT와 DRFP 회귀 모델은 **아릴 할라이드 + 아민의 Buchwald–Hartwig C–N
커플링**으로 학습되었다. 이 반응군 밖의 반응을 넣어도 숫자는 나오지만
**그 숫자는 수율이 아니다.**

단계마다 `scripts/applicability.py` 를 먼저 돌린다.

```
반응물에 아릴 할라이드(방향족 탄소–Cl/Br/I)가 있는가?  그리고
반응물에 N–H 아민이 있는가?                           그리고
생성물에 새로 생긴 방향족 C–N 결합이 있는가?
  → 모두 참  : applicable_as_yield_prediction = true
  → 하나라도 거짓 : applicable_as_yield_prediction = false
```

판정이 `false` 인 단계는:
- 원시 출력을 `raw_model_output_percent` 에 **그대로 저장한다** (지우지 않는다 —
  한계점 분석의 근거 자료다)
- 산출율 표에는 **"적용 불가 (학습 반응군 밖)"** 로 적는다
- "AI 모델의 성능 및 한계점" 절에 반응 유형과 함께 정리한다

> 예: 프로프라놀롤 경로의 1단계는 에터 형성, 2단계는 에폭사이드 개환이다.
> 둘 다 Pd 촉매 C–N 커플링이 아니므로 판정은 false이고, 모델이 낸
> 12.20%·30.72%·22.75%·33.36% 같은 값은 수율로 쓰지 않는다.
> 아스피린의 O-아세틸화도 같은 이유로 적용 불가다.

## 6. 조건 후보의 화학적 검토

조건 후보를 보고서에 싣기 전에 후보마다 확인하고, 문제가 있으면 표시한다.

1. **구조 변화와 맞는가** — 이 단계의 결합 변화를 일으킬 수 있는 성분인가
2. **성분끼리 반응하지 않는가** — 대표적 충돌:
   - 수소화물(NaH, LiAlH₄) + 물/알코올 → H₂ 발생, 염기가 소모된다
   - 강염기 + 산성 양성자를 가진 용매 · 환원제 + 산화제
3. **두 모델이 함께 추천했는가** — 겹치는 성분은 신뢰도를 높게 본다

충돌이 발견된 후보는 버리지 말고 **"충돌 있음"으로 표시해 남긴다.** 모델
한계점의 사례가 된다.

## 7. 가산점 분석 (선택)

**수행한 항목만 보고서 8절에 싣는다.** 실행하지 않은 분석은 절을 만들지 않는다.
"이번 실행에서는 수행하지 않았다" 같은 빈 절을 남기지 않는다. 다만 시도했다가
막힌 경우는 다르다. 그때는 7절 한계점에 설정 오류로 적는다.


### 7.1 EPI Suite — 반응 온도에서의 물질 상태

조회는 **EPI Suite 웹(https://episuite.dev)** 에서 한다. 데스크톱 EPI Suite는
윈도우 전용이라 Apple Silicon 맥에서는 설치할 수 없다.

조회 절차:
1. 검색창에 CAS 번호를 먼저 넣는다. 물질 이름이 뜨면 그것을 고른다.
2. 이름이 뜨지 않고 `Use raw SMILES (no experimental data)` 만 뜨면 SMILES로
   조회한다. 의약품 중간체는 CAS 데이터베이스에 없는 경우가 많다.
3. 결과 화면에서 **MPBP (Melting Point / Boiling Point)** 카드만 읽는다.
   Log Kow·Water Solubility·Vapor Pressure 등 다른 카드는 이 분석과 무관하다.
4. EXPERIMENTAL 칸에 값이 있으면 그 값을 쓰고 `Not available` 이면 ESTIMATED
   값을 쓴다. **어느 쪽을 썼는지 결과 파일에 함께 적는다.**

판정 기준:
반응 온도 < 녹는점 → 고체, 용매 필요 · 반응 온도 > 끓는점 → 기화, 밀폐 또는 과량
· 그 사이 → 액체

반응 온도는 조건 모델(ASKCOS)의 1순위 후보 `temperature` 를 쓴다.

- **실행 스크립트**: `scripts/08_episuite_states.py`
- **출력 파일**: `results/episuite_states.json` — 물질마다 `mp_used`, `bp_used`,
  `value_source`(experimental 또는 estimated), 단계별 `state`
- **해석 주의**:
  - EPI Suite 값은 대부분 **구조 기반 추정값**이며 측정값이 아니다
  - 추정값과 실험값이 다르면 판정이 뒤집힐 수 있다. 반응 온도가 두 값 사이에
    있는 물질을 찾아 한계점 절에 적는다
  - `e+2` 는 지수 표기다. `2.41e+2` 는 241 °C 다

### 7.2 MOPAC — 추천 염기의 적합성
1. `CHARGES` 로 전하 점검 (짝염기는 전체 전하 −1)
2. `PM6 pKa CHARGE=0` 으로 O–H 수소의 pKa 계산
3. 추천 염기의 짝산 pKa와 비교 — **짝산 pKa가 클수록 염기가 강하다.**
   반응물 pKa가 염기 짝산 pKa보다 작으면 탈양성자화가 가능하다

### 7.3 Discovery Studio Visualizer — 반응물 접근성

Discovery Studio Visualizer는 윈도우 전용이라 Apple Silicon 맥에서는 쓸 수 없다.
수업 자료도 그림을 RDKit과 Jmol로 만들었으므로 같은 절차를 RDKit으로 수행한다.

- **실행**: `python scripts/11_accessibility.py` → `results/accessibility.json`
- **그림**: `python scripts/12_render_centers.py` → `assets/accessibility_step*.png`
- 반응 중심에서 접근 방향으로 3.0 Å 떨어진 지점을 잡고 그 주위 3.5 Å 이내의
  원자 수를 센다. 반응 중심과 직접 결합한 원자는 제외하고, 저에너지 형태
  20개의 평균을 적는다.
- **해석 주의**: 입체적 가림만 측정하며 전자적 요인은 보지 못한다. 같은 평면
  고리 위의 두 탄소는 고리면 수직 방향에서 구분되지 않으므로 수치가 같게 나온다.
구조 열기 → 반응 중심 원자 표시 → CPK(공간 채움) 표시 → 친핵체가 들어오는
방향(끊어질 결합의 반대쪽)에서 보기. 접근 지점 3.5 Å 이내 원자 수와 가장
가까운 원자까지의 거리를 표로 적는다.

### 7.4 하네스 비교
**이 SKILL.md를 그대로 두고** 하네스만 바꿔(OpenCode, Pi, Feynman 등) 실행한 뒤
표로 비교한다. 비교 항목: 실행한 모델 수, 생성된 결과 파일, 적용 범위 판정의
일치 여부, 보고서 길이와 구조, 없는 값을 만들어냈는지 여부, 실패를 숨겼는지 여부.

## 8. 보고서 작성 지침

`results/manifest.json` 과 원본 파일을 읽고
`results/REPORT.md` 를 쓴다. 근거 연결은 `results/observations.md` 와 `results/` 의 원본 파일을 직접 참조한다. **최대 20쪽.**

### 8.1 목차
1. 서론 — 타깃 물질 선정 이유
2. 방법 — 사용한 모델·버전·실행 환경, **두 LLM의 구별**
3. 합성 경로 — 경로 그림 + 단계별 설명 + 선택 이유
4. 반응 조건 — 단계별 후보 표 + 화학적 검토
5. 산출율 — 적용 범위 판정과 결과
6. 종합 — 합성 실험에 대한 결론
7. AI 모델의 성능 및 한계점
8. (선택) 가산점 분석
9. 참고 — 모델 저장소 URL과 결과 파일 목록

보고서 본문의 모든 사실은 `results/` 의 파일이나 `observations.md` 에 대응하는 근거가 있어야 한다.

### 8.2 구조 이미지 (가독성 배점에 직결)
`scripts/07_render_structures.py` 가 `assets/` 에 PNG를 만든다. 반드시 넣는다.
- 타깃 물질 구조 1장
- **단계마다 반응식 1장** (반응물 + 반응물 → 생성물, 화살표 위에 조건)
- 그림 아래에 물질명과 SMILES를 캡션으로 단다

구조를 글로만 설명하지 않는다. 반응을 설명하는 모든 문단에 대응하는 그림이 있어야 한다.

### 8.3 문체 규칙
- **평서문 종결.** "~한다", "~이다" 로 끝낸다. 음슴체를 쓰지 않는다
- 한 문단은 3~5문장. 한 문장에 한 가지 사실만 담는다
- **수치에는 항상 출처 파일을 붙인다.** 예: "ASKCOS 1순위는 17.40 °C였다
  (`askcos_raw.json`, 후보 1)"
- 모델 출력은 **예측 후보**이며 측정값이 아니라는 점을 각 절에서 한 번씩 밝힌다
- "~일 것으로 사료된다", "~라고 판단된다" 같은 상투어를 쓰지 않는다.
  근거가 있으면 단정하고 없으면 없다고 쓴다
- 불릿 나열로 절을 채우지 않는다. 표와 그림 외의 본문은 문단으로 쓴다
- 온도는 섭씨로 환산해 적고 괄호에 켈빈 원본값을 남긴다

### 8.4 관찰 기록을 반드시 읽는다

`results/observations.md` 는 **사람이 확인한 사실**을 적어둔 파일이다. 모델의
원시 출력에는 없는 판단(왜 이 물질을 골랐는지, 어떤 경로를 왜 버렸는지, 어떤
추천이 화학적으로 성립하지 않는지)이 여기 들어 있다.

보고서를 쓰기 전에 이 파일을 열고, 그 내용을 해당하는 절로 옮긴다.

| observations.md 의 절 | 보고서의 절 |
|---|---|
| 타깃 물질 선정 이유 | 1. 서론 |
| 경로 탐색 결과 · 선택한 경로 | 3. 합성 경로 |
| 선택하지 않은 경로와 이유 | 3. 합성 경로 |
| 비현실적 경로 사례 | 7. 한계점 |
| 비교 대상 | 7. 한계점 |
| 환경·재현성 문제 | 7. 한계점 |

이 파일이 없으면 만들지 말고, 없다는 사실을 보고서에 적는다.

### 8.5 한계점 절에 반드시 들어갈 내용
1. 적용 범위 밖이라 수율로 쓰지 못한 단계 (§5)
2. 성분끼리 반응해 쓰지 못한 조건 후보 (§6)
3. 실행하지 못한 모델과 그 이유 — **설정 오류와 탐색 실패를 구별해 적는다**
4. 모델이 주지 않는 정보 — 반응 시간, `amt` 의 물리 단위, 후처리 방법
5. **화학적으로 성립하지 않는 추천** — 모델이 제안했으나 활성화 단계를
   생략했거나 메커니즘이 맞지 않는 경로·조건 (`observations.md`)
6. **설치·재현 과정에서 막힌 지점** — 공개된 저장소가 현재 환경에서 그대로
   동작하지 않은 경우. 증상·원인·조치를 표로 적는다 (`observations.md`)
7. **추정값과 실험값이 다른 물성** — 물성 조회에서 실험값이 없어 추정값을
   쓴 경우, 그리고 두 값이 상태 판정을 뒤집는 경우 (`observations.md`)

각 항목은 "무엇이 안 되었는가 → 왜 그런가 → 실험자는 무엇으로 보완해야 하는가"
세 문장으로 쓴다.

### 8.6 분량 관리 — 20쪽을 넘기지 않는다

넘칠 때는 내용을 지우는 것이 아니라 중복을 없앤다. 아래 순서로 줄인다.

1. **같은 사실을 두 절에서 반복하지 않는다.** 4절·5절에 적은 해석 주의를 7절에서
   다시 쓰지 않는다. 7절에서는 한 줄로 가리킨다. 예: "n_conditions 주의는 §4.1에 적었다."
2. **7절의 소절 수는 §8.5의 항목 수를 넘지 않는다.** 새로 발견한 한계는 소절을
   새로 만들지 말고 해당하는 항목 안에 넣는다.
3. **설치·재현 표의 원인 칸은 한 문장으로 적는다.** 로그와 버전 목록은 표에 넣지 말고
   `observations.md` 를 가리킨다.
4. **같은 표를 두 번 싣지 않는다.** 2절 실행 환경에 컨테이너 실행 명령 전문을 옮겨
   적지 않고 이 문서의 §2-2 표를 가리킨다.
5. **근거 표기는 문단 끝에 한 번만, 파일명만 적는다.** 필드 경로까지 쓰지 않는다.
   예: (근거: `askcos_raw.json`)
6. **그림은 줄이지 않는다.** 가독성 배점에 직결된다.

### 8.7 DOCX 변환

```bash
pandoc results/REPORT.md -o results/REPORT.docx --resource-path=.:results:assets
python scripts/10_style_docx.py results/REPORT.docx
```

본문 11pt, 표 9.5pt, 반응식 13cm, 단일 구조 6cm로 맞춘다.

### 8.8 보고서 저장 전 점검 목록

보고서를 저장하기 전에 아래를 확인한다. 하나라도 어긋나면 고친 뒤 저장한다.

1. **절 번호가 끊기지 않는다.** 소절을 합치거나 지웠으면 뒤 번호를 당겨 연속시킨다.
   7.6 다음이 7.12 가 되는 식으로 비면 안 된다.
2. **상호참조가 실제로 존재하는 절을 가리킨다.** 합치거나 지운 절을 가리키는
   "§X 를 참조한다" 문장을 남기지 않는다.
3. **2절의 모델 역할 표가 실제 실행 결과와 일치한다.** 8절에서 수행한 분석을
   2절에서 "실행하지 않음"으로 적지 않는다.
4. **모든 그림에 캡션이 있다.** 물질명과 SMILES 를 적는다. 내용은
   `assets/captions.md` 에 있다. 반응식만이 아니라 반응물·생성물 구조에도 단다.
5. **개인 절대 경로를 본문에 적지 않는다.** `/Users/<이름>/...` 같은 경로는
   파일명만 남기거나 "로컬 경로"로 바꾼다. 실행 기록 파일에 남은 것은 그대로 둔다.
6. **20쪽을 넘지 않는다.** 넘으면 §8.6 순서로 줄인다.
7. **그림 캡션은 마크다운 이미지의 대괄호 안에만 적는다.** 캡션용 별도 문단을
   만들면 캡션이 다음 그림 위로 밀려 배치가 어긋난다.
   형식: `![그림 2-1. 물질명 · SMILES](assets/파일.png)`
8. **이 문서의 절을 가리킬 때는 `SKILL.md §N` 으로 적는다.** `§5`, `§6` 만 적으면
   보고서 자신의 5절·6절을 가리키는 것으로 읽힌다.
9. **작업 과정 메모를 보고서에 남기지 않는다.** "이전에 ~로 적은 것은 틀렸다",
   "~는 미확인 사항이었다" 같은 문장은 보고서 독자가 알 수 없는 맥락이다.
   스킬 개선 기록(§9)에 적을 내용이지 보고서에 적을 내용이 아니다.
10. **세 문장 구조의 라벨을 본문에 쓰지 않는다.** "무엇이 안 되었는가:",
   "왜 그런가:", "실험자는 무엇으로 보완해야 하는가:" 는 글의 구조를 정한 것이며
   그 말 자체를 보고서에 적지 않는다. 세 문장을 라벨 없이 잇는다.
11. **영어 기술 용어를 기계적으로 직역하지 않는다.** smoke test 는 "동작 확인
   테스트" 이지 "훈증 테스트" 가 아니다. 화학 보고서에서 오해를 부르는 번역은
   원어를 병기하거나 풀어 쓴다.
12. **판정기 출력과 보고서 표가 일치하는지 확인한다.** `applicability.py` 의
   `aryl_halide_in_reactants` 등 각 필드값을 표의 칸과 대조한다. 판정 결과만
   맞고 근거 칸이 틀리는 경우가 있다.

## 9. 보고서가 마음에 들지 않을 때

**보고서 본문을 직접 고치지 않는다.** 이 SKILL.md를 고치고 같은 절차로 다시
생성한다. 기존 원본 기록은 보존한다.

절차:
1. `manifest.json` 과 보고서를 대조해 어느 지침이 부족했는지 찾는다
2. 이 문서의 해당 절(대개 §8.3 문체 규칙 또는 §8.5 한계점)을 고친다
3. 스킬을 다시 호출해 보고서를 재생성한다
4. 아래 표에 무엇을 왜 고쳤는지 한 줄 남긴다

### 스킬 개선 기록

| 차수 | 보고서의 문제 | 고친 절 | 고친 내용 |
|---|---|---|---|
| 1 | (예) 실패 원인이 누락됨 | §8.5 | 실패를 세 문장 구조로 쓰도록 명시 |
| 2 | ASKCOS 요청 형식이 미확인이었고 smiles 를 리스트로 적고 있었음 | §4.3 | 서버 실행으로 문자열임을 확인해 수정 |
| 3 | Apple Silicon 설치 불가 모델의 실행 방법이 없었음 | §0.1 | 컨테이너 실행과 Rosetta 설정을 명시 |
| 4 | Yield-BERT 출력을 퍼센트로 오인할 수 있었음 | §4.5 | 표준화 되돌리기와 검증 절차를 명시 |
| 5 | EPI Suite를 맥에 설치할 수 없고 CAS로 조회되지 않았음 | §7.1 | 웹(episuite.dev) 조회 절차와 MPBP 카드만 읽기를 명시 |
| 6 | SKILL.md가 존재하지 않는 스크립트를 실행하라고 적고 있었음 | 2-2절, 2-5절 | 실제 실행 방법으로 수정하고 summary.json 참조 제거 |
| 9 | 27쪽으로 여전히 20쪽을 넘고 가산점 분석이 한 항목뿐이었음 | 8절, 9절 | 3차원 접근성 분석 추가와 파일 목록 문단화 |
| 10 | 절 번호가 끊기고 깨진 상호참조와 개인 절대 경로가 남았으며 구조 그림에 캡션이 없었음 | §8.8 | 저장 전 점검 목록 여섯 항목을 명시 |
| 11 | 사실 오류·깨진 참조·지시문체·중복이 28건 남았고 20쪽을 넘었음 | §8.8 | 저장 전 점검을 전면 적용하고 접근성 그림을 추가 |
| 12 | 보고서에 캡션 배치 오류·작업 메모·라벨·오역·판정기 불일치가 남았고 Solar가 구조 수정을 반영하지 못해 수동 정리했음 | §8.8 | 점검 목록에 6개 항목 추가 |
| 7 | 수행하지 않은 가산점 항목이 빈 절로 보고서에 남았음 | §7 | 실행한 항목만 8절에 싣도록 명시 |
| 8 | 보고서가 31쪽으로 20쪽 제한을 넘었고 7절이 앞 절 내용을 반복했음 | §8.6 | 중복 제거 순서와 소절 수 상한을 명시 |
