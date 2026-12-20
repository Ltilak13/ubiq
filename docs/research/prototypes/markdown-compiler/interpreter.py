"""A reference interpreter for the IR that compile.py parses, and a differential test of emitters.

This is throwaway research code for decision 0046. It runs the procedures of a module record
from the IR in `Module.ir`, with no generated code, and defines each operation once. "Decrease"
checks that its result stays in its type: below the minimum, it fails with `OutOfType`.

    python interpreter.py inventory.md --depth 3

The command compares the interpreter with three Python emitters on every reachable state up to
the depth: the model that compile.py generates, an emitter that checks the type of a decrease,
and an emitter whose subtraction stops at 0, as Lean's `Nat` does.
"""

from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import sys
import types as pytypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from compile import E, Module, snake


class Failure(Exception):
    """An action failed with one of the module's declared errors."""


class OutOfType(Exception):
    """An operation made a value that is not in its type. The IR declares this error, not the module."""


# ---- the interpreter -----------------------------------------------------

class Interpreter:
    """Runs the IR of one module. A state is plain data: a dict of field name to map or list."""

    def __init__(self, module: Module):
        self.m = module

    def empty(self) -> dict:
        return {f: {} if s[0] == "map" else [] for f, s in self.m.fields(self.m.state).items()}

    def instance(self, name: str) -> dict:
        value = self.m.instances[name]["value"]
        return {f: dict(v) if isinstance(v, dict) else [dict(x) for x in v] for f, v in value.items()}

    def fits(self, t: str, v: object) -> bool:
        kind = self.m.kind(t)
        if kind == "int":
            return isinstance(v, int) and v >= self.m.minimum(t)
        schema = self.m.types[t]["schema"]
        if kind == "enum":
            return v in schema["enum"]
        if kind == "string":
            return isinstance(v, str) and len(v) >= schema.get("minLength", 0)
        return True

    def check(self, t: str, v: object, what: str) -> object:
        if not self.fits(t, v):
            raise OutOfType(f"{what} would be {v!r}, which is not a {t}")
        return v

    # expressions and conditions
    def value(self, e: E, s: dict, env: dict) -> object:
        a = e.args
        if e.kind == "param":
            return env["params"][a[0]]
        if e.kind == "var":
            return env["vars"][a[0]]
        if e.kind == "field":
            return self.value(a[0], s, env)[a[1]]
        if e.kind == "mapget":
            # A missing entry reads as 0, as the generated Python model does (decision 0046 leaves it open).
            return s[a[0]].get(self.value(a[1], s, env), 0)
        if e.kind == "lit":
            return a[0]
        if e.kind == "plus":
            return self.value(a[0], s, env) + self.value(a[1], s, env)
        if e.kind == "count":
            return len(s[a[0]])
        lf, _t, f, _ft, ef, _et, variant, kf, er = a
        key = self.value(er, s, env)
        return sum(x[f] for x in s[lf] if x[ef] == variant and x[kf] == key)

    def holds(self, c: tuple, s: dict, env: dict) -> bool:
        if c[0] == "notin":
            return self.value(c[2], s, env) not in s[c[1]]
        if c[0] == "exists":
            _, lf, _t, kf, er = c
            key = self.value(er, s, env)
            return any(x[kf] == key for x in s[lf])
        if c[0] == "gt":
            return self.value(c[1], s, env) > self.value(c[2], s, env)
        _, er, ef, _et, variant = c
        return self.value(er, s, env)[ef] == variant

    # operations
    def run(self, name: str, state: dict, args: dict) -> object:
        """Run one function. An action returns a new state; a query returns its result."""
        fn = self.m.functions[name]
        for p, t in fn.get("params", {}).items():
            self.check(t, args[p], f"the {p}")
        s = {f: dict(v) if isinstance(v, dict) else [dict(x) for x in v] for f, v in state.items()}
        env: dict = {"params": args, "vars": {}}
        for op in self.m.ir[name]:
            k = op[0]
            if k == "fail":
                if self.holds(op[1], s, env):
                    raise Failure(op[2])
            elif k == "stop":
                if self.holds(op[1], s, env):
                    return state
            elif k == "find":
                _, var, lf, kf, er, err = op
                key = self.value(er, s, env)
                found = next((x for x in s[lf] if x[kf] == key), None)
                if found is None:
                    raise Failure(err)
                env["vars"][var] = found
            elif k == "change":
                _, sign, mf, vt, ek, ea = op
                key, amount = self.value(ek, s, env), self.value(ea, s, env)
                old = s[mf].get(key, 0)
                new = old + amount if sign == "+" else old - amount
                s[mf][key] = self.check(vt, new, f"the {mf} of {key!r}")
            elif k == "set":
                _, mf, vt, ek, ev = op
                key = self.value(ek, s, env)
                s[mf][key] = self.check(vt, self.value(ev, s, env), f"the {mf} of {key!r}")
            elif k == "add":
                _, t, lf, given, ef, et, variant = op
                rec = {f: self.check(ft, self.value(ev, s, env), f"the {f} of a {t}") for f, (ev, ft) in given.items()}
                rec[ef] = self.check(et, variant, f"the {ef} of a {t}")
                s[lf].append(rec)
            elif k == "mark":
                _, var, _t, lf, kf, ef, et, variant = op
                key = env["vars"][var][kf]
                self.check(et, variant, f"the {ef} of the {var}")
                s[lf] = [{**x, ef: variant} if x[kf] == key else x for x in s[lf]]
            else:
                return self.value(op[1], s, env)
        return s


# ---- emitters to test against it -----------------------------------------

class CheckedEmitter(Module):
    """The Python emitter of compile.py, with a type check after each decrease."""

    def py_op(self, op: tuple) -> list[str]:
        if op[0] != "change" or op[1] != "-":
            return super().py_op(op)
        _, _sign, mf, vt, ek, ea = op
        key, f = self.py_e(ek), snake(mf)
        return [f"_new = s.{f}.get({key}, 0) - {self.py_e(ea)}",
                f"if _new < {self.minimum(vt)}:",
                f"    raise OutOfType('the {mf} of ' + repr({key}) + ' would be ' + repr(_new))",
                f"s = replace(s, {f}={{**s.{f}, {key}: _new}})"]

    def python(self) -> str:
        return super().python() + "\n\nclass OutOfType(Exception):\n    pass\n"


class ClampedEmitter(Module):
    """A wrong emitter: its subtraction stops at 0, as Lean's `Nat` subtraction does."""

    def py_op(self, op: tuple) -> list[str]:
        if op[0] != "change" or op[1] != "-":
            return super().py_op(op)
        _, _sign, mf, _vt, ek, ea = op
        key, f = self.py_e(ek), snake(mf)
        return [f"s = replace(s, {f}={{**s.{f}, {key}: max(0, s.{f}.get({key}, 0) - {self.py_e(ea)})}})"]


def load(module: Module) -> pytypes.ModuleType:
    """Execute the Python that `module` emits, under a name of its own."""
    mod = pytypes.ModuleType(f"{module.name}_{type(module).__name__.lower()}")
    sys.modules[mod.__name__] = mod
    # The code is what this prototype just emitted from the record, not outside input.
    exec(compile(module.python(), f"<{mod.__name__}>", "exec"), mod.__dict__)  # noqa: S102
    return mod


def compiled(path: Path, emitter: type[Module] = Module) -> Module:
    m = emitter(path)
    m.compile()
    errors = [d for d in m.diags if not d.warning]
    if errors:
        raise ValueError(f"{path} does not compile: {errors[0].code} {errors[0].message}")
    return m


# ---- the differential test -----------------------------------------------

def plain(state: object) -> dict:
    """An emitted state as the interpreter's plain data, keyed by the record's field names."""
    d = dataclasses.asdict(state)  # type: ignore[call-overload]
    return {k.replace("_", " "): (dict(v) if isinstance(v, dict) else list(v)) for k, v in d.items()}


def key(state: dict) -> str:
    return json.dumps(state, sort_keys=True)


def actions(m: Module) -> list[tuple[str, dict]]:
    doms = m.domains()
    out = []
    for name, fn in m.functions.items():
        if fn["kind"] != "action":
            continue
        ps = list(fn.get("params", {}).items())
        for combo in itertools.product(*(doms.get(t, []) for _, t in ps)):
            out.append((name, dict(zip((p for p, _ in ps), combo))))
    return out


def differ(m: Module, model: pytypes.ModuleType, depth: int) -> list[str]:
    """Compare the interpreter with an emitted model on every state reachable in `depth` actions.

    Both are deterministic, so agreeing on each (state, action) pair of each reachable state means
    agreeing on every action sequence up to the depth. Queries are compared on each state too.
    Returns one line per disagreement, with the actions that reach it.
    """
    it = Interpreter(m)
    starts = [("the empty " + m.state, it.empty(), model.EMPTY)] + [
        (f"the {i}", it.instance(i), getattr(model, snake(i).upper()))
        for i, sp in m.instances.items() if sp["type"] == m.state]
    acts = actions(m)
    doms = m.domains()
    queries = [(n, fn) for n, fn in m.functions.items() if fn["kind"] == "query"]
    seen: dict[str, list[str]] = {}
    frontier = []
    for label, s, e in starts:
        if plain(e) != s:
            return [f"{label}: the start states differ"]
        seen[key(s)] = [label]
        frontier.append((s, e))
    found: list[str] = []
    for _ in range(depth):
        nxt = []
        for s, e in frontier:
            path = seen[key(s)]
            for name, fn in queries:
                ps = list(fn.get("params", {}).items())
                for combo in itertools.product(*(doms.get(t, []) for _, t in ps)):
                    args = dict(zip((p for p, _ in ps), combo))
                    want = it.run(name, s, args)
                    got = getattr(model, snake(name))(e, **{snake(p): v for p, v in args.items()})
                    if want != got:
                        found.append(f"{', '.join(path)}; {name}{args}: interpreter {want!r}, emitted {got!r}")
            for name, args in acts:
                step = f"{name}({', '.join(f'{k}={v!r}' for k, v in args.items())})"
                try:
                    t = it.run(name, s, args)
                    want: object = ("ok", t)
                except Failure as f:
                    want = ("fails with", f.args[0])
                except OutOfType:
                    want = ("out of type",)
                try:
                    te = getattr(model, snake(name))(e, **{snake(p): v for p, v in args.items()})
                    got: object = ("ok", plain(te))
                except model.Failure as f:
                    got = ("fails with", f.args[0])
                except Exception as exc:  # the emitter's own out-of-type error, if it has one
                    if type(exc).__name__ != "OutOfType":
                        raise
                    got = ("out of type",)
                if want != got:
                    shown = (lambda r: r[0] if r[0] != "fails with" else f"fails with {r[1]}")
                    found.append(f"{', '.join(path + [step])}: interpreter {shown(want)}, emitted {shown(got)}"
                                 + (f" {got[1]}" if got[0] == "ok" else ""))
                    continue
                if want[0] == "ok" and key(want[1]) not in seen:  # type: ignore[index]
                    seen[key(want[1])] = path + [step]  # type: ignore[index]
                    nxt.append((want[1], te))
        frontier = nxt
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module", type=Path)
    ap.add_argument("--depth", type=int, default=3)
    a = ap.parse_args()
    bad = 0
    for label, emitter in [("generated model", Module), ("checked emitter", CheckedEmitter),
                           ("clamped emitter", ClampedEmitter)]:
        m = compiled(a.module, emitter)
        found = differ(m, load(m), a.depth)
        print(f"{label}: {'agrees' if not found else f'{len(found)} disagreements'}")
        for line in found[:3]:
            print(f"  {line}")
        bad += bool(found)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
