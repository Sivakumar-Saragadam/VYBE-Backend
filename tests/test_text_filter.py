import pytest

from app.core.text_filter import contains_blocked_word
from tests.conftest import API, PASSWORD
from tests.test_events import body, create


MESSAGE = "Please remove offensive words and try again."


@pytest.mark.parametrize("value", ["What the FUCK", "sh1t show", "b!tch", "fück"])
def test_blocks_offensive_words(value):
    assert contains_blocked_word(value)


@pytest.mark.parametrize(
    "value",
    [
        "Scunthorpe classic assembly",
        "Hancock Hall, 5th floor @ 7",
        "Siva Kumar",
        "Cumin cooking class",
        "Bring $10!",
        "Dinner cum party with SPIC MACAY",
        "Randi and Kike",
        "Walk against rape",
        "తెలుగు సంగీతం",
    ],
)
def test_allows_ordinary_text(value):
    assert not contains_blocked_word(value)


def rejected(response):
    return response.status_code == 422 and MESSAGE in response.text


@pytest.mark.parametrize("field", ["title", "description", "venue", "city"])
def test_events_reject_offensive_text(client, make_user, field):
    user = make_user()
    event = create(client, user)
    bad = body(**{field: "a shitty night"})

    assert rejected(client.post(f"{API}/events", json=bad, headers=user.headers))
    assert rejected(
        client.put(f"{API}/events/{event['id']}", json=bad, headers=user.headers)
    )


@pytest.mark.parametrize("field", ["full_name", "username", "bio", "city"])
def test_profiles_reject_offensive_text(client, make_user, field):
    user = make_user()
    profile = {"full_name": "Test User", "username": "tester", field: "big_whore"}

    assert rejected(
        client.put(f"{API}/users/me", json=profile, headers=user.headers)
    )


def test_sign_up_rejects_offensive_name(client):
    assert rejected(
        client.post(
            f"{API}/auth/register",
            json={
                "full_name": "Fuck You",
                "email": "x@example.com",
                "password": PASSWORD,
            },
        )
    )
