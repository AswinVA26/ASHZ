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

## Current limitations

This is an experimental, single-threaded development server bound to localhost. It is not suitable for public production deployment. It does not yet provide TLS, streaming, async I/O, WebSockets, production concurrency, robust request-size limits, or a security-reviewed middleware stack. Do not expose it directly to the public internet. These capabilities are planned for later milestones.
