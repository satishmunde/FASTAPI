from prometheus_client import Counter, Histogram, Gauge

# Connection Telemetry
NATS_CONNECTION_STATUS = Gauge("nats_connection_status", "Current NATS connection state")
NATS_RECONNECTS = Counter("nats_reconnects_total", "Total NATS reconnect events")

# Operation Telemetry
NATS_MESSAGES_PUBLISHED = Counter(
    "nats_messages_published_total", "Total messages published", ["subject"]
)
NATS_MESSAGES_RECEIVED = Counter(
    "nats_messages_received_total", "Total messages received", ["subject"]
)
NATS_PUBLISH_LATENCY = Histogram("nats_publish_latency_seconds", "Latency of publish operations")
NATS_RPC_LATENCY = Histogram(
    "nats_rpc_latency_seconds", "Latency of RPC request operations", ["subject"]
)

# Error & Recovery Telemetry
NATS_RPC_FAILURES = Counter("nats_rpc_failures_total", "Total RPC failures", ["subject"])
NATS_CONSUMER_LAG = Gauge(
    "nats_consumer_lag", "Pending messages for consumer", ["stream", "consumer"]
)


class ObservabilityMixin:
    """
    Enterprise Observability.
    Injects Prometheus metrics tracking into the NATS lifecycle.
    """

    def track_publish(self, subject: str, latency: float):
        NATS_MESSAGES_PUBLISHED.labels(subject=subject).inc()
        NATS_PUBLISH_LATENCY.observe(latency)

    def track_consume(self, subject: str):
        NATS_MESSAGES_RECEIVED.labels(subject=subject).inc()

    def track_rpc_latency(self, subject: str, latency: float):
        NATS_RPC_LATENCY.labels(subject=subject).observe(latency)

    def track_rpc_failure(self, subject: str):
        NATS_RPC_FAILURES.labels(subject=subject).inc()
