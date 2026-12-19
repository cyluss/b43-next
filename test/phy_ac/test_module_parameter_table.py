"""Each bcm43602_* module parameter has a chip limit, an issue, a class and a removal condition (#286).

docs/bcm43602/module-parameters.md has one row for each parameter. A new parameter without a row fails here.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DOC = REPO / "docs/bcm43602/module-parameters.md"
CLASSES = (
    "fix, confirmed",
    "test arm, no effect shown",
    "equal to macOS, effect not known",
    "diagnostic",
    "under test",
)
COLUMNS = ("name", "applies to", "issue", "class", "removal condition")

COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.DOTALL)
# module_param(), and each variant: _named, _array_named, _cb, _string, _unsafe and so on.
DECLARATION = re.compile(r"\bmodule_param\w*\s*\(\s*(bcm43602_\w+)")
ROW = re.compile(r"^\|\s*`?(bcm43602_\w+)`?\s*\|(.*)\|\s*$", re.MULTILINE)
PLACEHOLDER = re.compile(r"(?:[-?\s]*|none|n/a|tbd|todo|unknown|not known)\.?", re.IGNORECASE)


def declared(source: str) -> list[str]:
    return DECLARATION.findall(COMMENT.sub(" ", source))


def problems(*, source: str, table: str) -> list[str]:
    """One line for each fault of @table against the parameters that @source declares."""
    names = set(declared(source))
    found = []
    rows = [(name, [cell.strip() for cell in rest.split("|")]) for name, rest in ROW.findall(table)]
    seen = [name for name, _ in rows]
    found += [f"{name}: no row" for name in sorted(names - set(seen))]
    found += [f"{name}: no such parameter" for name in sorted(set(seen) - names)]
    found += [f"{name}: {seen.count(name)} rows" for name in sorted(set(seen)) if seen.count(name) > 1]
    for name, cells in rows:
        if len(cells) != len(COLUMNS) - 1:
            found.append(f"{name}: {len(cells) + 1} cells, not {len(COLUMNS)}")
            continue
        limit, issue, kind, condition = cells
        if PLACEHOLDER.fullmatch(limit):
            found.append(f"{name}: no 'applies to'")
        if not re.search(r"#[1-9]\d*\b", issue):
            found.append(f"{name}: no issue")
        if kind not in CLASSES:
            found.append(f"{name}: unknown class '{kind}'")
        if PLACEHOLDER.fullmatch(condition):
            found.append(f"{name}: no removal condition")
    return found


SOURCE = """
static int one;
module_param_named(bcm43602_one, one, int, 0444);
module_param_named(other, other, int, 0444);
module_param_array_named(bcm43602_list,
\t\t\t words, ushort, &words_count, 0444);
"""
ONE = "| `bcm43602_one` | core rev 49 | #14 | diagnostic | #14 closes. |\n"
LIST = "| `bcm43602_list` | chip 0xaa52 | #15, #16 | under test | #16 has a result. |\n"
HEAD = "| Parameter | Applies to | Issue | Class | Removal condition |\n|---|---|---|---|---|\n"


def test_complete_table_has_no_problem() -> None:
    assert problems(source=SOURCE, table=HEAD + ONE + LIST) == []


@pytest.mark.parametrize(
    "text",
    [
        "module_param(bcm43602_new, int, 0444);",
        "module_param_named(bcm43602_new, new, int, 0444);",
        "module_param_named(\n\tbcm43602_new,\n\tnew, int, 0444);",
        "module_param_array_named(bcm43602_new, new, ushort, &count, 0444);",
        "module_param_cb(bcm43602_new, &ops, &new, 0644);",
    ],
)
def test_new_parameter_without_a_row_fails(text: str) -> None:
    assert problems(source=SOURCE + text, table=HEAD + ONE + LIST) == ["bcm43602_new: no row"]


def test_declaration_in_a_comment_does_not_count() -> None:
    text = "/* module_param_named(bcm43602_old, old,\n * int, 0444); */\n// module_param(bcm43602_old, int, 0);\n"
    assert problems(source=SOURCE + text, table=HEAD + ONE + LIST) == []


def test_row_without_a_parameter_fails() -> None:
    gone = ONE.replace("_one", "_gone")
    assert problems(source=SOURCE, table=HEAD + ONE + LIST + gone) == ["bcm43602_gone: no such parameter"]


def test_second_row_of_a_parameter_fails() -> None:
    assert problems(source=SOURCE, table=HEAD + ONE + LIST + ONE) == ["bcm43602_one: 2 rows"]


@pytest.mark.parametrize("limit", ["", "-", "?", "unknown"])
def test_empty_applies_to_fails(limit: str) -> None:
    row = ONE.replace("core rev 49", limit)
    assert problems(source=SOURCE, table=HEAD + row + LIST) == ["bcm43602_one: no 'applies to'"]


@pytest.mark.parametrize("issue", ["", "-", "private record", "#"])
def test_empty_issue_fails(issue: str) -> None:
    row = ONE.replace("| #14 |", f"| {issue} |")
    assert problems(source=SOURCE, table=HEAD + row + LIST) == ["bcm43602_one: no issue"]


@pytest.mark.parametrize("condition", ["", "-", "?", "none", "TBD", "Not known."])
def test_empty_removal_condition_fails(condition: str) -> None:
    row = ONE.replace("#14 closes.", condition)
    assert problems(source=SOURCE, table=HEAD + row + LIST) == ["bcm43602_one: no removal condition"]


@pytest.mark.parametrize("kind", ["", "finished"])
def test_class_outside_the_class_table_fails(kind: str) -> None:
    row = ONE.replace("diagnostic", kind)
    assert problems(source=SOURCE, table=HEAD + row + LIST) == [f"bcm43602_one: unknown class '{kind}'"]


def test_row_with_a_missing_cell_fails() -> None:
    row = ONE.replace(" diagnostic |", "")
    assert problems(source=SOURCE, table=HEAD + row + LIST) == ["bcm43602_one: 4 cells, not 5"]


def driver_source() -> str:
    return "\n".join(path.read_text() for path in sorted((REPO / "b43-next").rglob("*.[ch]")))


def test_scan_finds_every_parameter_name_of_the_driver() -> None:
    """MODULE_PARM_DESC is a second list of the names. A form that DECLARATION misses shows here."""
    source = driver_source()
    described = re.findall(r"\bMODULE_PARM_DESC\s*\(\s*(bcm43602_\w+)", source)
    assert described
    assert sorted(declared(source)) == sorted(described)


def test_driver_parameters_match_the_table() -> None:
    assert problems(source=driver_source(), table=DOC.read_text()) == []


def test_document_explains_each_class() -> None:
    text = DOC.read_text()
    assert [kind for kind in CLASSES if f"\n| {kind} |" not in text] == []
