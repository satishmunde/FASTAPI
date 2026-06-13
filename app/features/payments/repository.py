from sqlalchemy.orm import Session

from app.core.repository import BaseRepository
from app.features.payments.models import PaymentOrder


class PaymentOrderRepository(BaseRepository[PaymentOrder]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, PaymentOrder)

    def get_by_order_id(self, order_id: str) -> PaymentOrder | None:
        return self.get_by_field("order_id", order_id)

    def get_for_user(self, order_id: str, user_id: int) -> PaymentOrder | None:
        return (
            self.session.query(PaymentOrder)
            .filter(PaymentOrder.order_id == order_id, PaymentOrder.user_id == user_id)
            .first()
        )
