# English Assessment Systems

[English](README.en.md) | [프로젝트](#프로젝트) | [빠른 실행](#빠른-실행) | [공통 디렉터리 구조](docs/repository_structure.md)

## 소개

발표 영상 분석, 영어 글쓰기 데이터 생성, 아동 영어 음성 인식, 답변 재사용 검색을 한 저장소에 모았습니다.

크레버스에서 했던 업무를 바탕으로 다시 구현한 포트폴리오이고, 회사 코드와 내부 데이터, 학습 가중치는 들어 있지 않으며 아래 수치는 모두 이 포트폴리오를 위해 새로 진행한 실험에서 나왔습니다.

네 프로젝트는 따로따로 봐도 됩니다. 발표 태도 평가, 글쓰기, 답변 재사용 모듈은
Python 3.13과 `uv.lock`을 함께 쓰고, 아동 ASR 학습만 별도 CUDA 환경에서 돌립니다.

## 프로젝트

### [Presentation Attitude Assessment](presentation_attitude_assessment/README.md)

발표 영상 하나에서 얼굴과 손 랜드마크를 뽑아 영상 전체의 발표 태도를 판정합니다.
FFmpeg로 프레임을 읽고, MediaPipe 좌표를 정규화하고 평활화한 뒤 PyTorch GRU에 넣습니다.
전처리 전후 비교 그림, 합성 데이터로 학습하고 평가하는 예제, FastAPI 업로드 데모가 있습니다.

### [Writing Data Synthesis](writing_data_synthesis/README.md)

학년과 글 유형을 정해 주면 영어 글을 쓰고 그 학년 루브릭으로 검수합니다.
유치원부터 12학년까지 39개 루브릭 조합 가운데 하나를 골라, 생성과 검수, 결과 저장을 Python 워크플로로 이었습니다.
모델은 OpenAI 호환 SDK로 연결하고, API는 FastAPI로 만들어 결과를 SQLite에 남깁니다. 모델 서버가 없어도 Mock API와 UI로 돌려 볼 수 있습니다.

### [Child Speech Recognition](child_speech_recognition/README.md)

한국 아동의 영어 음성에 맞춰 NVIDIA NeMo로 Parakeet TDT를 파인튜닝했습니다.
AI Hub 음성으로 만든 고정 Test에서 WER가 14.45%에서 8.50%로 내려갔습니다.
평가 수치와 전사 예시는 공개하고, 음성과 정답 파일은 재배포하지 않습니다.

[![새 AI Hub 실험 결과 요약. 같은 Test 음성 4,567개에서 WER가 학습 전 14.45%, 학습 후 8.50%. 좋아진 전사 예시와 나빠진 전사 예시를 하나씩 표시하며, 무작위 표본은 아닙니다.](child_speech_recognition/docs/assets/asr-results-overview.svg)](child_speech_recognition/README.md#결과)

[자세한 결과와 주의 사항](child_speech_recognition/README.md#결과)

### [Hybrid Answer Reuse](hybrid_answer_reuse/README.md)

이미 답한 질문과 가까운 질문이 오면 LLM을 부르지 않고 저장된 답을 다시 씁니다. 가까운지는 BM25와 sentence-transformers 임베딩 점수를 섞어 판단합니다.
공개 데이터 CLINC150에서 재사용 정답률 목표 0.90에 맞춘 임계값으로 비교했더니
LLM 호출 비율은 BM25만 60.0%, 벡터만 21.2%, 하이브리드 20.2%였습니다.
API 키 없이 Mock LLM으로 데모를 돌릴 수 있고, 실제 모델은 OpenAI 호환 SDK로 연결합니다.

## 빠른 실행

[uv](https://docs.astral.sh/uv/)를 설치하고 저장소 루트에서 공통 환경을 준비합니다.

```sh
uv sync --locked
```

바로 돌려 볼 수 있는 예제는 각 프로젝트 README에 있습니다.

| 프로젝트 | 시작할 곳 | 확인할 내용 |
|---|---|---|
| 발표 태도 평가 | [빠른 실행](presentation_attitude_assessment/README.md#빠른-실행) | 합성 좌표로 학습과 평가 |
| 글쓰기 데이터 생성 | [빠른 실행](writing_data_synthesis/README.md#빠른-실행) | Mock 생성과 검수, SQLite 저장 |
| 아동 음성 인식 | [결과와 실행 방법](child_speech_recognition/README.md#빠른-실행) | 공개된 Test 결과 |
| 답변 재사용 검색 | [빠른 실행](hybrid_answer_reuse/README.md#빠른-실행) | Mock LLM으로 재사용 판단과 호출 수 |

CUDA 학습 환경이나 실제 입력 데이터가 필요한 작업은 각 프로젝트 안내를 따르세요.
[공통 Python 환경](docs/python_environment.md) | [디렉터리 구조](docs/repository_structure.md)

## 저장소 구성

```text
presentation_attitude_assessment/   영상 전처리, 학습, 분석 API
writing_data_synthesis/             학년별 루브릭, 글 생성과 검수
child_speech_recognition/           아동 ASR 실험과 공개 결과
hybrid_answer_reuse/                BM25와 벡터를 결합한 검색, 답변 재사용 평가
docs/                               공통 환경과 폴더 구조 안내
```

[MIT License](LICENSE). 외부 데이터와 영상에는 각각 원본의 이용 조건이 적용됩니다.
