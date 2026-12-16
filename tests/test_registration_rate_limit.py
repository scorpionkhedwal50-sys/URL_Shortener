
def test_registration_rate_limit(client):
    responses = []

    for i in range(6):
        response = client.post(
            "/api/auth/register",
            json={
                "email": f"ratelimit{i}@example.com",
                "password": "Password123!"
            }
        )
        responses.append(response.status_code)

    assert responses.count(201) == 5
    assert responses.count(429) == 1
