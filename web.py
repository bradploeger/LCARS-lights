# Minimal async HTTP server + JSON API
import json
import gc
import patterns
import hue

_engine = None
_pattern_json = None

CT = {
    "html": "text/html; charset=utf-8",
    "js": "application/javascript",
    "css": "text/css",
    "json": "application/json",
    "ico": "image/x-icon",
    "svg": "image/svg+xml",
    "png": "image/png",
}


def init(engine):
    global _engine, _pattern_json
    _engine = engine
    _pattern_json = json.dumps([
        {"id": p.pid, "name": p.name, "cat": p.cat, "uses": p.uses}
        for p in patterns.REGISTRY
    ])


def _unquote(s):
    s = s.replace("+", " ")
    out = ""
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "%" and i + 2 < len(s):
            try:
                out += chr(int(s[i + 1:i + 3], 16))
                i += 3
                continue
            except ValueError:
                pass
        out += ch
        i += 1
    return out


def _query(qs):
    d = {}
    for part in qs.split("&"):
        if "=" in part:
            k, v = part.split("=", 1)
            d[_unquote(k)] = _unquote(v)
    return d


async def _send(writer, status, ctype, body, extra=""):
    if isinstance(body, str):
        body = body.encode()
    hdr = ("HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n"
           "Cache-Control: no-store\r\nAccess-Control-Allow-Origin: *\r\n"
           "Connection: close\r\n%s\r\n") % (status, ctype, len(body), extra)
    writer.write(hdr.encode())
    writer.write(body)
    await writer.drain()


async def _send_json(writer, obj, status="200 OK"):
    await _send(writer, status, CT["json"], json.dumps(obj))


async def _send_file(writer, path):
    ext = path.rsplit(".", 1)[-1]
    gz = False
    try:
        f = open(path + ".gz", "rb")
        gz = True
    except OSError:
        try:
            f = open(path, "rb")
        except OSError:
            await _send(writer, "404 Not Found", "text/plain", "Not found")
            return
    try:
        f.seek(0, 2)
        size = f.tell()
        f.seek(0)
        hdr = ("HTTP/1.1 200 OK\r\nContent-Type: %s\r\nContent-Length: %d\r\n"
               "%sCache-Control: max-age=60\r\nConnection: close\r\n\r\n") % (
            CT.get(ext, "application/octet-stream"), size,
            "Content-Encoding: gzip\r\n" if gz else "")
        writer.write(hdr.encode())
        buf = bytearray(1024)
        mv = memoryview(buf)
        while True:
            k = f.readinto(buf)
            if not k:
                break
            writer.write(mv[:k])
            await writer.drain()
    finally:
        f.close()


def _full_state():
    d = _engine.state()
    d["info"] = _engine.info()
    d["info"]["alexa"] = hue.status() if hue.enabled() else None
    return d


async def handle(reader, writer):
    try:
        line = await reader.readline()
        if not line:
            return
        try:
            method, target, _ = line.decode().split(" ", 2)
        except ValueError:
            return
        clen = 0
        while True:
            h = await reader.readline()
            if not h or h in (b"\r\n", b"\n"):
                break
            if h[:15].lower() == b"content-length:":
                clen = int(h[15:].strip())
        body = b""
        if 0 < clen <= 4096:
            body = await reader.readexactly(clen)

        path, _, qs = target.partition("?")
        e = _engine

        if method == "OPTIONS":
            await _send(writer, "204 No Content", "text/plain", "",
                        "Access-Control-Allow-Methods: GET, POST, PUT\r\n"
                        "Access-Control-Allow-Headers: Content-Type\r\n")
        elif path in ("/", "/index.html"):
            await _send_file(writer, "www/index.html")
        elif path == "/api/patterns":
            await _send(writer, "200 OK", CT["json"], _pattern_json)
        elif path == "/api/state":
            if method == "POST" and body:
                e.apply(json.loads(body))
            elif qs:
                e.apply(_query(qs))
            await _send_json(writer, _full_state())
        elif path == "/api/set":            # handy for curl / home automation
            e.apply(_query(qs))
            await _send_json(writer, e.state())
        elif path == "/api/toggle":
            e.toggle()
            await _send_json(writer, e.state())
        elif path == "/api/next":
            e.step_pattern(1)
            await _send_json(writer, e.state())
        elif path == "/api/prev":
            e.step_pattern(-1)
            await _send_json(writer, e.state())
        elif path == "/api/presets":
            if method == "POST" and body:
                d = json.loads(body)
                ok = e.preset(d.get("slot", -1), d.get("action", ""), d.get("name"))
                await _send_json(writer, {"ok": ok, "presets": e.presets, "state": e.state()})
            else:
                await _send_json(writer, {"presets": e.presets})
        elif path == "/description.xml" and hue.enabled():
            await _send(writer, "200 OK", "text/xml",
                        hue.description_xml(e.ip, e.cfg.HTTP_PORT))
        elif path.startswith("/api") and hue.enabled():
            res = hue.handle_api(method, path, body)
            if res is None:
                await _send(writer, "404 Not Found", "text/plain", "Not found")
            else:
                await _send_json(writer, res)
        elif path.startswith("/www/") and ".." not in path:
            await _send_file(writer, path[1:])
        elif path == "/favicon.ico":
            await _send(writer, "204 No Content", "text/plain", "")
        else:
            await _send(writer, "404 Not Found", "text/plain", "Not found")
    except Exception as ex:
        print("http error", ex)
        try:
            await _send_json(writer, {"error": str(ex)}, "400 Bad Request")
        except Exception:
            pass
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass
        gc.collect()
