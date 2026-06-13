def test_send_notification_requires_superuser(client, regular_user, auth_headers):
    response = client.post(
        "/api/notification/send-notification/",
        json={"title": "Hello", "message": "World"},
        headers=auth_headers,
    )
    assert response.status_code == 403


def test_send_notification_as_superuser(client, superuser_headers, regular_user):
    response = client.post(
        "/api/notification/send-notification/",
        json={
            "title": "Admin broadcast",
            "message": "Test message",
            "user_id": regular_user.id,
        },
        headers=superuser_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert len(body["ids"]) == 1


def test_list_notifications(client, auth_headers, superuser_headers, regular_user):
    client.post(
        "/api/notification/send-notification/",
        json={"title": "Hi", "message": "There", "user_id": regular_user.id},
        headers=superuser_headers,
    )
    response = client.get("/api/notification/", headers=auth_headers)
    assert response.status_code == 200
    assert len(response.json()) >= 1
