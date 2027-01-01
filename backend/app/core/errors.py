from typing import Any, ClassVar


class DomainError(Exception):
    code: ClassVar[str] = "DOMAIN_ERROR"
    status_code: ClassVar[int] = 400
    default_message: ClassVar[str] = "Domain error"

    def __init__(
        self,
        message: str | None = None,
        *,
        extra: dict[str, Any] | None = None,
    ) -> None:
        self.message: str = message if message is not None else self.default_message
        self.extra: dict[str, Any] = dict(extra) if extra is not None else {}
        super().__init__(self.message)


class BadRequest(DomainError):
    code: ClassVar[str] = "BAD_REQUEST"
    status_code: ClassVar[int] = 400
    default_message: ClassVar[str] = "Bad request"


class Unauthorized(DomainError):
    code: ClassVar[str] = "UNAUTHORIZED"
    status_code: ClassVar[int] = 401
    default_message: ClassVar[str] = "Unauthorized"


class NotFound(DomainError):
    code: ClassVar[str] = "NOT_FOUND"
    status_code: ClassVar[int] = 404
    default_message: ClassVar[str] = "Not found"


class Forbidden(DomainError):
    code: ClassVar[str] = "FORBIDDEN"
    status_code: ClassVar[int] = 403
    default_message: ClassVar[str] = "Forbidden"


class Conflict(DomainError):
    code: ClassVar[str] = "CONFLICT"
    status_code: ClassVar[int] = 409
    default_message: ClassVar[str] = "Conflict"


class InsufficientTokens(DomainError):
    code: ClassVar[str] = "INSUFFICIENT_TOKENS"
    status_code: ClassVar[int] = 402
    default_message: ClassVar[str] = "Not enough tokens"


class QuotaExceeded(DomainError):
    code: ClassVar[str] = "QUOTA_EXCEEDED"
    status_code: ClassVar[int] = 403
    default_message: ClassVar[str] = "Plan limit reached"


class FeatureNotAvailable(DomainError):
    code: ClassVar[str] = "FEATURE_NOT_AVAILABLE"
    status_code: ClassVar[int] = 403
    default_message: ClassVar[str] = "Not included in your plan"


class GateRequired(DomainError):
    code: ClassVar[str] = "GATE_REQUIRED"
    status_code: ClassVar[int] = 403
    default_message: ClassVar[str] = "Join the channel first"


class TooManyRequests(DomainError):
    code: ClassVar[str] = "RATE_LIMITED"
    status_code: ClassVar[int] = 429
    default_message: ClassVar[str] = "Too many requests"


class NotConfigured(DomainError):
    code: ClassVar[str] = "NOT_CONFIGURED"
    status_code: ClassVar[int] = 503
    default_message: ClassVar[str] = "This feature is not configured"


class UnprocessableEntity(DomainError):
    code = "VALIDATION_ERROR"
    status_code = 422
    default_message = "Invalid request"
