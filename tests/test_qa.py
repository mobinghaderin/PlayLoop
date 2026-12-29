import pytest

from playloop import defects, qa


def test_clean_build_passes(browser, creative, book, tmp_path):
    checks = qa.inspect(browser, creative, tmp_path, book)
    assert [c.model_dump() for c in checks if not c.ok] == []


def test_tuning_lands_in_the_band(browser, creative, book):
    hard = creative.level.model_copy(update={"seconds": 9.0, "goal_count": 24})
    level, fresh = qa.tune(browser, hard, book.win_rate)
    assert book.win_rate[0] - 0.05 <= fresh["win_rate"] <= book.win_rate[1] + 0.05
    assert level.seconds > 9


@pytest.mark.parametrize("d", defects.DEFECTS, ids=lambda d: d.id)
def test_every_defect_still_applies(creative, tmp_path, d):
    """The full benchmark runs in its own workflow; this keeps its patches in step with the engine."""
    from playloop.build import compile_html

    broken = d.creative(creative)
    html = compile_html(broken, tmp_path)
    assert d.html(html) != html or broken != creative
