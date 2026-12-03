# Writing Data Synthesis

[English](README.en.md) | [빠른 실행](#빠른-실행) | [학년별 루브릭](criteria/README.md) | [공통 디렉터리 구조](../docs/repository_structure.md)

## 소개

학년과 글 유형을 정해 요청하면 그에 맞는 영어 글을 만들고, 해당 루브릭으로 검수합니다.

크레버스에서 했던 글쓰기 데이터 생성 업무를 바탕으로 다시 구현한 포트폴리오이고, 회사 코드와 비공개 학생 데이터는 들어 있지 않습니다.
생성부터 검수, 저장까지는 고정된 Mock 응답으로 돌려 볼 수 있습니다.

## 빠른 실행

[uv](https://docs.astral.sh/uv/)를 설치하고 모노레포 루트에서 실행하세요.
모델 서버 없이 6학년 논증문 한 편을 생성하고 검수한 뒤, 결과를 조회하고 SQLite를 다시 열어 보는 데까지 확인합니다.

```sh
uv sync --locked
uv run --locked writing-mock-smoke \
  --data-dir .local-data/writing-data-synthesis/readme-demo
```

입력은 학교 정원을 다룬 가상 과제와 지문, 그리고 6학년 논증문 루브릭입니다.
실행하면 `execution_mode: mock`, 실행 ID, 결과 JSON 경로와 SQLite 경로가 출력됩니다.
`POST /run`으로 요청을 넣고 Mock 생성과 Mock 검수를 거쳐 SQLite에 저장한 다음, `GET /runs/{id}`로 다시 읽어 오는 데까지 확인합니다.
Mock 글과 점수는 교육적인 품질이나 실제 데이터셋으로 쓸 만한지를 보여 주지 않습니다.

## 처리 흐름

```mermaid
flowchart LR
    A[학년 · 글 유형 · 과제] --> B[해당 학년 루브릭 선택]
    B --> C{실행 모드}
    C -->|글 생성| D[생성자]
    C -->|기존 글 평가| E[입력된 글]
    D --> F[검수자]
    E --> F
    F --> G[점수 검증 · 표시값 계산]
    G --> H[결과 · 상태 저장]
```

유치원부터 12학년까지 학년별 파일 13개 가운데 하나에서 요청한 글 유형의 루브릭을 꺼냅니다.
생성과 검수는 OpenAI 호환 SDK 어댑터로 하거나, 네트워크가 필요 없는 Mock으로 돌립니다.
모델 응답은 Pydantic으로 확인하고, 화면에 보여 줄 값은 코드가 계산합니다.
FastAPI로 받은 요청과 단계별 상태는 SQLite에 남고, 로컬 UI는 Next.js로 만들었습니다.

### 학년별 루브릭

13개 학년 파일에 학년과 글 유형 조합이 모두 39개 들어 있습니다.
6학년 논증문을 요청하면 6학년 파일에서 논증문 루브릭을 고르는 식입니다.
K–5는 의견문, 정보문, 서사문을, 6–12학년은 논증문, 정보문, 서사문을 지원합니다.
[학년별 평가표](criteria/README.md) | [출처와 재구성 과정](docs/rubric-evidence/README.md)

내용, 구성, 표현, 문법을 각각 1–4점으로 매깁니다.
출처 사용은 과제가 요구할 때만 평가하고, 코드가 항목마다 0–100 표시값으로 바꿉니다.
이 값은 총점이 아니고, 학년끼리 실력을 비교하는 점수도 아닙니다.

### 생성자와 검수자가 받는 정보

생성자는 과제, 선택한 학년과 글 유형의 루브릭, 목표 수준, 필요한 지문을 받습니다. 이미 작성된 글은 받지 않습니다.
검수자는 같은 과제와 루브릭, 작성된 글, 필요한 지문을 받고, 생성자에게 준 목표 수준은 모릅니다.

평가만 요청하면 생성자를 건너뛰고 입력된 글을 바로 검수합니다.
돌아온 점수와 상태를 검사한 뒤 실행 단계마다 스냅샷을 저장합니다.

## 실행 방법

### 준비물

Python 3.13과 [uv](https://docs.astral.sh/uv/)가 필요하고, 루트에서 `uv sync --locked`를 실행해 둡니다.
로컬 UI에는 Node.js와 npm이, 실제 모델 연결에는 OpenAI 호환 Chat Completions 서버와 쓸 모델이 있어야 합니다.

### 서버

모노레포 루트에서 UI 의존성을 설치하고 Mock API와 UI를 같이 띄웁니다.

```sh
npm ci --prefix writing_data_synthesis/frontend
uv run --locked writing-ui
```

[localhost:18742](http://127.0.0.1:18742)에서 가상 예시를 채워 실행해 볼 수 있습니다.
API는 18741 포트에서 돌고, Ctrl+C를 누르면 둘 다 꺼집니다.
포트가 이미 쓰이고 있으면 `--api-port`, `--ui-port`로 바꾸세요.
이 명령은 Mock 모드로 실행됩니다.

### API

| 경로 | 결과 |
|---|---|
| `POST /run` | 글 생성과 평가, 또는 입력 글 평가 |
| `GET /runs/{run_id}` | 저장된 글, 평가, 실행 상태 조회 |
| `GET /criteria?family=project` | 39개 학년과 글 유형 조합 조회 |
| `GET /runtime` | Mock 또는 실제 모델 연결 모드 확인 |

데모 요청에는 `rubric_id: "project-writing-v1"`, `us_6` 같은 학년, 지원하는 `genre`, 과제 설명 `user_prompt`를 넣습니다.
생성 모드에서는 `level`을, 평가 전용 모드에서는 `essay`를 더 넣습니다.
논증문에는 `source_passages`가 있어야 합니다.

<details>
<summary>실제 모델 연결 설정</summary>

API를 직접 실행할 때 `WDS_LLM_MODE=openai`를 주고, 연결할 서버의
`WDS_LLM_BASE_URL`, `WDS_LLM_MODEL`, `WDS_LLM_API_KEY`를 설정합니다.
기본 주소는 `http://localhost:11434/v1`입니다.
OpenAI SDK의 텍스트 Chat Completions 형식으로 요청하고,
일반 `OPENAI_API_KEY`와 `OPENAI_BASE_URL` 환경변수는 읽지 않습니다.
UI 실행 명령 `writing-ui`는 실제 모델 설정이 있어도 Mock을 씁니다.

실제 모델이 쓴 글의 품질과 평가 신뢰도는 이 저장소에서 확인하지 않았습니다.
실행 상태는 SQLite에 남지만, 중단된 실행을 자동으로 다시 시작하지는 않습니다.

</details>

## 코드 둘러보기

Python 코드는 [`src/writing_synthesis`](src/writing_synthesis)에 있습니다.
실행 순서는 [`workflows/`](src/writing_synthesis/workflows), 글 생성과 검수는 [`agents/`](src/writing_synthesis/agents),
학년별 루브릭 선택은 [`criteria/`](src/writing_synthesis/criteria)에서 보면 됩니다.
모델 연결과 Mock은 [`llm/`](src/writing_synthesis/llm), API와 상태 저장은 [`api/`](src/writing_synthesis/api)와 [`storage/`](src/writing_synthesis/storage),
요청과 평가 스키마는 [`schemas/`](src/writing_synthesis/schemas)에 있습니다.

실행에 쓰는 루브릭은 [`criteria/grades/`](criteria/grades)에,
사람이 읽는 평가표와 출처는 [루브릭 안내](criteria/README.md)에 있습니다.

## 검사

모노레포 루트에서 실행합니다.

```sh
uv run --locked python -m unittest discover -s writing_data_synthesis/tests -t writing_data_synthesis -q
uv run --locked writing-materialize-rubrics --check
```

학년과 글 유형 선택, 점수 형식, 생성자와 검수자의 입력 분리, 실패 기록, 저장 후 조회를 검사합니다.
지금은 생성과 평가를 한 번 하거나 입력된 글을 평가하는 데까지 구현돼 있습니다.
결과 채택, 재생성 규칙, 데이터셋 일괄 내보내기는 아직 없습니다.

[← 모노레포로 돌아가기](../README.md)
