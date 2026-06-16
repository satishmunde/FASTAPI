from typing import Dict, Any


class HealthMixin:
    """
    Cluster Health Exposure.
    Kubernetes and Load Balancer Readiness Checks.
    """

    async def health(self) -> Dict[str, Any]:
        nc = getattr(self, "nc", None)
        js = getattr(self, "js", None)
        connected = nc.is_connected if nc else False

        return {
            "connected": connected,
            "jetstream": js is not None,
            "cluster_size": len(nc.discovered_servers) + 1 if connected and nc is not None and getattr(nc, 'discovered_servers', None) else (1 if connected else 0),
            "latency_ms": getattr(self, "nc")._rtt * 1000 if connected and nc is not None and hasattr(nc, "_rtt") else 0,
            "active_consumers": 0,  # This can be fetched dynamically if tracked
        }
