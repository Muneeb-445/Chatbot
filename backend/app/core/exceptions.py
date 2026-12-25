"""Application errors raised by services.

Services never import FastAPI; app.api.errors maps these to HTTP responses.
"""


class AppError(Exception):
    """Base class for expected errors with a user-facing message."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidInputError(AppError):
    """The request is well-formed but not acceptable."""


class AuthenticationError(AppError):
    """The supplied credentials are wrong."""


class NotFoundError(AppError):
    """The resource does not exist or belongs to another user."""


class PayloadTooLargeError(AppError):
    """The uploaded content exceeds the configured limit."""


class RateLimitedError(AppError):
    """The caller made too many requests."""


class ConfigurationError(AppError):
    """The server is not configured correctly."""
