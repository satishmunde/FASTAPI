import msgspec


class RetryPolicy(msgspec.Struct):
    max_attempts: int = 5
    backoff: str = "exponential"
    delay_sec: int = 2


class RetryMixin:
    """
    Centralized Retry Policy Engine.
    """

    def get_default_retry_policy(self) -> RetryPolicy:
        return RetryPolicy()
