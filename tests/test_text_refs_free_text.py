"""Regression test: the text-reference scan must see free texts on pages.

A renumber reported "no text references" while three free-text notes still
spelled out old marks ("move -J12 from -J5 to this end"). The scan read
component, cable and folio descriptions and symbol texts, but never the
project's multilingual (free) texts.

Cases:
  A. a free text naming an old mark is reported, with its id and page id
  B. the whole-word rule holds: K3 does not hit K30 or MK3
  C. a project whose text manager raises still scans the rest

Run directly:
    .venv/Scripts/python.exe tests/test_text_refs_free_text.py
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from solidworks_electrical_mcp import workflows as wf

failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)
        print("FAIL:", msg)


class Obj:
    def __init__(self, **kw):
        self.kw = kw

    def __getattr__(self, name):
        if name in self.kw:
            v = self.kw[name]
            return v if callable(v) else (lambda *a: v)
        raise AttributeError(name)


def text(tid, fid, body):
    return Obj(getID=tid, getFileID=fid, getText=lambda lang: body)


def project(texts, comps=(), broken_texts=False):
    def text_mgr():
        if broken_texts:
            raise RuntimeError("no text manager")
        return Obj(getEwProjectMultilingualTextArray=list(texts))
    return Obj(
        getEwProjectComponentManager=Obj(getEwProjectComponentArray=list(comps)),
        getEwProjectCableManager=Obj(getEwProjectCableArray=[]),
        getEwProjectFileManager=Obj(getEwProjectFileArray=[]),
        getEwProjectSymbolManager=Obj(getProjectSymbolsFromFileID=[]),
        getEwProjectMultilingualTextManager=text_mgr,
    )


def scan(proj, tags):
    orig = (wf._project, wf._each)
    wf._project = lambda app: proj
    wf._each = lambda client, arr: list(arr or ())
    try:
        return wf._text_references_multi(None, None, tags)
    finally:
        wf._project, wf._each = orig


# --- A ---------------------------------------------------------------------
p = project([text(1, 10, "With option: move -J12 from -J5 to this end"),
             text(2, 10, "Only in use if option is added")])
hits = scan(p, ["J12"])
check(len(hits) == 1, f"A: expected one hit, got {hits}")
if hits:
    h = hits[0]
    check(h["kind"] == "free text" and h["id"] == 1 and h["file_id"] == 10
          and h["mark"] == "J12", f"A: wrong hit {h}")
if not failures:
    print("A ok: a free text naming an old mark is reported")

# --- B ---------------------------------------------------------------------
mark = len(failures)
p = project([text(3, 11, "see -K30 and MK3")])
check(scan(p, ["K3"]) == [], "B: K3 must not hit K30 or MK3")
check(len(scan(p, ["K30"])) == 1, "B: K30 must hit")
if len(failures) == mark:
    print("B ok: whole-word match")

# --- C ---------------------------------------------------------------------
mark = len(failures)
comp = Obj(getDescription=lambda lang: "spare for -J12", getID=5,
           getTag="J99")
p = project([], comps=[comp], broken_texts=True)
hits = scan(p, ["J12"])
check([h["kind"] for h in hits] == ["component description"],
      f"C: the rest must still be scanned, got {hits}")
if len(failures) == mark:
    print("C ok: a failing text manager does not stop the scan")

print()
if failures:
    print(f"{len(failures)} FAILURE(S)")
    sys.exit(1)
print("all free-text reference checks passed")
