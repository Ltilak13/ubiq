"""The logic parity prototype gives each English construct one meaning (decision 0045).

The prototype lives in docs/research/prototypes/markdown-compiler. It reads controlled English
over a domain of two reservations and two items. These tests evaluate each sentence on every
model of that domain, 1024 of them, and compare it with a hand-written Python predicate.
"""

import importlib
import itertools
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.repo

PROTOTYPE = Path(__file__).resolve().parents[1] / "docs/research/prototypes/markdown-compiler"
R = ("r1", "r2")
I = ("widget", "gadget")


@pytest.fixture(scope="module")
def lp():
    sys.path.insert(0, str(PROTOTYPE))
    try:
        yield importlib.import_module("logic_parity")
    finally:
        sys.path.remove(str(PROTOTYPE))


@pytest.fixture(scope="module")
def models(lp):
    return list(lp.models())


def item_of(m, r):
    return dict(m.item_of)[r]


def holds(m, r, i):
    return (r, i) in m.holds


# One row for each construct of the parity table: the English sentence and its meaning in Python.
CONSTRUCTS = [
    ("every", "Every reservation is active.", lambda m: all(r in m.active for r in R)),
    ("each", "Each item is known.", lambda m: all(i in m.known for i in I)),
    ("a", "A reservation is active.", lambda m: any(r in m.active for r in R)),
    ("some", "Some reservation holds \"widget\".", lambda m: any(holds(m, r, "widget") for r in R)),
    ("no", "No reservation is active.", lambda m: not any(r in m.active for r in R)),
    ("does not", "Every reservation does not hold \"gadget\".", lambda m: all(not holds(m, r, "gadget") for r in R)),
    ("is not", "Each item is not known.", lambda m: all(i not in m.known for i in I)),
    ("never", "Each reservation is never active.", lambda m: all(r not in m.active for r in R)),
    ("and", "Every reservation is active and holds an item.",
     lambda m: all(r in m.active and any(holds(m, r, i) for i in I) for r in R)),
    ("or", "Every reservation is active or holds \"widget\".",
     lambda m: all(r in m.active or holds(m, r, "widget") for r in R)),
    ("if-then", "If a reservation holds \"widget\", then the reservation is active.",
     lambda m: all(r in m.active for r in R if holds(m, r, "widget"))),
    ("at most one", "At most one reservation is active.", lambda m: sum(r in m.active for r in R) <= 1),
    ("exactly one", "Every reservation holds exactly one item.",
     lambda m: all(sum(holds(m, r, i) for i in I) == 1 for r in R)),
    ("equals", "The item of every reservation is \"widget\".", lambda m: all(item_of(m, r) == "widget" for r in R)),
    ("the X of Y", "The item of each reservation is known.", lambda m: all(item_of(m, r) in m.known for r in R)),
    ("the X of Y, bound", "Every reservation holds the item of the reservation.",
     lambda m: all(holds(m, r, item_of(m, r)) for r in R)),
    ("that", "Every reservation that is active holds an item that is known.",
     lambda m: all(any(holds(m, r, i) and i in m.known for i in I) for r in R if r in m.active)),
    ("who", "No reservation who holds \"gadget\" is active.",
     lambda m: not any(holds(m, r, "gadget") and r in m.active for r in R)),
    ("no, as object", "Some reservation holds no item.", lambda m: any(not any(holds(m, r, i) for i in I) for r in R)),
    ("not, before an object", "A reservation does not hold an item.",
     lambda m: any(not any(holds(m, r, i) for i in I) for r in R)),
    ("for all, there is", "Every reservation holds an item.", lambda m: all(any(holds(m, r, i) for i in I) for r in R)),
    ("there is, for all", "A reservation holds every item.", lambda m: any(all(holds(m, r, i) for i in I) for r in R)),
    ("there is", "There is an item that is known.", lambda m: any(i in m.known for i in I)),
]


@pytest.mark.parametrize(("construct", "sentence", "meaning"), CONSTRUCTS, ids=[c[0] for c in CONSTRUCTS])
def test_each_construct_means_its_predicate_on_every_model(lp, models, construct, sentence, meaning):
    tree = lp.read(sentence)
    wrong = [m for m in models if lp.evaluate(tree, m) != meaning(m)]
    assert wrong == [], f"{construct}: {sentence!r} differs on {len(wrong)} models, such as {wrong[0]}"


EQUIVALENT = [
    ("Every reservation is active.", "If there is a reservation, then the reservation is active."),
    ("Every reservation holds an item.", "If there is a reservation, then the reservation holds an item."),
    ("Every reservation that holds \"widget\" is active.",
     "If a reservation holds \"widget\", then the reservation is active."),
]


@pytest.mark.parametrize(("every", "if_then"), EQUIVALENT)
def test_every_and_if_then_agree_on_every_model(lp, models, every, if_then):
    a, b = lp.read(every), lp.read(if_then)
    assert [m for m in models if lp.evaluate(a, m) != lp.evaluate(b, m)] == []


def test_quantifier_order_changes_the_meaning(lp, models):
    first, second = lp.read("Every reservation holds an item."), lp.read("A reservation holds every item.")
    differ = [m for m in models if lp.evaluate(first, m) != lp.evaluate(second, m)]
    assert differ, "the two orders agree on every model"
    # Each reservation holds one item, and no reservation holds both: only the first is true.
    one_each = next(m for m in differ if m.holds == {("r1", "widget"), ("r2", "gadget")})
    assert lp.evaluate(first, one_each) and not lp.evaluate(second, one_each)


@pytest.mark.parametrize(("sentence", "diagnostic"), [
    ("If a reservation is active and a reservation holds \"widget\", then the reservation is active.",
     'scope: "the reservation" can name 2 values'),
    ("Every reservation that is active and holds \"widget\" is known.",
     'scope: "and holds" after a relative clause can continue the clause or the sentence'),
    ("Every reservation is active and the reservation holds an item.",
     'scope: "the reservation" names no reservation'),
    ("No reservation is active and the reservation holds an item.",
     'scope: "the reservation" names no reservation'),
    ("An item is active.", 'type: "active" must be a reservation, not an item'),
    ("Most reservations are active.", '"most" does not start a noun phrase'),
])
def test_a_sentence_whose_scope_or_type_cannot_be_fixed_is_refused(lp, sentence, diagnostic):
    with pytest.raises(lp.Refused) as refused:
        lp.read(sentence)
    assert diagnostic in str(refused.value)


A, B, C = '"widget" is known', '"gadget" is known', "a reservation is active"


def a(m):
    return "widget" in m.known


def b(m):
    return "gadget" in m.known


def c(m):
    return bool(m.active)


# ACE I-4.2: "and" binds before "or", "or" before ", and", and ", and" before ", or".
BINDING = [
    (f"{A} or {B} and {C}.", lambda m: a(m) or (b(m) and c(m))),
    (f"{A} and {B} or {C}.", lambda m: (a(m) and b(m)) or c(m)),
    (f"{A}, and {B} or {C}.", lambda m: a(m) and (b(m) or c(m))),
    (f"{A} or {B}, and {C}.", lambda m: (a(m) or b(m)) and c(m)),
    (f"{A}, or {B} and {C}.", lambda m: a(m) or (b(m) and c(m))),
    (f"{A}, or {B}, and {C}.", lambda m: a(m) or (b(m) and c(m))),
    (f"{A}, and {B}, or {C}.", lambda m: (a(m) and b(m)) or c(m)),
]


@pytest.mark.parametrize(("sentence", "meaning"), BINDING, ids=[s for s, _ in BINDING])
def test_and_or_binding_follows_ace(lp, models, sentence, meaning):
    tree = lp.read(sentence)
    assert [m for m in models if lp.evaluate(tree, m) != meaning(m)] == []


def test_the_two_groupings_of_and_and_or_differ(models):
    """The binding test means something: the groupings it tells apart differ on some model."""
    meanings = [meaning for _, meaning in BINDING[:4]]
    for f, g in itertools.combinations(meanings, 2):
        assert any(f(m) != g(m) for m in models)


SENTENCES = [s for _, s, _ in CONSTRUCTS]
PHRASES = ["every", "each", "some", "no", "not", "at most one", "and", "or", "if", "then"]


def test_each_sentence_renders_as_a_gherkin_rule_with_its_phrases(lp):
    text = lp.feature(SENTENCES)
    lines = text.splitlines()
    for sentence in SENTENCES:
        title = f"  Rule: {sentence}"
        assert title in lines
        at = lines.index(title)
        assert lines[at - 1] == "  @invariant"
        then = next(line for line in lines[at:] if line.startswith("      Then "))
        assert then == f"      Then {sentence[0].lower()}{sentence[1:].rstrip('.')}"
    words = " ".join(line for line in lines if " Then " in line).split()
    assert {p for p in PHRASES if p.split()[0] in words} == set(PHRASES)
    # No logical notation anywhere in the rendering.
    assert not set(text) & set("∀∃¬∧∨→⊢⊨")


def test_the_example_of_each_rule_is_a_model_where_the_rule_is_true(lp, models):
    for sentence in SENTENCES:
        block = lp.rule_block(sentence)
        given = [line.strip().split(" ", 1)[1] for line in block.splitlines()[4:-1]]
        model = next(m for m in models if lp.given_steps(m) == given)
        assert lp.holds(sentence, model)


def test_the_gherkin_parser_accepts_the_rendering(lp):
    parser = pytest.importorskip("gherkin.parser", reason="gherkin-official is not installed")
    document = parser.Parser().parse(lp.feature(SENTENCES))
    rules = [child["rule"] for child in document["feature"]["children"]]
    assert [r["name"] for r in rules] == SENTENCES
    assert all([t["name"] for t in r["tags"]] == ["@invariant"] for r in rules)
