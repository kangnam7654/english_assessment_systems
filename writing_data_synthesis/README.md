# Writing Data Synthesis

[English](README.en.md)

학년과 글 유형을 정해 주면 영어 글을 쓰고, 그 학년 루브릭으로 검수해 결과를 SQLite에 남기는 워크플로입니다.
크레버스에서 했던 글쓰기 데이터 생성 일을 바탕으로 다시 구현했습니다. 회사 코드나 비공개 학생 데이터는 없습니다.

## 실행

```sh
uv sync --locked
uv run --locked writing-mock-smoke \
  --data-dir .local-data/writing-data-synthesis/readme-demo
```

모델 서버 없이 6학년 논증문 한 편을 생성하고 검수한 뒤, 결과를 조회하고 SQLite를 다시 열어 보는 데까지 확인합니다.
실행하면 `execution_mode: mock`, 실행 ID, 결과 JSON 경로와 SQLite 경로가 출력됩니다.
Mock 글과 점수는 교육적인 품질이나 실제 데이터셋으로 쓸 만한지를 보여 주지 않습니다.

## 루브릭

유치원부터 12학년까지 학년별 파일 13개에 학년과 글 유형 조합 39개가 들어 있습니다.

| 학년 | 글 유형 |
|---|---|
| K–5 | 의견문, 정보문, 서사문 |
| 6–12 | 논증문, 정보문, 서사문 |

내용, 구성, 표현, 문법을 각각 1–4점으로 매기고, 출처 사용은 과제가 요구할 때만 봅니다.
코드가 항목마다 0–100 표시값으로 바꾸지만 총점은 아니고, 학년끼리 실력을 비교하는 점수도 아닙니다.

검수자는 생성자와 같은 과제와 루브릭을 받지만, 생성자에게 준 목표 수준은 모릅니다.
모델 응답은 Pydantic으로 확인하고, 화면에 보여 줄 값은 코드가 계산합니다.
실제 모델은 OpenAI 호환 SDK로 붙일 수 있는데, 실제 모델이 쓴 글의 품질과 평가 신뢰도는 이 저장소에서 확인하지 않았습니다.
지금은 생성과 평가를 한 번 하거나 입력된 글을 평가하는 데까지 구현돼 있고, 결과 채택, 재생성 규칙, 데이터셋 일괄 내보내기는 아직 없습니다.

처리 흐름, 로컬 UI와 API, 실제 모델 연결 설정은 [docs/DESIGN.md](docs/DESIGN.md)에, 학년별 평가표는 [criteria/README.md](criteria/README.md)에 있습니다.
루브릭은 UEN, Smarter Balanced, Oregon 루브릭과 CCSS를 참고해 재구성했고, 출처와 이용 조건은 [재구성 근거](docs/rubric-evidence/README.md#원본-보관과-저작권)에 있습니다.
