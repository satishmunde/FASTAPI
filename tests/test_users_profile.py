def test_update_profile(client, auth_headers, regular_user):
    response = client.put(
        "/api/users/me/profile/",
        json={"first_name": "Ada", "last_name": "Lovelace", "email": "ada@example.com"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["profile"]["first_name"] == "Ada"
    assert body["profile"]["last_name"] == "Lovelace"


def test_get_profile(client, auth_headers, regular_user):
    response = client.get("/api/users/me/", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["phone_number"] == regular_user.phone_number
