from uuid import uuid4

from tests.conftest import API, PASSWORD
from tests.test_events import JPEG, create, titles


PROFILE = f"{API}/users/me"


def upload_photo(client, user):
    return client.post(
        f"{PROFILE}/image",
        files={"file": ("me.jpg", JPEG, "image/jpeg")},
        headers=user.headers,
    )


def delete_account(client, user, password):
    return client.request(
        "DELETE", PROFILE, json={"password": password}, headers=user.headers
    )


def test_saving_profile_keeps_fields_that_were_not_sent(client, make_user, storage):
    user = make_user()
    photo = upload_photo(client, user).json()["profile_image_url"]
    assert photo

    # This is what the app sends today.
    form = {
        "full_name": "New Name",
        "username": "newname",
        "bio": "Hello",
        "city": None,
        "date_of_birth": None,
    }
    profile = client.put(PROFILE, json=form, headers=user.headers).json()

    assert (profile["full_name"], profile["bio"]) == ("New Name", "Hello")
    assert profile["profile_image_url"] == photo

    cleared = client.put(
        PROFILE, json={**form, "bio": None}, headers=user.headers
    ).json()
    assert cleared["bio"] is None


def test_username_must_be_unique(client, make_user):
    first, second = make_user(), make_user("second@example.com")
    response = client.put(
        PROFILE,
        json={"full_name": "Second", "username": first.username},
        headers=second.headers,
    )
    assert response.status_code == 409


def test_replacing_photo_removes_the_old_one(client, make_user, storage):
    user = make_user()
    upload_photo(client, user)
    upload_photo(client, user)
    assert storage.deleted == storage.uploaded[:1]


def test_upload_without_storage_settings(client, make_user):
    response = upload_photo(client, make_user())
    assert response.status_code == 500
    assert response.json()["detail"] == "Image storage is not configured."


def test_delete_account(client, make_user, storage, sql):
    user, other = make_user(), make_user("other@example.com")
    event = create(client, user, title="mine")
    kept = create(client, other, title="kept")
    client.post(
        f"{API}/events/{event['id']}/image",
        files={"file": ("a.jpg", JPEG, "image/jpeg")},
        headers=user.headers,
    )
    upload_photo(client, user)
    client.post(f"{API}/events/{kept['id']}/favorite", headers=user.headers)
    client.post(
        f"{API}/events/{event['id']}/report",
        json={"reason": "spam"},
        headers=other.headers,
    )
    client.post(f"{API}/users/{user.id}/block", headers=other.headers)

    assert delete_account(client, user, "wrong-password").status_code == 403
    assert client.get(PROFILE, headers=user.headers).status_code == 200

    assert delete_account(client, user, PASSWORD).status_code == 204

    assert client.get(PROFILE, headers=user.headers).status_code == 401
    refresh = client.post(
        f"{API}/auth/refresh", json={"refresh_token": user.refresh_token}
    )
    assert refresh.status_code == 401
    assert titles(client, f"{API}/events") == ["kept"]
    assert sorted(storage.deleted) == sorted(storage.uploaded)

    for table in ("event_favorites", "event_reports", "user_blocks"):
        assert sql(f"SELECT count(*) FROM {table}")[0][0] == 0

    # The email can be used again.
    make_user()


def test_reporting_a_user(client, make_user, sql, monkeypatch):
    emails = []
    monkeypatch.setattr(
        "app.api.v1.users.send_report_email", lambda *args: emails.append(args)
    )
    reported, reporter = make_user(), make_user("reporter@example.com")

    def report(user_id, reason="spam"):
        return client.post(
            f"{API}/users/{user_id}/report",
            json={"reason": reason, "details": "Fake"},
            headers=reporter.headers,
        ).status_code

    assert report(reporter.id) == 400
    assert report(uuid4()) == 404
    assert report(reported.id, "nope") == 422
    assert emails == []

    # Reporting again replaces the first reason.
    assert report(reported.id) == 200
    assert report(reported.id, "scam") == 200
    assert [tuple(row) for row in sql("SELECT reason FROM user_reports")] == [
        ("scam",)
    ]
    assert emails[-1] == ("user", reported.id, "scam", "Fake")
