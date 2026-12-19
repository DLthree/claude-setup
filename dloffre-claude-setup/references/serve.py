#!/usr/bin/env python3
"""serve — a drop-in replacement for `python3 -m http.server` that gets HTTP
caching right, binds the LAN, and supports range requests.

    serve                  # cwd on port 8000
    serve 8777             # cwd on port 8777
    serve outputs 8777     # a directory on port 8777
    serve --open           # also print the gallery.html/index.html URL

Why this exists
---------------
`python3 -m http.server` sends no cache headers at all. Browsers fall back to
heuristic caching, so a page regenerated under the same filename keeps showing
the old copy with no way to tell from the server side. The usual reflex is to
kill caching entirely, which then re-downloads every multi-MB image on each
reload.

The correct fix is revalidation, not suppression. Every response carries a
strong `ETag` and `Cache-Control: no-cache`, which means "reuse the cached copy,
but ask first". An unchanged file answers in a ~200 byte `304`; a changed file
sends the new bytes. Fresh content, no redundant transfer.

Also supports `Range` requests, which stdlib `http.server` does not — without
them browsers cannot seek in an MP4 served from disk.
"""

import argparse
import datetime
import email.utils
import functools
import http.server
import mimetypes
import os
import pathlib
import re
import socket
import subprocess
import sys

RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def etag_for(st):
    """A strong validator from size and mtime. Cheaper than hashing the file,
    and enough to notice any regeneration that changes either."""
    return f'"{st.st_size:x}-{st.st_mtime_ns:x}"'


class CachingHandler(http.server.SimpleHTTPRequestHandler):
    def send_head(self):
        path = pathlib.Path(self.translate_path(self.path))

        if path.is_dir():
            # Defer directory handling (redirect, index lookup, listing) to the
            # stdlib, but let an index file come back through here for an ETag.
            if not self.path.endswith("/"):
                return super().send_head()
            for index in ("index.html", "gallery.html"):
                if (path / index).is_file():
                    self.path = self.path + index
                    return self.send_head()
            return super().send_head()

        try:
            st = path.stat()
            f = path.open("rb")
        except OSError:
            self.send_error(404, "File not found")
            return None

        etag = etag_for(st)
        last_modified = email.utils.formatdate(st.st_mtime, usegmt=True)

        if self.client_has_current(etag, st.st_mtime):
            f.close()
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            return None

        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        start, end = self.requested_range(st.st_size)

        if start is None:
            self.send_response(200)
            length = st.st_size
        else:
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{st.st_size}")
            f.seek(start)
            length = end - start + 1

        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Last-Modified", last_modified)
        self.send_header("ETag", etag)
        # "no-cache" permits caching but forces revalidation — the whole point.
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()

        if start is None:
            return f
        return _Truncated(f, length)

    def client_has_current(self, etag, mtime):
        """RFC 9110: If-None-Match wins outright when present; fall back to the
        date comparison only in its absence."""
        inm = self.headers.get("If-None-Match")
        if inm:
            return any(t.strip().lstrip("W/") == etag for t in inm.split(","))

        ims = self.headers.get("If-Modified-Since")
        if ims:
            try:
                since = email.utils.parsedate_to_datetime(ims)
            except (TypeError, ValueError):
                return False
            if since.tzinfo is None:
                since = since.replace(tzinfo=datetime.timezone.utc)
            # Both sides truncated to the second, since HTTP dates have no
            # sub-second resolution.
            return int(mtime) <= int(since.timestamp())
        return False

    def requested_range(self, size):
        header = self.headers.get("Range")
        if not header:
            return None, None
        m = RANGE_RE.match(header.strip())
        if not m:
            return None, None
        first, last = m.group(1), m.group(2)
        if first:
            start = int(first)
            end = int(last) if last else size - 1
        elif last:  # suffix form: the final N bytes
            start = max(0, size - int(last))
            end = size - 1
        else:
            return None, None
        if start >= size or start > end:
            return None, None
        return start, min(end, size - 1)

    def log_message(self, fmt, *args):
        status = args[1] if len(args) > 1 else ""
        # 304s are the healthy case here and would drown out everything else.
        if status != "304":
            sys.stderr.write(f"{self.address_string()} {fmt % args}\n")


class _Truncated:
    """Wraps a file so copyfile() stops at the end of the requested range."""

    def __init__(self, f, remaining):
        self.f, self.remaining = f, remaining

    def read(self, n=-1):
        if self.remaining <= 0:
            return b""
        if n is None or n < 0:
            n = self.remaining
        data = self.f.read(min(n, self.remaining))
        self.remaining -= len(data)
        return data

    def close(self):
        self.f.close()


def lan_ip():
    # home-net: prefer the Tailscale address (100.64.0.0/10), so links work from the phone anywhere
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True)
        for a in out.stdout.split():
            p = a.split(".")
            if len(p) == 4 and p[0] == "100" and 64 <= int(p[1]) <= 127:
                return a
    except (FileNotFoundError, ValueError):
        pass
    for iface in ("en0", "en1"):
        try:
            out = subprocess.run(["ipconfig", "getifaddr", iface],
                                 capture_output=True, text=True)
        except FileNotFoundError:
            break
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # no packets sent; just picks the route
        return s.getsockname()[0]
    finally:
        s.close()


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("args", nargs="*", help="[directory] [port], in either order")
    p.add_argument("--bind", default="0.0.0.0")
    args = p.parse_args()

    directory, port = ".", 8000
    for a in args.args:
        if a.isdigit():
            port = int(a)
        else:
            directory = a

    root = pathlib.Path(directory).resolve()
    if not root.is_dir():
        sys.exit(f"not a directory: {root}")
    os.chdir(root)

    handler = functools.partial(CachingHandler, directory=str(root))
    try:
        server = http.server.ThreadingHTTPServer((args.bind, port), handler)
    except OSError as e:
        sys.exit(f"cannot bind {args.bind}:{port} — {e}")

    ip = lan_ip() if args.bind == "0.0.0.0" else args.bind
    landing = next((n for n in ("index.html", "gallery.html")
                    if (root / n).is_file()), "")
    print(f"serving {root}")
    print(f"http://{ip}:{port}/{landing}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
