# Child Speech Recognition

[English](README.en.md)

한국 아동이 말한 영어를 더 정확히 받아쓰도록 Parakeet TDT 0.6B v2를 NVIDIA NeMo로 파인튜닝했습니다.
크레버스에서 했던 아동 영어 전사 개선 일을 AI Hub 음성으로 새로 실험해 다시 만들었습니다. 회사 코드나 데이터, 가중치는 없습니다.

## 실행

학습 환경 없이 공개한 결과 수치를 볼 수 있습니다. 모노레포 루트에서 실행합니다.

```sh
python3 -m json.tool child_speech_recognition/results/test.json
```

`before.wer`의 0.14448이 14.45%, `after.wer`의 0.08497이 8.50%입니다.
음성 파일과 학습된 모델은 저장소에 없습니다.
학습에는 CUDA와 NeMo가 설치된 별도 환경과 이용 권한을 받은 AI Hub 음성이 필요하고, 순서는 [실행 방법](docs/EXPERIMENTS.ko.md#실행-방법)에 적었습니다.

## 결과

같은 Test 음성 4,567개에서 학습 전후를 비교했습니다.

| 지표 | 학습 전 | 학습 후 |
|---|---:|---:|
| WER | 14.45% | 8.50% |
| CER | 8.14% | 4.54% |

![새 AI Hub 실험 결과 요약. 같은 Test 음성 4,567개에서 WER가 학습 전 14.45%, 학습 후 8.50%. 좋아진 전사 예시와 나빠진 전사 예시를 하나씩 표시하며, 무작위 표본은 아닙니다.](docs/assets/asr-results-overview.svg)

Test는 Validation WER가 가장 낮았던 2.75 epoch 모델(10.78%)을 고른 뒤에만 썼습니다. 목표로 잡았던 Validation WER 10% 미만에는 못 미쳤습니다.
일부 라벨은 로컬 Whisper 전사와 비교했지만, 다르다는 이유만으로 바꾸지는 않았습니다. `NNN`으로 표시된 녹음은 뺐습니다.

Train/Validation/Test는 AI Hub 공식 Validation 중 자유발화 부분을 화자 그룹별로 직접 다시 나눈 것이고, 이 수치는 AI Hub 공식 벤치마크 점수가 아닙니다.
이 Test는 이전 실험에서도 본 적이 있어서 처음 보는 외부 데이터로 잰 결과도 아닙니다.

전사 예시, 데이터 분할, 실행 순서는 [docs/EXPERIMENTS.ko.md](docs/EXPERIMENTS.ko.md)에, 학습 설정 전체는 [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)(영어)에 있습니다.
데이터 출처: [AI Hub 「학습용 아동 영어 음성 데이터」](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541). 음성과 정답 파일은 재배포하지 않습니다.
