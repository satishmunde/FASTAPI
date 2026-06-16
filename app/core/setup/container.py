from contextlib import contextmanager
from typing import Iterator
from sqlalchemy.orm import Session

class AppContainer:
    """Lightweight Dependency Injection Container for non-HTTP contexts."""
    
    @property
    def nats(self):
        from app.core.messaging import nats_service
        return nats_service
        
    @property
    def cache(self):
        from app.core.cache.service import cache_service
        return cache_service
        
    @property
    def email(self):
        from app.core.services.email import email_service
        return email_service
        
    @property
    def sms(self):
        from app.core.services.sms import sms_service
        return sms_service
        
    @property
    def otp(self):
        from app.core.services.otp import otp_service
        return otp_service
        
    @contextmanager
    def db_session(self) -> Iterator[Session]:
        from app.core.db.database import get_db_session
        with get_db_session() as db:
            yield db

container = AppContainer()
