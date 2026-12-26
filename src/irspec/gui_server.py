"""The HTTP side of `irspec gui`: 127.0.0.1 only, a random port, a random token, the page in
data/gui/ and the JSON of gui_api.py. The checks are those of pdfmd's editor (pdfmd_serve/shell.py).

The token travels once, in the URL that irspec opens (`?t=...`); the server answers it with an
HttpOnly, SameSite=Strict cookie and a redirect, so the page never handles it and it does not stay in
the address bar. A script may send `Authorization: Bearer TOKEN` instead. Every request is checked
before anything is done: Host (another site's name that points at this computer is refused), Origin
when there is one, then the token. No CORS header is sent.

A GET only reads, and one with a body is refused unread. A change is a POST: it needs the Origin of
this page when it comes with the cookie, a stated length within the limit and its own content type,
which no form of another site can send. A request refused before its body was read ends the
connection, so that the rest of it cannot be taken for another request.
"""
import hmac
import json
import os
import secrets
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from socketserver import TCPServer
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

# Written out: on Windows `mimetypes` reads the registry, where a program may have changed .js.
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
        ".svg": "image/svg+xml", ".ttf": "font/ttf", ".txt": "text/plain; charset=utf-8"}
# What an export writes, to look at in a tab of its own.
MADE = {".png": "image/png", ".tiff": "image/tiff", ".pdf": "application/pdf", ".svg": MIME[".svg"],
        ".md": MIME[".txt"], ".tex": MIME[".txt"]}

# The page's own files and nothing else: a title in a manifest can never run as a script.
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

# matplotlib writes the colours of an SVG as styles; a browser shows no PDF in a sandbox.
MADE_CSP = {".pdf": "frame-ancestors 'none'",
            ".svg": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; frame-ancestors 'none'; sandbox"}

JSON_TYPE, FILE_TYPE = "application/json", "application/octet-stream"
DROP, PICTURE = "/api/add", "/api/picture"      # their body is a file, every other one's is JSON

FOLDERS = ("gui", "fonts")      # the parts of irspec/data/ that are served, as /gui/... and /fonts/...


def static_files():
    """{"/gui/app.js": its file, ...}: the only files there are, so no path can lead elsewhere."""
    data = resources.files("irspec").joinpath("data")
    found = {f"/{folder}/{f.name}": f for folder in FOLDERS for f in data.joinpath(folder).iterdir()
             if f.is_file() and suffix(f.name) in MIME}
    found["/"] = found["/gui/index.html"]
    return found


def suffix(name):
    return "." + name.rpartition(".")[2].lower()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, api):
        super().__init__(("127.0.0.1", 0), Handler)
        self.api, self.files, self.token = api, static_files(), secrets.token_urlsafe(24)
        port = self.server_address[1]
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.cookie = f"irspec_token_{port}"
        self.url = f"http://127.0.0.1:{port}/?t={self.token}"

    def server_close(self):
        super().server_close()
        self.api.close()                          # ends what still runs and removes the drawn figures

    def server_bind(self):
        """Without HTTPServer's own step, which asks the network for this computer's name: where
        nothing answers, that takes half a minute."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "irspec", ""

    def log_message(self, format, *args):      # the terminal is for real trouble
        pass

    # ---- answers --------------------------------------------------------------------------------
    def send(self, status, data, mime, headers=(), csp=CSP):
        self.send_response(status)
        for key, value in (("Content-Type", mime), ("Content-Length", str(len(data))),
                           ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                           ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", csp),
                           ("Cross-Origin-Resource-Policy", "same-origin"), *headers):
            self.send_header(key, value)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, status, answer):
        text = json.dumps(answer, ensure_ascii=False, allow_nan=False)
        self.send(status, text.encode("utf-8", "replace"), MIME[".json"])

    def refuse(self, status, message):
        self.send_json(status, {"error": message})

    # ---- checks ---------------------------------------------------------------------------------
    def same(self, given):
        return hmac.compare_digest(given.encode("utf-8", "replace"), self.server.token.encode())

    def authorised(self):
        given = self.headers.get("Authorization", "")
        if given.startswith("Bearer "):
            return self.same(given[7:])
        try:
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(self.server.cookie)
        except CookieError:
            return False
        return morsel is not None and self.same(morsel.value)

    def origin_ok(self):
        origin = self.headers.get("Origin")
        return origin is None or origin in {f"http://{host}" for host in self.server.hosts}

    # ---- requests -------------------------------------------------------------------------------
    def change(self, path, query):
        """A POST, its body unread so far; every refusal here ends the connection."""
        self.close_connection = True
        api = self.server.api
        if path not in (DROP, PICTURE) and path not in api.changes:
            return self.refuse(405, "nothing can be changed here")
        if "Origin" not in self.headers and "Authorization" not in self.headers:
            return self.refuse(403, "a change has to come from the page itself")
        wanted = FILE_TYPE if path in (DROP, PICTURE) else JSON_TYPE
        if self.headers.get_content_type() != wanted:
            return self.refuse(415, f"the body must be {wanted}")
        length = self.headers.get("Content-Length", "")
        if self.headers.get("Transfer-Encoding") or not (length.isascii() and length.isdigit()):
            return self.refuse(411, "the length of the body is missing")
        length = int(length)
        if length > api.max_bytes:
            return self.refuse(413, f"larger than {api.max_bytes / 1e6:g} MB (irspec gui --max-file-size)")
        if path in (DROP, PICTURE):
            answer = (api.add(query.get("name", ""), self.rfile, length) if path == DROP
                      else api.picture(query, self.rfile, length))
            self.close_connection = answer[0] != 200
            return self.send_json(*answer)
        try:
            asked = json.loads(self.rfile.read(length))
        except ValueError:
            asked = None
        if not isinstance(asked, dict):
            return self.refuse(400, "the body must be a JSON object")
        self.close_connection = False
        self.send_json(*api.change(path, asked))

    def answer(self):
        body = self.headers.get("Transfer-Encoding") or self.headers.get("Content-Length", "0") != "0"
        if body:                      # never read, so the connection cannot carry another request
            self.close_connection = True
        if self.headers.get("Host", "") not in self.server.hosts:
            return self.refuse(403, "this server answers only to 127.0.0.1 and localhost")
        if not self.origin_ok():
            return self.refuse(403, "a request from another site")
        try:
            parts = urlsplit(self.path)
        except ValueError:
            return self.refuse(400, "not a valid path")
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        exchange = "t" in query and parts.path == "/"
        if not (self.same(query["t"]) if exchange else self.authorised()):
            return self.refuse(403, "Open the address that `irspec gui` printed: it carries the key.")
        if self.command == "POST":
            return self.change(parts.path, query)
        if self.command not in ("GET", "HEAD"):
            return self.refuse(405, "this server takes GET and POST")
        if body:
            return self.refuse(413, "a GET takes no body")
        if exchange:                  # the printed address: trade the token for the cookie
            rest = urlencode([(k, v) for k, v in query.items() if k != "t"])
            return self.send(302, b"", MIME[".txt"], [
                ("Location", "/" + ("?" + rest if rest else "")),
                ("Set-Cookie", f"{self.server.cookie}={self.server.token}; "
                               f"HttpOnly; SameSite=Strict; Path=/")])
        if parts.path.startswith("/api/"):
            return self.send_json(*self.server.api.handle(parts.path, query))
        if parts.path == "/made":
            return self.send_made(self.server.api.made(query))
        found = self.server.files.get(parts.path)
        if found is None:
            return self.refuse(404, "not found")
        self.send(200, found.read_bytes(), MIME[suffix(found.name)])

    def send_made(self, path):
        """A picture or document that a job wrote."""
        ending = suffix(path or "")
        if ending not in MADE:
            return self.refuse(404, "not found")
        with open(path, "rb") as f:
            data = f.read()
        self.send(200, data, MADE[ending], [
            ("Content-Disposition", "inline; filename*=UTF-8''" + quote(os.path.basename(path), safe=""))],
            MADE_CSP.get(ending, CSP))

    def handle_any(self):
        try:
            self.answer()
        except (BrokenPipeError, ConnectionResetError):    # the page was closed meanwhile
            self.close_connection = True

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = handle_any
