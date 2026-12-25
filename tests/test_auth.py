import pytest

from tests.conftest import API, PASSWORD


def register(client, email):
    return client.post(
        f"{API}/auth/register",
        json={"full_name": "Test User", "email": email, "password": PASSWORD},
    )


def login(client, email, password=PASSWORD):
    return client.post(
        f"{API}/auth/login",
        json={"email": email, "password": password},
    )


def verify(client, email, code):
    return client.post(
        f"{API}/auth/verify-email",
        json={"email": email, "code": code},
    )


def wrong(code):
    return "000000" if code != "000000" else "111111"


def test_same_email_prefix_on_two_domains(client, sql):
    assert register(client, "sam@example.com").status_code == 201
    assert register(client, "sam@example.org").status_code == 201

    usernames = [row[0] for row in sql("SELECT username FROM user_profiles")]
    assert "sam" in usernames
    assert len(set(usernames)) == 2


@pytest.mark.parametrize("local", ["a" * 60, "x", "+++", "sam+tag"])
def test_unusual_email_prefixes(client, sql, local):
    assert register(client, f"{local}@example.com").status_code == 201
    assert 3 <= len(sql("SELECT username FROM user_profiles")[0][0]) <= 50


def test_email_is_case_insensitive(client, make_user):
    make_user("Sam@Example.com")

    assert register(client, "sam@example.com").status_code == 409
    assert login(client, "SAM@example.com").status_code == 200


def test_old_mixed_case_account_can_still_log_in(client, make_user, sql):
    make_user("sam@example.com")
    sql("UPDATE users SET email = 'Sam@example.com'")

    assert login(client, "Sam@example.com").status_code == 200
    assert login(client, "sam@example.com").status_code == 200


def test_rapid_logins_all_succeed(client, make_user):
    make_user()

    assert [login(client, "sam@example.com").status_code for _ in range(5)] == [
        200
    ] * 5


def test_failed_logins_are_limited(client, make_user):
    make_user()

    for _ in range(10):
        assert login(client, "sam@example.com", "wrong-password").status_code == 401

    assert login(client, "sam@example.com").status_code == 429


def test_verification_attempts_are_limited(client, outbox):
    register(client, "sam@example.com")
    code = outbox[-1][2]

    for _ in range(5):
        assert verify(client, "sam@example.com", wrong(code)).status_code == 400

    response = verify(client, "sam@example.com", code)
    assert response.status_code == 400
    assert "Too many" in response.json()["detail"]


def test_resend_replaces_the_old_code(client, outbox, sql):
    register(client, "sam@example.com")
    sql("UPDATE email_verifications SET code = '123456'")

    url = f"{API}/auth/resend-verification"
    assert client.post(url, json={"email": "sam@example.com"}).status_code == 200
    # A second request within a minute is refused.
    assert client.post(url, json={"email": "SAM@example.com"}).status_code == 429

    assert len(outbox) == 2
    new_code = outbox[-1][2]

    if new_code != "123456":
        assert verify(client, "sam@example.com", "123456").status_code == 400

    assert verify(client, "sam@example.com", new_code).status_code == 200


def test_expired_code_can_be_replaced(client, outbox, sql):
    register(client, "sam@example.com")
    sql("UPDATE email_verifications SET expires_at = now() - interval '1 minute'")
    assert verify(client, "sam@example.com", outbox[-1][2]).status_code == 400

    client.post(
        f"{API}/auth/resend-verification", json={"email": "sam@example.com"}
    )
    assert verify(client, "sam@example.com", outbox[-1][2]).status_code == 200


@pytest.mark.parametrize("path", ["resend-verification", "forgot-password"])
def test_unknown_email_gets_the_same_response(client, make_user, outbox, path):
    register(client, "known@example.com")
    outbox.clear()

    known = client.post(f"{API}/auth/{path}", json={"email": "known@example.com"})
    unknown = client.post(f"{API}/auth/{path}", json={"email": "no@example.com"})

    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert [email for _, email, _ in outbox] == ["known@example.com"]


def test_password_reset(client, make_user, outbox):
    user = make_user()
    client.post(f"{API}/auth/forgot-password", json={"email": user.email})
    kind, _, code = outbox[-1]
    assert kind == "reset"

    def reset(value):
        return client.post(
            f"{API}/auth/reset-password",
            json={
                "email": user.email,
                "code": value,
                "new_password": "new-password-1",
            },
        ).status_code

    assert reset(wrong(code)) == 400
    assert reset(code) == 200
    assert reset(code) == 400

    assert login(client, user.email).status_code == 401
    assert login(client, user.email, "new-password-1").status_code == 200

    # Existing sessions are signed out.
    refresh = client.post(
        f"{API}/auth/refresh", json={"refresh_token": user.refresh_token}
    )
    assert refresh.status_code == 401


def test_reset_code_cannot_verify_email(client, outbox):
    register(client, "sam@example.com")
    verify_code = outbox[-1][2]
    client.post(f"{API}/auth/forgot-password", json={"email": "sam@example.com"})
    reset_code = outbox[-1][2]

    if reset_code != verify_code:
        assert verify(client, "sam@example.com", reset_code).status_code == 400


def test_refresh_and_logout(client, make_user):
    body = {"refresh_token": make_user().refresh_token}

    assert client.post(f"{API}/auth/refresh", json=body).status_code == 200
    assert client.post(f"{API}/auth/logout", json=body).status_code == 200
    assert client.post(f"{API}/auth/refresh", json=body).status_code == 401
