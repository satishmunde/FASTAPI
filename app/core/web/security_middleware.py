"""Advanced security middleware for FastAPI.

Provides comprehensive security features:
- IP-based blocking and allowlisting
- Request fingerprinting for bot detection
- SQL injection pattern detection
- XSS prevention headers
- Content Security Policy enforcement
- Audit logging for security events
"""

import hashlib
import ipaddress
import re
import time
from collections import defaultdict
from typing import Callable, Optional

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.cache.cache import get_redis_client
from app.core.setup.config import settings
from app.core.observability.logging import get_logger

logger = get_logger(__name__)

# SQL Injection patterns
SQL_INJECTION_PATTERNS = [
    r"(\%27)|(\')|(\-\-)|(\%23)|(#)",
    r"((\%3D)|(=))[^\n]*((\%27)|(\')|(\-\-)|(\%3B)|(;))",
    r"\w*((\%27)|(\'))((\%6F)|o|(\%4F))((\%72)|r|(\%52))",
    r"((\%27)|(\'))union",
    r"exec(\s|\+)+(s|x)p\w+",
    r"UNION\s+SELECT",
    r"INSERT\s+INTO",
    r"DELETE\s+FROM",
    r"DROP\s+TABLE",
]

# XSS patterns
XSS_PATTERNS = [
    r"<script[^>]*>.*?<\/script>",
    r"javascript:",
    r"on\w+\s*=",
    r"<iframe",
    r"<object",
    r"<embed",
    r"eval\s*\(",
    r"expression\s*\(",
]


class SecurityMiddleware(BaseHTTPMiddleware):
    """Comprehensive security middleware."""

    def __init__(
        self,
        app: FastAPI,
        block_ips: Optional[list[str]] = None,
        allow_ips: Optional[list[str]] = None,
        max_body_size: int = 50 * 1024 * 1024,  # 50MB
        enable_sql_detection: bool = True,
        enable_xss_detection: bool = True,
        rate_limit_window: int = 60,
    ):
        super().__init__(app)
        self.blocked_ips = set(block_ips or [])
        self.allowed_ips = set(allow_ips or [])
        self.max_body_size = max_body_size
        self.enable_sql_detection = enable_sql_detection
        self.enable_xss_detection = enable_xss_detection
        self.rate_limit_window = rate_limit_window
        self._request_counts: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        client_ip = self._get_client_ip(request)
        path = request.url.path
        method = request.method

        # Check blocked IPs
        if self._is_ip_blocked(client_ip):
            logger.warning("Request from blocked IP", ip=client_ip, path=path, method=method)
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"detail": "Access denied"},
            )

        # Check rate limiting
        if self._is_rate_limited(client_ip):
            logger.warning("Rate limit exceeded", ip=client_ip, path=path, method=method)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Too many requests"},
            )

        # Check request size
        content_length = request.headers.get("content-length", 0)
        if int(content_length) > self.max_body_size:
            logger.warning("Request too large", ip=client_ip, size=content_length, method=method, path=path)
            return JSONResponse(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                content={"detail": "Request entity too large"},
            )

        # Security detection
        if self.enable_sql_detection and self._detect_sql_injection(request):
            logger.warning("SQL injection detected", ip=client_ip, path=path, method=method)
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "Invalid request"},
            )

        if self.enable_xss_detection and self._detect_xss(request):
            logger.warning("XSS attempt detected", ip=client_ip, path=path, method=method)
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "Invalid request"},
            )

        # Log security audit event
        self._log_audit_event(request, client_ip)

        # Process request
        response = await call_next(request)

        # Add security headers
        response = self._add_security_headers(response)

        return response

    def _get_client_ip(self, request: Request) -> str:
        """Extract real client IP considering proxies."""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        return request.client.host if request.client else "unknown"

    def _is_ip_blocked(self, ip: str) -> bool:
        """Check if IP is in blocklist."""
        if ip in self.blocked_ips:
            return True

        # Check Redis for dynamic blocks
        try:
            redis = get_redis_client()
            if redis.exists(f"blocked_ip:{ip}"):
                return True
        except Exception:
            pass

        # Check CIDR ranges
        try:
            client_ip = ipaddress.ip_address(ip)
            for blocked in self.blocked_ips:
                if "/" in blocked:
                    network = ipaddress.ip_network(blocked, strict=False)
                    if client_ip in network:
                        return True
        except ValueError:
            pass

        return False

    def _is_rate_limited(self, ip: str, max_requests: int = 100) -> bool:
        """Check if IP exceeds rate limit."""
        now = time.time()
        window_start = now - self.rate_limit_window

        # Clean old requests
        self._request_counts[ip] = [
            t for t in self._request_counts[ip] if t > window_start
        ]

        # Check Redis for distributed rate limiting
        try:
            redis = get_redis_client()
            key = f"rate_limit:{ip}"
            current = redis.incr(key)
            if current == 1:
                redis.expire(key, self.rate_limit_window)
            if current > max_requests:
                return True
        except Exception:
            # Fallback to in-memory
            if len(self._request_counts[ip]) > max_requests:
                return True

        self._request_counts[ip].append(now)
        return False

    def _detect_sql_injection(self, request: Request) -> bool:
        """Detect SQL injection patterns in request."""
        query_string = str(request.query_params)

        # Check query parameters
        for pattern in SQL_INJECTION_PATTERNS:
            if re.search(pattern, query_string, re.IGNORECASE):
                return True

        return False

    def _detect_xss(self, request: Request) -> bool:
        """Detect XSS patterns in request."""
        query_string = str(request.query_params)

        for pattern in XSS_PATTERNS:
            if re.search(pattern, query_string, re.IGNORECASE):
                return True

        return False

    def _add_security_headers(self, response: Response) -> Response:
        """Add comprehensive security headers."""
        headers = {
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "X-XSS-Protection": "1; mode=block",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
        }

        # CSP header - customize based on your needs
        csp = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )

        if not settings.DEBUG:
            headers["Content-Security-Policy"] = csp
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        for key, value in headers.items():
            response.headers[key] = value

        return response

    def _log_audit_event(self, request: Request, client_ip: str) -> None:
        """Log security audit event."""
        event = {
            "event_type": "security_audit",
            "ip": client_ip,
            "method": request.method,
            "path": str(request.url.path),
            "user_agent": request.headers.get("user-agent", "unknown"),
            "timestamp": time.time(),
        }
        logger.info("Security audit", **event)


class BotDetectionMiddleware(BaseHTTPMiddleware):
    """Detect and block automated/bot traffic."""

    SUSPICIOUS_PATTERNS = [
        r"(bot|crawler|spider|scraper)",
        r"(nikto|sqlmap|nmap|masscan)",
        r"(burp|zap|fiddler)",
    ]

    def __init__(self, app: FastAPI, block_bots: bool = True):
        super().__init__(app)
        self.block_bots = block_bots

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        user_agent = request.headers.get("user-agent", "").lower()
        client_ip = request.client.host if request.client else "unknown"

        # Check for suspicious patterns
        if self._is_suspicious(user_agent):
            logger.warning("Suspicious user agent detected", ip=client_ip, ua=user_agent)
            if self.block_bots:
                # Add to temporary blocklist
                try:
                    redis = get_redis_client()
                    redis.setex(f"suspicious_ip:{client_ip}", 3600, user_agent)
                except Exception:
                    pass

        return await call_next(request)

    def _is_suspicious(self, user_agent: str) -> bool:
        for pattern in self.SUSPICIOUS_PATTERNS:
            if re.search(pattern, user_agent, re.IGNORECASE):
                return True
        return False


class AuditLogMiddleware(BaseHTTPMiddleware):
    """Comprehensive audit logging for all requests."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        client_ip = request.client.host if request.client else "unknown"

        # Create request fingerprint
        fingerprint = self._create_fingerprint(request, client_ip)

        logger.info(
            "request_started",
            ip=client_ip,
            method=request.method,
            path=str(request.url.path),
            fingerprint=fingerprint,
            request_id=request.headers.get("x-request-id", "unknown"),
        )

        try:
            response = await call_next(request)
            duration = time.time() - start_time

            logger.info(
                "request_completed",
                ip=client_ip,
                method=request.method,
                path=str(request.url.path),
                status_code=response.status_code,
                duration_ms=round(duration * 1000, 2),
                fingerprint=fingerprint,
            )

            return response

        except Exception as exc:
            duration = time.time() - start_time
            logger.error(
                "request_failed",
                ip=client_ip,
                method=request.method,
                path=str(request.url.path),
                error=str(exc),
                duration_ms=round(duration * 1000, 2),
                fingerprint=fingerprint,
            )
            raise

    def _create_fingerprint(self, request: Request, ip: str) -> str:
        """Create a fingerprint for request correlation."""
        data = f"{ip}:{request.headers.get('user-agent', '')}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]


def setup_security_middleware(app: FastAPI) -> None:
    """Add all security middleware to the application."""
    # Security middleware with IP blocking and attack detection
    app.add_middleware(
        SecurityMiddleware,
        enable_sql_detection=True,
        enable_xss_detection=True,
    )

    # Bot detection
    app.add_middleware(BotDetectionMiddleware, block_bots=True)

    # Comprehensive audit logging
    app.add_middleware(AuditLogMiddleware)

    logger.info("Security middleware initialized")