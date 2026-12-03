# Presentation Attitude Assessment

[English](README.en.md) | [빠른 실행](#빠른-실행) | [문서](docs/README.md) | [공통 디렉터리 구조](../docs/repository_structure.md)

## 소개

발표 영상 하나를 받아 영상 전체의 발표 태도를 적절 또는 부적절로 분류합니다.
판단에는 얼굴과 손의 움직임만 씁니다.

크레버스에서 했던 업무를 바탕으로 다시 구현한 포트폴리오이고, 회사 내부 데이터와 코드, 가중치는 들어 있지 않습니다.

## 빠른 실행

[uv](https://docs.astral.sh/uv/)를 설치하고 모노레포 루트에서 실행하세요.
영상 없이 합성 좌표를 만들어 작은 GRU를 CPU에서 3 epoch 학습해 봅니다.

```sh
uv sync --locked
uv run --locked presentation-training-smoke \
  --output .local-data/presentation-attitude/demo
```

명령이 직접 합성 시퀀스 12개(학습 8개, 검증 4개)를 만들고, 따로 테스트 시퀀스 4개도 만듭니다.
시퀀스 하나는 `[8~20프레임, 1043]` 모양입니다. 기본 설정으로 돌리면 이렇게 나옵니다.

```text
epoch 1: train=0.729900 validation=0.554458
epoch 2: train=0.506110 validation=0.388161
epoch 3: train=0.354907 validation=0.280806
Synthetic pipeline check complete: 6 optimizer steps; no attitude performance claim.
```

모델은 `demo/training/best.pt`에, 학습 기록은 `demo/training/summary.json`에 저장됩니다.
여기서 나누는 두 클래스는 합성 숫자 패턴이라 이 결과로 실제 발표 태도 성능을 말할 수는 없습니다.
어떤 명령이든 `--output`에는 새 폴더를 지정하세요.

## 처리 흐름

```mermaid
flowchart LR
    A[영상] --> B[얼굴·손 랜드마크 추출]
    B --> C[정규화 · 이동평균]
    C --> D[GRU 분류기]
    D --> E[영상 전체 판정]
```

FFmpeg로 영상을 NumPy 배열로 읽으면서 5fps로 샘플링하고, MediaPipe로 랜드마크를 뽑습니다.
좌표는 얼굴을 원점으로 XY 정규화한 뒤 이동평균을 겁니다.
학습과 평가는 길이가 제각각인 영상을 받는 PyTorch GRU로 하고, F1과 ROC-AUC, 영상별 예측을 남깁니다.
서빙은 FastAPI로 영상을 올리고 분석 결과를 조회하는 형태입니다.

### 특징 추출 (얼굴과 손)

![원본 영상 프레임과 MediaPipe가 추출한 얼굴·손 랜드마크 비교](docs/assets/mediapipe-landmarks.png)

<sub>이미지 출처: <a href="https://ocw.mit.edu/courses/9-00sc-introduction-to-psychology-fall-2011/resources/lecture-1-introduction/">MIT OpenCourseWare, 9.00SC Lecture 1 (Fall 2011)</a>.
강의 프레임에 랜드마크와 설명을 추가한 이미지이며, <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>으로 제공합니다.</sub>

영상의 프레임마다 얼굴과 손의 좌표를 뽑습니다.
초록색 점이 얼굴 랜드마크 478개, 주황색 점이 손마다 21개씩인 손 랜드마크입니다.
위 그림은 실제 추출 결과 중 한 프레임이고, 분류기에는 각 점의 X, Y 좌표가 들어갑니다.

### 전처리

#### 1. 촬영 거리 영향을 줄이는 정규화

카메라에 가까우면 얼굴과 손이 크게, 멀면 작게 찍힙니다.
그래서 얼굴 중심을 빼고 얼굴 크기로 나눕니다.
얼굴과 양손을 같은 식으로 나누니까 얼굴에 대한 손의 상대 위치는 그대로 남습니다.

$$
\mathbf{p}' = \frac{\mathbf{p} - \mathbf{c}}{\sqrt{w_f h_f}}
$$

$\mathbf{p}$는 랜드마크의 픽셀 좌표, $\mathbf{c}$는 얼굴 영역의 중심입니다.
$w_f$, $h_f$는 얼굴 랜드마크를 둘러싼 영역의 너비와 높이입니다.

![같은 프레임의 원본과 확대 이미지에서 추출한 좌표 및 정규화 전후 비교](docs/assets/landmark-normalization.png)

같은 프레임을 1.4배 확대하고 두 이미지에서 MediaPipe를 따로 다시 돌려 봤습니다.
정규화 전에는 크기와 위치가 달랐던 좌표가 정규화 후에는 거의 겹칩니다.
아래 값은 그림에서 큰 점으로 표시한 왼손 검지 끝의 실제 좌표입니다.

| 입력 이미지 | 정규화 전 `(X, Y)` · 픽셀 | 정규화 후 `(X, Y)` |
|---|---:|---:|
| 원본 · 1.00배 | (449.8, 177.1) | (1.82, 1.10) |
| 확대 · 1.40배 | (500.8, 202.0) | (1.85, 1.14) |

<sub>위 MIT OpenCourseWare 강의 프레임을 확대하고, 재추출한 좌표를 시각화했습니다.
이 이미지도 <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>으로 제공합니다.</sub>

#### 2. 좌표 잔떨림을 줄이는 이동평균

같은 부위를 추적해도 랜드마크는 프레임마다 조금씩 튑니다.
정규화한 X, Y 좌표마다 이전, 현재, 다음 3프레임의 평균을 씁니다.
영상 전체를 한 번에 업로드받으니 다음 프레임도 볼 수 있습니다.

$$
\bar{\mathbf{p}}_t = \frac{\mathbf{p}'_{t-1} + \mathbf{p}'_t + \mathbf{p}'_{t+1}}{3}
$$

연속된 유효 좌표가 3개 있을 때만 평균을 냅니다.
검출이 빠졌거나 추적 구간이 끊기는 곳에서는 현재 좌표를 그대로 두고, 빠진 좌표를 임의로 채우지 않습니다.

![실제 오른손 랜드마크를 확대한 이동평균 전후 비교 GIF](docs/assets/landmark-smoothing.gif)

실제 영상에서 뽑은 오른손 좌표입니다. 왼쪽이 적용 전, 오른쪽이 이동평균 후이고 점선은 검지 끝이 지나간 경로입니다.
실제 제품을 개발할 때도 입력 좌표의 잔떨림을 줄이는 데 도움이 됐습니다.

[좌표값을 평균하는 계산 예시](docs/assets/landmark-smoothing.png)

<sub>위 MIT OpenCourseWare 강의의 추출 좌표를 시각화했습니다.
이 GIF와 계산 예시도 <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>으로 제공합니다.</sub>

[전처리 구현과 세부 규칙](docs/guides/preprocessing.md)

### 모델 입력

영상 하나는 시간순 좌표 시퀀스 `[T, 1043]`이 됩니다.
`T`는 샘플링한 프레임 수로, 1분짜리 영상이면 5fps에서 약 300프레임입니다.

한 프레임의 1,043개 값은 얼굴 X, Y 478 × 2 = 956개, 왼손 21 × 2 = 42개, 오른손 21 × 2 = 42개에
얼굴과 왼손, 오른손 특징을 쓸 수 있는지 표시하는 값 3개를 더한 것입니다.
쓸 수 없는 부위는 좌표를 0으로 채우고 사용 가능 표시도 0으로 둡니다.

길이가 다른 영상을 함께 학습할 때는 뒤쪽에 패딩을 붙여 `[B, T_max, 1043]`으로 묶습니다.
`B`는 한 번에 처리하는 영상 수, `T_max`는 그중 가장 긴 시퀀스의 길이입니다.
영상마다 실제 길이도 같이 넘기므로 GRU는 패딩 부분을 건너뜁니다.

```text
좌표 시퀀스 → GRU(hidden=32) → 마지막 상태 → Linear → 영상당 판정 1개
```

## 실행 방법

### 준비물

[uv](https://docs.astral.sh/uv/)와 Python 3.13이 있어야 하고, 의존성은 `uv sync --locked`로 설치합니다.
영상을 처리하려면 FFmpeg가 필요하며 `ffmpeg`, `ffprobe`가 `PATH`에 있어야 합니다.
업로드 UI를 빌드하려면 Node.js와 npm도 있어야 합니다.

아래 명령도 모두 모노레포 루트에서 실행합니다.

### 서버

터미널 1에서 UI를 빌드하고 업로드 API를 띄웁니다.

```sh
npm ci --prefix presentation_attitude_assessment/frontend
npm run build --prefix presentation_attitude_assessment/frontend
uv run --locked presentation-serve
```

터미널 2에서는 영상 분석 프로그램을 띄웁니다.

```sh
uv run --locked presentation-worker
```

[localhost:43187/ui/](http://127.0.0.1:43187/ui/)에서 영상을 올리면 됩니다.
분석이 끝나면 얼굴과 손의 검출률, 사용 가능한 특징 비율이 화면에 나옵니다.

기본 실행은 특징 추출 모드입니다. 적절과 부적절을 판정하려면 실제 태도 데이터로 학습한
체크포인트가 있어야 하고, 빠른 실행에서 만든 합성 학습 모델로는 안 됩니다.
[서빙 설정](docs/guides/serving.md)

### 학습

빠른 실행에서 만든 데이터로 Mac의 MPS에서 학습하는 예입니다.
`manifest.json`은 시퀀스 경로와 라벨, 학습/검증 구분을 적어 둔 데이터 목록입니다.

```sh
DEMO_DIR=.local-data/presentation-attitude/demo
uv run --locked presentation-train \
  --manifest "$DEMO_DIR/data/manifest.json" \
  --output "$DEMO_DIR/training-mps" \
  --epochs 3 --batch-size 4 --device mps
```

MPS가 없는 환경에서는 `--device cpu`로 바꾸세요.
실제 영상으로 학습하려면 특징 추출 결과와 검수한 태도 라벨로 데이터 목록을 만들어야 합니다.
[학습 데이터 형식과 설정](docs/guides/gru_training.md)

### 테스트

위 학습 단계에서 저장한 모델을 학습에 쓰지 않은 테스트 시퀀스 4개로 평가합니다.
`--device auto`는 MPS를 쓸 수 있으면 MPS를, 아니면 CPU를 고릅니다.

```sh
DEMO_DIR=.local-data/presentation-attitude/demo
uv run --locked presentation-evaluate \
  --checkpoint "$DEMO_DIR/training-mps/best.pt" \
  --manifest "$DEMO_DIR/test-data/manifest.json" \
  --training-manifest "$DEMO_DIR/data/manifest.json" \
  --output "$DEMO_DIR/evaluation" \
  --device auto
```

결과는 `demo/evaluation/`에 생깁니다. `summary.json`에 Accuracy, Precision, Recall, F1, ROC-AUC와 혼동행렬이,
`predictions.jsonl`에 시퀀스별 정답과 예측, 확률이, `misclassifications.jsonl`에 틀린 시퀀스가 들어갑니다.

이 예제의 지표는 합성 데이터에서 나온 값입니다. 실제 성능은 따로 모은 태도 라벨 데이터로 평가해야 합니다.
[성능 평가와 결과 읽기](docs/guides/evaluation.md)

<details>
<summary>CLI로 내 영상의 특징만 추출하기</summary>

입력 경로를 본인 영상으로 바꿔 실행합니다.

```sh
uv run --locked presentation-process /path/to/video.mp4 \
  --output .local-data/presentation-attitude/my-video \
  --fps 5 --window 3
```

처음 실행하면 MediaPipe 모델을 내려받고 확인합니다.
프레임별 좌표는 `sequence.jsonl`에, 처리 요약은 `summary.json`에 저장됩니다.
[출력 형식](docs/guides/whole_video_pipeline.md)

</details>

## 코드 둘러보기

Python 코드는 [`src/presentation_attitude`](src/presentation_attitude)에 있습니다.
모델과 추론은 [`models/`](src/presentation_attitude/models), 데이터와 전처리는 [`data/`](src/presentation_attitude/data),
전체 실행 순서는 [`pipelines/`](src/presentation_attitude/pipelines)에서 보면 됩니다.
영상 입력과 추적은 [`vision/`](src/presentation_attitude/vision), API와 워커는 [`serving/`](src/presentation_attitude/serving)에 있습니다.

더 자세한 내용은 [구조와 공개 인터페이스](docs/guides/python_structure.md), [라벨링 가이드](docs/guides/presentation_attitude.md),
[데이터 확보 현황](docs/data/data_access_review.md)에 있습니다. 상세 가이드는 지금 한국어로만 쓰여 있습니다.

## 검사

```sh
uv run --locked python -m unittest discover -s presentation_attitude_assessment/tests -v
```

2026-09-26에 돌렸을 때 테스트 75개가 통과했습니다.
영상 입력, 전처리, 학습, 평가, 작업 처리를 검사합니다.
[검사 상세와 lint 명령](docs/guides/python_structure.md#검사-명령)

[← 모노레포로 돌아가기](../README.md)
