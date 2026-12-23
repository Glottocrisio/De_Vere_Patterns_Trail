from cipher_test.cipher import closure_equivalent_to_n_mod_s, extract


def test_extraction_formula_and_stop():
    tokens = [f"w{i}" for i in range(1, 31)]
    ext = extract(tokens, (6, 2, 4), start=0)
    assert ext.positions == [6, 8, 12, 18, 20, 24, 30]
    assert ext.N == 30
    assert ext.exhaustion is True


def test_closure_equivalence_s0():
    for n in range(12, 80):
        tokens = [f"w{i}" for i in range(n)]
        ext = extract(tokens, (6, 2, 4), start=0)
        assert closure_equivalent_to_n_mod_s(ext)
        predicted = ext.exhaustion and (n % 12 == 0)
        assert ext.closure is predicted


def test_closure_11_9():
    for n in range(20, 80):
        tokens = [f"w{i}" for i in range(n)]
        ext = extract(tokens, (11, 9), start=0)
        assert closure_equivalent_to_n_mod_s(ext)
        assert ext.closure is (ext.exhaustion and n % 20 == 0)


def test_key_sum_is_computed_not_abstract():
    ext = extract(["a"] * 40, (6, 2, 4), start=0)
    assert ext.key_sum == 12
    ext2 = extract(["a"] * 40, (11, 9), start=0)
    assert ext2.key_sum == 20
