# AI 유기합성 기말 프로젝트 — 합성 경로·조건·산출율 예측 스킬

물질 정보를 입력하면 AI 모델로 합성 경로·반응 조건·산출율을 예측하고,
실행 기록과 근거를 연결한 보고서를 작성하는 스킬이다.

최종 보고서는 **Solar Pro 4** 가 `SKILL.md` 를 읽고 작성한다.

## 파일 구성

```
SKILL.md            스킬 본체 — 입력·실행·기록·보고 절차
scripts/            실행 코드
  manifest.py         실행 기록(manifest.json) 관리
  applicability.py    수율 모델 적용 범위 판정 (Buchwald-Hartwig 여부)
  00_setup_check.py   입력 확인과 기록 시작
  07_render_structures.py  반응식·구조 PNG 생성
references/         모델 저장소와 해석 근거
results/            실행 산출물 (manifest.json, 원본 출력, REPORT.md)
assets/             보고서용 구조 이미지
```

## 사용 모델

| 역할 | 모델 | 저장소 |
|---|---|---|
| 합성 경로 | SynthEx (내부 LLM: Solar Pro 4) | https://github.com/schwallergroup/synthex |
| 합성 경로 | AiZynthFinder | https://github.com/MolecularAI/aizynthfinder |
| 합성 조건 | ASKCOS context_recommender | https://gitlab.com/mlpds_mit/askcosv2/context_recommender |
| 합성 조건 | Parrot | https://github.com/wangxr0526/Parrot |
| 산출율 | Yield-BERT (rxn_yields) | https://github.com/rxn4chemistry/rxn_yields |
| 산출율 | DRFP + 회귀 | https://github.com/reymond-group/drfp |

## 설치 — 맥북(Apple Silicon)에 아무것도 없는 상태에서

### 1단계. 기본 도구
```bash
# Homebrew (이미 있으면 건너뛴다)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

brew install --cask miniconda
brew install git
conda init zsh          # 실행 후 터미널을 새로 연다
```

### 2단계. 이 스킬의 기본 환경 (로컬에서 바로 돌아간다)
```bash
conda create -n aizynth-env python=3.11 -y
conda activate aizynth-env
pip install rdkit drfp scikit-learn pandas requests
```

### 3단계. AiZynthFinder (로컬 가능)
```bash
conda create -n aizynth-env "python>=3.10,<3.13" -y
conda activate aizynth-env
pip install aizynthfinder            # [all] 은 붙이지 않는다 (아래 주의 참고)
download_public_data ~/aizynth_data  # 모델·stock·config.yml 을 받는다
```

### 3-1단계. 설치 중 알려진 문제 두 가지

**(1) `pip install "aizynthfinder[all]"` 가 메타데이터 오류로 실패한다**

`[all]` 이 딸고 오는 `route-distances` 가 옛 버전 `pytorch-lightning` 을 요구하는데,
그 패키지의 메타데이터 표기가 pip 24.1 이상의 문법 검사를 통과하지 못한다.
`[all]` 을 빼고 설치하면 된다. 경로 탐색 기능은 기본 설치에 모두 들어 있다.

```bash
pip install aizynthfinder drfp scikit-learn
```

**(2) `download_public_data` 가 ZINC 재고 파일에서 403으로 멈춘다**

`zinc_stock_17_04_20.hdf5` (663 MB) 를 받는 단계에서 figshare가 스크립트의
요청을 거부하는 경우가 있다. 네 개의 모델 파일은 받아지고 `config.yml` 은
생성되지 않은 채 중단된다.

해결: 브라우저로 https://doi.org/10.6084/m9.figshare.12334577 을 열어
`zinc_stock_17_04_20.hdf5` 를 직접 받은 뒤 이름을 바꿔 넣고,
`download_public_data .` 를 다시 실행해 `config.yml` 만 생성한다.

```bash
mv ~/Downloads/zinc_stock_17_04_20.hdf5 <데이터폴더>/zinc_stock.hdf5
cd <데이터폴더> && download_public_data .
```

받지 못했다면 `smiles2stock --files <목록>.smi --output stock.hdf5` 로 자체
재고를 만들어 쓸 수 있다. 그 경우 **공개 ZINC 재고를 쓰지 않았다는 사실과
자체 목록의 크기를 보고서의 한계점 절에 적는다.** `is_solved` 판정이 재고
목록에 따라 달라지기 때문이다.

### 4단계. 로컬에서 어려운 모델

| 모델 | 로컬 가능 여부 | 대안 |
|---|---|---|
| Yield-BERT | Python 3.6 고정이라 Apple Silicon에서 사실상 불가 | Google Colab |
| Parrot | 리눅스만 테스트됨, CPU로는 느림 | Colab 또는 학교 컴퓨터 |
| ASKCOS | Docker 컨테이너 필요 | Docker Desktop 또는 학교 컴퓨터 |
| SynthEx | Solar API 키 필요 | 학교 컴퓨터의 opencode 설정 |

로컬에서 실행하지 못한 모델은 **실행하지 않았다고 기록한다.**
`manifest.json` 에 `failure_category: "설정 오류"` 로 남기고 보고서의
한계점 절에 적는다. 추정값을 만들어 채우지 않는다.

## 선행 조건

1. **Docker 컨테이너 세 개**가 필요하다.
   - `parrot-amd64` (continuumio/miniconda3, --platform linux/amd64)
   - `rxnyields-amd64` (continuumio/miniconda3, --platform linux/amd64)
   - `context_recommender` (ASKCOS, registry.gitlab.com/mlpds_mit/askcosv2/askcos2_core/context_recommender:1.0-cpu)
2. **Docker Desktop 설정에서 Rosetta를 꺼야 ASKCOS가 기동한다.** SKILL.md §0.1에 설명이 있다.
   "Use Rosetta for x86_64/amd64 emulation on Apple Silicon" 을 끈다.
3. **AiZynthFinder 모델 파일은 `download_public_data`로 따로 받는다.** 용량이 커서 저장소에 없다.
4. **`aizynth_data/config.template.yml`을 `config.yml`로 복사해 쓴다.** 경로는 상대 경로다.

## 실행

```bash
conda activate aizynth-env

# 1) 입력 확인
python scripts/00_setup_check.py --input "<SMILES>" --name "<물질명>"

# 2) 경로 — AiZynthFinder
aizynthcli --config config.yml --smiles smiles.txt --output out.json.gz
python scripts/01_extract_route.py --list
python scripts/01_extract_route.py --target <트리인덱스> --route <경로인덱스> --name "<물질명>"

# 3) 조건 — ASKCOS (컨테이너 서버에 POST 요청, §4.3 참고)
# 4) 조건 — Parrot (컨테이너에서 inference.py 실행)
# 5) 산출율 — Yield-BERT
python scripts/yieldbert_infer.py
# 6) 산출율 — DRFP
python scripts/06_yield_drfp.py --route results/route_reactions.json --conditions results/askcos_raw.json

# 7) 구조 이미지 생성
python scripts/07_render_structures.py
```

판정기만 따로 시험하려면:
```bash
python scripts/applicability.py "Ic1ccccn1.Cc1ccc(N)cc1>>Cc1ccc(Nc2ccccn2)cc1"
```

## 주의

- API 키는 환경변수로만 읽는다. 저장소에 키를 커밋하지 않는다
- `results/` 의 원본 출력은 지우지 않는다. 보고서의 근거 파일이다
- 보고서가 마음에 들지 않으면 보고서를 고치지 말고 `SKILL.md` 를 고쳐
  다시 생성한다 (`SKILL.md` §9)

## 재현 범위

`results/` 에 모든 모델 출력이 포함되어 있으므로, 모델을 다시 실행하지 않고
SKILL.md 를 호출해 보고서만 재생성할 수 있다. 이것이 이 저장소가 보장하는 재현 범위다.

모델을 처음부터 다시 실행하려면 위 선행 조건(컨테이너 3개, Rosetta 해제,
AiZynthFinder 모델 파일 별도 다운로드)이 모두 갖춰져야 한다.
AiZynthFinder 모델 파일과 ZINC 재고(663 MB)는 용량 때문에 저장소에 포함하지 않았다.
