"""Request-ID middleware.

* Every response carries ``X-Request-ID`` for traceability.
* Unhandled exceptions are converted to the standard JSON 500 error *here*,
  inside the CORS middleware. If they were left to Starlette's outermost
  ServerErrorMiddleware, the 500 response would bypass CORS and a browser
  would report a network failure instead of the API error.
"""

import re
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.errors import unhandled_error_handler

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _VALID_ID.match(incoming) else uuid.uuid4().hex
        request.state.request_id = request_id
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001 - converted to a safe JSON 500
            response = await unhandled_error_handler(request, exc)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
