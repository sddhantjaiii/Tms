from tests.conftest import login

WIN = "?from=2026-06-12&to=2026-06-12"


def put(client, **kw):
    body = {"date": "2026-06-12", "kind": "morning", "yesterday": "y",
            "today": "t", "blockers": None} | kw
    return client.put("/api/standups", json=body)


def test_mood_set_via_upsert_and_clamped(client, org):
    login(client, "saket")
    assert put(client, mood=4).status_code == 200
    # read it back through the manager's aggregate path (no per-person endpoint):
    login(client, "siddhant")
    pts = client.get("/api/mood" + WIN).json()
    assert len(pts) == 1 and pts[0]["avgMood"] == 4.0 and pts[0]["count"] == 1

    # clamp: values outside 1-5 are pinned into range on upsert.
    login(client, "saket")
    assert put(client, mood=99).status_code == 200  # conflict-update -> clamps to 5
    login(client, "siddhant")
    pts = client.get("/api/mood" + WIN).json()
    assert pts[0]["avgMood"] == 5.0
    login(client, "saket")
    assert put(client, mood=0).status_code == 200  # clamps to 1
    login(client, "siddhant")
    assert client.get("/api/mood" + WIN).json()[0]["avgMood"] == 1.0


def test_daily_average_over_subtree(client, org):
    # two reports file mood on the same day -> manager sees one averaged point.
    login(client, "shivam"); put(client, mood=2)
    login(client, "saket"); put(client, mood=4)
    login(client, "siddhant")
    pts = client.get("/api/mood" + WIN).json()
    assert len(pts) == 1
    assert pts[0]["date"] == "2026-06-12"
    assert pts[0]["avgMood"] == 3.0  # (2 + 4) / 2
    assert pts[0]["count"] == 2


def test_standups_without_mood_excluded(client, org):
    login(client, "shivam"); put(client)              # no mood -> excluded
    login(client, "saket"); put(client, mood=5)       # counted
    login(client, "siddhant")
    pts = client.get("/api/mood" + WIN).json()
    assert pts[0]["count"] == 1 and pts[0]["avgMood"] == 5.0


def test_subtree_scoped_excludes_out_of_subtree(client, org):
    # satish is above siddhant; his mood must NOT appear in siddhant's trend.
    login(client, "satish"); put(client, mood=1)
    login(client, "saket"); put(client, mood=5)
    login(client, "siddhant")
    pts = client.get("/api/mood" + WIN).json()
    assert pts[0]["count"] == 1 and pts[0]["avgMood"] == 5.0  # only saket


def test_non_manager_forbidden(client, org):
    # saket is a leaf (subtree of just himself) -> no team trend, refused.
    login(client, "saket"); put(client, mood=3)
    res = client.get("/api/mood" + WIN)
    assert res.status_code == 403


def test_no_per_person_mood_in_payload(client, org):
    # the aggregate exposes ONLY date/avgMood/count — never a userId/per-person mood.
    login(client, "shivam"); put(client, mood=2)
    login(client, "saket"); put(client, mood=4)
    login(client, "siddhant")
    pts = client.get("/api/mood" + WIN).json()
    assert set(pts[0].keys()) == {"date", "avgMood", "count"}
