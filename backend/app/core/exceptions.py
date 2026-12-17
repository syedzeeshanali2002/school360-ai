from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(
        self,
        status_code: int,
        detail: str,
        code: str = "error",
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.code = code
        self.extra = extra


class NotFoundError(AppError):
    def __init__(self, resource: str = "Resource", code: str = "not_found") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, f"{resource} not found", code)


class ForbiddenError(AppError):
    def __init__(self, detail: str = "You do not have permission to perform this action", code: str = "forbidden") -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, detail, code)


class UnauthorizedError(AppError):
    def __init__(self, detail: str = "Authentication required", code: str = "unauthorized") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail, code)


class ConflictError(AppError):
    def __init__(self, detail: str = "Resource already exists", code: str = "conflict") -> None:
        super().__init__(status.HTTP_409_CONFLICT, detail, code)


class ValidationAppError(AppError):
    def __init__(self, detail: str, code: str = "validation_error") -> None:
        super().__init__(status.HTTP_422_UNPROCESSABLE_ENTITY, detail, code)


class PaymentError(AppError):
    def __init__(self, detail: str, code: str = "payment_error") -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, detail, code)
