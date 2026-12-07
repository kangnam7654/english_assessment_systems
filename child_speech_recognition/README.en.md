# Child Speech Recognition

[한국어](README.md)

I fine-tuned Parakeet TDT 0.6B v2 with NVIDIA NeMo to transcribe Korean children's English speech more accurately.
It rebuilds children's English transcription work I did at Creverse as a new experiment on AI Hub audio. No company code, data or weights are included.

## Run

You can look at the published metrics without the training environment. Run this from the monorepo root:

```sh
python3 -m json.tool child_speech_recognition/results/test.json
```

`before.wer` of 0.14448 is 14.45%, and `after.wer` of 0.08497 is 8.50%.
Audio and trained model weights are not in the repository.
Training needs a separate CUDA and NeMo environment and authorized AI Hub audio; the steps are under [How to run](docs/EXPERIMENTS.md#how-to-run).

## Results

Before and after fine-tuning, on the same 4,567 Test recordings.

| Metric | Before | After |
|---|---:|---:|
| WER | 14.45% | 8.50% |
| CER | 8.14% | 4.54% |

![Results overview of the new AI Hub experiment. Test WER on the same 4,567 Test recordings: 14.45% before fine-tuning, 8.50% after. One improved and one regressed transcript example, not a random sample.](docs/assets/asr-results-overview.svg)

Test was used only after picking the 2.75-epoch checkpoint, which had the lowest Validation WER (10.78%). The target of under 10% Validation WER was not reached.
Some labels were compared with local Whisper transcripts, but a disagreement alone didn't change a label. Recordings marked `NNN` were excluded.

Train/Validation/Test are my own speaker-group repartition of the free-speech part of AI Hub's official Validation set, and this is not an official AI Hub benchmark score.
The same Test data had been seen in earlier experiments, so it is not a fresh external holdout either.

Transcript examples, the data split, training settings and run steps are in [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).
Data source: [AI Hub children's English speech dataset](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541). The audio and reference files are not redistributed.
