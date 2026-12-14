# 모델 입력·출력·해석 주의 정리표

| 모델 | 입력 | 읽을 출력 | 읽을 때 주의 |
|---|---|---|---|
| ASKCOS | 반응 SMILES + reagents + n_conditions | agents · temperature(K) · score | role 없음 · amt 단위 없음 · score ≠ 수율 |
| Parrot | 반응 SMILES 한 줄 (텍스트 파일) | catalyst1 · solvent1/2 · reagent1/2 · scores | 온도 칸 없음 · 슬롯 이름 그대로 기록 |
| Yield-BERT | 반응 SMILES (반응물·조건 성분 >> 생성물) | raw_model_output_percent | Buchwald-Hartwig에서만 · 값 1개 = 조건 조합 1개 |
| DRFP + 회귀 | 반응 SMILES (반응물·용매·염기 >> 생성물) | raw_model_output_percent | DRFP는 지문 · 수율은 회귀 · 학습 반응군 밖이면 쓰지 않음 |

## 점수의 뜻을 섞지 않는다

AiZynthFinder 안에는 이름이 비슷한 숫자가 여럿 있고 역할이 모두 다르다.

- **p (정책 확률)** — 신경망이 어느 템플릿을 먼저 볼지 정하는 추천 점수
- **R (상태 보상)** — 현재 분자 집합이 출발물질 목록에 얼마나 가까운지의 평가
- **Q+U (선택 점수)** — 탐색 중 어느 분기를 다음에 볼지 정하는 값

셋 중 어느 것도 수율이나 실험 성공 확률이 아니다. 서로 바꿔 쓰면 경로 해석이 틀린다.

ASKCOS의 `score`(reagent 점수의 곱)와 Parrot의 `scores`(빔 서치 순위 점수)도
정의가 달라 서로 비교하지 않는다.

## 표기 차이

같은 물질이라도 모델마다 SMILES 표기가 다르다.

| 물질 | ASKCOS | Parrot |
|---|---|---|
| NaOH | `O[Na]` | `[Na+].[OH-]` |

비교하기 전에 RDKit 정규화 SMILES(`Chem.MolToSmiles(Chem.MolFromSmiles(s))`)로 맞춘다.
