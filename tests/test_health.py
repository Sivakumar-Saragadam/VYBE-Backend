import pytest

from tests.conftest import API


@pytest.mark.parametrize("path", ["/health", "/health/db"])
def test_health_accepts_get_and_head(client, path):
    response = client.get(f"{API}{path}")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

    assert client.head(f"{API}{path}").status_code == 200
