import inspect

from cipher_test.config import load_lexicon, load_menu
from cipher_test.ingest.targets import t1_record, t2_record
from cipher_test.keys.menus import key_search_space
from cipher_test.schema import Group, Line, TextRecord


def _control_like(t: TextRecord) -> TextRecord:
    d = t.to_dict()
    d["id"] = "control_" + t.id
    d["is_target"] = False
    return TextRecord.from_dict(d)


def test_search_space_function_has_no_target_branch():
    src = inspect.getsource(key_search_space)
    assert "is_target" not in src


def test_identical_menu_for_target_and_control():
    lexicon = load_lexicon()
    menu = load_menu("mirror")
    for rec in (t1_record(), t2_record()):
        ctrl = _control_like(rec)
        a = key_search_space(rec, menu, lexicon)
        b = key_search_space(ctrl, menu, lexicon)
        assert [(x.key, x.convention.name, x.start, x.source) for x in a] == [
            (x.key, x.convention.name, x.start, x.source) for x in b
        ]


def test_t1_layout_key_present():
    lexicon = load_lexicon()
    menu = load_menu("mirror")
    items = key_search_space(t1_record(), menu, lexicon)
    keys = {x.key for x in items}
    assert (6, 2, 4) in keys
