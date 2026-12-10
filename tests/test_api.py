from fastapi.testclient import TestClient
from app.main import create_app


def test_api_flow(sk):
    c = TestClient(create_app(sk))
    r = c.post("/sessions", json={"user_id": "u", "goal": "help me prepare"}).json()
    sid = r["session_id"]
    assert r["phase"] == "clarify" and len(r["questions"]) == 5
    c.post(f"/sessions/{sid}/clarifications", json={"answers": {"role": "software engineer"}})
    assert c.post(f"/sessions/{sid}/stage/next").status_code == 409
    c.post(f"/sessions/{sid}/clarifications", json={"answers": {"timeline": "4 weeks", "level": "beginner",
           "weak_areas": "dp", "hours_per_day": "2"}})
    for i in range(5):
        m = c.post(f"/sessions/{sid}/stage/next").json()
        if i == 0:
            c.post("/feedback", json={"user_id": "u", "session_id": sid, "message_id": m["id"],
                                      "thumb": -1, "tags": ["too_long"]})
        c.post(f"/sessions/{sid}/stage/complete")
    fin = c.post(f"/sessions/{sid}/finish").json()
    assert fin["profile"]["rules"][0]["key"] == "length:short"
    assert c.get(f"/messages/{m['id']}/why").status_code == 200
    assert c.delete("/users/u").json() == {"deleted": "u"}
    assert c.get("/users/u/profile").json()["rules"] == []


def test_api_keeps_unanswered_clarifications_open(sk):
    c = TestClient(create_app(sk))
    sid = c.post("/sessions", json={"user_id": "u", "goal": "help me prepare"}).json()["session_id"]
    response = c.post(f"/sessions/{sid}/clarifications", json={"answers": {"role": "software engineer"}})
    assert response.json()["phase"] == "clarify"
    assert set(response.json()["missing"]) == {"timeline", "level", "weak_areas", "hours_per_day"}
