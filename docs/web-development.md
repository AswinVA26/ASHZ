# Web development with ASHZ (experimental)

ASHZ includes an initial HTTP development-server primitive through `serve(port, handler)`.

## Start a server

```ashz
fun handle(request) {
    if (request["path"] == "/") {
        return {
            "status": 200,
            "headers": {"Content-Type": "text/html; charset=utf-8"},
            "body": "<h1>Hello from ASHZ</h1>"
        };
    }

    if (request["path"] == "/api/health") {
        return {"status": 200, "body": {"ok": true}};
    }

    return {"status": 404, "body": "Not found"};
}

serve(8080, handle);
```

Run it:

```powershell
python ashz.py run examples/web_server.ashz
```

Open `http://127.0.0.1:8080` or `http://127.0.0.1:8080/api/health`.

## Request map

The handler receives a map with:
- `method`: HTTP method string.
- `path`: URL path, without the query string.
- `query`: map of query parameter names to values (repeated values become arrays).
- `headers`: map of lowercase header names to values.
- `body`: request body decoded as UTF-8 text.

## Response map

Return a map with:
- `status`: optional HTTP status (default 200).
- `body`: optional response body (default empty string).
- `headers`: optional map of response headers.

String bodies are sent as UTF-8 text. Array and map bodies are JSON-encoded and default to an application/json content type.

## JSON helpers

- `json_parse(text)`: parse a JSON string into ASHZ maps, arrays, strings, numbers, booleans or `nil`. Invalid JSON raises an ASHZ runtime error.
- `json_stringify(value)`: serialize an ASHZ value to a JSON string. Unsupported values and non-finite numbers raise an ASHZ runtime error.

Example POST handler:

```ashz
if (request["path"] == "/api/echo" and request["method"] == "POST") {
    let payload = json_parse(request["body"]);
    return {"status": 200, "body": {"received": payload}};
}
```

Try it with a JSON request body, for example `{"message":"hello"}` sent to `/api/echo` using POST.

## Current limitations

This is an experimental, single-threaded development server bound to localhost. It accepts request bodies up to 1 MiB, rejects malformed or repeated Content-Length headers, rejects Transfer-Encoding requests, requires UTF-8 request bodies, and applies a 10-second socket timeout. Response headers are checked for newline injection and reserved framing headers; response Content-Length and Connection are controlled by the server. Invalid requests receive 400, oversized bodies receive 413, and unsupported transfer encoding receives 501. Handler failures return a generic 500 response.\n\nIt is still not suitable for public production deployment. It does not provide TLS, streaming, async I/O, WebSockets, production concurrency, or a security-reviewed middleware stack. Keep it bound to localhost and do not expose it directly to the public internet.
