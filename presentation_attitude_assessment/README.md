# Presentation Attitude Assessment

[English](README.en.md)

발표 영상 하나에서 얼굴과 손 랜드마크를 뽑아, 영상 전체의 발표 태도를 적절 또는 부적절로 분류합니다.
크레버스에서 했던 일을 바탕으로 다시 구현했습니다. 회사 코드나 데이터, 가중치는 없습니다.

## 실행

영상 없이 합성 좌표를 만들어 작은 GRU를 CPU에서 3 epoch 학습해 봅니다.

```sh
uv sync --locked
uv run --locked presentation-training-smoke \
  --output .local-data/presentation-attitude/demo
```

```text
epoch 1: train=0.729900 validation=0.554458
epoch 2: train=0.506110 validation=0.388161
epoch 3: train=0.354907 validation=0.280806
Synthetic pipeline check complete: 6 optimizer steps; no attitude performance claim.
```

두 클래스는 합성 숫자 패턴이라 이 결과로 실제 발표 태도 성능을 말할 수는 없습니다.
영상 업로드 서버, 학습, 평가 명령은 [실행 방법](docs/PIPELINE.md#실행-방법)에 있습니다.

## 결과

FFmpeg로 5fps로 읽은 프레임에서 MediaPipe 랜드마크를 뽑고, 얼굴 중심을 빼고 얼굴 크기로 나눈 뒤 3프레임 이동평균을 겁니다.
아래는 같은 프레임을 1.4배 확대해 MediaPipe를 따로 돌렸을 때 왼손 검지 끝 좌표입니다.

![같은 프레임의 원본과 확대 이미지에서 추출한 좌표 및 정규화 전후 비교](docs/assets/landmark-normalization.png)

| 입력 이미지 | 정규화 전 `(X, Y)`, 픽셀 | 정규화 후 `(X, Y)` |
|---|---:|---:|
| 원본 1.00배 | (449.8, 177.1) | (1.82, 1.10) |
| 확대 1.40배 | (500.8, 202.0) | (1.85, 1.14) |

정규화 전에는 크기와 위치가 달랐던 좌표가 정규화 후에는 거의 겹쳤습니다.
손도 얼굴과 같은 값으로 나누니까 얼굴에 대한 손의 상대 위치는 그대로 남습니다.
이동평균은 실제 제품을 개발할 때도 입력 좌표의 잔떨림을 줄이는 데 도움이 됐습니다. 검출이 빠진 프레임은 임의로 채우지 않습니다.

서버는 기본으로 특징 추출까지만 합니다. 적절과 부적절을 판정하려면 실제 태도 데이터로 학습한 체크포인트가 있어야 합니다.

처리 흐름 그림과 계산식, 모델 입력, 코드 위치는 [docs/PIPELINE.md](docs/PIPELINE.md)에, 세부 가이드는 [docs/README.md](docs/README.md)에 있습니다.
좌표와 그림은 [MIT OpenCourseWare 9.00SC 강의](https://ocw.mit.edu/courses/9-00sc-introduction-to-psychology-fall-2011/resources/lecture-1-introduction/) 프레임에서 뽑았고 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)을 따릅니다.
