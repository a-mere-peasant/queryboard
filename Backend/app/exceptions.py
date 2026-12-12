from __future__ import annotations

from typing import Any


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class ValidationAppError(AppError):
    def __init__(
        self, message: str, details: list[dict[str, str]] | None = None
    ) -> None:
        super().__init__("validation_error", message, 422, details)


class PayloadTooLargeError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("upload_too_large", message, 413)


class UnsupportedMediaTypeError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("unsupported_media_type", message, 415)


class ChatSessionBusyError(AppError):
    def __init__(self) -> None:
        super().__init__(
            "chat_session_busy",
            "Another message is still being processed for this chat session",
            503,
        )


class LlmError(AppError):
    def __init__(self, message: str = "The answer model failed") -> None:
        super().__init__("llm_error", message, 502)


class IngestionTerminalError(Exception):
    code = "ingestion_failed"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UnsupportedDocumentError(IngestionTerminalError):
    code = "unsupported_document"


class EncryptedDocumentError(IngestionTerminalError):
    code = "encrypted_document"


class InvalidDocumentError(IngestionTerminalError):
    code = "invalid_document"


class EncryptedPdfError(EncryptedDocumentError):
    code = "encrypted_pdf"


class InvalidPdfError(InvalidDocumentError):
    code = "invalid_pdf"


class NoExtractableTextError(IngestionTerminalError):
    code = "no_extractable_text"


class EmbeddingDimensionError(IngestionTerminalError):
    code = "embedding_dimension_mismatch"


def error_payload(
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        },
        "request_id": request_id,
    }
