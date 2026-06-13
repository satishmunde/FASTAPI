"""Payment authorization tests (G-TEST-01).

Tests for IDOR protection: users cannot access other users' payment orders.
"""

import pytest
from fastapi import status


class TestPaymentAuthorization:
    """Test that payment endpoints enforce user-scoped access."""

    def test_user_can_create_own_payment_order(self, client, regular_user, auth_headers):
        """User can create a payment order for themselves."""
        response = client.post(
            "/api/payment/create/",
            headers=auth_headers,
            json={
                "order_id": "user_order_123",
                "amount": "100.00",
                "customer_name": "Test User",
                "customer_phone": "+911234567890",
                "customer_email": "test@example.com",
            },
        )
        # May fail due to gateway, but should not be 403
        assert response.status_code != status.HTTP_403_FORBIDDEN
        assert response.status_code != status.HTTP_401_UNAUTHORIZED

    def test_user_can_verify_own_payment_order(self, client, regular_user, auth_headers, db):
        """User can verify their own payment order."""
        from app.features.payments.models import PaymentOrder

        # Create a payment order directly in DB (bypass gateway)
        order = PaymentOrder(
            user_id=regular_user.id,
            order_id="own_order_456",
            amount=200.00,
            status="PENDING",
        )
        db.add(order)
        db.commit()

        # Verify own order - should get response (gateway may fail)
        response = client.get(
            f"/api/payment/verify/own_order_456/",
            headers=auth_headers,
        )
        # Should not be 404 (order exists and belongs to user)
        # Gateway may return error but we should not get 404
        assert response.status_code != status.HTTP_404_NOT_FOUND

    def test_user_cannot_verify_other_users_payment_order(
        self, client, regular_user, auth_headers, db
    ):
        """IDOR test: User A cannot verify User B's payment order (G-SEC-01)."""
        from app.features.payments.models import PaymentOrder
        from app.features.users.models import User

        # Create another user
        other_user = User(
            phone_number="+919999999999",
            password="hashed_password",
            is_active=True,
        )
        db.add(other_user)
        db.commit()
        db.refresh(other_user)

        # Create order for other user
        other_order = PaymentOrder(
            user_id=other_user.id,
            order_id="other_user_order_789",
            amount=500.00,
            status="PENDING",
        )
        db.add(other_order)
        db.commit()

        # Regular user tries to verify other user's order
        response = client.get(
            f"/api/payment/verify/other_user_order_789/",
            headers=auth_headers,
        )

        # Should get 404 (not found for this user) - not 403 to avoid enumeration
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_user_cannot_refund_other_users_payment_order(
        self, client, regular_user, auth_headers, db
    ):
        """Refund endpoint also enforces user scope."""
        from app.features.payments.models import PaymentOrder
        from app.features.users.models import User

        # Create another user with a paid order
        other_user = User(
            phone_number="+918888888888",
            password="hashed_password",
            is_active=True,
        )
        db.add(other_user)
        db.commit()
        db.refresh(other_user)

        other_order = PaymentOrder(
            user_id=other_user.id,
            order_id="other_paid_order",
            amount=300.00,
            status="PAID",
        )
        db.add(other_order)
        db.commit()

        # Try to refund other user's order
        response = client.post(
            "/api/payment/refund/",
            headers=auth_headers,
            json={
                "order_id": "other_paid_order",
                "refund_amount": "100.00",
                "refund_note": "Trying to refund someone else's order",
            },
        )

        # Should get 404 - order not found for this user
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_payment_order_persisted_before_gateway_call(
        self, client, regular_user, auth_headers, db
    ):
        """G-ARCH-05: Order is persisted in PENDING state before gateway call."""
        from app.features.payments.models import PaymentOrder

        order_id = "persist_test_order"

        # Make request (may fail at gateway)
        response = client.post(
            "/api/payment/create/",
            headers=auth_headers,
            json={
                "order_id": order_id,
                "amount": "50.00",
                "customer_name": "Persist Test",
                "customer_phone": "+917777777777",
                "customer_email": "persist@test.com",
            },
        )

        # Check DB directly - order should exist
        db_order = (
            db.query(PaymentOrder)
            .filter(PaymentOrder.order_id == order_id)
            .first()
        )

        # Order record exists even if gateway failed
        assert db_order is not None
        assert db_order.user_id == regular_user.id
        assert db_order.status in ["PENDING", "FAILED"]

    def test_unauthenticated_payment_endpoints_blocked(self, client):
        """Payment endpoints require authentication."""
        endpoints = [
            ("POST", "/api/payment/create/", {"order_id": "test", "amount": "10.00"}),
            ("GET", "/api/payment/verify/test_order/", None),
            ("POST", "/api/payment/refund/", {"order_id": "test", "refund_amount": "5.00"}),
        ]

        for method, path, body in endpoints:
            if method == "POST":
                response = client.post(path, json=body or {})
            else:
                response = client.get(path)

            assert response.status_code in [
                status.HTTP_401_UNAUTHORIZED,
                status.HTTP_403_FORBIDDEN,
            ], f"{method} {path} should require auth"
