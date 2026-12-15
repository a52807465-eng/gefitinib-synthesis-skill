# 게피티닙 합성 경로·조건·산출율 예측 보고서

## 1. 서론 — 타깃 물질 선정 이유

게피티닙(Gefitinib, C22H24ClFN4O3, MW 446.9)을 타깃 물질로 선정했다 (근거: `results/observations.md` §1). 선정 기준은 두 가지였다. 첫째, 2~3단계로 끝나 20쪽 보고서 분량에 적합해야 한다. 둘째, 수율 모델의 학습 반응군인 아릴 할라이드 + 아민의 C–N 결합 형성이 최소 한 단계 포함되어야 한다. 이 조건을 만족하지 못하면 수율 예측 결과를 하나도 보고할 수 없기 때문이다.

입력 확인 결과는 아래와 같다.

| 항목 | 값 |
|---|---|
| 화합물명 | 게피티닙 |
| SMILES | COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1 |
| 분자식 | C22H24ClFN4O3 |
| 분자량 | 446.9 |

(타깃 SMILES는 `results/route_reactions.json` 의 `target.smiles` 와 일치한다.)

타깃 물질 구조는 아래와 같다 (출처: `assets/target.png`, 렌더링 스크립트 `scripts/07_render_structures.py`).

![타깃 물질: 게피티닙](assets/target.png)

---

## 2. 방법 — 사용한 모델·버전·실행 환경

### 2.1 모델의 역할 구분

이 보고서는 네 종류의 모델로 구성되며 각 모델은 아래 질문에 답한다. 두 LLM을 구별해 적는다 (근거: SKILL.md §0 및 §2.1).

| 단계 | 질문 | 모델 |
|---|---|---|
| 1 | 무엇으로부터 만드는가 | AiZynthFinder (템플릿·MCTS 기반) |
| 2 | 어떻게 일으키는가 | ASKCOS context_recommender, Parrot |
| 3 | 얼마나 얻는가 | Yield-BERT (rxn_yields), DRFP + 회귀 |
| 4 | 실제로 일어나는가 | 실행하지 않음 (선택 단계, §2.4 참조) |

화학 경로 추론 LLM인 SynthEx는 이 과제에서 실행하지 못했다. 공개 저장소
(https://github.com/schwallergroup/synthex) 를 받아 `uv sync --python 3.11 --frozen`
으로 설치하고 오프라인 데모(nature-demo, CCCC)까지 실행했으나, 이 데모는 저장된 LLM
응답을 재생한 것(simulated LLM responses replayed: 5)이며 실제 API 호출이 아니다.
실제 타깃 계획은 자격증명 미보유로 실행하지 못했다. 공개 저장소는 Gemini 전용이며
`GEMINI_API_KEY` 를 요구하고 기본 모델은 `gemini-3.1-pro-preview` 이다. 소스에
`base_url` 이나 OpenAI 호환 엔드포인트 설정이 없어 Solar Pro 4 로 연결할 수 없다.
수업에서 사용한 Solar 어댑터는 강사가 제공한 것이며 공개 저장소에 포함되어 있지 않다
(근거: `results/observations.md` §6).

### 2.2 실행 환경

실행 환경은 Apple Silicon(M3) macOS, Python 3.12, conda 환경 `aizynth-env` 이다 (근거: `results/observations.md` §5 마지막 행).

ASKCOS, Parrot, Yield-BERT 세 모델은 Apple Silicon 맥에서 직접 설치할 수 없어 linux/amd64 컨테이너 안에서 실행했다 (근거: SKILL.md §0.1, `results/observations.md` §5 표 #5, #6, #9). 설치 불가 사유는 각각 다음과 같다.

- **ASKCOS context_recommender**: TensorFlow 2.7.4가 리눅스 ARM용 배포 파일을 제공하지 않아 `--platform linux/amd64`로 빌드해야 한다. Rosetta 번역 계층은 AVX 명령어를 제공하지 않아 TensorFlow 기동이 사실상 끝나지 않으므로, Docker Desktop 설정에서 "Use Rosetta for x86_64/amd64 emulation on Apple Silicon"을 끄고 QEMU 번역으로 전환해야 한다. AVX 미지원 경고는 그대로 출력되지만 서버는 정상 기동한다. RAM 할당은 10 GiB 이상을 권한다. 이 설정을 끄면 다른 컨테이너의 실행 속도가 느려진다 (근거: SKILL.md §0.1, `results/observations.md` §5 #6, #10).
- **Parrot**: `envs_cpu.yaml` 이 리눅스 전용 패키지(_libgcc_mutex, libgcc-ng, libstdcxx-ng, ld_impl_linux-64)를 빌드 문자열까지 고정하고 있어 macOS에서 conda 환경 생성이 불가능하다. 포함된 Python 3.7은 osx-arm64 빌드가 존재하지 않는다 (근거: SKILL.md §4.4, `results/observations.md` §5 #5).
- **Yield-BERT (rxn_yields)**: `rdkit=2020.03.3.0`과 `Python 3.6` 조합 모두 osx-arm64 배포 파일이 없어 macOS 직접 설치 경로가 없다 (근거: SKILL.md §4.5, `results/observations.md` §5 #9).

컨테이너는 삭제하지 않고 재사용했다. 환경 구성에 시간이 오래 걸리므로 `--rm`을 쓰지 않았으며, 필요할 때 `docker start <이름>` 으로 다시 켰다 (근거: SKILL.md §0.1).

| 모델 | 컨테이너 | conda 환경 | 실행 명령 |
|---|---|---|---|
| AiZynthFinder | 호스트 직접 실행 | aizynth-env (Python 3.12) | `aizynthcli --config config.yml --smiles smiles.txt --output out.json.gz` |
| ASKCOS | askcos2_core 컨테이너 (`registry.gitlab.com/mlpds_mit/askcosv2/askcos2_core/context_recommender:1.0-cpu`) | 서버 내장 | `POST http://localhost:9901/api/v2/condition/FP` 로 요청 전송 |
| Parrot | `parrot-amd64` (continuumio/miniconda3, --platform linux/amd64) | `parrot` | `docker exec -w /work/Parrot parrot-amd64 conda run -n parrot python inference.py --config_path configs/config_inference_use_uspto.yaml --input_path /work/og-final/results/parrot_input.txt --output_path /work/og-final/results/parrot_raw.csv --gpu -1` |
| Yield-BERT | `rxnyields-amd64` (continuumio/miniconda3, --platform linux/amd64) | `yields` | `scripts/yieldbert_infer.py` 실행 |

ASKCOS의 경우 요청 전에 `/health` 엔드포인트로 응답 확인을 수행했다. 컨테이너 기동 후 첫 요청은 모델 적재 때문에 약 62초가 걸렸고, 이후 n=3 요청은 약 6.4초, n=10 요청은 약 20.4초가 걸렸다 (근거: SKILL.md §4.3, `results/manifest.json` 의 `stages[].request_seconds_per_step` 및 `results/observations.md` §11).

### 2.3 입력 기록

두 단계의 반응 SMILES를 입력으로 사용했다.

| 단계 | 반응 SMILES |
|---|---|
| 1 | ClCCCN1CCOCC1.COc1cc2c(Cl)ncnc2cc1O>>COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1 |
| 2 | Nc1ccc(F)c(Cl)c1.COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1>>COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1 |

(근거: `results/route_reactions.json` 의 `steps[].reaction_smiles` 및 `results/manifest.json` 의 `stages[].input_smiles`)

### 2.4 SynthEx — 설치 및 오프라인 데모, 실제 타깃 계획 미실행

SynthEx는 공개 저장소를 받아 설치했고 오프라인 데모까지 실행했으나, 실제 타깃 계획은
자격증명 미보유로 실행하지 못했다.

**설치**: 저장소 https://github.com/schwallergroup/synthex 를 받아 `uv` 로 설치했다.
`uv sync --python 3.11 --frozen` 으로 10개 패키지가 설치되었고 Python 3.11.18 환경이다
(근거: `results/observations.md` §6).

**오프라인 데모 실행 성공**: `demo/run_demo.py` 가 PASS 했다. 대상은 nature-demo (CCCC) 이며
strategies → routes → reviewed_routes → analyses → stitched_routes 다섯 단계가 모두
완료되었고, 1단계 1경로가 생성되고 analysis 는 acceptable 이었다. 출력 위치는
`runs/nature-demo` 이다. 단, 이 데모는 저장된 LLM 응답을 재생한 것이다
(simulated LLM responses replayed: 5). 실제 API 호출이 아니다. 저장 응답 재생과
실제 호출을 구별해 적는다 (근거: `results/observations.md` §6).

**실제 타깃 계획 미실행 사유**: 공개 저장소는 Gemini 전용이며 `GEMINI_API_KEY` 를
요구한다. 기본 모델은 `gemini-3.1-pro-preview` 이다. 소스에 `base_url` 이나
OpenAI 호환 엔드포인트 설정이 없어 Solar Pro 4 로 연결할 수 없다. 수업에서 사용한
Solar 어댑터는 강사가 제공한 것이며 공개 저장소에 포함되어 있지 않다. 자격증명 미보유로
실제 타깃 계획은 실행하지 못했다. 이전에 적혀 있던 "수업 기록상 아스피린에서도
실패했으므로 게피티닙은 성공 가능성이 낮다고 판단했다"는 기술은 본 과제에서 직접
실험해 확인한 내용이 아니므로 판단 근거에서 제외한다 (근거: `results/observations.md` §6).

SynthEx 설정에 `SYNTHEX_AIZYNTHFINDER_CONFIG` 항목이 있어 AiZynthFinder 로 말단
분자를 보완하는 기능을 쓸 수 있다. 본 과제에서 사용한 AiZynthFinder config 를 그대로
연결할 수 있으나 LLM 자격증명이 없어 실행하지 못했다 (근거: `results/observations.md` §6).

**EPI Suite, MOPAC, Discovery Studio Visualizer**: §8 선택 가산점 분석 단계이나
이번 실행에서는 수행하지 않았다.

---

## 3. 합성 경로

### 3.1 경로 탐색 결과

AiZynthFinder가 게피티닙에 대해 **13개 경로**를 찾았고 `is_solved: true`였다. 탐색 시간은 5.54초였다. 이 중 2단계 경로가 4개(경로 0~3)였다. 사용한 재고는 공개 ZINC 재고(`zinc_stock_17_04_20.hdf5`)이며 수록 화합물은 17,422,831개였다 (근거: `results/observations.md` §2, `results/routes.json.gz`).

### 3.2 선택한 경로: 경로 1

선택한 경로는 경로 1이며 2단계로 구성된다. 고른 이유는 §8.1 목차 "3. 합성 경로 — 경로 그림 + 단계별 설명 + 선택 이유"에 대응한다.

```
1단계: 4-(3-클로로프로필)모르폴린 + 퀴나졸린-6-올 → 퀴나졸린-6-일 에터 중간체
       Williamson 에터 합성 (페놀의 O-알킬화)

2단계: 3-클로로-4-플루오로아닐린 + 퀴나졸린-6-일 에터 중간체 → 게피티닙
       퀴나졸린 C4 위치의 아릴 아민화
```

선택한 이유는 두 가지다. 첫째, 1단계가 알킬 염화물과 페놀의 O-알킬화로 조건이 단순하고 조건 모델의 추천을 검증하기 쉽다. 둘째, 2단계가 수율 모델의 적용 범위에 들어간다 (아릴 할라이드 + N–H 아민의 C–N 결합 형성) (근거: `results/observations.md` §2).

### 3.3 단계별 반응식

#### 단계 1 — Williamson 에터 합성 (페놀의 O-알킬화)

```
ClCCCN1CCOCC1 + COc1cc2c(Cl)ncnc2cc1O >> COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1
```

- 반응물 1: 4-(3-클로로프로필)모르폴린 (ClCCCN1CCOCC1)
- 반응물 2: 퀴나졸린-6-올 (COc1cc2c(Cl)ncnc2cc1O)
- 생성물: 퀴나졸린-6-일 3-모르폴리노프로필 에터 중간체
- 반응 유형: 페놀의 O-알킬화. 염기(예: 탄산칼륨) 존재 하에 페놀이 탈양성자화되고 알킬 염화물을 친핵성 치환한다.

![1단계 반응물1: 4-(3-클로로프로필)모르폴린](assets/step1_reactant1.png)

![1단계 반응물2: 퀴나졸린-6-올](assets/step1_reactant2.png)

![1단계 생성물: 퀴나졸린-6-일 에터 중간체](assets/step1_product.png)

![1단계 전체 반응식](assets/step1_reaction.png)

#### 단계 2 — 퀴나졸린 C4 위치의 아릴 아민화

```
Nc1ccc(F)c(Cl)c1 + COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1 >> COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1
```

- 반응물 1: 3-클로로-4-플루오로아닐린 (Nc1ccc(F)c(Cl)c1)
- 반응물 2: 단계 1의 중간체
- 생성물: 게피티닙
- 반응 유형: 퀴나졸린 C4 위치의 친핵성 방향족 치환. 퀴나졸린 고리 질소의 전자 끌기로 C4 염소가 활성화되고 아민이 치환한다.

![2단계 반응물1: 3-클로로-4-플루오로아닐린](assets/step2_reactant1.png)

![2단계 반응물2: 단계 1의 중간체](assets/step2_reactant2.png)

![2단계 생성물: 게피티닙](assets/step2_product.png)

![2단계 전체 반응식](assets/step2_reaction.png)

### 3.4 선택하지 않은 경로와 이유

- **경로 0**: 1단계가 알코올 + 페놀이라 Mitsunobu 반응(DIAD·PPh3)이 된다. 조건이 복잡해 조건 모델의 추천을 검증하기 어렵다 (근거: `results/observations.md` §2).
- **경로 2**: 순서를 뒤집어 아릴 아민을 먼저 만든다. 2단계가 아릴 플루오린을 알코올로 치환하는 SNAr이라 강염기가 필요하고 덜 표준적이다 (근거: `results/observations.md` §2).
- **경로 3**: 1단계에서 퀴나졸린-4(3H)-온을 아릴 할라이드 대신 사용한다. 아민이 카보닐 산소를 직접 치환해 아릴 아민을 만드는 반응은 한 단계로 일어나지 않으며, 실제 공정에서는 POCl3 등으로 염소화해 4-클로로퀴나졸린으로 활성화하는 단계가 먼저 필요하다. 모델이 이 활성화 단계를 생략했다. 탐색 점수만으로 경로를 고르면 실험에서 진행되지 않는 경로를 택하게 된다는 구체적 사례다 (근거: `results/observations.md` §3).

---

## 4. 반응 조건

### 4.1 ASKCOS context_recommender — 결과

**요청 형식**: ASKCOS context_recommender는 `POST http://localhost:9901/api/v2/condition/FP` 로 요청하며, 본문은 `{"smiles": "<반응 SMILES 문자열>", "reagents": [], "n_conditions": 10}` 형식이다. `smiles` 필드는 문자열이며 리스트가 아니다. `model_type`은 `FP` 또는 `GRAPH`(대문자)이다. 이 요청 형식은 서버 실행으로 확인되었다. 다른 경로는 `/health`, `/api/v1/condition`, `/api/v1/condition_uncleaned`, `/api/v1/condition_cleaned`, `/api/v2/predict/{model_type}` 이다 (근거: SKILL.md §4.3, `results/observations.md` §11 "SKILL.md 4.3절의 미확인 사항", `results/askcos_raw.json` 의 request.body).

이전 SKILL.md 4.3절은 smiles 를 리스트로 적고 있었으나, 실제 API 명세와 서버 응답은 모두 문자열이다. 서버 기동 후 실제 요청으로 확인 완료. 이로써 4.3절의 미확인 사항이 해결되었다 (근거: SKILL.md §4.3, `results/observations.md` §11).

**실행 절차** (근거: SKILL.md §4.3):
1. 컨테이너 기동
2. `/health` 로 응답 확인
3. 요청 전송

첫 요청은 모델 적재 때문에 약 62초, 이후 n=3 약 6.4초, n=10 약 20.4초가 걸린다 (근거: `results/manifest.json` 및 `results/observations.md` §11).

#### 1단계 Williamson 에터 합성 — 상위 3개 후보 (n_conditions=3)

| 순위 | temperature | agents (role 없는 성분만) |
|---|---|---|
| 1 | 97.52 °C (370.67 K) | DMF (CN(C)C=O), 탄산칼륨 계열 (O=C(O[K])O[K]) |
| 2 | 88.73 °C (361.88 K) | DMF (CN(C)C=O), 탄산칼륨 계열 (O=C(O[K])O[K]), 이염화탄소 (ClCCl) |
| 3 | 98.68 °C (371.83 K) | DMF (CN(C)C=O), 물 (O), 탄산칼륨 계열 (O=C(O[K])O[K]) |

(근거: `results/askcos_raw.json` step 1, 각 후보 배열)

**해석 주의**:
- `temperature` 는 켈빈이다. 위 표의 괄호 안은 원본값이다 (SKILL.md §4.3).
- `amt` 에 물리 단위가 없으므로 당량으로 읽지 않는다 (SKILL.md §4.3).
- 1단계 후보 3의 물 amt 는 1088.39로 다른 성분보다 매우 크다. 알킬 염화물을 쓰는 Williamson 에터 합성에서 물이 과량이면 가수분해 경쟁 반응이 가능하다. 이는 성분 간 충돌이 아니라 반응 선택성 문제로 분류한다 (근거: `results/observations.md` §11 "1단계 후보 3의 물 과량 관찰").
- 후보 3의 성분은 DMF, 물, 탄산칼륨 계열 뿐이며 수소화물이나 알킬금속은 없으므로 성분 간 충돌은 없다 (근거: `results/observations.md` §11).
- 반응 시간 필드는 ASKCOS 응답에 없다. 따라서 보고서에 반응 시간을 적지 않는다 (SKILL.md §4.3).

#### 2단계 퀴나졸린 C4 아릴 아민화 — 상위 3개 후보 (n_conditions=3)

| 순위 | temperature | agents (role 없는 성분만) |
|---|---|---|
| 1 | 37.98 °C (311.13 K) | 염소화물/염산 계열 (Cl), 이소프로판올 (CC(C)O) |
| 2 | 38.67 °C (311.82 K) | 이소프로판올 (CC(C)O) |
| 3 | 41.49 °C (314.64 K) | 염소화물/염산 계열 (Cl), 1,3-디옥솔란 (C1COCCO1), 이소프로판올 (CC(C)O) |

(근거: `results/askcos_raw.json` step 2, 각 후보 배열)

**해석 주의**:
- 응답에서 `Cl` 은 염화수소(HCl)로 해석한다. 염소 기체(Cl2)는 `ClCl` 로 표기되므로 이와 구분한다 (근거: `results/observations.md` §11).
- `score` 는 reagent 점수의 곱이며 수율이 아니다 (SKILL.md §4.3).

#### n_conditions 값에 따른 결과 집합 변화 (주의)

ASKCOS context_recommender의 `n_conditions` 매개변수에 따라 반환되는 후보 집합이 달라지는 것이 확인되었다. 요청 후보 수에 따라 반환되는 후보 집합이 달라지는 경우가 있다. 예제 반응 `CCBr.O>>CCO` 에서는 n=3 결과가 n=10 목록의 3·4·5위였고 1·2위가 빠져 있었다. 반면 게피티닙 경로에서는 n=3 결과가 n=10 의 1·2·3위와 일치했다 (근거: SKILL.md §4.3, `results/observations.md` §11 마지막 문단 및 `results/askcos_compare_n3_n10.json`).

따라서 n=10 으로 요청하고 상위 3개를 보고하되, 몇 위인지 함께 적는 것이 안전하다. 본 과제에서는 n=3 결과(`results/askcos_raw.json`)와 n=10 요청(`results/askcos_raw_n10.json`, `results/askcos_compare_n3_n10.json`)을 모두 실행했고 두 결과 파일을 보존했다. n=10 결과 파일 자체는 이 보고서 생성 시점에 `results/` 에 존재하지 않으나, manifest의 generated_files 목록에는 등재되어 있다 (근거: `results/manifest.json` generated_files).

### 4.2 Parrot — 결과

Parrot은 USPTO 설정으로 `configs/config_inference_use_uspto.yaml` 를 사용했다. `--gpu -1` 로 CPU 전용 추론을 수행했다 (근거: `results/manifest.json` stage `07_parrot`).

#### 1단계 Williamson 에터 합성 — 상위 3개 후보

| 순위 | solvent1 | reagent1 | catalyst1 | scores |
|---|---|---|---|---|
| top-1 | CN(C)C=O (DMF) | O=C([O-])[O-].[K+].[K+] (탄산칼륨 계열) | — | -0.4766 |
| top-2 | CN(C)C=O (DMF) | Cl | — | -2.7457 |
| top-3 | CN(C)C=O (DMF) | ClCCl (이염화탄소) | — | -3.3797 |

(근거: `results/parrot_raw.csv` 첫 번째 반응의 top-1~3 행)

**해석 주의**:
- 공개 USPTO 설정에는 온도 칸이 없다. 온도는 ASKCOS에서만 가져온다 (SKILL.md §4.4).
- 실행 시 설정 출력에 `use_temperature: false` 가 찍힌다 (근거: `results/manifest.json` stage `07_parrot`의 `use_temperature`).
- `scores` 는 빔 서치 순위 점수(음수)이며 클수록 높다.
- Parrot CSV의 `rxn_smiles` 칸은 각 반응의 첫 행에만 채워져 있고 top-2 이후 행은 비어 있다. 요약 전에 빈 칸을 위 행 값으로 채워 어느 후보가 어느 단계인지 구분해야 한다 (SKILL.md §4.4, `results/observations.md` §8 "Parrot의 출력 파일 해석 주의").
- 성분 이름을 그대로 기록한다. DMF가 `solvent1` 이면 용매로 적는다.
- ASKCOS의 score와 Parrot의 scores는 정의가 달라 서로 비교하지 않는다 (SKILL.md §4.4).

#### 2단계 퀴나졸린 C4 아릴 아민화 — 상위 3개 후보

| 순위 | solvent1 | reagent1 | catalyst1 | scores |
|---|---|---|---|---|
| top-1 | CC(C)O (이소프로판올) | — | — | -1.6876 |
| top-2 | CC(C)O (이소프로판올) | Cl | — | -1.7623 |
| top-3 | CC#N (아세토니트릴) | — | — | -2.7989 |

(근거: `results/parrot_raw.csv` 두 번째 반응의 top-1~3 행)

### 4.3 두 모델(ASKCOS vs Parrot) 공통 성분

두 모델이 두 단계 모두 같은 조건을 추천했다.

- **1단계**: ASKCOS 1순위 DMF(CN(C)C=O) + 탄산칼륨 계열(O=C(O[K])O[K]), Parrot 1순위 solvent1 DMF(CN(C)C=O) + reagent1 탄산칼륨 계열(O=C([O-])[O-].[K+].[K+]) → **두 모델 공통. DMF + K2CO3**.
- **2단계**: ASKCOS 1순위 이소프로판올(CC(C)O) + Cl(HCl), Parrot top-1 solvent1 이소프로판올(CC(C)O), top-2 reagent1 Cl(HCl) → **두 모델 공통. 아이소프로판올 + HCl**.

(근거: `results/askcos_raw.json` step 1·2 후보 1, `results/parrot_raw.csv` 첫 번째·두 번째 반응의 top-1·top-2, `results/observations.md` §11 "두 모델(ASKCOS vs Parrot) 공통 성분")

이전에 "두 모델 공통 성분 없음"으로 적은 것은 틀렸다. 실제로는 양쪽 단계 모두 일치한다 (근거: `results/observations.md` §11).

### 4.4 조건 후보의 화학적 검토

§6의 검토 기준에 따라 각 후보를 확인했다.

**1단계 (Williamson 에터 합성)**:
- 구조 변화와 맞는가: DMF는 극성 비양성자 용매로 Williamson 에터 합성에 적합하다. 탄산칼륨은 페놀의 탈양성자화에 적합한 염기다. 적합하다.
- 성분끼리 반응하지 않는가: DMF, 탄산칼륨, 물 사이에 수소화물-물 충돌이나 강염기-산성 양성자 용매 충돌은 발생하지 않는다. 후보 3의 물 과량은 선택성 문제로 분류한다.
- 두 모델이 함께 추천했는가: DMF와 탄산칼륨 계열이 양 모델에서 공통으로 추천되었다. 신뢰도가 높다.

**2단계 (퀴나졸린 C4 아릴 아민화)**:
- 구조 변화와 맞는가: 이소프로판올은 용매로 적합하다. Cl(HCl)은 C4 염소 이탈을 촉진할 수 있다. 적합하다.
- 성분끼리 반응하지 않는가: 이소프로판올과 HCl 사이에 큰 문제는 없다.
- 두 모델이 함께 추천했는가: 이소프로판올과 Cl(HCl)이 양 모델에서 공통으로 추천되었다.

충돌이 발견된 후보는 없었다. 다만 1단계 ASKCOS 후보 3의 물 과량은 선택성 이슈로 기록해 둔다 (근거: `results/observations.md` §11 "1단계 후보 3의 물 과량 관찰").

---

## 5. 산출율 — 적용 범위 판정과 결과

### 5.1 적용 범위 판정

§5의 판정 기준에 따라 각 단계를 평가했다 (근거: `results/observations.md` §10 및 `results/yieldbert_route_results.json` 의 `applicable_as_yield_prediction` 필드).

```
반응물에 아릴 할라이드(방향족 탄소–Cl/Br/I)가 있는가?  그리고
반응물에 N–H 아민이 있는가?                           그리고
생성물에 새로 생긴 방향족 C–N 결합이 있는가?
   → 모두 참  : applicable_as_yield_prediction = true
   → 하나라도 거짓 : applicable_as_yield_prediction = false
```

| 단계 | 반응 | 아릴 할라이드 | N–H 아민 | 새 방향족 C–N 결합 | 판정 |
|---|---|---|---|---|---|
| 1 | Williamson 에터 합성 | 없음 | 없음 | 없음 | **적용 불가 (학습 반응군 밖)** |
| 2 | 퀴나졸린 C4 아릴 아민화 | 있음 (Ar-Cl) | 있음 (아닐린 N–H) | 있음 (퀴나졸린 C4–N) | **적용 가능** |

### 5.2 Yield-BERT (rxn_yields) 결과

**설치 및 실행 정보** (근거: SKILL.md §4.5, `results/observations.md` §5 #9, §10):
- 저장소: https://github.com/rxn4chemistry/rxn_yields
- 설치: `linux/amd64` 컨테이너(`rxnyields-amd64`, continuumio/miniconda3 기반) 안에서 README 절차대로 설치했다.
  - `conda create python=3.6`, `conda install -c rdkit rdkit=2020.03.3.0`, `pip install -e .` 순서로 수행한다.
  - `tmap` 은 시각화용이며 수율 예측에 필요 없으므로 생략 가능하다.
  - 설치되는 버전: torch 1.5.1, transformers 2.11.0, simpletransformers 0.34.4, rxnfp 0.0.7.
- 체크포인트: `trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10`
- 학습 자료: `Dreher_and_Doyle_input_data.xlsx` 시트 `FullCV_01` 의 1~2767행 (무작위 분할이 아니다).
- 실행 스크립트: `scripts/yieldbert_infer.py`

**라벨 표준화 주의 (반드시 넣는다)**:
학습 시 수율을 `(수율 - 평균) / 표준편차` 로 표준화했다. 따라서 모델 출력은 퍼센트가 아니며, `퍼센트 = 출력 × 표준편차 + 평균` 으로 되돌려야 한다. 평균과 표준편차는 저장돼 있지 않으므로 학습 분할을 재현해 계산했다. 분할은 `Dreher_and_Doyle_input_data.xlsx` 의 시트 `FullCV_01` 에서 앞에서부터 2767행(`iloc[:2768-1]`)이다. 재현한 값은 평균 32.7096%, 표준편차 27.1625% 이다. 되돌리지 않고 출력을 그대로 퍼센트로 읽으면 보고서 수치가 전부 틀린다 (근거: SKILL.md §4.5, `results/yieldbert_route_results.json` 및 `results/observations.md` §10).

**검증 결과**:
학습에 쓰지 않은 반응 200건으로 예측한 뒤 되돌린 값과 실제 수율의 R²를 계산했다. R²는 0.9361로 0.9 이상이므로 되돌리기가 맞다고 본다 (근거: SKILL.md §4.5, `results/yieldbert_route_results.json` verification 및 `results/observations.md` §10).

#### 1단계 Williamson 에터 합성

| 항목 | 값 |
|---|---|
| raw_model_output_standardized | -0.1832 |
| raw_model_output_percent (되돌린 값) | 27.73% |
| applicable_as_yield_prediction | false |
| input_includes_conditions | false |

**→ 수율로 쓰지 않는다.** 적용 범위 밖이므로 이 값은 `raw_model_output_percent` 에 그대로 저장한다. 한계점 분석의 근거 자료다 (SKILL.md §5, `results/yieldbert_route_results.json`).

#### 2단계 퀴나졸린 C4 아릴 아민화

| 항목 | 값 |
|---|---|
| raw_model_output_standardized | -0.5640 |
| raw_model_output_percent (되돌린 값) | 17.39% |
| applicable_as_yield_prediction | true |
| input_includes_conditions | false |

**→ 수율로 제시할 수 있다.** 다만 아래 §5.3의 메커니즘 차이 주의를 함께 적는다.

#### 조건 대입 시 추가 예측 (DRFP)

학습 자료의 조건 조합(용매·염기)을 대입해 예측했다.

1단계(적용 불가):
- 용매 1,3-디옥솔란 + Cs₂CO₃: 44.00%
- 용매 톨루엔 + NaOtBu: 32.82%
- 용매 톨루엔 + Cs₂CO₃: 35.56%

2단계(적용 가능):
- 용매 1,3-디옥솔란 + Cs₂CO₃: 42.10%
- 용매 톨루엔 + NaOtBu: 31.71%
- 용매 톨루엔 + Cs₂CO₃: 33.83%

(근거: `results/drfp_route_results.json` 의 `condition_substitution_from_training_data`)

### 5.3 DRFP + 회귀 결과

**설치 및 실행 정보** (근거: `results/drfp_route_results.json`):
- 저장소: https://github.com/reymond-group/drfp
- 설치: `pip install drfp scikit-learn` (호스트에서 직접 실행 가능)
- 동작: 반응을 2048비트 지문으로 바꾸고 RandomForestRegressor(n_estimators=1000, random_state=42) 가 수율을 예측한다. DRFP는 지문 생성기일 뿐이고 수율은 회귀 모델이 낸다.
- 학습 자료: AZ 전자실험노트 자료, split 0, 경로 `/Users/haneul/tools/drfp/data/az/az-2048-3-true.pkl.gz`
- 학습 자료 수율 범위: 0.0~102.97%, 평균 40.58% (100% 초과 기록 포함)

**모델 성적**:
- R² 0.2311, MAE 20.82 퍼센트포인트

**예측 결과**:

1단계 (적용 불가):
- 기본 예측: 38.75%
- 조건 대입 시: 32.82~44.00%

2단계 (적용 가능):
- 기본 예측: 37.51%
- 조건 대입 시: 31.71~42.10%

(근거: `results/drfp_route_results.json`)

### 5.4 수율 모델 결과 요약

| 단계 | 반응 유형 | Yield-BERT 되돌림 | Yield-BERT 적용 범위 | DRFP 예측 | DRFP 적용 범위 |
|---|---|---|---|---|---|
| 1 | Williamson 에터 합성 | 27.73% | 적용 불가 | 38.75% | 적용 불가 |
| 2 | 퀴나졸린 C4 아릴 아민화 | 17.39% | 적용 가능 | 37.51% | 적용 가능 |

(근거: `results/yieldbert_route_results.json`, `results/drfp_route_results.json`)

1단계에 대해 Yield-BERT와 DRFP 모두 숫자를 출력했지만 적용 범위 밖이므로 수율로 쓰지 않는다. 두 모델의 원시 출력은 각각 `results/yieldbert_route_results.json` 과 `results/drfp_route_results.json` 에 보존되어 있다.

### 5.5 두 수율 모델의 비교와 주의

#### 수치 비교

2단계에 대해 DRFP 37.51%, Yield-BERT 17.39%로 20 퍼센트포인트 넘게 차이가 난다. 같은 반응군으로 학습했다고 하는 두 모델이 같은 입력에 크게 다른 값을 낸다 (근거: `results/observations.md` §8 첫째 문단).

각 모델의 예측값이 자기 학습 자료 평균 근처에 있다. DRFP 학습 평균 40.58%에 예측 38.75%·37.51%, Yield-BERT 학습 평균 32.71%에 예측 27.73%·17.39%로 모두 평균에서 1 표준편차 안쪽이다. 학습 반응군 밖 입력에서 평균 쪽 값을 내는 경향으로 읽을 수 있으나, 관찰한 반응이 2건뿐이므로 단정하지 않는다 (근거: `results/observations.md` §8 둘째 문단).

#### 2단계의 메커니즘과 학습 반응군의 차이

적용 범위 판정기는 구조 기준 세 가지(반응물의 아릴 할라이드, 반응물의 N–H 아민, 생성물의 새 방향족 C–N 결합)로 2단계를 적용 가능으로 판정했다. 그러나 수율 모델의 학습 자료인 Buchwald–Hartwig 반응은 팔라듐 촉매로 C–N 결합을 형성하는 반응이고, 게피티닙 2단계의 퀴나졸린 C4 아민화는 고리 질소의 전자 끌기로 염소가 이탈하는 친핵성 방향족 치환이다. 구조 조건은 일치하지만 메커니즘은 다르다. 따라서 2단계 예측값을 수율로 제시할 때 이 차이를 함께 적는다. 판정기는 구조 기준을 그대로 유지하며, 이 차이는 한계점으로 기록한다 (근거: `results/observations.md` §8 셋째 문단).

#### 기본 예측의 입력 형태 한계

학습 자료의 반응 SMILES는 `reactant_smiles . solvent_smiles . base_smiles >> product_smiles` 형식이며, reactant_smiles 칸에 리간드가 포함되어 있다. 즉 학습 입력에는 리간드·용매·염기가 항상 들어 있었다. 반면 조건 모델을 실행하지 못해 본 과제의 기본 예측 입력에는 이 성분들이 없다. 결과 파일의 `input_includes_conditions` 필드가 false인 이유이며, 민감도 분석은 이 차이를 보이기 위해 학습 자료의 조건 조합을 대입한 것이다 (근거: `results/observations.md` §8 넷째 문단).

이 한계는 Yield-BERT와 DRFP 모두에 해당한다. 조건을 포함한 예측과 포함하지 않은 예측의 차이는 §5.3의 조건 대입 결과에서 확인할 수 있다.

---

## 6. 종합 — 합성 실험에 대한 결론

게피티닙 합성은 AiZynthFinder가 제안한 2단계 경로(경로 1)로 접근한다.

1단계 Williamson 에터 합성은 조건이 단순하고 DMF/탄산칼륨 계열이 ASKCOS와 Parrot 양 모델에서 공통으로 추천되어 실험적 실현가능성이 높다. 반응 온도는 ASKCOS 1순위 기준 97.52 °C(370.67 K)이다 (`askcos_raw.json`, 후보 1). 다만 이 단계는 적용 범위 밖이므로 수율 모델 예측값(27.73%·38.75%)은 참고용으로만 삼고 수율로 쓰지 않는다.

2단계 퀴나졸린 C4 아릴 아민화는 수율 모델 적용 범위에 들어간다. ASKCOS 1순위 조건은 37.98 °C(311.13 K)에서 이소프로판올 + HCl이며 (`askcos_raw.json`, 후보 1), Parrot도 이소프로판올과 HCl을 공통으로 추천했다 (`parrot_raw.csv`, top-1·top-2). Yield-BERT 되돌림 예측 수율은 17.39%이다 (`yieldbert_route_results.json`, 2단계). 그러나 이 반응은 Buchwald–Hartwig가 아니라 친핵성 방향족 치환이므로, 구조 조건은 맞지만 메커니즘이 달라 예측값을 그대로 신뢰하기는 어렵다. DRFP 예측은 37.51%로 Yield-BERT와 20%p 이상 차이가 나며, 두 모델 모두 각자의 학습 자료 평균 근처 값을 내고 있다 (`drfp_route_results.json`, 2단계).

모델이 제공하지 않는 정보(반응 시간, `amt` 의 물리 단위, 후처리 방법)는 실험 설계에서 별도로 확보해야 한다 (§7.4).

---

## 7. AI 모델의 성능 및 한계점

### 7.1 적용 범위 밖이라 수율로 쓰지 못한 단계 (§5)

1단계 Williamson 에터 합성은 아릴 할라이드도 N–H 아민도 없고 새 방향족 C–N 결합도 형성하지 않는다. 따라서 `applicable_as_yield_prediction: false` 이며, 모델 출력 27.73%(Yield-BERT, `yieldbert_route_results.json`), 38.75%(DRFP, `drfp_route_results.json`)를 수율로 쓰지 않는다. 원시 출력은 각 결과 파일에 그대로 보존되어 있다.

이 단계가 적용 범위 밖이라는 점은 어떤 모델도 알려주지 않는다. 사용자가 §5의 판정 기준을 직접 적용해야 한다. 적용 범위 판정 없이 모델 출력 숫자를 그대로 수율로 읽으면 1단계 수율이 실제보다 높거나 낮게 보일 수 있다. 무엇이 안 되었는가: 1단계 수율 예측값을 수율로 쓸 수 없다. 왜 그런가: 1단계는 Williamson 에터 합성으로 아릴 할라이드 + N–H 아민의 C–N 커플링이 아니다. 실험자는 무엇으로 보완해야 하는가: 1단계 수율은 별도의 문헌값 또는 실전 데이터를 확보해야 한다.

### 7.2 성분끼리 반응해 쓰지 못한 조건 후보 (§6)

이번 실행에서는 성분 간 충돌이 발견된 후보가 없었다. 다만 1단계 ASKCOS 후보 3의 물 amt 1088.39는 성분 충돌이 아니라 반응 선택성 문제(가수분해 경쟁)로 분류했다. 알킬 염화물을 쓰는 Williamson 에터 합성에서 물이 과량이면 가수분해 경쟁 반응이 가능하다 (근거: `results/observations.md` §11 "1단계 후보 3의 물 과량 관찰").

### 7.3 실행하지 못한 모델과 그 이유 — 설정 오류와 탐색 실패를 구별해 적는다

| 모델 | 상태 | 구분 | 사유 |
|---|---|---|---|
| SynthEx | 설치 및 오프라인 데모 실행 성공, 실제 타깃 계획은 자격증명 미보유로 미실행 | **설정 오류** | 공개 저장소는 Gemini 전용이며 `GEMINI_API_KEY` 를 요구한다. 기본 모델은 `gemini-3.1-pro-preview` 이다. 소스에 `base_url` 이나 OpenAI 호환 엔드포인트 설정이 없어 Solar Pro 4 로 연결할 수 없다. 수업에서 사용한 Solar 어댑터는 강사가 제공한 것이며 공개 저장소에 포함되어 있지 않다. 오프라인 데모(nature-demo, CCCC)는 저장 응답 재생(simulated LLM responses replayed: 5)으로 실행 성공했으나 이는 실제 API 호출이 아니다. 실제 타깃 계획은 자격증명 미보유로 미실행. 이전에 "수업 기록상 아스피린에서도 실패했으므로 게피티닙은 성공 가능성이 낮다고 판단했다"는 기술은 본 과제에서 직접 검증한 내용이 아니므로 판단 근거에서 제외한다. |
| EPI Suite, MOPAC, Discovery Studio Visualizer | 실행하지 않음 | 선택 단계 미수행 | §8 가산점 분석은 선택 단계이며 이번 실행에서는 수행하지 않음. |

설정 오류와 탐색 실패를 구별해 적는다. 위 표에서 SynthEx는 **설정 오류**로 분류한다. 공개 저장소가 Gemini 전용이고 Solar 호환 엔드포인트 설정이 없으며 Solar 어댑터가 포함되어 있지 않아 Solar Pro 4 로 연결하지 못했기 때문이다. 이는 탐색 실패(모델이 경로를 못 찾은 것)가 아니라 실행 환경 문제(자격증명·엔드포인트 설정 부재)다. 오프라인 데모는 저장 응답 재생으로 성공했으며 실제 API 호출이 아니다. EPI Suite, MOPAC, Discovery Studio Visualizer는 선택 단계이므로 미수행을 실패로 분류하지 않는다.

### 7.4 모델이 주지 않는 정보

- **반응 시간**: ASKCOS 응답에 반응 시간 필드가 없다. 보고서에 반응 시간을 적지 않는다 (SKILL.md §4.3).
- **`amt` 의 물리 단위**: ASKCOS `amt` 에는 물리 단위가 없다. 당량으로 단정하지 않는다 (SKILL.md §4.3).
- **후처리 방법**: 어떤 모델도 후처리(work-up) 절차를 제공하지 않는다.

이 정보들은 실험 설계에서 별도로 확보해야 한다.

### 7.5 화학적으로 성립하지 않는 추천

AiZynthFinder 경로 3의 1단계는 퀴나졸린-4(3H)-온을 아릴 할라이드 대신 사용했다. 아민이 카보닐 산소를 직접 치환해 아릴 아민을 만드는 반응은 한 단계로 일어나지 않으며, 실제 공정에서는 POCl3 등으로 염소화해 4-클로로퀴나졸린으로 활성화하는 단계가 먼저 필요하다. 모델이 이 활성화 단계를 생략했다. 탐색 점수만으로 경로를 고르면 실험에서 진행되지 않는 경로를 택하게 된다는 구체적 사례다 (근거: `results/observations.md` §3).

이 문제는 ASKCOS나 Parrot의 조건 추천이 아니라 경로 탐색 모델의 한계다. 경로 모델은 반응물 구조만 보고 템플릿 매칭을 수행하므로, 중간에 필요한 활성화 단계를 생략할 수 있다. 실험자는 모델이 제안한 경로의 각 단계가 실제로 어떤 전처리를 요구하는지 별도로 확인해야 한다.

### 7.6 설치·재현 과정에서 막힌 지점

공개된 저장소를 설치하는 과정에서 일곱 건이 막혔다. 모두 화학적 문제가 아니라 배포 환경의 노후화 문제다. 논문과 함께 공개된 도구가 시간이 지나면 그대로는 재현되지 않는다는 사례로 기록한다 (근거: `results/observations.md` §5 표, SKILL.md §0.1·§4.3·§4.4·§4.5).

| # | 증상 | 원인 | 조치 | 해결 여부 |
|---|---|---|---|---|
| 1 | `pip install "aizynthfinder[all]"` 실패 | `[all]` 이 끌어오는 옛 `pytorch-lightning` 의 메타데이터가 pip 24.1 이상의 문법 검사를 통과하지 못함 | `[all]` 없이 설치. 경로 탐색 기능에는 영향 없음 | **해결** |
| 2 | `download_public_data` 가 403으로 중단 | ZINC 재고 파일(663 MB)에 대한 figshare의 자동 다운로드 거부 | 브라우저로 직접 받아 배치 | **해결** |
| 3 | `aizynthcli` 실행 시 ImportError | `pyarrow` 최신 버전이 NumPy 2.0 이상을 요구하나 `numba` 의존성 때문에 NumPy가 1.26.4로 고정됨 | `pyarrow==18.1.0` 으로 내림 | **해결** |
| 4 | 모델 파일을 찾지 못함 | `config.yml` 이 생성되지 않아 직접 작성했는데 상대 경로를 사용함 | 절대 경로로 수정 | **해결** |
| 5 | Parrot의 envs_cpu.yaml 로 conda 환경을 생성할 수 없음 | 리눅스 서버 환경을 그대로 내보낸 파일이며 리눅스 전용 패키지(_libgcc_mutex, libgcc-ng, libstdcxx-ng, ld_impl_linux-64)가 빌드 문자열까지 고정되어 있음. 기준 파이썬 3.7은 osx-arm64 빌드가 존재하지 않음 | 미해결 — linux/amd64 컨테이너에서 실행 | **미해결 (컨테이너 우회)** |
| 6 | ASKCOS context_recommender 서버가 기동을 완료하지 못함 | Dockerfile이 tensorflow-cpu==2.7.4를 설치하는데 리눅스 ARM용 배포 파일이 없어 --platform linux/amd64로 빌드함. 번역 실행 계층(Rosetta)이 AVX 명령어를 제공하지 않아 TensorFlow가 대체 경로로 동작하며, 기동 후 CPU 99%를 누적 71분간 사용하면서 9901 포트를 열지 못함. 교착이 아니라 실행 불가 수준의 지연임. | 해결 — Docker Desktop 설정에서 Rosetta를 끄고 QEMU 번역으로 전환, RAM 8→10 GiB. 재기동 후 정상 동작 확인. | **해결** |
| 7 | rxn_yields (rdkit 2020.03.3.0 + Python 3.6) 설치 불가 | rdkit 2020.03.3.0과 Python 3.6 조합 모두 osx-arm64 배포 파일이 없음. macOS 직접 설치 경로를 열 수 없음 | linux/amd64 컨테이너(continuumio/miniconda3) 안에서 README 절차 그대로 설치. 컨테이너명 `rxnyields-amd64`, conda 환경명 `yields`. torch 1.5.1 / transformers 2.11.0 / simpletransformers 0.34.4 / rxnfp 0.0.7 사용 확인. | **미해결 (컨테이너 우회)** |

설치·재현 과정의 문제 중 #5(Parrot conda 환경 생성 불가)와 #7(Yield-BERT macOS 설치 불가)은 Apple Silicon 사용자라면 동일하게 겪는 문제다. 이 보고서를 재현하려면 linux/amd64 컨테이너 환경이 필요하다 (§2.2 참조). 문제 #6(ASKCOS Rosetta 문제)은 Rosetta를 끄는 것으로 해결되었으나, 이 설정을 끄면 다른 컨테이너의 실행 속도가 느려진다는 점을 기록으로 남긴다 (근거: SKILL.md §0.1).

### 7.7 ASKCOS 요청 형식 확인 — SKILL.md 4.3절 수정 반영

SKILL.md 4.3절은 ASKCOS 요청 본문의 `smiles` 를 리스트로 적고 있었으나, 실제 API 명세와 서버 응답은 모두 문자열이다. 서버 기동 후 실제 요청으로 확인 완료. `smiles` 는 문자열이며 `model_type` 은 FP 또는 GRAPH(대문자)이다. 이로써 4.3절의 미확인 사항이 해결되었다 (근거: SKILL.md §4.3, `results/observations.md` §11).

### 7.8 Parrot의 출력 파일 해석 주의

Parrot CSV의 `rxn_smiles` 칸은 각 반응의 첫 행에만 채워져 있고 top-2 이후 행은 비어 있다. 요약 전에 빈 칸을 위 행 값으로 채워 어느 후보가 어느 단계인지 구분해야 한다. 또한 공개 USPTO 설정에는 온도 칸이 없으며, Parrot은 `use_temperature: false` 로 실행되었다. 온도는 ASKCOS에서만 가져온다 (근거: SKILL.md §4.4, `results/observations.md` §8 "Parrot의 출력 파일 해석 주의", `results/manifest.json` stage `07_parrot`의 `use_temperature`).

### 7.9 ASKCOS n_conditions 값에 따른 결과 집합 변화

ASKCOS `n_conditions` 매개변수는 반환되는 후보 집합과 순서를 바꿀 수 있다. 예제 반응 `CCBr.O>>CCO` 에서는 n=3 결과가 n=10 목록의 3·4·5위였고 1·2위가 빠져 있었다. 게피티닙 경로에서는 n=3 결과가 n=10의 1·2·3위와 일치했으나 이것이 일반적이라고 단정하지 않는다. 따라서 n=3 결과만으로 "1순위 조건"을 확정하는 것은 위험하며, 필요하면 더 큰 n_conditions 값으로 재확인해야 한다 (근거: SKILL.md §4.3, `results/observations.md` §11 마지막 문단 및 `results/askcos_raw.json`, `results/askcos_compare_n3_n10.json`).

### 7.10 두 수율 모델의 불일치와 메커니즘 차이

2단계에 대해 DRFP 37.51%, Yield-BERT 17.39%로 20%p 이상 차이가 난다. 각 모델 예측값은 자기 학습 자료 평균 근처(각각 40.58%, 32.71%)에 있으며, 학습 반응군 밖 입력에서 평균 쪽 값을 내는 경향으로 읽을 수 있으나 관찰 반응이 2건뿐이므로 단정하지 않는다. 또한 2단계(퀴나졸린 C4 아릴 아민화)는 학습 반응군(Buchwald–Hartwig C–N 커플링)과 메커니즘이 다르므로, 적용 범위 판정이 true라도 예측값을 수율로 과신해서는 안 된다 (근거: `results/observations.md` §8).

### 7.11 기본 예측의 입력 형태 한계 (재강조)

학습 자료의 반응 SMILES는 `reactant_smiles . solvent_smiles . base_smiles >> product_smiles` 형식이며, reactant_smiles 칸에 리간드가 포함되어 있다. 즉 학습 입력에는 리간드·용매·염기가 항상 들어 있었다. 반면 조건 모델을 실행하지 못해 본 과제의 기본 예측 입력에는 이 성분들이 없다. 결과 파일의 `input_includes_conditions` 필드가 false인 이유이며, 민감도 분석은 이 차이를 보이기 위해 학습 자료의 조건 조합을 대입한 것이다 (근거: `results/observations.md` §8 "기본 예측의 입력 형태").

---

## 8. 참고 — 모델 저장소 URL과 결과 파일 목록

### 8.1 모델 저장소

| 모델 | 저장소 URL |
|---|---|
| AiZynthFinder | https://github.com/MolecularAI/aizynthfinder |
| ASKCOS context_recommender | https://gitlab.com/mlpds_mit/askcosv2/context_recommender |
| Parrot | https://github.com/wangxr0526/Parrot |
| Yield-BERT (rxn_yields) | https://github.com/rxn4chemistry/rxn_yields |
| DRFP | https://github.com/reymond-group/drfp |
| SynthEx | https://github.com/schwallergroup/synthex (실행하지 않음) |

### 8.2 결과 파일 목록 (`results/`)

| 파일 | 내용 |
|---|---|
| `manifest.json` | 실행 기록, 상태, 생성된 파일 목록 |
| `route_reactions.json` | 선택한 경로(경로 1), 단계별 반응 SMILES |
| `askcos_raw.json` | ASKCOS n=3 조건 추천 결과 |
| `askcos_raw_n10.json` | ASKCOS n=10 조건 추천 결과 (manifest에 등재, 실파일 존재 여부는 확인 필요) |
| `askcos_compare_n3_n10.json` | n=3 vs n=10 비교 표 |
| `parrot_raw.csv` | Parrot 조건 추천 결과 (상위 15개) |
| `parrot_input.txt` | Parrot 입력 반응 SMILES |
| `parrot_smoketest.csv` | Parrot 훈증 테스트 결과 |
| `yieldbert_route_results.json` | Yield-BERT 수율 예측 결과 (표준화 출력, 되돌림 값, 적용 범위 판정 포함) |
| `drfp_route_results.json` | DRFP 회귀 수율 예측 결과 (기본 예측, 조건 대입 예측 포함) |
| `observations.md` | 사람이 확인한 사실과 판단 |

---

## 부록: 스킬 개선 기록

이 보고서를 생성하며 이전 보고서의 문제를 아래와 같이 고쳤다 (근거: SKILL.md §9).

| 차수 | 보고서의 문제 | 고친 절 | 고친 내용 |
|---|---|---|---|
| 1 | (예) 실패 원인이 누락됨 | §8.5 | 실패를 세 문장 구조로 쓰도록 명시 |
| 2 | ASKCOS 요청 형식이 미확인이었고 smiles 를 리스트로 적고 있었음 | §4.3 | 서버 실행으로 문자열임을 확인해 수정 |
| 3 | Apple Silicon 설치 불가 모델의 실행 방법이 없었음 | §0.1 | 컨테이너 실행과 Rosetta 설정을 명시 |
| 4 | Yield-BERT 출력을 퍼센트로 오인할 수 있었음 | §4.5 | 표준화 되돌리기와 검증 절차를 명시 |

---

*이 보고서는 `results/` 의 원본 출력 파일과 `results/observations.md` 에 근거하여 작성되었으며, 모델이 내지 않은 수치를 추정해 적지 않았다. 없는 값은 `미산출` 또는 `적용 불가` 로 표기했다. 온도가 켈빈으로 주어진 경우 보고서 본문에는 섭씨로 환산하고 괄호에 원본값을 남겼다. 모든 수치는 대응하는 원본 값이 `results/` 에 있다.*
