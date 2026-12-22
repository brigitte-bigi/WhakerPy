"""
:filename: tests.httpd.test_hserver.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the BaseHTTPDServer in package httpd.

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

import os
import tempfile
import time
import unittest

from whakerpy.htmlmaker import HTMLTree
from whakerpy.htmlmaker import HTMLNode
from whakerpy.httpd import BaseHTTPDServer
from whakerpy.httpd import BaseResponseRecipe
from whakerpy.httpd.handler import HTTPDHandler
from whakerpy.httpd.hsignedurl import SignedURL

# ---------------------------------------------------------------------------


class SiteServer(BaseHTTPDServer):
    """A server with one page, which links to a page to be protected."""

    def _create_pages(self, **kwargs):
        tree = HTMLTree("index")
        link = HTMLNode(tree.body_main.identifier, None, "a",
                        attributes={"href": "/protected_1.html"}, value="protected")
        tree.body_main.append_child(link)
        self._pages["index.html"] = BaseResponseRecipe(name="index.html", tree=tree)

# ---------------------------------------------------------------------------


class _RecordingRecipe(BaseResponseRecipe):
    """A recipe that keeps the headers and the events it receives."""

    def __init__(self, name="record.html"):
        self.received_headers = None
        self.received_events = None
        super().__init__(name=name)

    def _process_events(self, events, **kwargs) -> bool:
        self.received_events = events
        self.received_headers = kwargs["headers"]
        self._status.code = 200
        return False

# ---------------------------------------------------------------------------


class _RecordingServer(BaseHTTPDServer):
    """A server with one page, which keeps what it receives."""

    def _create_pages(self, **kwargs):
        self.recipe = _RecordingRecipe()
        self._pages["record.html"] = self.recipe

# ---------------------------------------------------------------------------


class TestBaseHTTPDServer(unittest.TestCase):

    def setUp(self):
        self.server = SiteServer(("localhost", 0), HTTPDHandler)

    def tearDown(self):
        self.server.server_close()

    # -----------------------------------------------------------------------

    def test_default(self):
        self.assertEqual(self.server.default(), "index.html")

    # -----------------------------------------------------------------------

    def test_init_keeps_the_keyword_arguments(self):
        server = SiteServer(("localhost", 0), HTTPDHandler, bind_and_activate=False)
        self.addCleanup(server.server_close)
        # The socket is not bound: the address is the given one.
        self.assertEqual(("localhost", 0), server.server_address)

    # -----------------------------------------------------------------------

    def test_configure_without_pages(self):
        server = BaseHTTPDServer(("localhost", 0), HTTPDHandler)
        self.addCleanup(server.server_close)
        with self.assertRaises(NotImplementedError):
            server.configure()

    # -----------------------------------------------------------------------

    def test_page_bakery_html(self):
        self.server.configure()
        content, status = self.server.page_bakery("index.html", {}, {})
        self.assertEqual(status.code, 200)
        self.assertIn(b'href="/protected_1.html"', content)

    # -----------------------------------------------------------------------

    def test_page_bakery_data(self):
        self.server.configure()
        content, status = self.server.page_bakery("index.html", {}, {}, has_to_return_data=True)
        self.assertEqual(content, b"{}")

    # -----------------------------------------------------------------------

    def test_page_bakery_unknown_page(self):
        self.server.configure()
        content, status = self.server.page_bakery("unknown.html", {}, {})
        self.assertEqual(status.code, 404)

    # -----------------------------------------------------------------------

    def test_page_bakery_gives_headers_and_events_to_the_page(self):
        server = _RecordingServer(("localhost", 0), HTTPDHandler)
        self.addCleanup(server.server_close)
        server.configure()
        server.page_bakery("record.html", {"User-Agent": "Firefox"}, {"name": "value"})
        self.assertEqual({"User-Agent": "Firefox"}, server.recipe.received_headers)
        self.assertEqual({"name": "value"}, server.recipe.received_events)

    # -----------------------------------------------------------------------

    def test_page_bakery_signs_protected_links(self):
        self.server.configure(signedurl={
            "secret": "test-secret",
            "ttl": 120,
            "protect": [{"prefix": "/protected_", "suffix": ".html"}],
            "querykeys": {"ts": "ts", "sig": "sig"}
        })
        content, status = self.server.page_bakery("index.html", {}, {})
        self.assertIn(b"/protected_1.html?ts=", content)
        self.assertIn(b"sig=", content)

    # -----------------------------------------------------------------------

    def test_policy_check_without_configuration(self):
        self.server.configure()
        allowed, content, status, mime = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertTrue(allowed)

    # -----------------------------------------------------------------------

    def test_policy_check_blacklist(self):
        self.server.configure(blacklist=["BadBot"])
        allowed, content, status, mime = self.server.policy_check(
            "/index.html", "", {"User-Agent": "BadBot"}, "127.0.0.1")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 403)

        allowed, content, status, mime = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertTrue(allowed)

    # -----------------------------------------------------------------------

    def test_policy_check_blacklistpath(self):
        self.server.configure(blacklistpath=["/wp-login.php"])
        allowed, content, status, mime = self.server.policy_check(
            "/wp-login.php", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 403)

    # -----------------------------------------------------------------------

    def test_policy_check_banlist(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        banlist = {"file": os.path.join(folder.name, "banned.txt"), "duration": 7200}
        self.server.configure(blacklistpath=["/wp-login.php"], banlist=banlist)

        allowed, content, status, mime = self.server.policy_check(
            "/wp-login.php", "", {"User-Agent": "Firefox"}, "10.0.0.1")
        self.assertFalse(allowed)

        allowed, content, status, mime = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "10.0.0.1")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 403)

        allowed, content, status, mime = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "10.0.0.2")
        self.assertTrue(allowed)

    # -----------------------------------------------------------------------

    def test_policy_check_signedurl(self):
        self.server.configure(signedurl={
            "secret": "test-secret",
            "ttl": 120,
            "protect": [{"prefix": "/protected_", "suffix": ".html"}],
            "querykeys": {"ts": "ts", "sig": "sig"}
        })
        allowed, content, status, mime = self.server.policy_check(
            "/protected_1.html", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 404)

    # -----------------------------------------------------------------------

    def test_policy_check_signedurl_of_an_open_page(self):
        config = {
            "secret": "test-secret",
            "ttl": 60,
            "pagettl": 3600,
            "protect": [{"prefix": "/protected_", "suffix": ".html"}],
            "querykeys": {"ts": "ts", "sig": "sig"}
        }
        self.server.configure(signedurl=config)
        signer = SignedURL()
        signer.configure({"signedurl": config})
        real_time = time.time
        try:
            time.time = lambda: real_time() - 1800
            path, query = signer.sign("/protected_1.html", 60).split("?", 1)
        finally:
            time.time = real_time

        headers = {"User-Agent": "Firefox"}
        self.assertFalse(self.server.policy_check(path, query, headers, "127.0.0.1")[0])
        self.assertTrue(self.server.policy_check(path, query, headers, "127.0.0.1", "POST")[0])

    # -----------------------------------------------------------------------

    def test_policy_check_file_without_staticspath(self):
        self.server.configure()
        self.assertTrue(self.server.policy_check_file("README.md")[0])
        self.assertFalse(self.server.policy_check_file("tests/httpd/test_hserver.py")[0])

    # -----------------------------------------------------------------------

    def test_policy_check_file_with_staticspath(self):
        self.server.configure(staticspath=["tests"])
        self.assertTrue(self.server.policy_check_file("README.md")[0])
        self.assertTrue(self.server.policy_check_file("tests/httpd/test_hserver.py")[0])

        allowed, content, status, mime = self.server.policy_check_file("whakerpy/httpd/hserver.py")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 403)

    # -----------------------------------------------------------------------

    def test_policy_check_file_config_file_is_never_served(self):
        self.server.configure(config_file="README.md")
        self.assertFalse(self.server.policy_check_file("README.md")[0])

    # -----------------------------------------------------------------------

    def test_policy_check_file_entry_file_is_never_served(self):
        self.server.configure(entry_file="README.md")
        self.assertFalse(self.server.policy_check_file("README.md")[0])

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
