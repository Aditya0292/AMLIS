"""Loopback HTTP entry point for a pinned advisory model."""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer

from services.system1.serving import AdvisoryRequest, ModelAdvisory

_MAX_REQUEST_BYTES = 64 * 1024


def advisory_server(model: ModelAdvisory, port: int) -> HTTPServer:
    class Handler(BaseHTTPRequestHandler):
        timeout = 5

        def do_GET(self) -> None:
            if self.path != "/health":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            state = "ready" if model.ready else "unavailable"
            code = HTTPStatus.OK if model.ready else HTTPStatus.SERVICE_UNAVAILABLE
            body = f'{{"status":"{state}","version":"{model.digest}"}}'.encode()
            self._json(body, code)

        def do_POST(self) -> None:
            if self.path != "/advice":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            if self.headers.get_content_type() != "application/json" or "Transfer-Encoding" in self.headers:
                self.send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
                return
            lengths = self.headers.get_all("Content-Length") or []
            if (
                len(lengths) != 1
                or len(lengths[0]) > 6
                or not lengths[0].isascii()
                or not lengths[0].isdigit()
            ):
                self.send_error(HTTPStatus.LENGTH_REQUIRED)
                return
            count = int(lengths[0])
            if not 0 < count <= _MAX_REQUEST_BYTES:
                self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            try:
                request = AdvisoryRequest.model_validate_json(self.rfile.read(count))
            except (ValueError, OSError):
                self.send_error(HTTPStatus.BAD_REQUEST)
                return
            self._json(model.predict(request).model_dump_json().encode("utf-8"))

        def _json(self, body: bytes, status: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    return HTTPServer(("127.0.0.1", port), Handler)
