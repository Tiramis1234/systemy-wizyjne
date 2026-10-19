"""Maps expected application errors to HTTP responses with a readable message.

The frontend shows the "detail" field to the user, so every error keeps the
interface informative instead of failing silently.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.errors import (
    ConfigFormatError,
    ConfigLoadError,
    ConfigSaveError,
    FrameOutOfRangeError,
    ImageDecodeError,
    ImageEncodeError,
    ImageLoadError,
    ImageSaveError,
    InvalidParameterError,
    InvalidRoiError,
    OutputTooLargeError,
    SourceReadError,
    SourceUnavailableError,
    VisionError,
)

# 404: the thing the user pointed to is not there; 400: it is there but invalid;
# 503: an opened source (e.g. camera) stopped delivering frames.
STATUS_CODES: dict[type[Exception], int] = {
    ImageLoadError: 404,
    ConfigLoadError: 404,
    SourceUnavailableError: 404,
    ImageDecodeError: 400,
    ImageEncodeError: 400,
    ImageSaveError: 400,
    FrameOutOfRangeError: 400,
    InvalidParameterError: 400,
    InvalidRoiError: 400,
    OutputTooLargeError: 400,
    ConfigFormatError: 400,
    ConfigSaveError: 400,
    SourceReadError: 503,
}


def describe_validation_errors(error: RequestValidationError) -> str:
    """One readable line per invalid field, e.g. "scale.factor: Input should be > 0".

    FastAPI's default answer is a JSON list meant for programs; the interface
    shows "detail" as text, so it gets a short sentence instead.
    """
    lines = []
    for item in error.errors():
        # loc starts with where the value came from ("body", "query"), not useful here.
        field = ".".join(str(part) for part in item["loc"][1:]) or "request"
        lines.append(f"{field}: {item['msg']}")
    return "; ".join(lines)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(VisionError)
    def handle_vision_error(request: Request, error: VisionError) -> JSONResponse:
        status_code = STATUS_CODES.get(type(error), 400)
        return JSONResponse(status_code=status_code, content={"detail": str(error)})

    @app.exception_handler(LookupError)
    def handle_missing_state(request: Request, error: LookupError) -> JSONResponse:
        # Raised when e.g. the result is requested before any image was loaded.
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @app.exception_handler(RequestValidationError)
    def handle_invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        # 422 kept (FastAPI's code for invalid parameters), only the message is readable.
        return JSONResponse(status_code=422, content={"detail": describe_validation_errors(error)})
