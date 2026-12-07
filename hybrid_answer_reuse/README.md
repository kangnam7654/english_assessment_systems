# Hybrid Answer Reuse

[English](README.en.md)

비슷한 질문에 이미 답한 적이 있으면 그 답을 다시 쓰고, 처음 보는 질문만 LLM에 보내는 검색 모듈입니다.
크레버스에서 BM25와 벡터 검색을 섞어 LLM 호출을 줄였던 일을 공개 데이터로 다시 만들어 봤습니다. 회사 코드나 데이터는 없습니다.

## 실행

```sh
uv sync --locked
uv run --locked answer-reuse-demo
```

```text
[cache] score=0.581  Should I write 'a hour' or 'an hour'?
[cache] score=0.495  present perfect: 'since' or 'for' before a year?
[llm  ] score=0.098  How do I pronounce the word 'colonel'?
[cache] score=0.556  What's the meaning of 'break the ice'?
[cache] score=0.582  how is 'colonel' pronounced
[llm  ] score=0.112  Is 'irregardless' a real word?
LLM calls: 2 of 6 questions
```

API 키 없이 돌아갑니다. LLM 자리에는 호출 수만 세는 Mock이 들어 있습니다.

## 결과

CLINC150 test 4,399문항에서 재사용한 답의 정답률을 90%에 맞췄을 때, LLM으로 간 질문 비율입니다.

| 방법 | LLM 호출 |
|---|---|
| BM25만 | 60.0% |
| 벡터만 | 21.2% |
| 하이브리드 RRF | 74.7% |
| 하이브리드 가중합 | 20.2% |

벡터 검색만 써도 거의 같았고, 하이브리드가 앞선 건 1%p 정도입니다.
RRF는 1등 후보를 가장 잘 맞혔지만(89.0%) 점수가 순위만 담고 있어서 임계값을 걸 수가 없었습니다.

BM25 점수는 질문별로 받을 수 있는 최대 점수로 나눠서 코사인과 더했습니다. 후보끼리 min-max를 하면 1등이 늘 1이 돼서 거를 수가 없습니다.
불용어는 지우지 않았습니다. 학습자는 a/an, in/on/at 같은 걸 자주 묻습니다.

ELL Stack Exchange로도 돌려 봤는데 어느 방법도 정답률 90%에 닿지 못했습니다.
데이터 분할, 구간 추정, 재현 명령은 [docs/EXPERIMENT.md](docs/EXPERIMENT.md)에 따로 뒀습니다.

데이터 라이선스는 CLINC150이 CC BY 3.0, ELL Stack Exchange 글이 CC BY-SA이고, 자세한 건 [데이터와 라이선스](docs/EXPERIMENT.md#데이터와-라이선스)에 있습니다.
