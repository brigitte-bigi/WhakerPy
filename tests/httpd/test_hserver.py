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
import http.client
import tempfile
import threading
import time
import unittest

from whakerpy.htmlmaker import HTMLTree
from whakerpy.htmlmaker import HTMLNode
from whakerpy.httpd import BaseHTTPDServer
from whakerpy.httpd import BaseResponseRecipe
from whakerpy.httpd import HTTPDRequest
from whakerpy.httpd import RequestHeaders
from whakerpy.httpd import RequestPath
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


class _ConcurrentRecipe(BaseResponseRecipe):
    """A recipe whose "first" request waits for the "second" one."""

    def __init__(self, name, tree, started):
        self.__started = started
        super().__init__(name=name, tree=tree)

    def _process_events(self, events, **kwargs) -> bool:
        self._data = {"request": events["request"]}
        self._status.code = int(events["status"])
        return True

    def _bake(self):
        request = self._data["request"]
        self._htree.body_main.set_value(request)
        self.__started[request].set()
        if request == "first":
            self.__started["second"].wait(0.2)

# ---------------------------------------------------------------------------


class _LongEventRecipe(BaseResponseRecipe):
    """A recipe whose "first" request is long, and gives its progress."""

    def __init__(self, name, tree, started):
        self.__started = started
        self.end = threading.Event()
        super().__init__(name=name, tree=tree)

    def _process_events(self, events, **kwargs) -> bool:
        request = events["request"]
        self._status.code = int(events["status"])
        if request == "first":
            self._data = {"progress": 50}
            self.__started[request].set()
            self.end.wait(5)
            self._data = {"progress": 100}
        if request == "second":
            self._data = {"request": "second"}
        return False

# ---------------------------------------------------------------------------


class _ConcurrentServer(BaseHTTPDServer):
    """A server with three pages, which share the same tree."""

    def _create_pages(self, **kwargs):
        self.started = {"first": threading.Event(), "second": threading.Event()}
        tree = HTMLTree("shared")
        for name in ("one.html", "two.html"):
            self._pages[name] = _ConcurrentRecipe(name, tree, self.started)
        self.long_page = _LongEventRecipe("long.html", tree, self.started)
        self._pages["long.html"] = self.long_page

# ---------------------------------------------------------------------------


class TestConcurrentRequests(unittest.TestCase):

    def setUp(self):
        self.server = _ConcurrentServer(("localhost", 0), HTTPDHandler)
        self.server.configure()
        self.answers = dict()
        self.main_loop = threading.Thread(target=self.server.serve_forever)
        self.main_loop.start()

    def tearDown(self):
        self.server.shutdown()
        self.main_loop.join()
        self.server.server_close()

    # -----------------------------------------------------------------------

    def post(self, page_name, request, status, accept):
        """Send a POST request and keep its answer under the given request name."""
        connection = http.client.HTTPConnection("localhost", self.server.server_address[1], timeout=10)
        self.addCleanup(connection.close)
        headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept": accept}
        connection.request("POST", "/" + page_name, "request={:s}&status={:d}".format(request, status), headers)
        response = connection.getresponse()
        self.answers[request] = (response.status, response.read())

    # -----------------------------------------------------------------------

    def post_both(self, first_page, second_page, accept):
        """Send the second request while the first one is baking its page."""
        first = threading.Thread(target=self.post, args=(first_page, "first", 200, accept))
        first.start()
        self.server.started["first"].wait(10)
        self.post(second_page, "second", 201, accept)
        first.join()

    # -----------------------------------------------------------------------

    def test_two_pages_of_the_same_tree(self):
        self.post_both("one.html", "two.html", "text/html")
        status, content = self.answers["first"]
        self.assertEqual(200, status)
        self.assertIn(b"first", content)
        status, content = self.answers["second"]
        self.assertEqual(201, status)
        self.assertIn(b"second", content)

    # -----------------------------------------------------------------------

    def test_status_and_data_of_the_same_page(self):
        self.post_both("one.html", "one.html", "application/json")
        self.assertEqual((200, b'{"request": "first"}'), self.answers["first"])
        self.assertEqual((201, b'{"request": "second"}'), self.answers["second"])

    # -----------------------------------------------------------------------

    def post_during_a_long_event(self, page_name, request, accept):
        """Send a request while the event of another one is being processed."""
        first = threading.Thread(target=self.post, args=("long.html", "first", 200, "application/json"))
        first.start()
        self.server.started["first"].wait(10)
        self.post(page_name, request, 201, accept)
        # The long event is not ended: its request has no answer yet.
        self.assertNotIn("first", self.answers)
        self.server.long_page.end.set()
        first.join()
        self.assertEqual((200, b'{"progress": 100}'), self.answers["first"])

    # -----------------------------------------------------------------------

    def test_long_event_and_the_same_page(self):
        self.post_during_a_long_event("long.html", "second", "application/json")
        self.assertEqual((201, b'{"request": "second"}'), self.answers["second"])

    # -----------------------------------------------------------------------

    def test_long_event_and_a_page_of_the_same_tree(self):
        self.post_during_a_long_event("two.html", "second", "text/html")
        status, content = self.answers["second"]
        self.assertEqual(201, status)
        self.assertIn(b"second", content)

    # -----------------------------------------------------------------------

    def test_long_event_gives_its_progress(self):
        self.post_during_a_long_event("long.html", "progress", "application/json")
        self.assertEqual((201, b'{"progress": 50}'), self.answers["progress"])

# ---------------------------------------------------------------------------


class TestBaseHTTPDServer(unittest.TestCase):

    def setUp(self):
        self.server = SiteServer(("localhost", 0), HTTPDHandler)

    def tearDown(self):
        self.server.server_close()

    # -----------------------------------------------------------------------

    @staticmethod
    def bake(server, page_name: str, method: str = "GET", headers: dict = None, query_string: str = "") -> tuple:
        """Return the content and the status of the answer of a page."""
        if headers is None:
            headers = dict()
        request = HTTPDRequest(method, RequestPath("/" + page_name), RequestHeaders(headers), query_string)
        answer = server.page_bakery(request)
        return answer.get_content(), answer.get_status()

    # -----------------------------------------------------------------------

    def test_default(self):
        self.assertEqual(self.server.default(), "index.html")

    # -----------------------------------------------------------------------

    def test_get_default_path(self):
        self.assertEqual("", self.server.get_default_path())
        for config, expected in ((dict(default_path="tests"), "tests"), (dict(default_path=None), ""), (dict(), "")):
            self.server.configure(**config)
            self.assertEqual(expected, self.server.get_default_path())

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
        content, status = self.bake(self.server, "index.html")
        self.assertEqual(status.code, 200)
        self.assertIn(b'href="/protected_1.html"', content)

    # -----------------------------------------------------------------------

    def test_page_bakery_data(self):
        self.server.configure()
        content, status = self.bake(self.server, "index.html", "POST", {"Accept": "application/json"})
        self.assertEqual(content, b"{}")

    # -----------------------------------------------------------------------

    def test_page_bakery_unknown_page(self):
        self.server.configure()
        content, status = self.bake(self.server, "unknown.html")
        self.assertEqual(status.code, 404)

    # -----------------------------------------------------------------------

    def test_page_bakery_gives_headers_and_events_to_the_page(self):
        server = _RecordingServer(("localhost", 0), HTTPDHandler)
        self.addCleanup(server.server_close)
        server.configure()
        self.bake(server, "record.html", "GET", {"User-Agent": "Firefox"}, "name=value")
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
        content, status = self.bake(self.server, "index.html")
        self.assertIn(b"/protected_1.html?ts=", content)
        self.assertIn(b"sig=", content)

    # -----------------------------------------------------------------------

    def test_page_bakery_signs_the_link_to_a_folder(self):
        self.server.configure(signedurl={
            "secret": "test-secret",
            "ttl": 120,
            "protect": [{"prefix": "/private/", "suffix": ".html"}],
            "querykeys": {"ts": "ts", "sig": "sig"}
        })
        tree = HTMLTree("folder")
        tree.element("a").set_attribute("href", "/private/")
        self.server._pages["folder.html"] = BaseResponseRecipe("folder.html", tree)
        # The default page of the server is the one of its folders.
        self.server._default = "home.html"
        content, status = self.bake(self.server, "folder.html")
        self.assertIn(b'href="/private/?ts=', content)
        query = content.decode("utf-8").split('href="/private/?')[1].split('"')[0]
        self.assertIsNone(self.server.policy_check("/private/home.html", query, {}, "127.0.0.1"))

    # -----------------------------------------------------------------------

    def test_policy_check_without_configuration(self):
        self.server.configure()
        refusal = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertIsNone(refusal)

    # -----------------------------------------------------------------------

    def test_policy_check_blacklist(self):
        self.server.configure(blacklist=["BadBot"])
        refusal = self.server.policy_check(
            "/index.html", "", {"User-Agent": "BadBot"}, "127.0.0.1")
        self.assertIsNotNone(refusal)
        self.assertEqual(refusal.get_status().code, 403)

        refusal = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertIsNone(refusal)

    # -----------------------------------------------------------------------

    def test_policy_check_blacklistpath(self):
        self.server.configure(blacklistpath=["/wp-login.php"])
        refusal = self.server.policy_check(
            "/wp-login.php", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertIsNotNone(refusal)
        self.assertEqual(refusal.get_status().code, 403)

    # -----------------------------------------------------------------------

    def test_policy_check_banlist(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        banlist = {"file": os.path.join(folder.name, "banned.txt"), "duration": 7200}
        self.server.configure(blacklistpath=["/wp-login.php"], banlist=banlist)

        refusal = self.server.policy_check(
            "/wp-login.php", "", {"User-Agent": "Firefox"}, "10.0.0.1")
        self.assertIsNotNone(refusal)

        refusal = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "10.0.0.1")
        self.assertIsNotNone(refusal)
        self.assertEqual(refusal.get_status().code, 403)

        refusal = self.server.policy_check(
            "/index.html", "", {"User-Agent": "Firefox"}, "10.0.0.2")
        self.assertIsNone(refusal)

    # -----------------------------------------------------------------------

    def test_policy_check_signedurl(self):
        self.server.configure(signedurl={
            "secret": "test-secret",
            "ttl": 120,
            "protect": [{"prefix": "/protected_", "suffix": ".html"}],
            "querykeys": {"ts": "ts", "sig": "sig"}
        })
        refusal = self.server.policy_check(
            "/protected_1.html", "", {"User-Agent": "Firefox"}, "127.0.0.1")
        self.assertIsNotNone(refusal)
        self.assertEqual(refusal.get_status().code, 404)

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
        self.assertIsNotNone(self.server.policy_check(path, query, headers, "127.0.0.1"))
        self.assertIsNone(self.server.policy_check(path, query, headers, "127.0.0.1", "POST"))

    # -----------------------------------------------------------------------

    def test_policy_check_file_without_staticspath(self):
        self.server.configure()
        self.assertIsNone(self.server.policy_check_file("README.md"))
        self.assertIsNotNone(self.server.policy_check_file("tests/httpd/test_hserver.py"))

    # -----------------------------------------------------------------------

    def test_policy_check_file_with_staticspath(self):
        self.server.configure(staticspath=["tests"])
        self.assertIsNone(self.server.policy_check_file("README.md"))
        self.assertIsNone(self.server.policy_check_file("tests/httpd/test_hserver.py"))

        refusal = self.server.policy_check_file("whakerpy/httpd/hserver.py")
        self.assertIsNotNone(refusal)
        self.assertEqual(refusal.get_status().code, 403)

    # -----------------------------------------------------------------------

    def test_policy_check_file_config_file_is_never_served(self):
        self.server.configure(config_file="README.md")
        self.assertIsNotNone(self.server.policy_check_file("README.md"))

    # -----------------------------------------------------------------------

    def test_policy_check_file_entry_file_is_never_served(self):
        self.server.configure(entry_file="README.md")
        self.assertIsNotNone(self.server.policy_check_file("README.md"))

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
