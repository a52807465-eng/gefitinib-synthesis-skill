# 게피티닙 합성 경로·조건·산출율 예측 보고서

## 1. 서론 — 타깃 물질 선정 이유

리도카인도 같은 설정으로 검토했다. `CCN(CC)CC(=O)Nc1c(C)cccc1C` 에 대해 탐색했고 `is_solved: true`, 경로 6개(모두 1단계), 탐색 시간은 4.89초였다. 리도카인의 1단계는 아마이드 형성이며 아릴 할라이드가 관여하지 않는다. 적용 범위 판정기(`scripts/applicability.py`)는 이 반응을 `applicable_as_yield_prediction: false` 로 판정했다. 수율 모델은 이 반응에 대해서도 숫자를 출력하지만 그 값은 수율이 아니다. 학습 반응군 밖의 입력에 대해 모델이 거부하지 않고 값을 내놓는다는 점이 사용자가 주의해야 할 지점이다(근거: `results/observations.md` §4).

게피티닙(Gefitinib, C22H24ClFN4O3, MW 446.9)을 타깃 물질로 선정했다(근거: `results/observations.md` §1). 선정 기준은 두 가지였다. 첫째, 2~3단계로 끝나 20쪽 보고서 분량에 적합해야 한다. 둘째, 수율 모델의 학습 반응군인 아릴 할라이드 + 아민의 C–N 결합 형성이 최소 한 단계 포함되어야 한다. 이 조건을 만족하지 못하면 수율 예측 결과를 하나도 보고할 수 없기 때문이다.

비교 대상으로 리도카인도 함께 검토했다(§7.3 참조).

입력 확인 결과는 아래와 같다.

| 항목 | 값 |
|---|---|
| 화합물명 | 게피티닙 |
| SMILES | COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1 |
| 분자식 | C22H24ClFN4O3 |
| 분자량 | 446.9 |

(타깃 SMILES는 `results/route_reactions.json` 의 `target.smiles` 와 일치한다.)

타깃 물질 구조는 아래와 같다(출처: `assets/target.png`, 렌더링 스크립트 `scripts/07_render_structures.py`).

![타깃 물질: 게피티닙](assets/target.png)

**그림 1.** 타깃 물질 게피티닙 · `COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1`

## 2. 방법 — 사용한 모델·버전·실행 환경

### 2.1 모델의 역할 구분

이 보고서는 네 종류의 모델로 구성되며 각 모델은 아래 질문에 답한다. 두 LLM을 구별해 적는다(근거: SKILL.md §0 및 §2.1).

| 단계 | 질문 | 모델 |
|---|---|---|
| 1 | 무엇으로부터 만드는가 | AiZynthFinder (템플릿·MCTS 기반) |
| 2 | 어떻게 일으키는가 | ASKCOS context_recommender, Parrot |
| 3 | 얼마나 얻는가 | Yield-BERT (rxn_yields), DRFP + 회귀 |
| 4 | 실제로 일어나는가 | EPI Suite 웹 조회·RDKit 접근성 계산 수행함. MOPAC·Discovery Studio Visualizer는 수행하지 않음 |

화학 경로 추론 LLM인 SynthEx는 이 과제에서 실행하지 못했다. 공개 저장소
(https://github.com/schwallergroup/synthex) 를 받아 `uv sync --python 3.11 --frozen`
으로 설치하고 오프라인 데모(nature-demo, CCCC)까지 실행했으나, 이 데모는 저장된 LLM
응답을 재생한 것(simulated LLM responses replayed: 5)이며 실제 API 호출이 아니다.
실제 타깃 계획은 자격증명 미보유로 실행하지 못했다. 공개 저장소는 Gemini 전용이며
`GEMINI_API_KEY` 를 요구하고 기본 모델은 `gemini-3.1-pro-preview` 이다. 소스에
`base_url` 이나 OpenAI 호환 엔드포인트 설정이 없어 Solar Pro 4 로 연결할 수 없다.
(근거: `results/observations.md` §6).

### 2.2 실행 환경

실행 환경은 Apple Silicon(M3) macOS, Python 3.12, conda 환경 `aizynth-env` 이다(근거: `results/observations.md` §5 마지막 행).

ASKCOS, Parrot, Yield-BERT 세 모델은 Apple Silicon 맥에서 직접 설치할 수 없어 linux/amd64 컨테이너 안에서 실행했다(근거: SKILL.md §0.1, `results/observations.md` §5 표 #5, #6, #9). ASKCOS는 TensorFlow 2.7.4가 리눅스 ARM용 배포 파일을 제공하지 않아 `--platform linux/amd64`로 빌드해야 하며, Rosetta 번역 계층은 AVX 명령어를 제공하지 않아 Docker Desktop 설정에서 Rosetta를 끄고 QEMU 번역으로 전환해야 기동이 완료된다. Parrot은 `envs_cpu.yaml` 이 리눅스 전용 패키지를 빌드 문자열까지 고정하고 Python 3.7이 osx-arm64 빌드가 없어 conda 환경 생성이 불가능하다. Yield-BERT는 `rdkit=2020.03.3.0` 과 `Python 3.6` 조합 모두 osx-arm64 배포 파일이 없어 macOS 직접 설치 경로가 없다. 상세는 `results/observations.md` §5를 참조한다.

컨테이너는 삭제하지 않고 재사용했다. 필요할 때 `docker start <이름>` 으로 다시 켰다(근거: SKILL.md §0.1). 각 모델이 어느 컨테이너의 어느 conda 환경에서 도는지는 아래 표와 같고, 실제 실행 명령은 SKILL.md 2-2절을 참조한다.

| 모델 | 컨테이너 | conda 환경 |
|---|---|---|
| AiZynthFinder | 호스트 직접 실행 | aizynth-env (Python 3.12) |
| ASKCOS | askcos2_core 컨테이너 (`registry.gitlab.com/mlpds_mit/askcosv2/askcos2_core/context_recommender:1.0-cpu`) | 서버 내장 |
| Parrot | `parrot-amd64` (continuumio/miniconda3, --platform linux/amd64) | `parrot` |
| Yield-BERT | `rxnyields-amd64` (continuumio/miniconda3, --platform linux/amd64) | `yields` |

ASKCOS의 경우 요청 전에 `/health` 엔드포인트로 응답 확인을 수행했다. 컨테이너 기동 후 첫 요청은 모델 적재 때문에 약 62초가 걸렸고, 이후 n=3 요청은 약 6.4초, n=10 요청은 약 20.4초가 걸렸다(근거: SKILL.md §4.3, `results/manifest.json` 의 `stages[].request_seconds_per_step` 및 `results/observations.md` §11).

### 2.3 입력 기록

두 단계의 반응 SMILES를 입력으로 사용했다.

```
1: ClCCCN1CCOCC1.COc1cc2c(Cl)ncnc2cc1O>>COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1
2: Nc1ccc(F)c(Cl)c1.COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1>>COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1
```

(근거: `results/route_reactions.json` 의 `steps[].reaction_smiles` 및 `results/manifest.json` 의 `stages[].input_smiles`)

---

## 3. 합성 경로

### 3.1 경로 탐색 결과

AiZynthFinder가 게피티닙에 대해 **13개 경로**를 찾았고 `is_solved: true`였다. 탐색 시간은 5.54초였다. 이 중 2단계 경로가 4개(경로 0~3)였다. 사용한 재고는 공개 ZINC 재고(`zinc_stock_17_04_20.hdf5`)이며 수록 화합물은 17,422,831개였다(근거: `results/observations.md` §2, `results/routes.json.gz`).

### 3.2 선택한 경로: 경로 1

선택한 경로는 경로 1이며 2단계로 구성된다.

```
1단계: 4-(3-클로로프로필)모르폴린 + 퀴나졸린-6-올 → 퀴나졸린-6-일 에터 중간체
       Williamson 에터 합성 (페놀의 O-알킬화)

2단계: 3-클로로-4-플루오로아닐린 + 퀴나졸린-6-일 에터 중간체 → 게피티닙
       퀴나졸린 C4 위치의 아릴 아민화
```

선택한 이유는 두 가지다. 첫째, 1단계가 알킬 염화물과 페놀의 O-알킬화로 조건이 단순하고 조건 모델의 추천을 검증하기 쉽다. 둘째, 2단계가 수율 모델의 적용 범위에 들어간다(아릴 할라이드 + N–H 아민의 C–N 결합 형성)(근거: `results/observations.md` §2).

### 3.3 단계별 반응식

#### 단계 1 — Williamson 에터 합성 (페놀의 O-알킬화)

```
ClCCCN1CCOCC1 + COc1cc2c(Cl)ncnc2cc1O >> COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1
```

- 반응물 1: 4-(3-클로로프로필)모르폴린 (ClCCCN1CCOCC1)
- 반응물 2: 퀴나졸린-6-올 (COc1cc2c(Cl)ncnc2cc1O)
- 생성물: 퀴나졸린-6-일 3-모르폴리노프로필 에터 중간체
- 반응 유형: 페놀의 O-알킬화. 염기(예: 탄산칼륨) 존재 하에 페놀은 탈양성자화되고 알킬 염화물을 친핵성 치환한다.

![1단계 반응물1: 4-(3-클로로프로필)모르폴린](assets/step1_reactant1.png)

**그림 2-1.** 1단계 반응물1 · 4-(3-클로로프로필)모르폴린 · `ClCCCN1CCOCC1`
![1단계 반응물2: 퀴나졸린-6-올](assets/step1_reactant2.png)

**그림 2-2.** 1단계 반응물2 · 퀴나졸린-6-올 · `COc1cc2c(Cl)ncnc2cc1O`
![1단계 생성물: 퀴나졸린-6-일 에터 중간체](assets/step1_product.png)

**그림 2-3.** 1단계 생성물 · 퀴나졸린-6-일 3-모르폴리노프로필 에터 중간체 · `COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1`
![1단계 전체 반응식](assets/step1_reaction.png)

**그림 2.** 1단계 · Williamson 에터 합성 (페놀의 O-알킬화)
반응 SMILES: `ClCCCN1CCOCC1.COc1cc2c(Cl)ncnc2cc1O>>COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1`

## 4.3 두 모델(ASKCOS vs Parrot) 공통 성분

#### 단계 2 — 퀴나졸린 C4 위치의 아릴 아민화

```
Nc1ccc(F)c(Cl)c1 + COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1 >> COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1
```

- 반응물 1: 3-클로로-4-플루오로아닐린 (Nc1ccc(F)c(Cl)c1)
- 반응물 2: 단계 1의 중간체
- 생성물: 게피티닙
- 반응 유형: 퀴나졸린 C4 위치의 친핵성 방향족 치환. 퀴나졸린 고리 질소의 전자 끌기로 C4 염소가 활성화되고 아민이 치환한다.

![2단계 반응물1: 3-클로로-4-플루오로아닐린](assets/step2_reactant1.png)

**그림 3-1.** 2단계 반응물1 · 3-클로로-4-플루오로아닐린 · `Nc1ccc(F)c(Cl)c1`
![2단계 반응물2: 단계 1의 중간체](assets/step2_reactant2.png)

**그림 3-2.** 2단계 반응물2 · 퀴나졸린-6-일 에터 중간체 · `COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1`
![2단계 생성물: 게피티닙](assets/step2_product.png)

**그림 3-3.** 2단계 생성물 · 게피티닙 · `COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1`
![2단계 전체 반응식](assets/step2_reaction.png)

**그림 3.** 2단계 · 퀴나졸린 C4 위치의 아릴 아민화
반응 SMILES: `Nc1ccc(F)c(Cl)c1.COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1>>COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1`

### 3.4 선택하지 않은 경로와 이유

- **경로 0**: 1단계가 알코올 + 페놀이라 Mitsunobu 반응(DIAD·PPh3)이 된다. 조건이 복잡해 조건 모델의 추천을 검증하기 어렵다(근거: `results/observations.md` §2).
- **경로 2**: 순서를 뒤집어 아릴 아민을 먼저 만든다. 2단계가 아릴 플루오린을 알코올로 치환하는 SNAr이라 강염기가 필요하고 덜 표준적이다(근거: `results/observations.md` §2).
- **경로 3**: 1단계에서 퀴나졸린-4(3H)-온을 아릴 할라이드 대신 사용한다. 아민이 카보닐 산소를 직접 치환해 아릴 아민을 만드는 반응은 한 단계로 일어나지 않으며, 실제 공정에서는 POCl3 등으로 염소화해 4-클로로퀴나졸린으로 활성화하는 단계가 먼저 필요하다. 모델이 이 활성화 단계를 생략했다. 탐색 점수만으로 경로를 고르면 실험에서 진행되지 않는 경로를 택하게 된다는 구체적 사례다(근거: `results/observations.md` §3).

---

## 4. 반응 조건

### 4.1 ASKCOS context_recommender — 결과

**요청 형식**: ASKCOS context_recommender는 `POST http://localhost:9901/api/v2/condition/FP` 로 요청하며, 본문은 `{"smiles": "<반응 SMILES 문자열>", "reagents": [], "n_conditions": 10}` 형식이다. `smiles` 필드는 문자열이며 리스트가 아니다. `model_type`은 `FP` 또는 `GRAPH`(대문자)이다. 이 요청 형식은 서버 실행으로 확인되었다. 다른 경로는 `/health`, `/api/v1/condition`, `/api/v1/condition_uncleaned`, `/api/v1/condition_cleaned`, `/api/v2/predict/{model_type}` 이다(근거: SKILL.md §4.3, `results/observations.md` §11, `results/askcos_raw.json` 의 request.body).

이전 SKILL.md 4.3절은 smiles 를 리스트로 적고 있었으나, 실제 API 명세와 서버 응답은 모두 문자열이다. 서버 기동 후 실제 요청으로 확인 완료. 이로써 4.3절의 미확인 사항이 해결되었다(근거: `results/observations.md` §11).

**실행 절차**(근거: SKILL.md §4.3):

1. 컨테이너 기동
2. `/health` 로 응답 확인
3. 요청 전송

첫 요청은 모델 적재 때문에 약 62초, 이후 n=3 약 6.4초, n=10 약 20.4초가 걸린다(근거: `results/manifest.json` 및 `results/observations.md` §11).

#### 1단계 Williamson 에터 합성 — 상위 3개 후보 (n_conditions=3)

| 순위 | temperature | agents (role 없는 성분만) |
|---|---|---|
| 1 | 97.52 °C (370.67 K) | DMF (CN(C)C=O), 탄산칼륨 계열 (O=C(O[K])O[K]) |
| 2 | 88.73 °C (361.88 K) | DMF (CN(C)C=O), 탄산칼륨 계열 (O=C(O[K])O[K]), 이염화탄소 (ClCCl) |
| 3 | 98.68 °C (371.83 K) | DMF (CN(C)C=O), 물 (O), 탄산칼륨 계열 (O=C(O[K])O[K]) |

(근거: `results/askcos_raw.json` step 1, 각 후보 배열)

**해석 주의**:

- `temperature` 는 켈빈이다. 위 표의 괄호 안은 원본값이다. 반응 시간 필드는 ASKCOS 응답에 없으므로 보고서에 적지 않는다(SKILL.md §4.3).
- `amt` 에 물리 단위가 없으므로 당량으로 읽지 않는다. 1단계 후보 3의 물 amt 는 1088.39로 매우 크며, 이는 성분 충돌이 아니라 가수분해 경쟁 가능성이라는 반응 선택성 문제로 분류한다(근거: `results/observations.md` §11, SKILL.md §4.3).

#### 2단계 퀴나졸린 C4 아릴 아민화 — 상위 3개 후보 (n_conditions=3)

| 순위 | temperature | agents (role 없는 성분만) |
|---|---|---|
| 1 | 37.98 °C (311.13 K) | 염소화물/염산 계열 (Cl), 이소프로판올 (CC(C)O) |
| 2 | 38.67 °C (311.82 K) | 이소프로판올 (CC(C)O) |
| 3 | 41.49 °C (314.64 K) | 염소화물/염산 계열 (Cl), 1,3-디옥솔란 (C1COCCO1), 이소프로판올 (CC(C)O) |

(근거: `results/askcos_raw.json` step 2, 각 후보 배열)

**해석 주의**:

- 응답에서 `Cl` 은 염화수소(HCl)로 해석한다. 염소 기체(Cl2)는 `ClCl` 로 표기되므로 이와 구분한다(근거: `results/observations.md` §11).
- `score` 는 reagent 점수의 곱이며 수율이 아니다(SKILL.md §4.3).

#### n_conditions 값에 따른 결과 집합 변화 (주의)

ASKCOS context_recommender의 `n_conditions` 매개변수에 따라 반환되는 후보 집합이 달라지는 것이 확인되었다. 예제 반응 `CCBr.O>>CCO` 에서는 n=3 결과가 n=10 목록의 3·4·5위였고 1·2위가 빠져 있었다. 반면 게피티닙 경로에서는 n=3 결과가 n=10의 1·2·3위와 일치했다(근거: `results/observations.md` §11 마지막 문단 및 `results/askcos_compare_n3_n10.json`).

따라서 n=10으로 요청하고 상위 3개를 보고하되, 몇 위인지 함께 적는 것이 안전하다. 본 과제에서는 n=3 결과(`results/askcos_raw.json`)와 n=10 요청(`results/askcos_raw_n10.json`)을 모두 실행했고 두 결과 파일을 보존했다(근거: `results/manifest.json` generated_files).

### 4.2 Parrot — 결과

Parrot은 USPTO 설정으로 `configs/config_inference_use_uspto.yaml` 를 사용했다. `--gpu -1` 로 CPU 전용 추론을 수행했다(근거: `results/manifest.json` stage `07_parrot`).

#### 1단계 Williamson 에터 합성 — 상위 3개 후보

| 순위 | solvent1 | reagent1 | catalyst1 | scores |
|---|---|---|---|---|
| top-1 | CN(C)C=O (DMF) | O=C([O-])[O-].[K+].[K+] (탄산칼륨 계열) | — | -0.4766 |
| top-2 | CN(C)C=O (DMF) | Cl | — | -2.7457 |
| top-3 | CN(C)C=O (DMF) | ClCCl (이염화탄소) | — | -3.3797 |

(근거: `results/parrot_raw.csv` 첫 번째 반응의 top-1~3 행)

**해석 주의**:

- 공개 USPTO 설정에는 온도 칸이 없다. 온도는 ASKCOS에서만 가져오며 실행 시 `use_temperature: false` 가 출력된다(근거: `results/manifest.json` stage `07_parrot`, SKILL.md §4.4).
- `scores` 는 빔 서치 순위 점수(음수)이며 클수록 높다. Parrot CSV의 `rxn_smiles` 칸은 각 반응 첫 행에만 채워져 있고 top-2 이후는 비어 있으므로 위 행 값으로 채워 단계를 구분해야 한다. ASKCOS의 score와 Parrot의 scores는 정의가 달라 비교하지 않는다. 상세는 SKILL.md §4.4를 참조한다.

#### 2단계 퀴나졸린 C4 아릴 아민화 — 상위 3개 후보

| 순위 | solvent1 | reagent1 | catalyst1 | scores |
|---|---|---|---|---|
| top-1 | CC(C)O (이소프로판올) | — | — | -1.6876 |
| top-2 | CC(C)O (이소프로판올) | Cl | — | -1.7623 |
| top-3 | CC#N (아세토니트릴) | — | — | -2.7989 |

(근거: `results/parrot_raw.csv` 두 번째 반응의 top-1~3 행)

### 4.3 두 모델(ASKCOS vs Parrot) 공통 성분

ASKCOS context_recommender의 `n_conditions` 매개변수에 따라 반환되는 후보 집합이 달라지는 것이 확인되었다. n_conditions=3으로 요청했을 때와 n_conditions=10으로 요청했을 때 후보 순서와 구성이 같지 않다. 게피티닙 경로 2단계에 대해 두 요청을 실행해 비교했다. n=3 결과 3개(후보 1·2·3)는 n=10 목록의 1·2·3위와 정확히 일치했다. n=10 목록의 4~10위 후보는 n=3 요청에서는 반환되지 않았다. 즉 이 경로에서는 n=3이 상위 3개를 단순히 잘라낸 것과 같았으나, 이것이 일반적이라고 단정하지 않는다. 예제 반응 `CCBr.O>>CCO`에서 n=3으로 요청했을 때 돌아온 3개는 n=10 목록의 3·4·5위였고, 1·2위는 빠져 있었다. 이 예에서는 단순 상위 절단이 아님을 직접 확인했다. 따라서 n=3 결과만으로 "1순위 조건"을 확정하는 것은 위험하며, 필요하면 더 큰 n_conditions 값으로 재확인해야 한다. 본 과제에서는 n=3과 n=10을 모두 실행했고, 두 결과 파일을 모두 보존한다(근거: results/askcos_raw.json (n=3), results/askcos_raw_n10.json (n=10), 비교 표 results/askcos_compare_n3_n10.json).

**1단계**: ASKCOS 1순위 DMF(CN(C)C=O) + 탄산칼륨 계열(O=C(O[K])O[K]), Parrot 1순위 solvent1 DMF(CN(C)C=O) + reagent1 탄산칼륨 계열(O=C([O-])[O-].[K+].[K+]) → **두 모델 공통. DMF + K2CO3**.
**2단계**: ASKCOS 1순위 이소프로판올(CC(C)O) + Cl(HCl), Parrot top-1 solvent1 이소프로판올(CC(C)O), top-2 reagent1 Cl(HCl) → **두 모델 공통. 아이소프로판올 + HCl**.

(근거: `results/askcos_raw.json` step 1·2 후보 1, `results/parrot_raw.csv` 첫 번째·두 번째 반응의 top-1·top-2, `results/observations.md` §11 "두 모델(ASKCOS vs Parrot) 공통 성분")

### 4.4 조건 후보의 화학적 검토

§6의 검토 기준에 따라 각 후보를 확인했다.

**1단계 (Williamson 에터 합성)**:

- 구조 변화와 맞는가: DMF는 극성 비양성자 용매로 Williamson 에터 합성에 적합하다. 탄산칼륨은 페놀의 탈양성자화에 적합한 염기다. 적합하다.
- 성분끼리 반응하지 않는가: DMF, 탄산칼륨, 물 사이에 수소화물-물 충돌이나 강염기-산성 양성자 용매 충돌은 발생하지 않는다. 후보 3의 물 과량은 선택성 문제(가수분해 경쟁)로 분류한다.
- 두 모델이 함께 추천했는가: DMF와 탄산칼륨 계열이 양 모델에서 공통으로 추천되었다. 신뢰도가 높다.

**2단계 (퀴나졸린 C4 아릴 아민화)**:

- 구조 변화와 맞는가: 이소프로판올은 용매로 적합하다. Cl(HCl)은 C4 염소 이탈을 촉진할 수 있다. 적합하다.
- 성분끼리 반응하지 않는가: 이소프로판올과 HCl 사이에 큰 문제는 없다.
- 두 모델이 함께 추천했는가: 이소프로판올과 Cl(HCl)이 양 모델에서 공통으로 추천되었다.

충돌이 발견된 후보는 없었다. 다만 1단계 ASKCOS 후보 3의 물 과량은 선택성 이슈로 기록해 둔다(근거: `results/observations.md` §11).

---

## 5. 산출율 — 적용 범위 판정과 결과

### 5.1 적용 범위 판정

§5의 판정 기준에 따라 각 단계를 평가했다(근거: `results/observations.md` §10 및 `results/yieldbert_route_results.json` 의 `applicable_as_yield_prediction` 필드).

```
반응물에 아릴 할라이드(방향족 탄소–Cl/Br/I)가 있는가?
반응물에 N–H 아민이 있는가?
생성물에 새로 생긴 방향족 C–N 결합이 있는가?
   → 모두 참  : applicable_as_yield_prediction = true
   → 하나라도 거짓 : applicable_as_yield_prediction = false
```

| 단계 | 반응 | 아릴 할라이드 | N–H 아민 | 새 방향족 C–N 결합 | 판정 |
|---|---|---|---|---|---|
| 1 | Williamson 에터 합성 | 있음 (퀴나졸린 C4-Cl) | 없음 (N–H 아민 없음) | 없음 (새 방향족 C–N 결합 없음) | **적용 불가 (학습 반응군 밖)** |
| 2 | 퀴나졸린 C4 아릴 아민화 | 있음 (Ar-Cl) | 있음 (아닐린 N–H) | 있음 (퀴나졸린 C4–N) | **적용 가능** |

### 5.2 Yield-BERT (rxn_yields) 결과

**실행 정보**: `linux/amd64` 컨테이너(`rxnyields-amd64`)의 conda 환경 `yields` 에서 `scripts/yieldbert_infer.py` 로 실행했다. 설치 상세는 §2.2와 §7.6을 참조한다.

- 체크포인트: `trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10`
- 학습 자료: `Dreher_and_Doyle_input_data.xlsx` 시트 `FullCV_01` 의 1~2767행(무작위 분할이 아니다)

**라벨 표준화 주의**:

학습 시 수율을 `(수율 - 평균) / 표준편차` 로 표준화했다. 따라서 모델 출력은 퍼센트가 아니며, `퍼센트 = 출력 × 표준편차 + 평균` 으로 되돌려야 한다. 평균과 표준편차는 저장돼 있지 않으므로 학습 분할을 재현해 계산했다. 분할은 `Dreher_and_Doyle_input_data.xlsx` 의 시트 `FullCV_01` 에서 앞에서부터 2767행(`iloc[:2768-1]`)이다. 재현한 값은 평균 32.7096%, 표준편차 27.1625% 이다. 되돌리지 않고 출력을 그대로 퍼센트로 읽으면 보고서 수치가 전부 틀린다(근거: SKILL.md §4.5, `results/yieldbert_route_results.json` 및 `results/observations.md` §10).

**검증 결과**: 학습에 쓰지 않은 반응 200건으로 예측한 뒤 되돌린 값과 실제 수율의 R²를 계산했다. R²는 0.9361로 0.9 이상이므로 되돌리기가 맞다고 본다(근거: SKILL.md §4.5, `results/yieldbert_route_results.json` verification 및 `results/observations.md` §10).

#### 1단계 Williamson 에터 합성

| 항목 | 값 |
|---|---|
| raw_model_output_standardized | -0.1832 |
| raw_model_output_percent (되돌린 값) | 27.73% |
| applicable_as_yield_prediction | false |
| input_includes_conditions | false |

**→ 수율로 쓰지 않는다.** 적용 범위 밖이므로 이 값은 그대로 보존한다. 한계점 분석의 근거 자료다(SKILL.md §5, `results/yieldbert_route_results.json`).

#### 2단계 퀴나졸린 C4 아릴 아민화

| 항목 | 값 |
|---|---|
| raw_model_output_standardized | -0.5640 |
| raw_model_output_percent (되돌린 값) | 17.39% |
| applicable_as_yield_prediction | true |
| input_includes_conditions | false |

**→ 수율로 제시할 수 있다.** 다만 아래 §5.5의 메커니즘 차이 주의를 함께 적는다.

#### 조건 대입 시 추가 예측 (DRFP)

학습 자료의 조건 조합(용매·염기)을 대입한 결과는 아래에 적었다. 1단계는 32.82~44.00%, 2단계는 31.71~42.10% 범위다(근거: `results/drfp_route_results.json`).

### 5.3 DRFP + 회귀 결과

**실행 정보**(근거: `results/drfp_route_results.json`): `pip install drfp scikit-learn` 로 호스트에서 직접 실행했다. 반응을 2048비트 DRFP 지문으로 바꾸고 RandomForestRegressor(n_estimators=1000, random_state=42) 가 수율을 예측한다. DRFP는 지문 생성기일 뿐이고 수율은 회귀 모델이 내며, 학습 자료는 AZ 전자실험노트 자료(split 0, `az-2048-3-true.pkl.gz`)로 수율 범위 0.0~102.97%, 평균 40.58%이다.

**모델 성적**: R² 0.2311, MAE 20.82 퍼센트포인트. 예측 결과는 §5.4의 요약표와 §5.2의 조건 대입 결과에 정리했다(근거: `results/drfp_route_results.json`).

### 5.4 수율 모델 결과 요약

| 단계 | 반응 유형 | Yield-BERT 되돌림 | Yield-BERT 적용 범위 | DRFP 예측 | DRFP 적용 범위 |
|---|---|---|---|---|---|
| 1 | Williamson 에터 합성 | 27.73% | 적용 불가 | 38.75% | 적용 불가 |
| 2 | 퀴나졸린 C4 아릴 아민화 | 17.39% | 적용 가능 | 37.51% | 적용 가능 |

(근거: `results/yieldbert_route_results.json`, `results/drfp_route_results.json`)

1단계에 대해 Yield-BERT와 DRFP 모두 숫자를 출력했지만 적용 범위 밖이므로 수율로 쓰지 않는다. 두 모델의 원시 출력은 각각 `results/yieldbert_route_results.json` 과 `results/drfp_route_results.json` 에 보존되어 있다.

### 5.5 두 수율 모델의 비교와 주의

#### 수치 비교

2단계에 대해 DRFP 37.51%, Yield-BERT 17.39%로 20 퍼센트포인트 넘게 차이가 난다. 두 모델의 학습 자료가 다르다. Yield-BERT는 Dreher–Doyle 고속 실험 자료(Dreher_and_Doyle_input_data.xlsx 시트 FullCV_01, 1~2767행)로 학습했고, DRFP 회귀는 AZ 전자실험노트 자료(az-2048-3-true.pkl.gz, split 0)로 학습했다. 둘 다 아릴 할라이드와 아민의 C–N 커플링 계열이지만 자료가 다르다(근거: `results/observations.md` §8 첫째 문단, `results/yieldbert_route_results.json` training_set, `results/drfp_route_results.json` training_data).

각 모델의 예측값이 자기 학습 자료 평균 근처에 있다. Yield-BERT 예측 27.73%·17.39%는 학습 평균 32.71%에 가깝다. 학습 반응군 밖 입력에서 평균 쪽 값을 내는 경향으로 읽을 수 있으나, 관찰한 반응이 2건뿐이므로 단정하지 않는다. DRFP 예측 38.75%·37.51%도 학습 평균 40.58% 근처이나, DRFP의 표준편차는 보고서에 없다(근거: `results/observations.md` §8 둘째 문단, `results/yieldbert_route_results.json` train_label_mean_percent·train_label_std_percent, `results/drfp_route_results.json` training_data.yield_range_observed.mean).

#### 2단계의 메커니즘과 학습 반응군의 차이

적용 범위 판정기는 구조 기준 세 가지(반응물의 아릴 할라이드, 반응물의 N–H 아민, 생성물의 새 방향족 C–N 결합)로 2단계를 적용 가능으로 판정했다. 그러나 수율 모델의 학습 자료인 Buchwald–Hartwig 반응은 팔라듐 촉매로 C–N 결합을 형성하는 반응이고, 게피티닙 2단계의 퀴나졸린 C4 아민화는 고리 질소의 전자 끌기로 염소가 이탈하는 친핵성 방향족 치환이다. 구조 조건은 일치하지만 메커니즘은 다르다. 따라서 2단계 예측값을 수율로 제시할 때 이 차이를 함께 적는다. 판정기는 구조 기준을 그대로 유지하며, 이 차이는 한계점으로 기록한다(근거: `results/observations.md` §8 셋째 문단).

#### 기본 예측의 입력 형태 한계

학습 자료의 반응 SMILES는 `reactant_smiles . solvent_smiles . base_smiles >> product_smiles` 형식이며, reactant_smiles 칸에 리간드가 포함되어 있다. 즉 학습 입력에는 리간드·용매·염기가 항상 들어 있었다. 반면 기본 예측은 조건 성분 없이 반응물만 넣어 실행했고 조건의 영향은 따로 대입해 확인했다. 결과 파일의 `input_includes_conditions` 필드가 false인 이유이며, 민감도 분석은 이 차이를 보이기 위해 학습 자료의 조건 조합을 대입한 것이다(근거: `results/observations.md` §8 넷째 문단).

이 한계는 Yield-BERT와 DRFP 모두에 해당한다. 조건을 포함한 예측과 포함하지 않은 예측의 차이는 §5.2의 조건 대입 결과에서 확인할 수 있다.

---

## 6. 종합 — 합성 실험에 대한 결론

가산점 분석 결론은 두 가지다. 두 단계 모두 추천 온도에서 반응물이 고체라 용매가 필요하고 조건 모델이 그 용매를 실제로 추천했다. 2단계 반응 온도 37.98 °C는 3-클로로-4-플루오로아닐린 녹는점 45.50 °C 바로 아래여서 실험 설계에서 주의가 필요하다. 수율 예측값은 수율로 읽지 않으며 한계점 분석의 근거로만 보존한다.

게피티닙 합성은 AiZynthFinder가 제안한 2단계 경로(경로 1)로 접근한다. 1단계 Williamson 에터 합성은 조건이 단순하고 DMF/탄산칼륨 계열이 ASKCOS와 Parrot 양 모델에서 공통으로 추천되어 실험적 실현가능성이 높다. 반응 온도는 ASKCOS 1순위 기준 97.52 °C(370.67 K)이며(`askcos_raw.json`, 후보 1), Parrot top-1도 DMF + 탄산칼륨 계열을 추천했다(`parrot_raw.csv`). 다만 이 단계는 적용 범위 밖이므로 수율 모델 예측값(27.73%·38.75%)은 수율로 쓰지 않는다. 2단계 퀴나졸린 C4 아릴 아민화는 수율 모델 적용 범위에 들어가며, ASKCOS 1순위 조건은 37.98 °C(311.13 K)에서 이소프로판올 + HCl이고(`askcos_raw.json`, 후보 1) Parrot도 이소프로판올과 HCl을 공통으로 추천했다(`parrot_raw.csv`, top-1·top-2). Yield-BERT 되돌림 예측 수율은 17.39%이나(`yieldbert_route_results.json`, 2단계) 이 반응은 Buchwald–Hartwig가 아니라 친핵성 방향족 치환이며 DRFP 예측은 37.51%로 Yield-BERT와 20%p 이상 차이가 나므로, 구조 조건은 맞지만 메커니즘 차이로 예측값을 그대로 신뢰하기는 어렵다. 두 모델 모두 각자의 학습 자료 평균 근처 값을 내고 있다(`drfp_route_results.json`, 2단계). 모델이 제공하지 않는 정보(반응 시간, `amt` 의 물리 단위, 후처리 방법)는 실험 설계에서 별도로 확보해야 한다(§7.4).

---

## 7. AI 모델의 성능 및 한계점

### 7.1 적용 범위 밖이라 수율로 쓰지 못한 단계 (§5)

1단계 Williamson 에터 합성은 아릴 할라이드는 있으나 N–H 아민이 없고 새 방향족 C–N 결합도 형성하지 않아 세 조건을 모두 만족하지 못한다. 따라서 `applicable_as_yield_prediction: false` 이며, 모델 출력 27.73%(Yield-BERT, `yieldbert_route_results.json`), 38.75%(DRFP, `drfp_route_results.json`)를 수율로 쓰지 않는다. 원시 출력은 각 결과 파일에 그대로 보존되어 있다.

이 단계가 적용 범위 밖이라는 점은 어떤 모델도 알려주지 않으므로 사용자가 §5의 판정 기준을 직접 적용해야 한다. 사용자는 1단계 수율을 별도의 문헌값 또는 실전 데이터로 확보해야 한다.

### 7.2 성분끼리 반응해 쓰지 못한 조건 후보 (§6)

이번 실행에서는 성분 간 충돌이 발견된 후보가 없었다. 다만 1단계 ASKCOS 후보 3의 물 amt 1088.39는 성분 충돌이 아니라 반응 선택성 문제(가수분해 경쟁)로 분류했다. 알킬 염화물을 쓰는 Williamson 에터 합성에서 물이 과량이면 가수분해 경쟁 반응이 가능하다(근거: `results/observations.md` §11 "1단계 후보 3의 물 과량 관찰").

### 7.3 실행하지 못한 모델과 그 이유 — 설정 오류와 탐색 실패를 구별해 적는다

SynthEx 는 설치 및 오프라인 데모 실행까지 성공했으나 실제 타깃 계획은 자격증명 미보유로 실행하지 못했다. 공개 저장소는 Gemini 전용이며 `GEMINI_API_KEY` 를 요구하고 기본 모델은 `gemini-3.1-pro-preview` 이다. 소스에 `base_url` 이나 OpenAI 호환 엔드포인트 설정이 없어 Solar Pro 4 로 연결할 수 없다. 오프라인 데모는 저장 응답 재생(simulated LLM responses replayed: 5)으로 성공했지만 실제 API 호출이 아니다. 구분: 이는 탐색 실패(모델이 경로를 못 찾은 것)가 아니라 설정 오류(자격증명·엔드포인트 설정 부재)다. 자세한 내용은 §2.1을 참조한다(근거: `results/observations.md` §6).

### 7.4 모델이 주지 않는 정보

- **반응 시간**: ASKCOS 응답에 반응 시간 필드가 없다. 보고서에 반응 시간을 적지 않는다(SKILL.md §4.3).
- **`amt` 의 물리 단위**: ASKCOS `amt` 에는 물리 단위가 없다. 당량으로 단정하지 않는다(SKILL.md §4.3).
- **후처리 방법**: 어떤 모델도 후처리(work-up) 절차를 제공하지 않는다.

이 정보들은 실험 설계에서 별도로 확보해야 한다.

접근성 계산(RDKit ETKDGv3 + MMFF94, `results/accessibility.json`)은 입체적 가림만 측정하고 전자적 요인을 보지 못한다. 2단계에서 퀴나졸린 C4와 C2의 접근성 수치가 동일하게 0.00개, 3.75 Å으로 나온 것은 같은 평면 고리 위 탄소라 기하학적으로 구분되지 않기 때문이며, 실제 C4 선택성은 염소의 이탈기 성질과 고리 질소의 전자 끌림으로 설명된다. 접근성 분석은 입체적 가림만 측정하므로 전자적으로 결정되는 선택성을 설명하지 못한다. ETKDGv3와 MMFF94는 기하 구조만 최적화하며 정전기적 퍼텐셜이나 공명 효과는 계산하지 않기 때문이다. 반응 자리 선택성의 원인을 입체 요인만으로 단정하지 않고 전자적 요인(이탈기 능력, 고리 헤테로원자의 전자 끌림)을 함께 검토한다.

### 7.5 화학적으로 성립하지 않는 추천

AiZynthFinder 경로 3의 1단계는 퀴나졸린-4(3H)-온을 아릴 할라이드 대신 사용했다. 아민이 카보닐 산소를 직접 치환해 아릴 아민을 만드는 반응은 한 단계로 일어나지 않으며, 실제 공정에서는 POCl3 등으로 염소화해 4-클로로퀴나졸린으로 활성화하는 단계가 먼저 필요하다. 모델이 이 활성화 단계를 생략했다. 탐색 점수만으로 경로를 고르면 실험에서 진행되지 않는 경로를 택하게 된다는 구체적 사례다(근거: `results/observations.md` §3).

이 문제는 ASKCOS나 Parrot의 조건 추천이 아니라 경로 탐색 모델의 한계다. 경로 모델은 반응물 구조만 보고 템플릿 매칭을 수행하므로, 중간에 필요한 활성화 단계를 생략할 수 있다. 실험자는 모델이 제안한 경로의 각 단계가 실제로 어떤 전처리를 요구하는지 별도로 확인해야 한다.

### 7.6 설치·재현 과정에서 막힌 지점

공개된 저장소를 설치하는 과정에서 일곱 건이 막혔다. 모두 화학적 문제가 아니라 배포 환경의 노후화 문제다. 원인은 `results/observations.md` §5 표에 적는다.

| # | 증상 | 조치 | 해결 여부 |
|---|---|---|---|
| 1 | `pip install "aizynthfinder[all]"` 실패 | `[all]` 없이 설치 | **해결** |
| 2 | `download_public_data` 가 403으로 중단 | 브라우저로 직접 받아 배치 | **해결** |
| 3 | `aizynthcli` 실행 시 ImportError | `pyarrow==18.1.0` 으로 내림 | **해결** |
| 4 | 모델 파일을 찾지 못함 | 절대 경로로 수정 | **해결** |
| 5 | Parrot의 envs_cpu.yaml 로 conda 환경을 생성할 수 없음 | 미해결 — linux/amd64 컨테이너에서 실행 | **미해결 (컨테이너 우회)** |
| 6 | ASKCOS 서버가 기동을 완료하지 못함 | Rosetta 끄고 QEMU 번역으로 전환, RAM 8→10 GiB. 재기동 후 정상 동작 확인 | **해결** |
| 7 | rxn_yields (rdkit 2020.03.3.0 + Python 3.6) 설치 불가 | linux/amd64 컨테이너에서 README 절차 그대로 설치. 컨테이너명 `rxnyields-amd64`, conda 환경명 `yields` | **미해결 (컨테이너 우회)** |

문제 #5(Parrot)와 #7(Yield-BERT)은 Apple Silicon 사용자라면 동일하게 겪는 문제다(근거: `results/observations.md` §5). #6(ASKCOS Rosetta)은 Rosetta를 끄는 것으로 해결되었으나 이 설정을 끄면 다른 컨테이너의 실행 속도가 느려진다(근거: SKILL.md §0.1).

### 7.7 앞 절에서 다룬 한계

아래 한계는 앞 절에 이미 적혀 있다. ASKCOS 요청 형식은 §4.1, Parrot 해석 주의는 §4.2, n_conditions 변화는 §4.1, 두 수율 모델 불일치와 메커니즘 차이는 §5.5, 입력 형태 한계는 §5.5를 참조한다.

### 7.8 EPI Suite 물질 상태 분석의 데이터 품질 한계와 판정 뒤집힘

EPI Suite 웹(episuite.dev)에서 조회한 다섯 물질 중 실험값이 있는 것은 3-클로로-4-플루오로아닐린 한 건뿐이고 나머지 네 건은 구조 기반 추정값이다(`results/episuite_states.json` 각 화합물 `value_source`). 게피티닙 경로 다섯 물질 중 네 건이 추정값이고 한 물질은 값 선택에 따라 상태 판정이 뒤집힌다. 의약품 중간체는 CAS 데이터베이스에 없는 경우가 많아 EPI Suite도 구조 추정으로 값을 내며, 3-클로로-4-플루오로아닐린의 녹는점은 추정값 35.37 °C, 실험값 45.50 °C 이고 2단계 반응 온도 37.98 °C(`askcos_raw.json` step 2 후보 1)가 그 사이에 있어 추정값 기준이면 액체, 실험값 기준이면 고체가 된다(`results/episuite_states.json` 해당 화합물). 합성 전에 대상 물질의 실제 물성(문헌값 또는 측정값)을 확인해 추정값과 다른지 점검하고, 반응 온도가 두 값 사이에 걸리는 물질은 실제 측정값을 확보해 판정을 확정한다. 본 보고서는 실험값을 우선하여 고체로 판정했다.

---

## 8. (선택) 가산점 분석

### 8.1 EPI Suite — 반응 온도에서의 물질 상태

조회는 EPI Suite 웹(episuite.dev)에서 2026-12-17에 수행했다. 데스크톱 EPI Suite는 윈도우 전용이라 Apple Silicon 맥에서는 설치할 수 없으므로 웹 조회를 사용했다. CAS 번호로 찾히지 않는 물질이 많아 대부분 SMILES로 조회했다(근거: SKILL.md §7.1, `results/observations.md` §12, `results/episuite_states.json`).

실험값이 있으면 그 값을, 없으면 추정값을 썼다(근거: SKILL.md §7.1).

반응 온도는 ASKCOS 1순위 후보의 temperature 를 썼다. 1단계 97.52 °C (370.67 K), 2단계 37.98 °C (311.13 K)(근거: `results/episuite_states.json` `step_temperatures`, `results/askcos_raw.json` 각 step 후보 1의 temperature).

#### 단계별 물질 상태 표

| 물질명 | 녹는점 | 끓는점 | 값의 출처 | 반응 온도에서의 상태 |
|---|---|---|---|---|
| 4-(3-클로로프로필)모르폴린 | 31.44 °C | 241.0 °C | 추정값(구조적) | 1단계 97.52 °C: 액체 (mp 31.44 °C < 97.52 °C < bp 241.0 °C) |
| 4-클로로-7-메톡시퀴나졸린-6-올 | 138.0 °C | 357.0 °C | 추정값(구조적) | 1단계 97.52 °C: 고체 (mp 138.0 °C > 97.52 °C) |
| 4-클로로-7-메톡시-6-(3-모르폴리노프로폭시)퀴나졸린 (중간체) | 191.0 °C | 453.0 °C | 추정값(구조적) | 1단계 97.52 °C: 고체 (mp 191.0 °C > 97.52 °C)<br>2단계 37.98 °C: 고체 (mp 191.0 °C > 37.98 °C) |
| 3-클로로-4-플루오로아닐린 | 45.50 °C (실험값) / 35.37 °C (추정값) | 228.0 °C (실험값) / 231.0 °C (추정값) | 실험값 (녹는점·끓는점 모두) | 2단계 37.98 °C: 고체 (mp 45.50 °C > 37.98 °C, 실험값 기준)<br>※ 추정값(35.37 °C) 기준이면 액체 |
| 게피티닙 | 239.0 °C | 556.0 °C | 추정값(구조적) | 2단계 37.98 °C: 고체 (mp 239.0 °C > 37.98 °C) |

(근거: `results/episuite_states.json` 각 화합물 항목. 온도는 섭씨로 표기하고 괄호에 켈빈 원본값을 남겼다: 1단계 97.52 °C (370.67 K), 2단계 37.98 °C (311.13 K).)

#### 상태 판정 해석

두 단계 모두 추천 온도에서 반응물이 고체 상태다. 끓는점을 넘는 물질은 없다. 1단계는 퀴나졸린-6-올(녹는점 138.0 °C 추정)과 중간체(녹는점 191.0 °C 추정)가 고체이고, 2단계는 중간체(녹는점 191.0 °C 추정)와 3-클로로-4-플루오로아닐린(녹는점 45.50 °C 실험값)이 고체다(근거: `results/episuite_states.json` 각 화합물 `states` 필드).

두 단계 모두 추천 온도에서 반응물이 고체 상태다. 끓는점을 넘는 물질은 없다. 1단계는 퀴나졸린-6-올(녹는점 138.0 °C 추정)과 중간체(녹는점 191.0 °C 추정)가 고체이고, 2단계는 중간체(녹는점 191.0 °C 추정)와 3-클로로-4-플루오로아닐린(녹는점 45.50 °C 실험값)이 고체다. ASKCOS가 1단계에 DMF, 2단계에 이소프로판올을 함께 추천했으므로 조건 후보는 물질 상태 면에서 모순되지 않는다. 고체인 반응물이 있는 단계에서 용매를 함께 추천하는 것은 일반적이며 ASKCOS의 DMF·이소프로판올 추천은 고체 반응물을 녹이는 용매의 역할과 정합한다(근거: `results/episuite_states.json` 각 화합물 `states` 필드).

#### 추정값과 실험값이 판정을 뒤집은 사례

EPI Suite 값은 대부분 구조 기반 추정값이며 측정값이 아니다. 추정값과 실험값이 다르면 판정이 뒤집힐 수 있다. 반응 온도가 두 값 사이에 있는 물질을 찾아 한계점 절(§7.8)에 적었다(근거: SKILL.md §7.1, `results/observations.md` §12).

3-클로로-4-플루오로아닐린의 녹는점은 추정값 35.37 °C, 실험값 45.50 °C 이다. 2단계 반응 온도 37.98 °C는 이 두 값 사이에 있다. 추정값으로 판정하면 액체, 실험값으로 판정하면 고체가 된다. 실험값을 우선한다는 규칙이 결론을 바꾼 구체적 사례다(근거: `results/episuite_states.json` 해당 화합물 `mp_est: 35.37`, `mp_exp: 45.50`, `mp_used: 45.50`, `states[2].state_if_estimated_used: "액체"`). 본 보고서는 실험값을 따라 고체로 판정했다. 자세한 논의는 §7.8을 참조한다.

### 8.2 3차원 접근성 분석

Discovery Studio Visualizer는 윈도우 전용이라 Apple Silicon 맥에 설치할 수 없다. 수업 자료 4.4~4.5절도 그림을 RDKit과 Jmol로 만들었으므로, 같은 절차를 RDKit으로 수행했다. 실행 스크립트는 `scripts/11_accessibility.py` 다(근거: `results/observations.md` §13, `results/accessibility.json`).

방법: ETKDGv3로 입체구조 20개를 만들고 MMFF94로 최적화했다. 반응 중심에서 접근 방향으로 3.0 Å 떨어진 지점을 잡고 그 주위 3.5 Å 이내의 원자 수를 셌다. 반응 중심과 직접 결합한 원자는 제외했다. 1단계는 끊어질 C–Cl 결합의 반대쪽(뒷면 공격), 2단계는 방향족 고리면의 수직 방향(친핵성 방향족 치환)이다.

![1단계 반응 중심 · 알킬 염화물 탄소](assets/accessibility_step1.png)

**그림 8-1.** 1단계 반응 중심 · 알킬 염화물 탄소(주황) · ClCCCN1CCOCC1
![2단계 반응 중심 · 퀴나졸린 C4와 비교군 C2](assets/accessibility_step2.png)

**그림 8-2.** 2단계 반응 중심 · 퀴나졸린 C4(주황)와 비교군 C2(파랑) · COc1cc2c(Cl)ncnc2cc1OCCCN1CCOCC1

| 반응 중심 | 3.5 Å 이내 평균 원자 수 | 가장 가까운 원자까지의 평균 거리 |
|---|---|---|
| 1단계 알킬 염화물 탄소(C–Cl) | 4.40개 (최소 1, 최대 13, 20개 conformer 평균) | 1.64 Å |
| 2단계 퀴나졸린 C4 (Cl 결합) | 0.00개 (최소 0, 최대 0, 20개 conformer 평균) | 3.75 Å |
| 2단계 퀴나졸린 C2 (비교군, N–CH–N) | 0.00개 (최소 0, 최대 0, 20개 conformer 평균) | 3.75 Å |

(근거: `results/accessibility.json` 각 center 항목, `n_conformers: 20`, `count_radius_A: 3.5`.)

1단계가 2단계보다 입체적으로 막혀 있다. 프로필 사슬과 모르폴린 고리가 접히면서 뒷면 공격 방향을 가려 평균 4.40개 원자가 3.5 Å 이내에 들어오고 가장 가까운 원자가 1.64 Å에 위치한다. 반면 2단계 퀴나졸린 고리면은 완전히 비어 있어 평균 0.00개, 가장 가까운 원자도 3.75 Å로 3.5 Å 반경 밖에 있다. 따라서 2단계 친핵체 접근은 입체 장애가 거의 없다(근거: `results/accessibility.json`).

C4와 C2의 수치가 같으므로 이 선택성은 입체 장애로 설명되지 않는다. 같은 평면 고리 위의 탄소라 고리면 수직 방향에서는 기하학적으로 구분되지 않기 때문이다. C4에만 이탈기인 염소(Cl)가 있다는 점과 고리 질소의 전자 끌림이 C4를 친핵성 치환 자리로 만든다(근거: `results/accessibility.json`, `results/observations.md` §13). 접근성 계산은 입체적 가림만 측정하며 전자적 요인을 보지 못한다는 점은 §7.4에 적었다.

---

## 9. 참고 — 모델 저장소 URL과 결과 파일 목록

### 9.1 모델 저장소

| 모델 | 저장소 URL |
|---|---|
| AiZynthFinder | https://github.com/MolecularAI/aizynthfinder |
| ASKCOS context_recommender | https://gitlab.com/mlpds_mit/askcosv2/context_recommender |
| Parrot | https://github.com/wangxr0526/Parrot |
| Yield-BERT (rxn_yields) | https://github.com/rxn4chemistry/rxn_yields |
| DRFP | https://github.com/reymond-group/drfp |
| SynthEx | https://github.com/schwallergroup/synthex (타깃 계획 미실행) |

### 9.2 결과 파일 목록 (`results/`)

실행 산출물은 다음과 같다. `manifest.json`(실행 기록·상태·생성 파일 목록), `route_reactions.json`(선택 경로 1, 단계별 반응 SMILES), `askcos_raw.json`(ASKCOS n=3 조건 추천), `askcos_raw_n10.json`(ASKCOS n=10 조건 추천), `askcos_compare_n3_n10.json`(n=3 대비 n=10 비교), `parrot_raw.csv`(Parrot 조건 추천 상위 15개), `parrot_input.txt`(Parrot 입력 반응 SMILES), `parrot_smoketest.csv`(Parrot 동작 확인 테스트), `routes.json.gz`(AiZynthFinder 탐색 결과 압축), `yieldbert_route_results.json`(Yield-BERT 표준화 출력·되돌림 값·적용 범위 판정), `drfp_route_results.json`(DRFP 기본 예측 및 조건 대입 예측), `episuite_states.json`(EPI Suite 녹는점·끓는점·상태 판정), `observations.md`(사람 확인 사실), `accessibility.json`(RDKit 접근성 계산 결과). 원본 출력 파일은 지우지 않았다(근거: SKILL.md §1, `results/manifest.json` generated_files).

### 9.3 구조 이미지 (`assets/`)

보고서 구조 이미지는 아래 열한 장이다. `target.png`(타깃 물질 게피티닙), `step1_reactant1.png`(4-(3-클로로프로필)모르폴린), `step1_reactant2.png`(퀴나졸린-6-올), `step1_product.png`(1단계 중간체), `step1_reaction.png`(1단계 전체 반응식), `step2_reactant1.png`(3-클로로-4-플루오로아닐린), `step2_reactant2.png`(1단계 중간체), `step2_product.png`(게피티닙), `step2_reaction.png`(2단계 전체 반응식). 

---

*이 보고서는 `results/` 의 원본 출력 파일과 `results/observations.md` 에 근거하여 작성되었으며, 모델이 내지 않은 수치를 추정해 적지 않았다. 없는 값은 `미산출` 또는 `적용 불가` 로 표기했다. 온도가 켈빈으로 주어진 경우 보고서 본문에는 섭씨로 환산하고 괄호에 원본값을 남겼다. 모든 수치는 대응하는 원본 값이 `results/` 에 있다.*
