from app.memory import rule_engine as re_


def _fb(store, tags, text="", thumb=-1, sid=1):
    store.ensure_user("u")
    return store.add_feedback("u", sid, None, thumb, tags, text)


def test_repeated_feedback_raises_confidence(store):
    _fb(store, ["too_long"])
    re_.consolidate(store, "u")
    c1 = store.get_rules("u")[0]["confidence"]
    _fb(store, ["too_long"])
    re_.consolidate(store, "u")
    assert store.get_rules("u")[0]["confidence"] > c1
    assert len(store.get_rules("u")[0]["evidence"]) == 2


def test_contradiction_lowers_and_eventually_flips(store):
    _fb(store, ["too_long"]); re_.consolidate(store, "u")
    for _ in range(4):
        _fb(store, ["too_short"]); re_.consolidate(store, "u")
    active = {r["dim"]: r["value"] for r in re_.get_active_rules(store, "u")}
    assert active["length"] == "detailed"


def test_time_decay_drops_stale_rules(store, clock):
    _fb(store, ["too_long"]); re_.consolidate(store, "u")
    assert re_.get_active_rules(store, "u")
    clock.day = 200
    assert re_.get_active_rules(store, "u") == []


def test_text_inference(store):
    _fb(store, [], "please make it shorter and give more examples"); re_.consolidate(store, "u")
    keys = {f"{r['dim']}:{r['value']}" for r in re_.get_active_rules(store, "u")}
    assert {"length:short", "examples:more"} <= keys


def test_top_n_limit(store):
    _fb(store, list(re_.TAG_SIGNALS)); re_.consolidate(store, "u")
    assert len(re_.get_active_rules(store, "u", top_n=3)) <= 3
