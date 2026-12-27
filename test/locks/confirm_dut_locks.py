#!/usr/bin/env python3
"""Confirm with clang that the marked data of the driver is used with its lock held.

Syntax check of the marked files with -Wthread-safety, on the kernel headers K and KG (test/integration/README.md).
Marks: __guarded_by() on a field, __must_hold() on a function that expects the lock from its caller.
Exit 0: no report. Exit 1: a report, printed. Exit 2: the check itself is not valid. Needs clang 23.
-Wno-thread-safety-precise: clang does not know that dev->wl is the wl of the caller. So the check does not
tell the lock of one device from the lock of another.
"""
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
FILES = ("main.c", "beacon.c")
CLANG = [os.environ.get("CLANG", "clang"), "-fsyntax-only", "-Wno-everything", "-Wthread-safety", "-Wthread-safety-beta",
         "-Wno-thread-safety-precise", "-fexperimental-late-parse-attributes"]
# Three good and three bad functions: without the right answer here, silence on the driver says nothing.
SAMPLE = """
struct box { struct sk_buff *item __guarded_by(&lock); spinlock_t lock; struct mutex m; };
struct dev { struct box *b; };
static void need(struct dev *d) __must_hold(&d->b->m)
{ }
void good1(struct dev *d) { guard(mutex)(&d->b->m); need(d); }
void good2(struct box *b) { scoped_guard(spinlock_irqsave, &b->lock) { b->item = NULL; } }
void good3(struct dev *d) { struct box *b = d->b; guard(mutex)(&b->m); if (d->b) return; need(d); }
void bad1(struct dev *d) { need(d); }
void bad2(struct box *b) { b->item = NULL; }
void bad3(struct box *b) { scoped_guard(spinlock_irqsave, &b->lock) { } b->item = NULL; }
"""
REPORT = re.compile(r"^(\S+?):(\d+):\d+: (?:warning|error|fatal error): (.*)$", re.M)


def not_valid(text):
    print(f"NOT VALID: {text}")
    sys.exit(2)


def kernel_flags():
    """The flags of the integration harness, with the two headers around the kernel's."""
    r = subprocess.run(["make", "-s", "-C", str(REPO / "test/integration"), "--eval=pf: ; @echo '$(KFLAGS)'", "pf"],
                       capture_output=True, text=True, check=False)
    if r.returncode or "-nostdinc" not in r.stdout:
        not_valid(f"no compiler flags: {r.stderr[-1500:]}")
    flags = shlex.split(r.stdout.strip().splitlines()[-1])
    at = next(i for i, f in enumerate(flags) if f.endswith("/linux/compiler_types.h")) + 1
    return [*flags[:at], "-include", str(HERE / "ctx_pre.h"), *flags[at:], "-include", str(HERE / "ctx_post.h")]


def reports(flags, path):
    r = subprocess.run([*CLANG, *flags, str(path)], cwd=REPO / "test/integration", capture_output=True, text=True, check=False)
    if r.returncode:
        not_valid(f"clang cannot read {path.name}\n{r.stderr[:3000]}")
    # The kernel's own headers have functions that take a lock for their caller. They have no marks before Linux 7.0.
    own = (str(REPO), str(path))
    return [(pathlib.Path(f), int(n), text) for f, n, text in REPORT.findall(r.stderr)
            if str((REPO / "test/integration" / f).resolve()).startswith(own)]


def main():
    flags = kernel_flags()
    with tempfile.TemporaryDirectory() as tmp:
        sample = pathlib.Path(tmp).resolve() / "sample.c"
        sample.write_text(SAMPLE)
        lines = SAMPLE.splitlines()
        hit = {re.search(r"void (\w+)", lines[n - 1])[1] for _, n, _ in reports(flags, sample)}
    if hit != {"bad1", "bad2", "bad3"}:
        not_valid(f"the sample gives {sorted(hit)}")
    found = [x for name in FILES for x in reports(flags, REPO / "b43-next" / name)]
    for f, n, text in found:
        print(f"{f.name}:{n}: {text}")
    print(f"FAILED: {len(found)} reports" if found else f"ok: no report in {' and '.join(FILES)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
