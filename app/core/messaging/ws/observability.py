from prometheus_client import Counter, Gauge, Histogram

# Gauges
ws_active_connections = Gauge('ws_active_connections_total', 'Total active WebSocket connections')
ws_active_rooms = Gauge('ws_active_rooms_total', 'Total active rooms')

# Counters
ws_messages_sent = Counter('ws_messages_sent_total', 'Total messages sent')
ws_messages_received = Counter('ws_messages_received_total', 'Total messages received')
ws_failed_deliveries = Counter('ws_failed_deliveries_total', 'Total failed deliveries')
ws_reconnects = Counter('ws_reconnects_total', 'Total reconnections')

# Histograms
ws_broadcast_latency = Histogram('ws_broadcast_latency_seconds', 'Latency of room broadcasts')
