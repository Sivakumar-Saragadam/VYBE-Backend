from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from tests.conftest import API


JPEG = b"\xff\xd8\xff\xe0" + b"0" * 32
NEARBY = f"{API}/events/nearby?latitude=17.4&longitude=78.4"
MAP = f"{API}/events/map?min_lat=17&min_lon=78&max_lat=18&max_lon=79"


def hours(value):
    return (datetime.now(timezone.utc) + timedelta(hours=value)).isoformat()


def body(**changes):
    return {
        "title": "Meetup",
        "category": "Music",
        "start_time": hours(1),
        "latitude": 17.4,
        "longitude": 78.4,
        **changes,
    }


def create(client, user, **changes):
    response = client.post(
        f"{API}/events", json=body(**changes), headers=user.headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def titles(client, url, headers=None):
    response = client.get(url, headers=headers)
    assert response.status_code == 200, response.text
    return [event["title"] for event in response.json()]


def test_create_edit_and_delete(client, make_user):
    owner, other = make_user(), make_user("other@example.com")
    event = create(client, owner, end_time=hours(3), venue="Hall")
    url = f"{API}/events/{event['id']}"

    assert (event["latitude"], event["longitude"]) == (17.4, 78.4)
    assert client.get(url).json() == event

    assert client.put(url, json=body(), headers=other.headers).status_code == 403
    updated = client.put(
        url, json=body(title="New", latitude=17.5), headers=owner.headers
    ).json()
    assert (updated["title"], updated["latitude"]) == ("New", 17.5)

    assert client.delete(url, headers=other.headers).status_code == 403
    assert client.delete(url, headers=owner.headers).status_code == 204
    assert client.get(url).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"latitude": 999},
        {"longitude": -181},
        {"start_time": hours(2), "end_time": hours(1)},
        # One time with an offset and one without must not crash.
        {"start_time": hours(2), "end_time": "2020-01-01T10:00:00"},
    ],
)
def test_invalid_events_are_rejected(client, make_user, changes):
    response = client.post(
        f"{API}/events", json=body(**changes), headers=make_user().headers
    )
    assert response.status_code == 422


def test_invalid_ids_and_coordinates(client):
    assert client.get(f"{API}/events/not-a-uuid").status_code == 422
    assert client.get(f"{API}/events/{uuid4()}").status_code == 404
    assert (
        client.get(f"{API}/events/nearby?latitude=999&longitude=0").status_code == 422
    )


def test_finished_events_are_hidden(client, make_user):
    user = make_user()
    create(client, user, title="running", start_time=hours(-2), end_time=hours(1))
    create(client, user, title="ended", start_time=hours(-3), end_time=hours(-1))
    create(client, user, title="open recent", start_time=hours(-3))
    create(client, user, title="open old", start_time=hours(-30))

    for url in (NEARBY, MAP, f"{API}/events"):
        assert set(titles(client, url)) == {"running", "open recent"}


def test_offsets_are_respected(client, make_user):
    event = create(client, make_user(), start_time="2030-01-01T19:00:00+05:30")
    start = datetime.fromisoformat(event["start_time"].replace("Z", "+00:00"))
    assert start == datetime(2030, 1, 1, 13, 30, tzinfo=timezone.utc)


def test_list_paging(client, make_user):
    user = make_user()
    for number in range(3):
        create(client, user, title=str(number), start_time=hours(number + 1))

    assert titles(client, f"{API}/events?limit=2") == ["0", "1"]
    assert titles(client, f"{API}/events?limit=2&offset=2") == ["2"]


def test_nearby_distance_and_radius(client, make_user):
    user = make_user()
    create(client, user, title="far", latitude=17.5)
    create(client, user, title="here")

    assert titles(client, NEARBY) == ["here"]
    events = client.get(f"{NEARBY}&radius=50000").json()
    assert [event["title"] for event in events] == ["here", "far"]
    assert events[0]["distance_meters"] == pytest.approx(0, abs=1)
    assert events[1]["distance_meters"] == pytest.approx(11_000, rel=0.02)


def test_favorites(client, make_user):
    user = make_user()
    event = create(client, user)
    url = f"{API}/events/{event['id']}/favorite"

    for _ in range(2):
        assert client.post(url, headers=user.headers).json()["is_favorited"] is True

    assert titles(client, f"{API}/events/favorites", user.headers) == ["Meetup"]
    assert client.delete(url, headers=user.headers).json()["is_favorited"] is False
    assert client.get(url, headers=user.headers).json()["is_favorited"] is False


def test_reported_event_is_hidden_from_the_reporter(client, make_user, sql):
    owner, reporter = make_user(), make_user("reporter@example.com")
    event = create(client, owner)
    url = f"{API}/events/{event['id']}/report"

    assert client.post(url, json={"reason": "spam"}).status_code in (401, 403)
    assert (
        client.post(url, json={"reason": "spam"}, headers=owner.headers).status_code
        == 400
    )
    assert (
        client.post(url, json={"reason": "nope"}, headers=reporter.headers).status_code
        == 422
    )

    for reason in ("spam", "scam"):
        response = client.post(
            url, json={"reason": reason}, headers=reporter.headers
        )
        assert response.status_code == 200

    assert [tuple(row) for row in sql("SELECT reason FROM event_reports")] == [
        ("scam",)
    ]
    assert titles(client, NEARBY, reporter.headers) == []
    assert titles(client, NEARBY, owner.headers) == ["Meetup"]


def test_blocking_hides_events_both_ways(client, make_user):
    first, second = make_user(), make_user("second@example.com")
    event = create(client, first, title="by first")
    create(client, second, title="by second")
    client.post(f"{API}/events/{event['id']}/favorite", headers=second.headers)
    url = f"{API}/users/{second.id}/block"

    for _ in range(2):
        assert client.post(url, headers=first.headers).json()["is_blocked"] is True

    for path in (NEARBY, MAP, f"{API}/events"):
        assert titles(client, path, first.headers) == ["by first"]
        assert titles(client, path, second.headers) == ["by second"]
        assert len(titles(client, path)) == 2

    assert titles(client, f"{API}/events/favorites", second.headers) == []

    blocks = client.get(f"{API}/users/me/blocks", headers=first.headers).json()
    assert [user["id"] for user in blocks] == [second.id]

    assert client.delete(url, headers=first.headers).json()["is_blocked"] is False
    assert len(titles(client, NEARBY, first.headers)) == 2


def test_block_errors(client, make_user):
    user = make_user()

    def block(user_id):
        return client.post(
            f"{API}/users/{user_id}/block", headers=user.headers
        ).status_code

    assert block(user.id) == 400
    assert block(uuid4()) == 404


def test_bad_token_on_public_list_is_401(client):
    response = client.get(NEARBY, headers={"Authorization": "Bearer nonsense"})
    assert response.status_code == 401


def test_event_image_upload_replace_and_delete(client, make_user, storage):
    user = make_user()
    event = create(client, user)
    url = f"{API}/events/{event['id']}"

    def upload(contents):
        # The declared type is wrong on purpose: only the bytes count.
        return client.post(
            f"{url}/image",
            files={"file": ("a.jpg", contents, "image/jpeg")},
            headers=user.headers,
        )

    assert upload(b"not an image").status_code == 400
    assert upload(b"").status_code == 400
    assert upload(JPEG + b"0" * 5 * 1024 * 1024).status_code == 400
    assert storage.uploaded == []

    first = upload(JPEG).json()["image_url"]
    assert f"/public/event-images/{event['id']}/" in first
    assert storage.deleted == []

    upload(JPEG)
    assert storage.deleted == storage.uploaded[:1]

    # Editing without image_url keeps the image.
    edited = client.put(url, json=body(), headers=user.headers).json()
    assert edited["image_url"]

    client.delete(url, headers=user.headers)
    assert storage.deleted == storage.uploaded


def test_cannot_delete_another_users_image(client, make_user, storage):
    victim, attacker = make_user(), make_user("attacker@example.com")
    victim_event = create(client, victim)
    victim_url = client.post(
        f"{API}/events/{victim_event['id']}/image",
        files={"file": ("a.jpg", JPEG, "image/jpeg")},
        headers=victim.headers,
    ).json()["image_url"]

    event = create(client, attacker, image_url=victim_url)
    client.delete(f"{API}/events/{event['id']}", headers=attacker.headers)

    assert storage.deleted == []
