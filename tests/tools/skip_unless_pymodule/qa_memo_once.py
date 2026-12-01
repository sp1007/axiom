#!/usr/bin/env python3
"""QA (T461c) adversarial check of tools/axtest.py `python_module_available`.

* the answer is memoised: `importlib.util.find_spec` is asked once per module name per run, however many tests or
  calls use the name (True and False answers alike);
* the lookup is made by the runner's own interpreter (`sys.executable` is what `cmd: python` steps run under);
* a ValueError / ImportError while looking counts as "absent".

Prints `OK qa_memo_once` and exits 0 when all hold. Python 3 standard library only.
"""

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def load_axtest():
    spec = importlib.util.spec_from_file_location("axtest_under_test", str(REPO / "tools" / "axtest.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["axtest_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    ax = load_axtest()
    real = importlib.util.find_spec
    calls = []

    def counting(name, *a, **k):
        calls.append(name)
        if name == "qa_value_error":
            raise ValueError("x.__spec__ is None")
        if name == "qa_import_error":
            raise ImportError("broken")
        return real(name, *a, **k)

    importlib.util.find_spec = counting
    try:
        for _ in range(3):
            assert ax.python_module_available("json") is True
            assert ax.python_module_available("axiom_qa_no_such_module") is False
            assert ax.python_module_available("qa_value_error") is False
            assert ax.python_module_available("qa_import_error") is False
    finally:
        importlib.util.find_spec = real
    for n in ("json", "axiom_qa_no_such_module", "qa_value_error", "qa_import_error"):
        assert calls.count(n) == 1, "find_spec(%r) called %d times: %r" % (n, calls.count(n), calls)
    r = ax.resolve_exec_tokens(["python", "-c", "pass"], str(REPO))
    assert r[0] == sys.executable, r
    sys.stdout.buffer.write(b"OK qa_memo_once\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
