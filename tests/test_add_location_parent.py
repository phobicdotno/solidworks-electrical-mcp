"""add_location with a parent: nest a location under another one.

Measured 2026-12-04 on 2025 SP5: add_location(parent_location_id=...) raised
AttributeError, because the location interface has no setParentID (its type
library lists no parent member at all), and left a half-made top-level
location behind. The parent is the raw field loc_loc_id, set with
setProperty after insert; the tag path then reads "+L1+L2".

Cases:
  A. with a parent: setProperty("loc_loc_id", parent) is used, the result
     carries the nested tag path and is ok
  B. the same tag under ANOTHER parent, or at the top level, is no clash
     (a child "L1" under "+L1" is normal); the same tag under the same
     parent is refused before anything is inserted
  C. an unknown parent id is refused before anything is inserted
  D. a parent that does not take (tag path stays top level) is not ok

Run directly:
    .venv/Scripts/python.exe tests/test_add_location_parent.py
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


class Loc:
    def __init__(self, mgr, lid, tag="", parent=None, desc=""):
        self.mgr, self.lid, self.tag, self.parent, self.desc = mgr, lid, tag, parent, desc
        self.log = []

    def getID(self):
        return self.lid

    def getTag(self):
        return self.tag

    def setTag(self, v):
        self.tag = v
        return 0

    def setTagRoot(self, v):
        return 0

    def setTagNumber(self, v):
        return 0

    def getTagPath(self):
        up = self.mgr.by_id[self.parent].getTagPath() if self.parent else ""
        return f"{up}+{self.tag}"

    def getDescription(self, lang):
        return self.desc

    def setDescription(self, lang, v):
        self.desc = v
        return 0

    def setProperty(self, name, value):
        self.log.append((name, value))
        if name == "loc_loc_id" and self.mgr.parent_takes:
            self.parent = value
        return 0

    def insert(self):
        self.mgr.by_id[self.lid] = self
        self.mgr.inserted.append(self.lid)
        return 0

    def update(self):
        return 0


class Mgr:
    def __init__(self):
        self.by_id, self.inserted, self.parent_takes = {}, [], True
        self.by_id[3] = Loc(self, 3, "L1")
        self.by_id[10] = Loc(self, 10, "L1", parent=3)
        self.by_id[11] = Loc(self, 11, "L9")
        self.next = 100

    def getEwProjectLocationArray(self):
        return list(self.by_id.values())

    def newEwProjectLocation(self):
        self.next += 1
        return Loc(self, self.next)


class Proj:
    def __init__(self):
        self.mgr = Mgr()

    def getEwProjectLocationManager(self):
        return self.mgr


class App:
    def __init__(self):
        self.proj = Proj()

    def getEwProjectCurrent(self):
        return self.proj


def main() -> int:
    each = wf._each
    wf._each = lambda client, arr: list(arr or [])
    try:
        # --- A ----------------------------------------------------------
        app = App()
        r = wf.add_location(app, None, "L2", "Power box", parent_location_id=3,
                            dry_run=False)
        new = app.proj.mgr.by_id[r["location"]["id"]]
        check(r["ok"] and r["location"]["tag_path"] == "+L1+L2", f"A: got {r}")
        check(new.log == [("loc_loc_id", 3)],
              f"A: the parent goes in through setProperty, got {new.log}")

        # --- B ----------------------------------------------------------
        app = App()
        r = wf.add_location(app, None, "L9", "nested twin", parent_location_id=3,
                            dry_run=False)
        check(r["ok"] and r["location"]["tag_path"] == "+L1+L9",
              f"B: a tag used at the top level is free under a parent, got {r}")
        app = App()
        try:
            wf.add_location(app, None, "L1", "dup", parent_location_id=3,
                            dry_run=False)
            check(False, "B: +L1+L1 exists and must be refused")
        except ValueError:
            pass
        check(app.proj.mgr.inserted == [], "B: a refusal inserts nothing")

        # --- C ----------------------------------------------------------
        app = App()
        try:
            wf.add_location(app, None, "L2", "x", parent_location_id=999,
                            dry_run=False)
            check(False, "C: an unknown parent must be refused")
        except ValueError:
            pass
        check(app.proj.mgr.inserted == [], "C: a refusal inserts nothing")

        # --- D ----------------------------------------------------------
        app = App()
        app.proj.mgr.parent_takes = False
        r = wf.add_location(app, None, "L2", "x", parent_location_id=3,
                            dry_run=False)
        check(r["ok"] is False and r["location"]["tag_path"] == "+L2",
              f"D: a parent that did not take is not ok, got {r}")
    finally:
        wf._each = each
    if failures:
        print(f"{len(failures)} failure(s)")
        return 1
    print("ok: add_location nests under a parent through loc_loc_id")
    return 0


if __name__ == "__main__":
    sys.exit(main())
