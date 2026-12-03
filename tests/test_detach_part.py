"""detach_manufacturer_part: take a wrong part off a component.

A copied drawing had an overview box carrying a 5-in-1 antenna part that
belonged to another device, so the BOM counted an antenna that is not there.
The component interface cannot take a part off; the project part's remove()
can.

Cases:
  A. dry run shows the part and removes nothing
  B. a real run removes exactly that part, the other part stays
  C. a part that belongs to another component is refused
  D. a part whose getObjectID collides with the component id but whose owner
     is another object (a location) is refused

Run directly:
    .venv/Scripts/python.exe tests/test_detach_part.py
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


class Owner:
    def __init__(self, oid):
        self.oid = oid

    def getID(self):
        return self.oid


class Part:
    def __init__(self, store, pid, obj, owner, ref):
        self.store, self.pid, self.obj, self.owner, self.ref = store, pid, obj, owner, ref

    def getID(self):
        return self.pid

    def getObjectID(self):
        return self.obj

    def getEwProjectComponent(self):
        return Owner(self.owner) if self.owner is not None else None

    def getManufacturer(self):
        return "Acme"

    def getReference(self):
        return self.ref

    def getDescription(self, lang):
        return self.ref

    def remove(self):
        self.store.remove(self)
        return 0


class Mgr:
    def __init__(self, parts):
        self.parts = parts

    def getEwProjectManufacturerPartArray(self):
        return list(self.parts)

    def findEwProjectManufacturerPartByID(self, pid):
        return next(p for p in self.parts if p.pid == pid)


class Proj:
    def __init__(self, parts):
        self.mgr = Mgr(parts)

    def getEwProjectManufacturerPartManager(self):
        return self.mgr


def build():
    store: list = []
    store += [Part(store, 1, 100, 100, "RADIO"), Part(store, 2, 100, 100, "ANTENNA"),
              Part(store, 3, 200, 200, "OTHER"), Part(store, 4, 100, None, "RAIL")]
    return store, Proj(store)


def run(proj, **kw):
    orig = (wf._project, wf._each)
    wf._project = lambda app: proj
    wf._each = lambda client, arr: list(arr or ())
    try:
        return wf.detach_manufacturer_part(None, None, **kw)
    finally:
        wf._project, wf._each = orig


# --- A ---------------------------------------------------------------------
store, p = build()
r = run(p, component_id=100, part_id=2)
check(r["ok"] and r["dry_run"] and r["plan"]["part"]["reference"] == "ANTENNA", f"A: {r}")
check(len(store) == 4, "A: dry run removed something")

# --- B ---------------------------------------------------------------------
r = run(p, component_id=100, part_id=2, dry_run=False)
check(r["ok"] and [x["reference"] for x in r["parts_after"]] == ["RADIO"], f"B: {r}")
check(len(store) == 3, "B: expected exactly one part removed")

# --- C ---------------------------------------------------------------------
store, p = build()
r = run(p, component_id=100, part_id=3, dry_run=False)
check(not r["ok"] and len(store) == 4, f"C: {r}")

# --- D ---------------------------------------------------------------------
r = run(p, component_id=100, part_id=4, dry_run=False)
check(not r["ok"] and len(store) == 4, f"D: {r}")

print("FAILED" if failures else "OK", len(failures))
sys.exit(1 if failures else 0)
