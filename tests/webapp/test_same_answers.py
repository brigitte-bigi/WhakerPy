"""
:filename: tests.webapp.test_same_answers.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: The local server and the WSGI application give the same answers.

.. _This file is part of WhakerPy: https://whakerpy.sourceforge.io
..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2026 Brigitte Bigi, CNRS
    Laboratoire Parole et Langage, Aix-en-Provence, France

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU Affero General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU Affero General Public License for more details.

    You should have received a copy of the GNU Affero General Public License
    along with this program.  If not, see <https://www.gnu.org/licenses/>.

    This banner notice must not be removed.

    -------------------------------------------------------------------------

"""

import http.client
import io
import json
import logging
import os
import tempfile
import threading
import unittest
from urllib.parse import unquote

from whakerpy.httpd import BaseHTTPDServer
from whakerpy.httpd import BaseResponseRecipe
from whakerpy.httpd import HTTPDAnswer
from whakerpy.httpd import HTTPDHandler
from whakerpy.httpd.answer import CacheControl
from whakerpy.webapp import WSGIApplication

# ---------------------------------------------------------------------------


class EventRecipe(BaseResponseRecipe):
    """A page whose status and data are the ones given by the events."""

    def _process_events(self, events, **kwargs) -> bool:
        self._status.code = int(events.get("status", 200))
        self._data = events
        return False

# ---------------------------------------------------------------------------


class LocalServer(BaseHTTPDServer):
    """The local server of a web site with two dynamic pages."""

    def _create_pages(self, **kwargs):
        for name in ("index.html", "data.json"):
            self._pages[name] = EventRecipe(name)

# ---------------------------------------------------------------------------


def create_kept_answer() -> HTTPDAnswer:
    """Return the answer of a page which says who can keep it, sent by chunks."""
    cache = CacheControl()
    cache.allow_browser(60)
    cache.allow_shared(3600)
    return HTTPDAnswer(200, iter([b"abc", b"def"]), "text/html", cache, 6)

# ---------------------------------------------------------------------------


class KeptLocalServer(LocalServer):
    """The local server of a web site whose pages say who can keep them."""

    def page_bakery(self, request) -> HTTPDAnswer:
        return create_kept_answer()

# ---------------------------------------------------------------------------


class KeptApplication(WSGIApplication):
    """The WSGI application of a web site whose pages say who can keep them."""

    def _bakery(self, request) -> HTTPDAnswer:
        return create_kept_answer()

# ---------------------------------------------------------------------------


class TestSameAnswers(unittest.TestCase):
    """The same request is sent to both servers of the same web site."""

    FORM = "application/x-www-form-urlencoded"
    SETTINGS = {"staticspath": ["css"], "blacklistpath": ["/admin"]}

    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)

        for root in ("", "site"):
            for name in ("style.css", "page.html", os.path.join("css", "a.css"), os.path.join("private", "b.css")):
                path = os.path.join(folder.name, root, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as fp:
                    fp.write(root + ":" + name)
                os.chmod(path, 0o644)
            os.chmod(os.path.join(folder.name, root, "private", "b.css"), 0o600)
            with open(os.path.join(folder.name, root, "site.json"), "w", encoding="utf-8") as fp:
                json.dump({"WhakerPy": dict(pagespath="", pages=dict(), **self.SETTINGS)}, fp)

    # -----------------------------------------------------------------------

    @staticmethod
    def ask_local(server, method: str, url: str, headers: dict, body: bytes) -> tuple:
        """Return the status, the headers and the content sent by the local server."""
        thread = threading.Thread(target=server.handle_request)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
        connection.request(method, url, body=body, headers=headers)
        response = connection.getresponse()
        content = response.read()
        connection.close()
        thread.join()
        sent = {name: value for name, value in response.getheaders() if name not in ("Server", "Date")}
        return response.status, sent, content

    # -----------------------------------------------------------------------

    @staticmethod
    def ask_wsgi(application, method: str, url: str, headers: dict, body: bytes) -> tuple:
        """Return the status, the headers and the content sent by the WSGI application."""
        path, _, query = url.partition("?")
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": unquote(path, encoding="latin-1"),
            "QUERY_STRING": query,
            "REMOTE_ADDR": "127.0.0.1",
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body)
        }
        if "Content-Type" in headers:
            environ["CONTENT_TYPE"] = headers["Content-Type"]
        if "Accept" in headers:
            environ["HTTP_ACCEPT"] = headers["Accept"]

        started = list()
        content = b"".join(application(environ, lambda status, sent: started.append((status, sent))))
        status, sent = started[0]
        return int(status.split(" ")[0]), dict(sent), content

    # -----------------------------------------------------------------------

    def compare(self, default_path: str) -> None:
        """Send the same requests to both servers of the web site of a folder."""
        server = LocalServer(("127.0.0.1", 0), HTTPDHandler)
        self.addCleanup(server.server_close)
        server.configure(default_path=default_path, config_file=os.path.join(default_path, "site.json"),
                         **self.SETTINGS)

        application = WSGIApplication(default_path, default_web_json="site.json")
        for name in ("index.html", "data.json"):
            self.assertTrue(application.add_page(name, EventRecipe(name)))

        form = {"Content-Type": self.FORM}
        for method, url, headers, body in (
                # Dynamic pages
                ("GET", "/", dict(), b""),
                ("GET", "/index.html?a=1", dict(), b""),
                ("GET", "/index.html?status=205", dict(), b""),
                ("GET", "/index.html?status=404", dict(), b""),
                ("GET", "/data.json", dict(), b""),
                ("POST", "/", form, b"a=1"),
                ("POST", "/index.html", form, b"status=205"),
                ("POST", "/data.json", form, b"a=1"),
                ("POST", "/index.html", dict(form, Accept="application/json"), b"a=1"),
                ("POST", "/index.html", {"Content-Type": "application/json"}, b"{"),
                # Static files
                ("GET", "/page.html", dict(), b""),
                ("GET", "/style.css?a=1", dict(), b""),
                ("GET", "/css/a.css", dict(), b""),
                ("GET", "/css//a.css", dict(), b""),
                ("GET", "/css/../style.css", dict(), b""),
                ("POST", "/style.css", form, b"a=1"),
                ("POST", "/style.css", form, b"a=" + b"1" * 5000000),
                ("POST", "/page.html", {"Content-Type": "application/json"}, b"{"),
                # Refused requests
                ("GET", "/private/b.css", dict(), b""),
                ("GET", "/private/index.html", dict(), b""),
                ("POST", "/private/index.html", form, b"a=1"),
                ("POST", "/admin", form, b"a=" + b"1" * 5000000),
                ("GET", "/site.json", dict(), b""),
                ("GET", "/../style.css", dict(), b""),
                ("GET", "/admin", dict(), b""),
                ("GET", "/a%00.html", dict(), b""),
                ("GET", "/css", dict(), b""),
                # Neither a file nor a page
                ("GET", "/css/", dict(), b""),
                ("GET", "/css/index.html", dict(), b""),
                ("POST", "/css/index.html", form, b"a=1"),
                ("GET", "/missing", dict(), b""),
                ("GET", "/missing.html", dict(), b""),
                ("GET", "/missing.css", dict(), b""),
                ("GET", "/css/missing.css", dict(), b""),
                ("GET", "/%3Cb%3E.html", dict(), b""),
                ("GET", "/%C3%A9t%C3%A9.html", dict(), b""),
                ("POST", "/missing.html", form, b"a=1"),
                ("POST", "/missing.html", {"Content-Type": "application/json"}, b"{"),
                # The folder of the web site, seen from the current one
                ("GET", "/site/style.css", dict(), b""),
                ("GET", "/site/css/a.css", dict(), b"")):
            methods = [method]
            if method == "GET":
                methods.append("HEAD")
            for name in methods:
                with self.subTest(default_path=default_path, method=name, url=url, body=body[:20]):
                    expected = self.ask_wsgi(application, name, url, headers, body)
                    self.assertEqual(expected, self.ask_local(server, name, url, headers, body))

    # -----------------------------------------------------------------------

    def test_web_site_in_the_current_folder(self):
        self.compare("")

    # -----------------------------------------------------------------------

    def test_web_site_in_another_folder(self):
        self.compare("site")

    # -----------------------------------------------------------------------

    def test_page_which_says_who_can_keep_it(self):
        server = KeptLocalServer(("127.0.0.1", 0), HTTPDHandler)
        self.addCleanup(server.server_close)
        server.configure()
        application = KeptApplication()

        headers = {"Content-Type": "text/html", "Cache-Control": "public,max-age=60,s-maxage=3600",
                   "Content-Length": "6"}
        for method, content in (("GET", b"abcdef"), ("HEAD", b"")):
            expected = (200, headers, content)
            self.assertEqual(expected, self.ask_wsgi(application, method, "/index.html", dict(), b""))
            self.assertEqual(expected, self.ask_local(server, method, "/index.html", dict(), b""))

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
