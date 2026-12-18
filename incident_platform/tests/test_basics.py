import json, pytest
from ipf import audit, check, config, db as dbm, evid, gen, graph, scen
from ipf.engine import Eng

CFG = config.load()

def test_audit_is_append_only():
    db = dbm.connect()
    audit.log(db, "I1", 0, "x", "k")
    with pytest.raises(Exception):
        db.execute("update audit set kind='changed'")
    with pytest.raises(Exception):
        db.execute("delete from audit")

def test_generator_repeatable_and_sized():
    a, b = dbm.connect(), dbm.connect()
    gen.make(a, seed=5); gen.make(b, seed=5)
    rows = lambda d: [tuple(r) for r in d.execute("select * from history order by id")]
    assert rows(a) == rows(b)
    c = dbm.connect()
    n = gen.make(c, seed=5, plants=1, lines=1, machines=2, hist=3)
    assert n["assets"] == 1 + 3 + 2 and n["history"] == 3        # plant + (line, cooling, order) + 2 machines
    assert c.execute("select count(*) from history").fetchone()[0] == 3

def make_db(name):
    db = dbm.connect()
    scen.setup(db, json.load(open(f"scenarios/{name}.json")))
    return db

def test_shared_dependency_found_and_independent_not_found():
    g = graph.build(make_db("golden"))
    assert graph.common(g, ["M-17", "M-18"]) == ["C-1"]
    g2 = graph.build(make_db("independent"))
    assert graph.common(g2, ["X-A", "X-B"]) == []

def test_confirmed_evidence_needs_trusted_source_or_verifier():
    db = make_db("golden")
    with pytest.raises(ValueError):
        evid.add(db, CFG, "I1", "CONFIRMED", "engineer says so", "C-1", "engineer", 0, who="eng1")
    evid.add(db, CFG, "I1", "CONFIRMED", "measured", "C-1", "inspection", 0, who="i2", verified_by="i2")
    evid.add(db, CFG, "I1", "SUSPECTED", "engineer says so", "C-1", "engineer", 0)

CTX = {"inc": "INC-1", "accepted": 345.8, "gap": 254.2, "eids": {1, 2}}
def good(**kw):
    d = {"incident_id": "INC-1", "accepted": 345.8, "gap": 254.2, "gaps": [], "recs": [],
         "hyps": [{"name": "h", "band": "Low", "cites": [{"evidence_id": 1, "why": "x"}]}]}
    d.update(kw); return d

@pytest.mark.parametrize("raw,ok", [
    (good(), True),
    (good(accepted=391.3), False),                                        # wrong number
    (good(incident_id="INC-9"), False),                                   # other incident
    (good(approved=True), False),                                         # AI tries to add an approval
    (good(hyps=[{"name": "h", "band": "Certain", "cites": []}]), False),  # bad band
    (good(hyps=[{"name": "h", "band": "Low", "cites": [{"evidence_id": 99, "why": "x"}]}]), False),  # unknown evidence
    ("not a dict", False),
])
def test_checker(raw, ok):
    assert (check.check(raw, CTX)[0] is not None) == ok

def test_platform_still_useful_when_ai_fails_or_is_invalid():
    for bad_ai in (lambda ctx: 1 / 0, lambda ctx: {"nonsense": 1}):
        e = scen.run("scenarios/golden.json", CFG, ai=bad_ai, until=0)
        s = e.summary()
        assert s["status"] == "INVESTIGATING"
        assert s["hypotheses"] and all("AI unavailable" in h[0] for h in s["hypotheses"])
        assert e.db.execute("select count(*) from audit where kind='ai_fallback'").fetchone()[0] >= 1
