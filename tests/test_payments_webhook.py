import json
import time

from app.features.payments.models import PaymentOrder
from tests.conftest import build_cashfree_signature


def test_webhook_rejects_invalid_signature(client, db, regular_user):
    db.add(
        PaymentOrder(
            user_id=regular_user.id,
            order_id="order-webhook-1",
            amount=100.00,
            status="PENDING",
        )
    )
    db.commit()

    payload = json.dumps(
        {"order": {"order_id": "order-webhook-1"}, "payment": {"payment_status": "SUCCESS"}}
    )
    # Use current timestamp for timestamp skew validation
    timestamp = str(int(time.time()))
    response = client.post(
        "/api/payment/webhook/",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Signature": "invalid",
            "X-Webhook-Timestamp": timestamp,
        },
    )
    assert response.status_code == 401


def test_webhook_updates_order_and_is_idempotent(client, db, regular_user, fake_redis):
    db.add(
        PaymentOrder(
            user_id=regular_user.id,
            order_id="order-webhook-2",
            amount=250.00,
            status="PENDING",
        )
    )
    db.commit()

    payload = json.dumps(
        {"order": {"order_id": "order-webhook-2"}, "payment": {"payment_status": "SUCCESS"}}
    )
    # Use current timestamp for timestamp skew validation
    timestamp = str(int(time.time()))
    signature = build_cashfree_signature(payload, timestamp, "test-cashfree-secret-for-webhooks")
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Signature": signature,
        "X-Webhook-Timestamp": timestamp,
    }

    first = client.post("/api/payment/webhook/", content=payload, headers=headers)
    assert first.status_code == 200
    assert first.json()["message"] == "Webhook processed successfully"

    order = db.query(PaymentOrder).filter(PaymentOrder.order_id == "order-webhook-2").one()
    assert order.status == "PAID"

    second = client.post("/api/payment/webhook/", content=payload, headers=headers)
    assert second.status_code == 200
    assert second.json()["message"] == "Webhook already processed"
