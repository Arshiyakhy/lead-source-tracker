"""Golden set runner.

Feeds every test case through the real pipeline (db.py) using a throwaway
database, then compares what we actually got with what we expected.

Run from the project folder:  python tests/run_golden.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden_set.json")


def expand(value):
    """Lets the json write 'x_REPEAT_200' to mean 'x' repeated 200 times."""
    if isinstance(value, str) and "_REPEAT_" in value:
        char, n = value.split("_REPEAT_")
        return char * int(n)
    return value


def fresh_db():
    path = os.path.join(tempfile.mkdtemp(), "test.db")
    db.DB_PATH = path
    db.init_db()


def run_cleaning_cases(cases):
    results = []
    for c in cases:
        detected, stated = expand(c["detected"]), expand(c["stated"])
        got_detected = db.clean_detected(detected)
        got_stated = db.clean_stated(stated)
        got = {
            "detected": got_detected,
            "stated": got_stated,
            "final": got_stated if got_stated else got_detected,
        }
        want = {k: expand(v) for k, v in c["expect"].items()}
        results.append((c["id"], got == want, want, got))
    return results


def run_scenario(sc_id, sc):
    fresh_db()
    for lead in sc["leads"]:
        db.save_lead(lead["name"], lead["email"], lead["detected"], lead["stated"], lead.get("last"))

    conn = db.connect()
    names = sorted(r["name"] for r in conn.execute("SELECT name FROM sources"))
    conn.close()
    per_source = {r["source"]: r["leads"] for r in db.leads_per_source()}

    got = {"source_names": names, "per_source": per_source}
    want = {
        "source_names": sc["expect"]["source_names"],
        "per_source": sc["expect"]["per_source"],
    }
    if "quality" in sc["expect"]:
        got["quality"] = db.quality_stats()
        want["quality"] = sc["expect"]["quality"]
    if "last_by_name" in sc["expect"]:
        got["last_by_name"] = {r["name"]: r["last"] for r in db.recent_leads(100)}
        want["last_by_name"] = sc["expect"]["last_by_name"]
    return (sc_id, got == want, want, got)


def run_touch_cases(cases):
    """The cookie logic lives in JavaScript, so we run it with node."""
    if not shutil.which("node"):
        print("SKIP  touch cases (node not installed)")
        return []
    runner = os.path.join(os.path.dirname(GOLDEN), "touch_runner.js")
    out = subprocess.run(["node", runner], capture_output=True, text=True)
    if out.returncode != 0:
        return [("touch_runner", False, "node ran ok", out.stderr.strip())]
    got_by_id = {r["id"]: r["got"] for r in json.loads(out.stdout)}
    return [(c["id"], got_by_id.get(c["id"]) == c["expect"], c["expect"], got_by_id.get(c["id"])) for c in cases]


def main():
    with open(GOLDEN) as f:
        golden = json.load(f)

    results = run_cleaning_cases(golden["cleaning_cases"])
    results += run_touch_cases(golden["touch_cases"])
    ps = golden["pipeline_scenario"]
    results.append(run_scenario("pipeline_scenario", ps))
    for sc in golden["edge_scenarios"]:
        results.append(run_scenario(sc["id"], sc))

    failed = [r for r in results if not r[1]]
    for name, ok, want, got in results:
        print(("PASS  " if ok else "FAIL  ") + name)
        if not ok:
            print("      expected:", want)
            print("      actual:  ", got)
    print("\n%d/%d passed" % (len(results) - len(failed), len(results)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
