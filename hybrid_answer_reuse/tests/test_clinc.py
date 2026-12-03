"""Building the CLINC150 evaluation set from a miniature file written in the test."""

import json

from answer_reuse.data.clinc import ClincConfig, build_dataset


def test_clinc_stores_training_queries_and_marks_out_of_scope(tmp_path):
    """Training queries become the cache; out-of-scope queries have no stored answer."""
    data = {
        "train": [["what's 5 euros in yen", "exchange_rate"], ["convert dollars to won", "exchange_rate"],
                  ["play some jazz", "play_music"]],
        "val": [["euro to yen rate", "exchange_rate"]],
        "test": [["put on a song", "play_music"]],
        "oos_train": [["how tall is everest", "oos"]],
        "oos_val": [["who won the 1998 world cup", "oos"]],
        "oos_test": [["is coffee good for you", "oos"]],
    }
    path = tmp_path / "data_full.json"
    path.write_text(json.dumps(data))

    stored, incoming, stats = build_dataset(path, ClincConfig(stored_per_intent=1, seed=0))

    assert {s.group for s in stored} == {"exchange_rate", "play_music"}
    assert len(stored) == 2, "one stored query per intent"
    groups = {q.text: q.group for q in incoming}
    assert groups["euro to yen rate"] == "exchange_rate"
    assert groups["is coffee good for you"] is None
    assert stats["incoming_out_of_scope"] == 3
    assert {q.split for q in incoming} <= {"dev", "test"}
