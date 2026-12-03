# Hybrid Answer Reuse

[English](README.en.md) · [Quick Start](#quick-start) · [결과](#results) · [공통 디렉터리 기준](../docs/repository_structure.md)

## About

**이미 답한 질문과 충분히 가까운 질문이 들어오면 저장된 답을 다시 쓰고, 나머지만 LLM에 보냅니다.**

크레버스에서 BM25와 벡터 검색을 결합해 LLM 호출을 줄였던 업무를 바탕으로 다시 구현했습니다.
당시의 모델, 검색 대상, 설정은 옮기지 않았고 공개 데이터와 이 저장소에서 새로 작성한 코드만 사용합니다.
아래 수치는 모두 이 모듈로 새로 측정한 값이며, 포트폴리오에 적힌 회사 내부 평가 수치와는 별개의 실험입니다.

## Quick Start

[uv](https://docs.astral.sh/uv/)를 설치한 뒤 **모노레포 루트**에서 실행합니다.
기본 LLM은 호출 수만 세는 Mock이라 API 키가 필요 없습니다.

```sh
uv sync --locked
uv run --locked answer-reuse-demo
```

처음 실행할 때 Hugging Face에서 임베딩 모델(all-MiniLM-L6-v2, 약 90 MB)을 내려받습니다.
영어 학습자 질문 다섯 개와 답을 미리 저장해 두고, 질문 여섯 개를 차례로 보냅니다.

```text
[cache] score=0.581  Should I write 'a hour' or 'an hour'?
[cache] score=0.495  present perfect: 'since' or 'for' before a year?
[llm  ] score=0.098  How do I pronounce the word 'colonel'?
[cache] score=0.556  What's the meaning of 'break the ice'?
[cache] score=0.582  how is 'colonel' pronounced
[llm  ] score=0.112  Is 'irregardless' a real word?
LLM calls: 2 of 6 questions
```

다섯 번째 질문은 세 번째 질문에 LLM이 답한 뒤 저장된 내용을 재사용한 경우입니다.
임계값 0.4와 α=0.5는 이 예시용 값입니다. 평가에서 고른 값은 [결과](#results)에 있습니다.

모델을 내려받을 수 없는 환경에서는 `--embedder hashing`을 붙입니다. 단어 해시로 만든 벡터라
의미가 비슷한 문장을 거의 찾지 못하며, 테스트와 CI에서 실행 경로만 확인하는 용도입니다.

실제 모델은 OpenAI 호환 Chat Completions 서버로 연결합니다.
기본값은 로컬 Ollama 주소(`http://localhost:11434/v1`)와 `gpt-oss:20b`입니다.

```sh
export ANSWER_REUSE_LLM_BASE_URL=https://api.example.com/v1
export ANSWER_REUSE_LLM_API_KEY=...
export ANSWER_REUSE_LLM_MODEL=<model>
uv run --locked answer-reuse-demo --llm openai
```

`OPENAI_API_KEY`는 읽지 않습니다. 로컬이 아닌 주소에서는 `ANSWER_REUSE_LLM_API_KEY`가 없으면 실행을 멈춥니다.

## Structure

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

| 경로 | 내용 |
|---|---|
| `src/answer_reuse/search/` | BM25, 벡터 검색, 가중합과 RRF 결합, 임베딩 모델 래퍼 |
| `src/answer_reuse/reuse/` | 재사용 여부를 정하고 새 답을 저장하는 `AnswerReuseService` |
| `src/answer_reuse/llm/` | OpenAI 호환 클라이언트와 Mock |
| `src/answer_reuse/data/` | CLINC150, Stack Exchange 덤프를 평가용 JSONL로 변환 |
| `src/answer_reuse/evaluation/` | 임계값 탐색, 부트스트랩 구간, 표와 SVG 차트 |
| `src/answer_reuse/cli/` | `answer-reuse-download`, `-prepare`, `-evaluate`, `-report`, `-demo` |
| `docs/results/` | 측정 결과 JSON (집계 수치만 담고 데이터 문장은 없음) |

## Design Decisions

**BM25 점수를 0–1로 맞추는 방법.** BM25 원점수에는 상한이 없어 코사인 유사도와 바로 더할 수 없습니다.
질문 안의 서로 다른 단어마다 `idf·(k1+1)`을 더한 값을 그 질문이 받을 수 있는 최대치로 보고 나눴습니다.
후보 문서들의 최댓값으로 나누는 min-max 방식은 쓰지 않았습니다. 그렇게 하면 어떤 질문이든 1등 점수가 1이 되어
임계값으로 거를 수 없기 때문입니다.

**불용어를 지우지 않습니다.** 학습자 질문은 a/an, in/on/at처럼 기능어 자체를 묻는 경우가 많습니다.

**RRF는 순위 결합에는 좋지만 재사용 게이트로는 약했습니다.** RRF 점수는 순위만 반영하므로
"얼마나 가까운가"를 담지 않습니다. CLINC150 test에서 1등 후보의 정답률은 RRF가 89.0%로 가장 높았지만,
재사용 정답률 0.90을 맞추려면 질문의 74.7%를 LLM에 보내야 했습니다. 가중합은 코사인 값의 크기를 유지합니다.

"같은 품질"은 **재사용한 답의 정답률이 목표치(0.90, 0.95) 이상**인 것으로 정했습니다.
dev 분할에서 목표를 만족하는 가장 낮은 임계값을 고르고(재사용 5건 이상), test에서는 그 임계값을 그대로 적용합니다.
가중합의 α도 목표마다 dev에서 0.1–0.9 중 LLM 호출이 가장 적은 값으로 골랐습니다. 동률이면 0.5에 가까운 값을 씁니다.

재사용이 맞았는지는 가장 가까운 저장 질문이 들어온 질문과 같은 그룹인지로 판정합니다.
CLINC150에서는 같은 의도(intent), Stack Exchange에서는 중복 링크로 이어진 같은 묶음입니다.

## Measurement

| 항목 | CLINC150 (주 실험) | ELL Stack Exchange (보조 실험) |
|---|---|---|
| 내용 | 가상 비서 질의 150개 의도와 범위 밖 질의 | 영어 학습자 Q&A 사이트 질문 |
| 저장된 질문 | train 15,000개 (의도당 100개) | 2020-01-01 이전에 작성되고 답이 달린 질문 68,596개 |
| 들어오는 질문 | val, test 7,500개 + 범위 밖 1,200개 | 이후 질문 중 중복 표시된 844개 + 중복이 아닌 844개 |
| dev / test | 4,301 / 4,399 | 853 / 835 |
| 정답이 저장소에 없는 질문 | 범위 밖 질의 | 중복이 아닌 질문 |

- 임베딩은 `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
- BM25는 k1=1.2, b=0.75이고 RRF는 k=60, 각 검색기 상위 100개를 씁니다.
- dev와 test는 질문 ID의 SHA-256 해시(seed 13)로 나눴습니다.
- Apple M4 MPS, Python 3.13.15에서 1회 실행했습니다. 점수 계산과 임계값 선택에는 무작위성이 없습니다.
  임베딩 계산은 CLINC150 약 5초, ELL 약 100초가 걸렸습니다.
- 95% 구간은 test 질문을 2,000번 재표집한 부트스트랩(seed 0)입니다.
- 평가 중에는 LLM을 호출하지 않습니다. LLM으로 갔을 질문 수만 셉니다.

재현 명령 (모노레포 루트):

```sh
uv run --locked answer-reuse-download --dataset clinc150
uv run --locked answer-reuse-prepare --dataset clinc150
uv run --locked answer-reuse-evaluate --dataset clinc150 --device mps
uv run --locked answer-reuse-report .local-data/hybrid_answer_reuse/results/clinc150.json \
  --lang ko --chart .local-data/hybrid_answer_reuse/results/clinc150.svg
```

`--dataset ell`은 약 237 MB 7z 파일을 내려받습니다. 두 데이터 모두 SHA-256을 확인한 뒤 압축을 풉니다.
`--device`를 생략하면 sentence-transformers가 장치를 고릅니다.

## Results

### CLINC150 test (4,399개 질문)

| 목표 정답률 | 방법 | 임계값 | LLM 호출 [95% 구간] | 재사용 정답률 | 저장소에 답이 있는 질문 중 맞게 재사용 | 답이 없는 질문 중 잘못 재사용 |
|---|---|---|---|---|---|---|
| 0.90 | BM25만 | 0.306 | 2,640 (60.0%) [58.6, 61.4] | 90.7% | 42.3% | 1.7% |
| 0.90 | 벡터만 | 0.614 | 932 (21.2%) [20.0, 22.4] | 88.5% | 81.4% | 11.3% |
| 0.90 | 하이브리드 RRF | 1.000 | 3,287 (74.7%) [73.4, 76.0] | 90.5% | 26.7% | 6.0% |
| 0.90 | **하이브리드 가중합, α=0.5** | 0.377 | **889 (20.2%)** [19.0, 21.3] | 89.0% | 82.9% | 12.0% |
| 0.95 | BM25만 | 0.437 | 3,955 (89.9%) [89.1, 90.8] | 93.5% | 11.0% | 0.0% |
| 0.95 | 벡터만 | 0.742 | 1,757 (39.9%) [38.6, 41.4] | 94.9% | 66.6% | 1.4% |
| 0.95 | 하이브리드 RRF | dev에서 목표 미달 | 4,399 (100%) | – | – | – |
| 0.95 | **하이브리드 가중합, α=0.8** | 0.626 | **1,684 (38.3%)** [36.9, 39.7] | 94.8% | 68.3% | 1.9% |

![CLINC150 test에서 방법별 LLM 호출 비율과 재사용 정답률. 하이브리드 가중합과 벡터 검색 곡선이 거의 겹치고 BM25와 RRF는 같은 정답률에서 더 많은 호출이 필요합니다.](docs/assets/clinc150-calls-vs-precision.ko.svg)

같은 test 질문을 짝지어 재표집한 차이(하이브리드 가중합 − 비교 방법, %p):

| 목표 | 비교 방법 | LLM 호출 비율 차이 [95% 구간] | 재사용 정답률 차이 [95% 구간] |
|---|---|---|---|
| 0.90 | 벡터만 | −0.98 [−1.61, −0.27] | +0.48 [−0.32, +1.25] |
| 0.95 | 벡터만 | −1.66 [−2.11, −1.23] | −0.12 [−0.53, +0.26] |
| 0.90 | BM25만 | −39.80 [−41.28, −38.37] | −1.70 [−3.17, −0.31] |
| 0.95 | BM25만 | −51.63 [−53.03, −50.22] | +1.34 [−0.97, +3.71] |

벡터 검색만 쓸 때와 비교하면 하이브리드 가중합은 LLM 호출을 0.90 목표에서 932회에서 889회로,
0.95 목표에서 1,757회에서 1,684회로 줄였습니다. 줄어든 폭은 1–2%p로 작고, 재사용 정답률 차이의 구간은 0을 포함합니다.
BM25만 쓸 때와의 차이는 40–52%p입니다.

0.90 목표에서 dev로 고른 임계값을 test에 적용하자 벡터와 하이브리드의 정답률이 88.5%, 89.0%로 목표보다 조금 낮았습니다.
LLM 호출 비율의 절댓값은 데이터 구성에 따라 달라집니다. CLINC150은 의도마다 저장 질문이 100개씩 있어
재사용할 곳이 많은 편이므로, 다른 질문 분포에서는 비율이 크게 다를 수 있습니다. 비교에 쓸 수 있는 것은 방법 사이의 차이입니다.

### ELL Stack Exchange (보조)

영어 학습 질문에 더 가까운 데이터이지만, 어느 방법도 dev에서 재사용 정답률 0.90에 이르지 못해
모든 방법이 질문 전부를 LLM에 보내는 결과가 나왔습니다. test에서 재사용 30건 이상인 지점 중 가장 높은
정답률도 벡터 검색의 38.7%였습니다.

| 방법 | 중복 질문의 1등 후보 정답률 (test) |
|---|---|
| BM25만 | 4.9% |
| 벡터만 | 17.1% |
| 하이브리드 RRF | 10.7% |
| 하이브리드 가중합, α=0.5 | 17.3% |

중복 링크는 대표 질문 하나를 가리키는 경우가 많고, 저장소에는 링크가 없지만 내용이 비슷한 질문이 많습니다.
이런 질문이 1등으로 올라와도 오답으로 셉니다. 이 데이터로는 방법 간 우열을 판단하지 않았습니다.
전체 수치는 [docs/results/ell.json](docs/results/ell.json)에 있습니다.

## Limitations

- all-MiniLM-L6-v2의 학습 데이터에는 Stack Exchange 중복 질문 쌍이 포함되어 있습니다. ELL 결과는 오염되었을 수 있습니다.
  모델 카드의 학습 데이터 목록에 CLINC150은 없습니다.
- CLINC150은 영어 학습 데이터가 아니라 가상 비서 질의입니다. 저장된 답은 의도별 자리표시 문장이고,
  재사용 정답 여부는 의도가 맞았는지로만 판정합니다.
- LLM이 만든 답의 품질은 평가하지 않았습니다.
- 임베딩 모델 하나, 데이터 하나에서 나온 결과이고 실행도 1회입니다.
- `AnswerReuseService`는 새 답을 저장할 때마다 검색 인덱스를 다시 만듭니다. 데모 규모용 구현입니다.

## Tests

```sh
uv run --locked --package hybrid-answer-reuse pytest hybrid_answer_reuse -q
```

작은 가짜 데이터와 해시 임베딩으로 검색, 서비스, 지표, 데이터 변환, LLM 클라이언트를 확인합니다.
GitHub Actions(`.github/workflows/ci.yml`)에서도 같은 테스트와 해시 임베딩 데모를 실행합니다.

## Data and Licenses

데이터와 모델 가중치는 저장소에 넣지 않습니다. 내려받은 파일은 Git에서 제외된 `.local-data/hybrid_answer_reuse/`에
저장되며, `ANSWER_REUSE_DATA_DIR`로 위치를 바꿀 수 있습니다.

| 자료 | 출처 | 라이선스 |
|---|---|---|
| CLINC150 | [clinc/oos-eval](https://github.com/clinc/oos-eval) `data_full.json`, 커밋 `828f809` 고정 | CC BY 3.0 |
| ELL Stack Exchange | [Stack Exchange Data Dump](https://archive.org/details/stackexchange) `ell.stackexchange.com.7z` (2024-04) | 게시물별 CC BY-SA 2.5/3.0/4.0 |
| all-MiniLM-L6-v2 | [Hugging Face](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache-2.0 |
| py7zr (ELL 압축 해제) | PyPI | LGPL-2.1-or-later |

CLINC150 인용: Stefan Larson et al. 2019. *An Evaluation Dataset for Intent Classification and Out-of-Scope Prediction.* EMNLP-IJCNLP.
Stack Exchange 글은 재배포하지 않으며, `docs/results/`에는 집계 수치만 있습니다.
