# English Assessment Systems

[English](README.en.md)

크레버스에서 했던 일 네 가지를 공개 데이터와 새 코드로 다시 만든 저장소입니다. 회사 코드나 내부 데이터, 학습 가중치는 없습니다.
수치는 모두 이 저장소를 위해 새로 돌린 실험에서 나왔습니다.

## 프로젝트

### [Presentation Attitude Assessment](presentation_attitude_assessment/README.md)

발표 영상에서 얼굴과 손 랜드마크를 뽑아 영상 전체의 발표 태도를 분류합니다.
FFmpeg, MediaPipe, PyTorch GRU, FastAPI로 만들었고, 영상 없이 합성 좌표로 학습과 평가를 돌려 볼 수 있습니다.

### [Writing Data Synthesis](writing_data_synthesis/README.md)

학년과 글 유형을 정해 주면 영어 글을 쓰고 그 학년 루브릭으로 검수합니다.
유치원부터 12학년까지 39개 루브릭 조합이 있고, 모델 서버 없이 Mock으로 돌려 볼 수 있습니다.

### [Child Speech Recognition](child_speech_recognition/README.md)

한국 아동의 영어 음성에 맞춰 NVIDIA NeMo로 Parakeet TDT를 파인튜닝했습니다.
AI Hub 음성으로 만든 고정 Test에서 WER가 14.45%에서 8.50%로 내려갔습니다. 음성과 정답 파일은 재배포하지 않습니다.

### [Hybrid Answer Reuse](hybrid_answer_reuse/README.md)

비슷한 질문에 이미 답한 적이 있으면 그 답을 다시 쓰고, 처음 보는 질문만 LLM에 보냅니다.
BM25와 임베딩 점수를 섞어 판단하고, 공개 데이터 CLINC150으로 검색 방법별 LLM 호출 비율을 비교했습니다.

## 실행

[uv](https://docs.astral.sh/uv/)를 설치하고 저장소 루트에서 공통 환경을 준비합니다.

```sh
uv sync --locked
```

발표 태도, 글쓰기, 답변 재사용은 Python 3.13과 `uv.lock`을 함께 쓰고, 바로 돌려 볼 명령은 각 설명서의 실행 절에 있습니다.
아동 ASR 학습만 별도 CUDA 환경에서 돌립니다.
[공통 Python 환경](docs/python_environment.md) | [디렉터리 구조](docs/repository_structure.md)

[MIT License](LICENSE). 외부 데이터와 영상에는 각각 원본의 이용 조건이 적용됩니다.
