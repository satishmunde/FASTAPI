# NATS Constants & Configuration


class Subjects:
    # System & Health
    SYSTEM_HEALTH = "system.health"
    SYSTEM_METRICS = "system.metrics"

    # Domains (Taxonomy)
    ORDERS_ALL = "domain.orders.>"
    ORDERS_NEW = "domain.orders.new"
    ORDERS_PROCESSED = "domain.orders.processed"

    PAYMENTS_ALL = "domain.payments.>"
    PAYMENTS_PROCESSED = "domain.payments.processed"
    PAYMENT_CREATED = "domain.payment.created"
    PAYMENT_COMPLETED = "domain.payment.completed"

    # Core Entites
    USER_CREATED = "domain.user.created"
    USER_UPDATED = "domain.user.updated"

    # Communication
    NOTIFICATION_CREATED = "system.notification.created"
    NOTIFICATION_READ = "system.notification.read"

    EMAIL_SEND = "system.email.send"
    EMAIL_SENT = "system.email.sent"

    SMS_SEND = "system.sms.send"
    SMS_SENT = "system.sms.sent"

    # Data
    AUDIT_EVENT = "domain.audit.event"
    ANALYTICS_EVENT = "domain.analytics.event"

    # IoT / Workers
    WORKER_LOCATION = "domain.worker.location"
    FARM_SENSOR_UPDATE = "domain.farm.sensor.update"
    WEATHER_UPDATED = "domain.weather.updated"

    # DLQ (Dead Letter Queue)
    DLQ_EMAIL = "dlq.email"
    DLQ_SMS = "dlq.sms"
    DLQ_NOTIFICATION = "dlq.notification"
    DLQ_ANALYTICS = "dlq.analytics"


class Streams:
    ORDERS_STREAM = "ORDERS_STREAM"
    PAYMENTS_STREAM = "PAYMENTS_STREAM"
    NOTIFICATIONS = "NOTIFICATIONS"
    EMAIL = "EMAIL"
    SMS = "SMS"
    AUDIT = "AUDIT"
    ANALYTICS = "ANALYTICS"


class QueueGroups:
    ORDER_WORKERS = "order_workers"
    PAYMENT_WORKERS = "payment_workers"
    NOTIFICATION_WORKERS = "notification_workers"


class Headers:
    EVENT_ID = "Nats-Msg-Id"
    DELAY = "Nats-Delay"
    TRACE_ID = "Trace-Id"
    CORRELATION_ID = "Correlation-Id"
    REQUEST_ID = "Request-Id"
    TENANT_ID = "Tenant-Id"
    VERSION = "Version"
    SOURCE_SERVICE = "Source-Service"
    RETRY_COUNT = "Retry-Count"
    CREATED_AT = "Created-At"


class Config:
    CLIENT_NAME = "dineflow-cluster"
