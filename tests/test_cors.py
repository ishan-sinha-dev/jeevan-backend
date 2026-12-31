def test_other_websites_are_not_allowed_to_call_the_api(client):
    res = client.options("/health", headers={
        "Origin": "https://evil.example",
        "Access-Control-Request-Method": "GET",
    })

    assert "access-control-allow-origin" not in res.headers
    assert "access-control-allow-credentials" not in res.headers


def test_the_api_still_answers_normal_requests(client):
    assert client.get("/health").json() == {"status": "ok"}
