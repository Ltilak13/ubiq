#!/usr/bin/env python3
"""Read the sentences of the logic parity table over a small finite domain.

A throwaway prototype for decision 0045 (docs/decisions/0045-logic-parity.md). It parses a
fragment of controlled English into a typed tree, evaluates the tree on finite models, and
writes each sentence as a Gherkin Rule block. It writes no logical notation: the tree is
internal, and the English is the only surface.

The domain uses words from inventory.md. A model has two reservations, "r1" and "r2", and two
items, "widget" and "gadget". It says which reservations are active, which items are known,
which reservation holds which item, and the item of each reservation.

Words:
    every, each              each value of the noun's type (ACE I-6.3)
    a, an, some              at least one value (ACE I-6.1)
    no                       no value
    at most one, exactly one a count of values
    does not, is not, never  the verb phrase is false
    and, or, ", and", ", or" coordination, binding in that order (ACE I-4.2)
    If ..., then ...         the then-part runs to the end of the sentence (ACE I-5.2)
    that, who                a relative clause on the noun before it (ACE I-4.1)
    the X of Y               the item of a reservation
    the X                    the one value of type X that an earlier noun introduced
    there is ...             the noun phrase has a value

Scope follows word order (ACE I-6.2). A sentence whose scope word order does not fix is
refused: a definite noun phrase that two quantifiers can bind, and a relative clause followed
by a bare "and" or "or". Write "and that" to continue the clause.

Usage:
    python logic_parity.py "Every reservation holds an item."   print the Gherkin Rule block
"""

from __future__ import annotations

import itertools
import re
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass

RESERVATIONS = ("r1", "r2")
ITEMS = ("widget", "gadget")
SORTS = {"reservation": RESERVATIONS, "item": ITEMS}
ADJECTIVES = {"active": "reservation", "known": "item"}
VERBS = {"holds": ("reservation", "item"), "hold": ("reservation", "item")}
FUNCTIONS = {"item": ("reservation", "item")}
DETERMINERS = {"every", "each", "a", "an", "some", "no", "at", "exactly"}
CONNECTIVES = {"and", "or"}


class Refused(Exception):
    """The sentence is outside the fragment, or its scope cannot be fixed."""


# ---- the typed tree ---------------------------------------------------------


@dataclass(frozen=True)
class Var:
    name: str
    sort: str


@dataclass(frozen=True)
class Const:
    name: str
    sort: str


@dataclass(frozen=True)
class Fn:
    name: str
    arg: Term
    sort: str


Term = Var | Const | Fn


@dataclass(frozen=True)
class Pred:
    name: str
    args: tuple[Term, ...]


@dataclass(frozen=True)
class Eq:
    left: Term
    right: Term


@dataclass(frozen=True)
class Not:
    body: Formula


@dataclass(frozen=True)
class And:
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Or:
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Some:
    var: Var
    body: Formula


@dataclass(frozen=True)
class Count:
    """The number of values of var for which body is true is at most, or exactly, n."""

    how: str
    n: int
    var: Var
    body: Formula


@dataclass(frozen=True)
class Truth:
    pass


Formula = Pred | Eq | Not | And | Or | Some | Count | Truth
TRUE = Truth()


def conj(a: Formula, b: Formula) -> Formula:
    if isinstance(a, Truth):
        return b
    if isinstance(b, Truth):
        return a
    return And(a, b)


# ---- models -----------------------------------------------------------------


@dataclass(frozen=True)
class Model:
    active: frozenset[str]
    known: frozenset[str]
    holds: frozenset[tuple[str, str]]
    item_of: tuple[tuple[str, str], ...]


def subsets(xs: tuple) -> Iterator[frozenset]:
    for n in range(len(xs) + 1):
        for c in itertools.combinations(xs, n):
            yield frozenset(c)


def models() -> Iterator[Model]:
    """Every model of the domain: 4 x 4 x 16 x 4 = 1024."""
    pairs = tuple(itertools.product(RESERVATIONS, ITEMS))
    for active in subsets(RESERVATIONS):
        for known in subsets(ITEMS):
            for holds in subsets(pairs):
                for items in itertools.product(ITEMS, repeat=len(RESERVATIONS)):
                    yield Model(active, known, holds, tuple(zip(RESERVATIONS, items)))


def value(t: Term, m: Model, env: dict[str, str]) -> str:
    if isinstance(t, Var):
        return env[t.name]
    if isinstance(t, Const):
        return t.name
    return dict(m.item_of)[value(t.arg, m, env)]


def evaluate(f: Formula, m: Model, env: dict[str, str] | None = None) -> bool:
    env = env or {}
    if isinstance(f, Truth):
        return True
    if isinstance(f, Pred):
        args = tuple(value(a, m, env) for a in f.args)
        if f.name == "active":
            return args[0] in m.active
        if f.name == "known":
            return args[0] in m.known
        return args in m.holds
    if isinstance(f, Eq):
        return value(f.left, m, env) == value(f.right, m, env)
    if isinstance(f, Not):
        return not evaluate(f.body, m, env)
    if isinstance(f, And):
        return evaluate(f.left, m, env) and evaluate(f.right, m, env)
    if isinstance(f, Or):
        return evaluate(f.left, m, env) or evaluate(f.right, m, env)
    if isinstance(f, Some):
        return any(evaluate(f.body, m, env | {f.var.name: x}) for x in SORTS[f.var.sort])
    n = sum(evaluate(f.body, m, env | {f.var.name: x}) for x in SORTS[f.var.sort])
    return n <= f.n if f.how == "at most" else n == f.n


# ---- syntax -----------------------------------------------------------------


@dataclass
class NP:
    det: str  # every, some, no, at most, exactly, the, name, of
    noun: str = ""
    rc: list | None = None  # a coordination of verb phrases
    inner: NP | None = None  # for "the X of Y"
    name: str = ""


@dataclass
class VP:
    neg: bool
    kind: str  # adj, eq, verb
    word: str = ""
    obj: NP | None = None


@dataclass
class Clause:
    np: NP | None  # None for "there is"
    vps: list  # a coordination of verb phrases, or [NP] for "there is"
    there: bool = False


@dataclass
class If:
    cond: list
    then: list


TOKEN = re.compile(r'"[^"]*"|,|[a-z]+')


def tokens(sentence: str) -> list[str]:
    s = sentence.strip().rstrip(".").lower()
    out = TOKEN.findall(s)
    if "".join(out).replace('"', "") != re.sub(r"[\s\"]", "", s):
        raise Refused(f'the sentence has a word or sign the fragment cannot read: "{sentence}"')
    return out


class Parser:
    def __init__(self, sentence: str):
        self.sentence = sentence
        self.t = tokens(sentence)
        self.i = 0

    def peek(self, k: int = 0) -> str:
        return self.t[self.i + k] if self.i + k < len(self.t) else ""

    def take(self, *words: str) -> str:
        w = self.peek()
        if words and w not in words:
            raise Refused(f'expected {" or ".join(words)} at "{w or "the end"}" in "{self.sentence}"')
        self.i += 1
        return w

    def connective(self) -> str:
        """Read "and", "or", ", and", or ", or" when one comes next."""
        if self.peek() == "," and self.peek(1) in CONNECTIVES:
            return ","
        return self.peek() if self.peek() in CONNECTIVES else ""

    def take_connective(self) -> str:
        if self.peek() == ",":
            self.take(",")
            return "," + self.take()
        return self.take()

    def starts_np(self, k: int = 0) -> bool:
        w = self.peek(k)
        return w in DETERMINERS or w == "the" or w.startswith('"') or w == "there"

    def starts_vp(self, k: int = 0) -> bool:
        return self.peek(k) in {"is", "does", "holds"}

    def parse(self) -> list:
        out = self.coordination(self.clause, self.starts_clause)
        if self.i != len(self.t):
            raise Refused(f'the fragment cannot read "{" ".join(self.t[self.i:])}" in "{self.sentence}"')
        return out

    def starts_clause(self, k: int) -> bool:
        return self.starts_np(k) or self.peek(k) == "if"

    def coordination(self, item: Callable, starts: Callable[[int], bool]) -> list:
        """A flat list: item, connective, item, ... The tree is built by binding order later."""
        out = [item()]
        while (c := self.connective()) and starts(2 if c == "," else 1):
            out += [self.take_connective(), item()]
        return out

    def clause(self) -> Clause | If:
        if self.peek() == "if":
            self.take("if")
            cond = self.coordination(self.clause, self.starts_clause)
            if self.peek() == ",":
                self.take(",")
            self.take("then")
            # I-5.2: the then-part runs to the end of the sentence.
            then = self.coordination(self.clause, self.starts_clause)
            return If(cond, then)
        if self.peek() == "there":
            self.take("there")
            self.take("is")
            return Clause(None, [self.np()], there=True)
        np = self.np()
        return Clause(np, self.coordination(self.vp, self.starts_vp))

    def np(self) -> NP:
        w = self.take()
        if w.startswith('"'):
            name = w.strip('"')
            for sort, values in SORTS.items():
                if name in values:
                    return NP("name", sort, name=name)
            raise Refused(f"{w} names no value of the domain")
        if w == "the":
            noun = self.noun()
            if self.peek() == "of":
                if noun not in FUNCTIONS:
                    raise Refused(f'"the {noun} of" names no function')
                self.take("of")
                return NP("of", noun, inner=self.np())
            return NP("the", noun)
        if w in ("at", "exactly"):
            if w == "at":
                self.take("most")
            self.take("one")
            det = "at most" if w == "at" else "exactly"
        elif w in ("every", "each"):
            det = "every"
        elif w in ("a", "an", "some"):
            det = "some"
        elif w == "no":
            det = "no"
        else:
            raise Refused(f'"{w}" does not start a noun phrase in "{self.sentence}"')
        noun = self.noun()
        rc = None
        if self.peek() in ("that", "who"):
            rc = self.relative_clause()
        return NP(det, noun, rc=rc)

    def noun(self) -> str:
        w = self.take()
        if w not in SORTS:
            raise Refused(f'"{w}" is not a noun of the domain')
        return w

    def relative_clause(self) -> list:
        self.take("that", "who")
        out = [self.vp()]
        while c := self.connective():
            k = 2 if c == "," else 1
            if self.peek(k) in ("that", "who"):
                out.append(self.take_connective())
                self.take("that", "who")
                out.append(self.vp())
            elif self.starts_vp(k):
                raise Refused(
                    f'scope: "{self.peek(k - 1)} {self.peek(k)}" after a relative clause can continue '
                    f'the clause or the sentence in "{self.sentence}". Write "{self.peek(k - 1)} that" '
                    "to continue the clause, or write two sentences."
                )
            else:
                break
        return out

    def vp(self) -> VP:
        w = self.take("is", "does", "holds")
        if w == "holds":
            return VP(False, "verb", "holds", self.np())
        if w == "does":
            self.take("not")
            self.take("hold")
            return VP(True, "verb", "holds", self.np())
        neg = False
        if self.peek() in ("not", "never"):
            self.take()
            neg = True
        if self.peek() in ADJECTIVES:
            return VP(neg, "adj", self.take())
        if self.starts_np():
            return VP(neg, "eq", obj=self.np())
        raise Refused(f'the fragment cannot read "is {self.peek()}" in "{self.sentence}"')


# ---- translation: syntax to the typed tree -----------------------------------
#
# The translation is dynamic, as in ACE's discourse representation: an indefinite noun
# phrase passes its variable on to the words after it, so that a later "the reservation"
# can name it. "If A, then B" is "not (A and not B)", with A's variables seen in B (I-8.6).
# "every X ..." is "no X ... is not ...", so "every" and "if-then" have one meaning (I-6.4).
# A universal, a negation, a count, a disjunction, and a conditional pass on no variable
# (I-8.4, I-8.5).

Env = tuple[tuple[str, Var], ...]
Cont = Callable[[Env], Formula]
Body = Callable[[Term, Env, Cont], Formula]


def done(_: Env) -> Formula:
    return TRUE


def article(noun: str) -> str:
    return f"{'an' if noun[0] in 'aeiou' else 'a'} {noun}"
BINDING = [",or", ",and", "or", "and"]  # loosest first (I-4.2)


class Translator:
    def __init__(self, sentence: str):
        self.sentence = sentence
        self.n = 0

    def fresh(self, sort: str) -> Var:
        self.n += 1
        return Var(f"{sort[0]}{self.n}", sort)

    def coord(self, items: list, env: Env, k: Cont, one: Callable[[object, Env, Cont], Formula]) -> Formula:
        if len(items) == 1:
            return one(items[0], env, k)
        ops = items[1::2]
        c = next(c for c in BINDING if c in ops)
        j = 2 * (len(ops) - 1 - ops[::-1].index(c)) + 1  # split at the last, so it groups left
        left, right = items[:j], items[j + 1 :]
        if c.endswith("and"):
            return self.coord(left, env, lambda e: self.coord(right, e, k, one), one)
        a = self.coord(left, env, done, one)
        b = self.coord(right, env, done, one)
        return conj(Or(a, b), k(env))

    def top(self, items: list) -> Formula:
        return self.coord(items, (), done, self.clause)

    def clause(self, c: Clause | If, env: Env, k: Cont) -> Formula:
        if isinstance(c, If):
            body = self.coord(c.cond, env, lambda e: Not(self.coord(c.then, e, done, self.clause)), self.clause)
            return conj(Not(body), k(env))
        if c.there:
            return self.np(c.vps[0], env, lambda t, e, kk: kk(e), k)
        return self.np(
            c.np, env, lambda t, e, kk: self.coord(c.vps, e, kk, lambda vp, e2, k2: self.vp(vp, t, e2, k2)), k
        )

    def vp(self, vp: VP, subject: Term, env: Env, k: Cont) -> Formula:
        if vp.kind == "adj":
            self.check(subject, ADJECTIVES[vp.word], f'"{vp.word}"')
            f: Formula = Pred(vp.word, (subject,))
            return conj(Not(f), k(env)) if vp.neg else conj(f, k(env))
        assert vp.obj is not None
        if vp.kind == "verb":
            s, o = VERBS[vp.word]
            self.check(subject, s, f'the subject of "{vp.word}"')

            def atom(t: Term, e: Env, kk: Cont) -> Formula:
                self.check(t, o, f'the object of "{vp.word}"')
                return conj(Pred(vp.word, (subject, t)), kk(e))

        else:

            def atom(t: Term, e: Env, kk: Cont) -> Formula:
                self.check(t, subject.sort, "the value after \"is\"")
                return conj(Eq(subject, t), kk(e))

        if vp.neg:
            # Word order: "not" comes before the object, so it contains the object's quantifier.
            return conj(Not(self.np(vp.obj, env, atom, done)), k(env))
        return self.np(vp.obj, env, atom, k)

    def check(self, t: Term, sort: str, where: str) -> None:
        if t.sort != sort:
            raise Refused(f'type: {where} must be {article(sort)}, not {article(t.sort)}, in "{self.sentence}"')

    def np(self, np: NP, env: Env, body: Body, k: Cont) -> Formula:
        """Translate a noun phrase. body is its scope; k is what follows the phrase's clause.

        An indefinite puts k inside its scope, so that later words can name its value. Every
        other quantifier closes its scope first, and k follows it.
        """
        if np.det == "name":
            return body(Const(np.name, np.noun), env, k)
        if np.det == "of":
            assert np.inner is not None
            arg, result = FUNCTIONS[np.noun]

            def apply(t: Term, e: Env, kk: Cont) -> Formula:
                self.check(t, arg, f'the value after "the {np.noun} of"')
                return body(Fn(np.noun, t, result), e, kk)

            return self.np(np.inner, env, apply, k)
        if np.det == "the":
            found = [v for noun, v in env if noun == np.noun]
            if not found:
                raise Refused(
                    f'scope: "the {np.noun}" names no {np.noun} that an earlier "{article(np.noun)}" '
                    f'introduced and that is still in scope, in "{self.sentence}"'
                )
            if len(found) > 1:
                raise Refused(
                    f'scope: "the {np.noun}" can name {len(found)} values that earlier noun phrases '
                    f'introduced, in "{self.sentence}". Name each one with a different noun phrase.'
                )
            return body(found[0], env, k)
        x = self.fresh(np.noun)
        inner = env + ((np.noun, x),)

        def restrict(then: Cont) -> Formula:
            if np.rc is None:
                return then(inner)
            return self.coord(np.rc, inner, then, lambda vp, e, kk: self.vp(vp, x, e, kk))

        if np.det == "some":
            return Some(x, restrict(lambda e: body(x, e, k)))
        if np.det == "every":
            return conj(Not(Some(x, restrict(lambda e: Not(body(x, e, done))))), k(env))
        if np.det == "no":
            return conj(Not(Some(x, restrict(lambda e: body(x, e, done)))), k(env))
        return conj(Count(np.det, 1, x, restrict(lambda e: body(x, e, done))), k(env))


def read(sentence: str) -> Formula:
    """Parse and translate one sentence. Raise Refused with a diagnostic when it cannot."""
    return Translator(sentence).top(Parser(sentence).parse())


def holds(sentence: str, m: Model) -> bool:
    return evaluate(read(sentence), m)


# ---- Gherkin --------------------------------------------------------------------


def given_steps(m: Model) -> list[str]:
    """Declared phrases that describe a model, one fact for each step."""
    out = []
    for r in RESERVATIONS:
        out.append(f'reservation "{r}" is {"active" if r in m.active else "not active"}')
    for i in ITEMS:
        out.append(f'"{i}" is {"known" if i in m.known else "not known"}')
    for r, i in m.item_of:
        out.append(f'the item of reservation "{r}" is "{i}"')
    for r, i in sorted(m.holds):
        out.append(f'reservation "{r}" holds "{i}"')
    return out


def rule_block(sentence: str, invariant: bool = True) -> str:
    """A Gherkin Rule block. Its title is the sentence, and its Then step is the sentence.

    The Example is a model of the domain in which the sentence is true. It is an example, not a
    proof: the exhaustive check over every model is the proof in this prototype.
    """
    f = read(sentence)
    example = next(m for m in models() if evaluate(f, m))
    text = sentence.strip().rstrip(".")
    lines = []
    if invariant:
        lines.append("  @invariant")
    lines.append(f"  Rule: {text}.")
    lines.append("")
    lines.append("    Example: one model where the rule is true")
    for n, step in enumerate(given_steps(example)):
        lines.append(f"      {'Given' if n == 0 else 'And'} {step}")
    lines.append(f"      Then {text[0].lower()}{text[1:]}")
    return "\n".join(lines)


def feature(sentences: list[str]) -> str:
    out = ["Feature: logic parity", "  The sentences of the parity table of decision 0045.", ""]
    for s in sentences:
        out += [rule_block(s), ""]
    return "\n".join(out).rstrip() + "\n"


if __name__ == "__main__":
    try:
        print(feature(sys.argv[1:]), end="")
    except Refused as exc:
        sys.exit(f"refused: {exc}")
