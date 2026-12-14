
def test_create_custom_url(client):
    response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "custom_alias": "example-test"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["original_url"] == "https://example.com/"
    assert data["short_code"] == "example-test"
    assert data["is_custom"] is True
    assert data["short_url"].endswith("/example-test")


def test_duplicate_custom_alias(client):
    payload = {
        "original_url": "https://example.com",
        "custom_alias": "example-test"
    }

    first_response = client.post("/api/shorten", json=payload)
    second_response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://google.com",
            "custom_alias": "example-test"
        }
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409


def test_create_automatic_url(client):
    response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "custom_alias": None
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["short_code"]
    assert data["is_custom"] is False


def test_redirect_url(client):
    create_response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "custom_alias": "redirect-test"
        }
    )

    assert create_response.status_code == 200

    response = client.get(
        "/redirect-test",
        follow_redirects=False
    )

    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/"


def test_click_count(client):
    client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "custom_alias": "click-test"
        }
    )

    # Visit the shortened URL
    client.get(
        "/click-test",
        follow_redirects=False
    )

    # Check statistics
    stats_response = client.get("/api/stats/click-test")

    assert stats_response.status_code == 200
    assert stats_response.json()["clicks"] == 1


def test_invalid_short_code(client):
    response = client.get(
        "/this-code-does-not-exist",
        follow_redirects=False
    )

    assert response.status_code == 404

def test_custom_alias_case_insensitive(client):
    # Create an alias with mixed case
    response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "custom_alias": "MyProject"
        }
    )

    assert response.status_code == 200

    # Test lowercase alias
    lower_response = client.get(
        "/myproject",
        follow_redirects=False
    )

    assert lower_response.status_code == 302
    assert lower_response.headers["location"] == "https://example.com/"

    # Test uppercase alias
    upper_response = client.get(
        "/MYPROJECT",
        follow_redirects=False
    )

    assert upper_response.status_code == 302
    assert upper_response.headers["location"] == "https://example.com/"

def test_invalid_url(client):
    response = client.post(
        "/api/shorten",
        json={
            "original_url": "not-a-valid-url",
            "custom_alias": "invalid-test"
        }
    )

    assert response.status_code == 422
    
def test_missing_original_url(client):
    response = client.post(
        "/api/shorten",
        json={
            "custom_alias": "missing-url"
        }
    )

    assert response.status_code == 422