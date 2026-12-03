# Hybrid Answer Reuse

[English](README.en.md) | [빠른 실행](#빠른-실행) | [결과](#결과) | [공통 디렉터리 구조](../docs/repository_structure.md)

## 소개

새 질문이 이미 답한 질문과 충분히 비슷하면 저장해 둔 답을 돌려주고, 그렇지 않을 때만 LLM을 부릅니다.
비슷한 정도는 BM25 점수와 임베딩 코사인 유사도를 섞어서 잽니다.

크레버스에서 BM25와 벡터 검색을 함께 써서 LLM 호출을 줄였던 일을 공개 데이터와 새로 짠 코드로 다시 만들었고, 아래 수치는 모두 이 모듈로 측정한 값입니다.

## 빠른 실행

[uv](https://docs.astral.sh/uv/)를 설치하고 모노레포 루트에서 실행하세요.
LLM 자리에는 호출 횟수만 세는 Mock이 기본으로 들어가 있어서 API 키 없이 돌아갑니다.

```sh
uv sync --locked
uv run --locked answer-reuse-demo
```

처음 실행하면 Hugging Face에서 all-MiniLM-L6-v2(약 90 MB)를 내려받습니다.
데모는 영어 학습자 질문과 답 다섯 쌍을 먼저 넣어 두고, 질문 여섯 개를 차례로 보냅니다.

```text
[cache] score=0.581  Should I write 'a hour' or 'an hour'?
[cache] score=0.495  present perfect: 'since' or 'for' before a year?
[llm  ] score=0.098  How do I pronounce the word 'colonel'?
[cache] score=0.556  What's the meaning of 'break the ice'?
[cache] score=0.582  how is 'colonel' pronounced
[llm  ] score=0.112  Is 'irregardless' a real word?
LLM calls: 2 of 6 questions
```

세 번째 질문은 LLM이 답했고, 그 답이 저장돼 있다가 다섯 번째 질문에서 다시 쓰였습니다.
임계값 0.4와 α=0.5는 데모용으로 정한 값입니다. 평가에서 고른 값은 [결과](#결과)에 있습니다.

모델을 받을 수 없는 환경이면 `--embedder hashing`을 붙이면 됩니다. 단어를 해시해서 만든 벡터라
바꿔 말한 질문은 거의 찾지 못합니다. 테스트와 CI에서 코드가 끝까지 도는지 볼 때만 씁니다.

실제 LLM은 OpenAI 호환 Chat Completions 서버라면 어디든 연결할 수 있습니다.
따로 지정하지 않으면 로컬 Ollama 주소(`http://localhost:11434/v1`)와 `gpt-oss:20b`를 씁니다.

```sh
export ANSWER_REUSE_LLM_BASE_URL=https://api.example.com/v1
export ANSWER_REUSE_LLM_API_KEY=...
export ANSWER_REUSE_LLM_MODEL=<model>
uv run --locked answer-reuse-demo --llm openai
```

`OPENAI_API_KEY`는 읽지 않습니다. 로컬이 아닌 주소인데 `ANSWER_REUSE_LLM_API_KEY`가 비어 있으면 실행을 멈춥니다.

## 구조

```mermaid
flowchart LR
    Q[새 질문] --> B[BM25 점수<br/>질문별 상한으로 나눔]
    Q --> V[MiniLM 임베딩<br/>코사인 유사도]
    B --> H["가중합 α×cos + (1−α)×BM25"]
    V --> H
    H --> D{가장 가까운 저장 질문의<br/>점수가 임계값 이상?}
    D -->|예| C[저장된 답 반환]
    D -->|아니오| L[LLM 호출]
    L --> S[질문과 답을 저장소에 추가]
```

코드는 `src/answer_reuse/` 아래에 있습니다.

```text
search/       BM25, 벡터 검색, 가중합과 RRF 결합, 임베딩 모델 래퍼
reuse/        재사용 여부를 정하고 새 답을 저장하는 AnswerReuseService
llm/          OpenAI 호환 클라이언트와 Mock
data/         CLINC150과 Stack Exchange 덤프를 평가용 JSONL로 변환
evaluation/   임계값 탐색, 부트스트랩 구간, 표와 SVG 차트
cli/          answer-reuse-download, -prepare, -evaluate, -report, -demo
```

측정 결과 JSON은 `docs/results/`에 있습니다.

## 설계

BM25 원점수에는 상한이 없어서 코사인 유사도와 그대로 더할 수 없습니다.
그래서 질문에 나온 서로 다른 단어마다 `idf·(k1+1)`을 더한 값, 곧 그 질문이 받을 수 있는 최대 점수로 나눴습니다.
후보들 안에서 min-max로 맞추는 방법은 쓰지 않았습니다. 그렇게 하면 어떤 질문이든 1등 점수가 1이 되어
임계값으로 거를 수가 없습니다.

불용어는 지우지 않았습니다. 학습자는 a/an, in/on/at 같은 기능어 자체를 자주 묻습니다.

결합 방식은 가중합과 RRF 두 가지를 구현했습니다. RRF 점수는 순위만 반영해서 얼마나 가까운지는 알려 주지 않습니다.
CLINC150 test에서 1등 후보 정답률은 RRF가 89.0%로 가장 높았지만, 재사용 정답률 0.90을 지키려면
질문의 74.7%를 LLM에 보내야 했습니다. 가중합에는 코사인 값의 크기가 그대로 남습니다.

품질을 유지한다는 말은 재사용한 답의 정답률이 목표치(0.90 또는 0.95) 이상이라는 뜻으로 썼습니다.
dev 분할에서 재사용이 5건 이상이면서 목표를 넘는 가장 낮은 임계값을 고르고, test에는 그 값을 그대로 적용합니다.
가중합의 α도 목표마다 dev에서 0.1–0.9 가운데 LLM 호출이 가장 적은 값으로 골랐고, 동률이면 0.5에 가까운 쪽을 택했습니다.

재사용이 맞았는지는 가장 가까운 저장 질문이 새 질문과 같은 묶음에 속하는지로 판정합니다.
CLINC150에서는 같은 의도(intent), Stack Exchange에서는 중복 링크로 이어진 질문들이 한 묶음입니다.

## 재현 방법

주 실험 데이터는 CLINC150입니다. 가상 비서 질의 150개 의도에 범위 밖 질의가 섞여 있습니다.
train 15,000개(의도당 100개)를 저장해 두고, val과 test 7,500개에 범위 밖 1,200개를 더해 새 질문으로 보냅니다.
범위 밖 질의는 저장소에 정답이 없는 질문입니다.

보조 실험은 영어 학습자 Q&A 사이트인 ELL Stack Exchange로 했습니다.
2020-01-01 이전에 작성되고 답이 달린 질문 68,596개를 저장해 두고, 그 뒤 질문 가운데 중복으로 표시된 844개와
중복이 아닌 844개를 보냅니다. 중복이 아닌 질문이 정답 없는 쪽입니다.

dev와 test는 질문 ID의 SHA-256 해시(seed 13)로 나눴습니다. CLINC150은 4,301 / 4,399개, ELL은 853 / 835개입니다.

임베딩 모델은 `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`입니다.
BM25는 k1=1.2, b=0.75로 두었고, RRF는 k=60으로 각 검색기의 상위 100개를 합칩니다.
95% 구간은 test 질문을 2,000번 재표집한 부트스트랩(seed 0)으로 구했습니다.
평가 중에는 LLM을 부르지 않고, LLM으로 갔을 질문 수만 셉니다.

실행 환경은 Apple M4 MPS, Python 3.13.15이고 1회 실행했습니다. 점수 계산과 임계값 선택에는 무작위성이 없습니다.
임베딩 계산에는 CLINC150이 약 5초, ELL이 약 100초 걸렸습니다.

모노레포 루트에서 아래 순서로 실행합니다.

```sh
uv run --locked answer-reuse-download --dataset clinc150
uv run --locked answer-reuse-prepare --dataset clinc150
uv run --locked answer-reuse-evaluate --dataset clinc150 --device mps
uv run --locked answer-reuse-report .local-data/hybrid_answer_reuse/results/clinc150.json \
  --lang ko --chart .local-data/hybrid_answer_reuse/results/clinc150.svg
```

`--dataset ell`로 바꾸면 약 237 MB짜리 7z 파일을 받습니다. 두 데이터 모두 SHA-256을 확인한 다음 압축을 풉니다.
`--device`를 빼면 sentence-transformers가 장치를 고릅니다.

## 결과

### CLINC150 test (4,399개 질문)

| 목표 정답률 | 방법 | 임계값 | LLM 호출 [95% 구간] | 재사용 정답률 | 저장소에 답이 있는 질문 중 맞게 재사용 | 답이 없는 질문 중 잘못 재사용 |
|---|---|---|---|---|---|---|
| 0.90 | BM25만 | 0.306 | 2,640 (60.0%) [58.6, 61.4] | 90.7% | 42.3% | 1.7% |
| 0.90 | 벡터만 | 0.614 | 932 (21.2%) [20.0, 22.4] | 88.5% | 81.4% | 11.3% |
| 0.90 | 하이브리드 RRF | 1.000 | 3,287 (74.7%) [73.4, 76.0] | 90.5% | 26.7% | 6.0% |
| 0.90 | 하이브리드 가중합, α=0.5 | 0.377 | 889 (20.2%) [19.0, 21.3] | 89.0% | 82.9% | 12.0% |
| 0.95 | BM25만 | 0.437 | 3,955 (89.9%) [89.1, 90.8] | 93.5% | 11.0% | 0.0% |
| 0.95 | 벡터만 | 0.742 | 1,757 (39.9%) [38.6, 41.4] | 94.9% | 66.6% | 1.4% |
| 0.95 | 하이브리드 RRF | dev에서 목표 미달 | 4,399 (100%) | – | – | – |
| 0.95 | 하이브리드 가중합, α=0.8 | 0.626 | 1,684 (38.3%) [36.9, 39.7] | 94.8% | 68.3% | 1.9% |

![CLINC150 test에서 방법별 LLM 호출 비율과 재사용 정답률. 하이브리드 가중합과 벡터 검색 곡선이 거의 겹치고 BM25와 RRF는 같은 정답률에서 더 많은 호출이 필요합니다.](docs/assets/clinc150-calls-vs-precision.ko.svg)

아래는 같은 test 질문을 짝지어 재표집해 구한 차이입니다. 하이브리드 가중합에서 비교 방법을 뺀 값이고 단위는 %p입니다.

| 목표 | 비교 방법 | LLM 호출 비율 차이 [95% 구간] | 재사용 정답률 차이 [95% 구간] |
|---|---|---|---|
| 0.90 | 벡터만 | −0.98 [−1.61, −0.27] | +0.48 [−0.32, +1.25] |
| 0.95 | 벡터만 | −1.66 [−2.11, −1.23] | −0.12 [−0.53, +0.26] |
| 0.90 | BM25만 | −39.80 [−41.28, −38.37] | −1.70 [−3.17, −0.31] |
| 0.95 | BM25만 | −51.63 [−53.03, −50.22] | +1.34 [−0.97, +3.71] |

벡터 검색만 쓸 때와 비교하면 하이브리드 가중합은 LLM 호출을 0.90 목표에서 932회에서 889회로,
0.95 목표에서 1,757회에서 1,684회로 줄였습니다. 1–2%p 정도의 작은 차이이고, 재사용 정답률 차이의 구간은 0을 포함합니다.
BM25만 쓸 때와는 40–52%p 차이가 납니다.

0.90 목표에서는 dev로 고른 임계값이 test에서 목표에 조금 못 미쳤습니다. 벡터는 88.5%, 하이브리드는 89.0%였습니다.

LLM 호출 비율 자체는 데이터에 따라 크게 달라집니다. CLINC150은 의도마다 저장 질문이 100개씩 있어 재사용할 곳이 많은 편이고,
질문 분포가 다르면 비율도 전혀 다르게 나올 수 있습니다. 다른 데이터에도 참고할 만한 것은 방법 사이의 차이입니다.

### ELL Stack Exchange (보조)

영어 학습 질문에 더 가까운 데이터인데, 어느 방법도 dev에서 재사용 정답률 0.90에 이르지 못해
모든 방법이 질문을 전부 LLM에 보냈습니다. test에서 재사용 30건 이상인 지점만 보면 가장 높은 정답률이
벡터 검색의 38.7%였습니다.

중복 질문에서 1등 후보가 맞은 비율(test)은 BM25만 4.9%, 벡터만 17.1%, 하이브리드 RRF 10.7%,
하이브리드 가중합(α=0.5) 17.3%였습니다. 중복 링크는 대개 대표 질문 하나만 가리키고, 저장소에는 링크 없이
내용만 비슷한 질문이 많습니다. 그런 질문이 1등에 올라와도 오답으로 셉니다. 이 데이터로는 방법끼리 우열을 가리지 않았습니다.
전체 수치는 [docs/results/ell.json](docs/results/ell.json)에 있습니다.

## 한계

all-MiniLM-L6-v2의 학습 데이터에 Stack Exchange 중복 질문 쌍이 들어 있으니 ELL 결과는 오염됐을 수 있습니다.
모델 카드의 학습 데이터 목록에 CLINC150은 없습니다.

CLINC150은 영어 학습 데이터가 아니라 가상 비서 질의입니다. 저장된 답도 의도별 자리표시 문장이어서,
재사용이 맞았는지는 의도가 일치했는지로만 판정했습니다. LLM이 만든 답의 품질은 평가하지 않았습니다.

임베딩 모델 하나, 데이터 하나에서 나온 결과이고 실행도 1회입니다.
`AnswerReuseService`는 답을 저장할 때마다 검색 인덱스를 새로 만듭니다. 데모 규모에 맞춘 구현입니다.

## 테스트

```sh
uv run --locked --package hybrid-answer-reuse pytest hybrid_answer_reuse -q
```

작은 가짜 데이터와 해시 임베딩으로 검색, 서비스, 지표, 데이터 변환, LLM 클라이언트를 확인합니다.
GitHub Actions(`.github/workflows/ci.yml`)에서도 같은 테스트와 해시 임베딩 데모를 실행합니다.

## 데이터와 라이선스

데이터와 모델 가중치는 저장소에 넣지 않습니다. 내려받은 파일은 Git에서 제외된 `.local-data/hybrid_answer_reuse/`에
저장되고, `ANSWER_REUSE_DATA_DIR`로 위치를 바꿀 수 있습니다.

| 자료 | 출처 | 라이선스 |
|---|---|---|
| CLINC150 | [clinc/oos-eval](https://github.com/clinc/oos-eval) `data_full.json`, 커밋 `828f809` 고정 | CC BY 3.0 |
| ELL Stack Exchange | [Stack Exchange Data Dump](https://archive.org/details/stackexchange) `ell.stackexchange.com.7z` (2024-04) | 게시물별 CC BY-SA 2.5/3.0/4.0 |
| all-MiniLM-L6-v2 | [Hugging Face](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache-2.0 |
| py7zr (ELL 압축 해제) | PyPI | LGPL-2.1-or-later |

CLINC150 인용: Stefan Larson et al. 2019. *An Evaluation Dataset for Intent Classification and Out-of-Scope Prediction.* EMNLP-IJCNLP.
Stack Exchange 글은 재배포하지 않으며, `docs/results/`에는 집계 수치만 있습니다.
