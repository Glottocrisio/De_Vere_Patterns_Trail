from cipher_test.cipher import extract
from cipher_test.ingest.targets import t1_record
from cipher_test.tokenize import C_A, tokenize_record


def test_t1_fixture_tokens_positions_and_properties():
    rec = t1_record()
    tokens = tokenize_record(rec, C_A)
    assert len(tokens) == 30
    ext = extract(tokens, (6, 2, 4), start=0)
    assert ext.positions == [6, 8, 12, 18, 20, 24, 30]
    assert [t.upper() for t in ext.message] == [
        "THESE",
        "SONNETS",
        "ALL",
        "BY",
        "EVER",
        "THE",
        "FORTH",
    ]
    assert ext.key_sum == 12
    assert ext.exhaustion is True
    # 30 mod 12 = 6, next step is +2 → word 2, not word 6
    assert ext.closure is False
    assert 30 % 12 == 6
