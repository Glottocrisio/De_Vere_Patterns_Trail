import json
from pathlib import Path

from cipher_test.config import ROOT


def test_targets_and_controls_absent_from_lm_training_when_present():
    meta = ROOT / "runs" / "_lm" / "train_meta.json"
    if not meta.exists():
        # Pipeline has not been trained yet; structural guarantee is the trainer's exclusion list.
        from cipher_test.coherence.train_lm import excluded_ids
        from cipher_test.ingest.targets import target_records
        from cipher_test.schema import TextRecord

        targets = target_records()
        dummy_ctrl = TextRecord.from_dict(
            {
                "id": "ctrl_x",
                "source": "x",
                "date": 1600,
                "genre": "dedication",
                "genre_evidence": "manual",
                "title_as_printed": "",
                "signature_as_printed": "",
                "author_attributed": "",
                "is_target": False,
                "layout_fidelity": "none",
                "groups": [],
            }
        )
        ids = excluded_ids(targets, [dummy_ctrl])
        assert "T1_sonnets_dedication" in ids
        assert "T2_to_the_reader" in ids
        assert "ctrl_x" in ids
        return
    payload = json.loads(meta.read_text(encoding="utf-8"))
    train = set(payload["train_ids"])
    hold = set(payload["hold_ids"])
    excluded_c = set(payload["excluded_controls"])
    excluded_t = set(payload["excluded_targets"])
    assert "T1_sonnets_dedication" in excluded_t
    assert "T2_to_the_reader" in excluded_t
    assert train.isdisjoint(excluded_c)
    assert train.isdisjoint(excluded_t)
    assert hold.isdisjoint(excluded_c)
    assert hold.isdisjoint(excluded_t)
