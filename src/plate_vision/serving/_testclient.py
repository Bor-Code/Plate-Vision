import asyncio
import json
from collections.abc import Mapping, MutableMapping
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI


class AsgiResponse:
    def __init__(self, status_code: int, headers: dict[str, str], body: bytes) -> None:
        self.status_code = status_code
        self.headers = headers
        self.body = body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8")

    def json(self) -> Any:
        return json.loads(self.text)


class AsgiTestClient:
    def __init__(self, app: FastAPI) -> None:
        self.app = app

    def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        raw_body: bytes = b"",
        content_type: str | None = None,
        headers: Mapping[str, str] | None = None,
        client_host: str = "127.0.0.1",
    ) -> AsgiResponse:
        parsed = urlsplit(path)
        headers_list: list[tuple[bytes, bytes]] = [(b"host", b"testserver")]
        if json_body is not None:
            payload_bytes = json.dumps(json_body).encode("utf-8")
            headers_list.append((b"content-type", b"application/json"))
        else:
            payload_bytes = raw_body
            if content_type is not None:
                headers_list.append((b"content-type", content_type.encode("latin-1")))
        headers_list.append((b"content-length", str(len(payload_bytes)).encode("ascii")))
        if headers is not None:
            for k, v in headers.items():
                headers_list.append((k.lower().encode("latin-1"), v.encode("latin-1")))

        scope: dict[str, Any] = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": "http",
            "path": parsed.path,
            "raw_path": parsed.path.encode("ascii"),
            "query_string": parsed.query.encode("ascii"),
            "headers": headers_list,
            "client": (client_host, 50000),
            "server": ("testserver", 80),
        }

        sent_request = False
        status_code = 500
        resp_headers: dict[str, str] = {}
        body_chunks: list[bytes] = []

        async def receive() -> dict[str, Any]:
            nonlocal sent_request
            if not sent_request:
                sent_request = True
                return {
                    "type": "http.request",
                    "body": payload_bytes,
                    "more_body": False,
                }
            return {"type": "http.disconnect"}

        async def send(message: MutableMapping[str, Any]) -> None:
            nonlocal status_code

            msg_type = message.get("type")
            if msg_type == "http.response.start":
                status_code = int(message.get("status", 200))
                for k, v in message.get("headers", []):
                    resp_headers[bytes(k).decode("latin-1").lower()] = bytes(v).decode("latin-1")
            elif msg_type == "http.response.body":
                chunk = message.get("body", b"")
                if chunk:
                    body_chunks.append(bytes(chunk))

        async def _invoke() -> None:
            await self.app(scope, receive, send)

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(_invoke())
        else:
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(asyncio.run, _invoke()).result()

        return AsgiResponse(
            status_code=status_code,
            headers=resp_headers,
            body=b"".join(body_chunks),
        )

    def get(
        self,
        path: str,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> AsgiResponse:
        return self.request("GET", path, headers=headers)

    def post(
        self,
        path: str,
        *,
        json: Any = None,
        raw_body: bytes = b"",
        content_type: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> AsgiResponse:
        return self.request(
            "POST",
            path,
            json_body=json,
            raw_body=raw_body,
            content_type=content_type,
            headers=headers,
        )


__all__ = [
    "AsgiResponse",
    "AsgiTestClient",
]
