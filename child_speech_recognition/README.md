# Child Speech Recognition

[English](README.en.md) | [결과](#결과) | [실험 기록](docs/EXPERIMENTS.md) | [공통 디렉터리 구조](../docs/repository_structure.md)

## 소개

한국 아동이 말한 영어를 더 정확히 받아쓰도록 Parakeet을 파인튜닝했습니다.

크레버스에서 했던 아동 영어 전사 개선 업무를 AI Hub 음성으로 새로 실험해 다시 구현한 것으로, 아래 수치는 당시 회사 시스템의 성능이 아니며 회사 코드와 내부 데이터, 가중치도 들어 있지 않습니다.

## 빠른 실행

학습 환경을 설치하지 않아도 결과 수치는 볼 수 있습니다. 모노레포 루트에서 실행하세요.

```sh
python3 -m json.tool child_speech_recognition/results/test.json
```

`before.wer`의 0.14448이 14.45%, `after.wer`의 0.08497이 8.50%입니다.
음성 파일과 학습된 모델은 저장소에 없습니다.

## 처리 흐름

```mermaid
flowchart LR
    A[AI Hub 음성·원본 라벨] --> B[라벨 검수·정제]
    B --> C[화자 그룹별 데이터 분리]
    C --> D[NeMo Parakeet 학습]
    D --> E[Validation으로 모델 선택]
    E --> F[고정 Test에서 전후 비교]
```

AI Hub 541 자유발화 음성의 라벨에서 오타와 불명확한 표식을 확인하고, 일부 음성은 로컬 Whisper 전사와 맞춰 봤습니다.
그다음 음성을 화자 그룹별로 나눠 Parakeet TDT 0.6B v2를 NVIDIA NeMo로 학습했습니다. 학습 루프는 PyTorch로 작성했고 옵티마이저는 AdamW입니다.
0.25 epoch마다 Validation WER를 재서 가장 낮은 모델을 골랐고, 학습 전후 WER와 CER은 같은 Test 음성과 정답, 같은 텍스트 정규화로 비교했습니다.

### 라벨 검수

전사문이 틀리면 모델은 틀린 문장을 정답으로 배웁니다. 그래서 학습 전에 원본 라벨의
오타와 `NNN` 같은 불명확한 표식을 확인했습니다. 일부 음성은 로컬 Whisper가 받아쓴
문장과도 비교했지만, 두 문장이 다르다는 이유만으로 라벨을 바꾸지는 않았습니다.
확실하지 않은 문장은 그대로 두고, `NNN`으로 표시된 녹음은 뺐습니다.

이 규칙을 [`asr-review-labels` 명령](src/child_speech/cli/review_labels.py)으로 정리했습니다.
`queue`는 다시 볼 라벨을 모으고, `apply`는 검토자가 승인한 수정만 반영합니다. 원본 ZIP은 건드리지 않습니다.

가상 예시로 보면, `I can spel.`은 오타로 확인되면 `spell`로 고치고 `NNN sees a rose.`는 정답을 알 수 없어 뺍니다.
`I saw a tree.`는 Whisper가 `I see a tree.`라고 받아써도 원문을 일단 유지합니다.
명령 사용법과 승인 파일 형식은 [라벨 검수 안내](docs/LABEL_REVIEW.md)에 적었습니다.

### 데이터와 모델

데이터는 [AI Hub 「학습용 아동 영어 음성 데이터」](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541)
공식 Validation 중 자유발화 음성과 라벨입니다. 아래 Train/Validation/Test는 이 일부를
직접 다시 나눈 것이고, AI Hub 공식 평가 세트가 아닙니다.

| 데이터 | 음성 수 | 길이 | 용도 |
|---|---:|---:|---|
| Train | 41,183개 | 58.87시간 | 모델 학습 |
| Validation | 5,178개 | 7.16시간 | 학습 중 모델 선택 |
| Test | 4,567개 | 7.41시간 | 선택한 모델의 최종 비교 |

3 epoch를 학습하는 동안 Validation WER가 가장 낮았던 2.75 epoch 모델(10.78%)을 골랐습니다.
Test는 모델을 고른 뒤 학습 전후를 비교할 때만 썼습니다. Test 점수를 보고 모델을 고르면
최종 성능이 실제보다 좋아 보일 수 있습니다. 목표로 잡았던 Validation WER 10%
미만에는 못 미쳤습니다. 자세한 설정은 [실험 기록](docs/EXPERIMENTS.md)에 있습니다.

## 결과

같은 Test 음성 4,567개에서 단어 오류율(WER)이 14.45%에서 8.50%로 내려갔습니다.

![새 AI Hub 실험 결과 요약. 같은 Test 음성 4,567개에서 WER가 학습 전 14.45%, 학습 후 8.50%. 공개된 모델 출력 예시 두 개: 좋아진 예 "Grandpa's house is in Soul." → "Grandpa's house is in Seoul"(단어 오류 1 → 0), 나빠진 예 "And Grandpa read me a book." → "And grandpa reads me a book"(단어 오류 0 → 1). 무작위 표본이 아닌 예시입니다.](docs/assets/asr-results-overview.svg)

그림은 공개된 [Test 결과](results/test.json)와 [전사 예시](results/examples.json)만 가지고 만들었습니다.

| 지표 | 학습 전 | 학습 후 |
|---|---:|---:|
| 단어 오류율 WER ↓ | 14.45% | 8.50% |
| 문자 오류율 CER ↓ | 8.14% | 4.54% |

WER는 정답과 비교해 잘못 쓴 단어, 빠뜨린 단어, 더 쓴 단어의 비율입니다.
이번 결과에서 단어 오류는 상대적으로 41.2% 줄었습니다.
[정확한 수치](results/test.json) | [Validation 기록](results/validation.json)

### 실제 전사 예시

| 학습 전 | 학습 후 | 학습 전 단어 오류 | 학습 후 단어 오류 |
|---|---|---:|---:|
| Grandpa's house is in Soul. | Grandpa's house is in Seoul | 1 | 0 |
| And Grandpa read me a book. | And grandpa reads me a book | 0 | 1 |

좋아진 예 하나와 나빠진 예 하나를 골랐습니다. 무작위 표본이 아니니 전체 성능은
위 Test WER로 봐야 합니다. 정답은 데이터셋에 들어 있는 라벨입니다.
[다른 예시와 고른 방법](results/examples.json)

이 수치는 AI Hub 공식 벤치마크 점수가 아닙니다. 이전 실험에서도 같은 Test 데이터를
본 적이 있어서 완전히 새로운 외부 데이터로 잰 결과도 아닙니다. 화자는 메타데이터로
구분했고, 실제로 다른 사람인지까지는 확인하지 못했습니다.

## 실행 방법

### 준비물

학습하려면 Linux/CUDA와 NeMo가 설치된 별도 환경, 그리고 접근 권한을 받은 AI Hub 음성이 필요합니다.
공통 Python 환경에는 NeMo를 설치하지 않습니다.
먼저 [전용 환경 설치와 고정 데이터 분할 준비](docs/EXPERIMENTS.md#run-the-code)를 따라 하세요.

### 데이터 준비

1. 위 [AI Hub 데이터셋](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541) 이용 권한을 받은 뒤,
   이 실험에 쓴 공식 Validation 자유발화 라벨 `VL_eng_free_01.zip`과 음성
   `VS_eng_free_01.zip`을 `.local-data/aihub541/`에 둡니다.
2. [라벨 검수 절차](docs/LABEL_REVIEW.md)대로 후보를 확인하고 승인한 수정만 적용합니다.
   결과로 `eligible.jsonl`과 `excluded.jsonl`이 나오고, 이 단계에서는 아직 Train/Validation/Test가
   만들어지지 않습니다.
3. 학습에는 화자 그룹별로 나눈 `splits/{train,validation,test}.jsonl`이 필요합니다.
   기존 실험에서는 화자 메타데이터와 음성 해시 중복을 확인하고 약 80:10:10으로 직접
   나눴습니다. 그때의 승인 파일과 고정 분할 목록은 공개하지 않았고, 공개된 검수 스크립트는
   분할을 만들지 않습니다. 새 데이터로 나누면 별도 실험으로 기록해야 합니다.

### 학습과 테스트

전용 환경과 데이터를 갖춘 CUDA 호스트에서 저장소 루트를 기준으로 실행합니다.
`ASR_DATA_DIR`에는 원본 음성 ZIP과 기록해 둔 `splits/{train,validation,test}.jsonl`이 있어야 하고,
출력 디렉터리는 새 실험용으로 지정합니다.

```sh
export ASR_DATA_DIR="$PWD/.local-data/aihub541"
export ASR_RUN_DIR="$PWD/.local-data/asr-nemo-reproduction"
.local-data/asr-nemo-venv/bin/python -m child_speech.cli.train
.local-data/asr-nemo-venv/bin/python -m child_speech.cli.evaluate_test
```

두 번째 명령은 Validation으로 모델을 고른 다음에 실행합니다.
데이터와 분할 목록, 체크포인트를 공개하지 않으니 저장소만으로 같은 학습 수치를 재현할 수는 없습니다.

<details>
<summary>권한이 있는 음성으로 로컬 청취 예시 만들기</summary>

학습 전후 예측 파일도 준비한 뒤 실행합니다.

```sh
uv pip install --python .venv/bin/python --no-deps -e child_speech_recognition
.venv/bin/python -m child_speech.cli.build_examples \
  --before .local-data/asr-nemo/test-0.jsonl \
  --after .local-data/asr-nemo/test-28314.jsonl \
  --audio-zip .local-data/aihub541/VS_eng_free_01.zip \
  --private-output .local-data/asr-listening \
  --public-output child_speech_recognition/results/examples.json
```

만들어진 `.local-data/asr-listening/index.html`을 로컬 브라우저에서 엽니다.
이 HTML에는 원본 음성이 들어 있으므로 공개하지 않습니다.

</details>

## 코드 둘러보기

Python 코드는 [`src/child_speech`](src/child_speech)에 있습니다.
음성과 모델 로딩은 [`common/`](src/child_speech/common), 라벨 후보와 승인 처리는 [`data/`](src/child_speech/data),
파인튜닝은 [`training/`](src/child_speech/training), 고정 Test 평가는 [`evaluation/`](src/child_speech/evaluation)에 있습니다.
전후 비교와 결과 그림, 로컬 청취 페이지는 [`reporting/`](src/child_speech/reporting)이 만들고, 실행 명령은 [`cli/`](src/child_speech/cli)에 있습니다.

공개해도 되는 집계 지표는 [`results/`](results)에, 실험 조건은
[`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md)에 있습니다.

## 검사

ML 의존성 없이 결과와 전사 예시를 다루는 코드를 검사합니다. 저장소 루트에서 실행하세요.

```sh
PYTHONPATH=child_speech_recognition/src python3 -m unittest discover -s child_speech_recognition/tests -v
```

결과 그림이 공개 JSON과 맞는지도 확인합니다. `--check`를 빼면 그림을 다시 만듭니다.

```sh
PYTHONPATH=child_speech_recognition/src python3 -m child_speech.reporting.results_overview --check
```

모델 출처: [Parakeet 모델과 라이선스](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2)

[← 모노레포로 돌아가기](../README.md)
