"""
:filename: tests.httpd.test_answer.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the classes of an answer in package httpd.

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
import shutil
import tempfile
import unittest
from io import BytesIO
from unittest import mock

from whakerpy.httpd.answer import CacheControl
from whakerpy.httpd.answer import ErrorAnswer
from whakerpy.httpd.answer import FileAnswer
from whakerpy.httpd.answer import HeadAnswer
from whakerpy.httpd.answer import HTTPDAnswer
from whakerpy.httpd.answer import PageAnswer
from whakerpy.httpd.answer import StaticFile
from whakerpy.httpd.hresponse import BaseResponseRecipe
from whakerpy.httpd.hstatus import HTTPDStatus
from whakerpy.httpd.hstatus import HTTPDValueError
from whakerpy.httpd.page_set import PageSet
from whakerpy.httpd.request import HTTPDRequest
from whakerpy.httpd.request import RequestBodyError
from whakerpy.httpd.request import RequestHeaders
from whakerpy.httpd.request import RequestPath

# ---------------------------------------------------------------------------


class _FolderTestCase(unittest.TestCase):
    """Create a folder with a file, which are removed after each test."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        self.path = os.path.join(self.folder, "style.css")
        with open(self.path, "wb") as fp:
            fp.write(b"body {}\r\n")
        os.chmod(self.path, 0o644)

# ---------------------------------------------------------------------------


class TestStaticFile(_FolderTestCase):

    def test_file(self):
        static_file = StaticFile(self.path)
        self.assertEqual(self.path, static_file.get_path())
        self.assertTrue(static_file.exists())
        self.assertFalse(static_file.is_folder())
        self.assertTrue(static_file.is_readable())
        self.assertEqual("text/css", static_file.get_mime_type())
        self.assertEqual(9, static_file.get_size())
        self.assertEqual(b"body {}\r\n", static_file.get_content())

    # -----------------------------------------------------------------------

    def test_folder(self):
        self.assertTrue(StaticFile(self.folder).exists())
        self.assertTrue(StaticFile(self.folder).is_folder())

    # -----------------------------------------------------------------------

    def test_missing_file(self):
        static_file = StaticFile(os.path.join(self.folder, "missing.js"))
        self.assertFalse(static_file.exists())
        self.assertFalse(static_file.is_folder())
        self.assertEqual("text/javascript", static_file.get_mime_type())
        with self.assertRaises(OSError):
            static_file.get_content()

    # -----------------------------------------------------------------------

    def test_file_not_readable_by_the_others(self):
        os.chmod(self.path, 0o640)
        self.assertFalse(StaticFile(self.path).is_readable())

    # -----------------------------------------------------------------------

    def test_unknown_type(self):
        self.assertEqual("unknown", StaticFile("a.unknown-extension").get_mime_type())
        with self.assertRaises(TypeError):
            StaticFile(None)

    # -----------------------------------------------------------------------

    def test_large_file_is_read_by_chunks(self):
        size = 100 * 1024 * 1024
        with open(self.path, "wb") as fp:
            fp.truncate(size)
        answer = FileAnswer(StaticFile(self.path))
        self.assertNotIsInstance(answer.get_content(), bytes)
        self.assertEqual(size, answer.get_length())
        self.assertIn(("Content-Length", str(size)), answer.get_headers())
        self.assertEqual(size, sum(len(chunk) for chunk in answer.get_content()))

# ---------------------------------------------------------------------------


class TestCacheControl(unittest.TestCase):

    def test_nobody_is_allowed(self):
        self.assertEqual([("Cache-Control", "no-cache,no-store,must-revalidate,max-age=0"),
                          ("Pragma", "no-cache"), ("Expires", "0")], CacheControl().get_headers())

    # -----------------------------------------------------------------------

    def test_allow_shared(self):
        cache = CacheControl()
        cache.allow_shared()
        self.assertEqual([("Cache-Control", "no-cache,no-store,must-revalidate"),
                          ("Pragma", "no-cache"), ("Expires", "0")], cache.get_headers())

    # -----------------------------------------------------------------------

    def test_allow_browser(self):
        cache = CacheControl()
        cache.allow_browser()
        self.assertEqual([("Cache-Control", "private")], cache.get_headers())

    # -----------------------------------------------------------------------

    def test_allow_browser_and_shared(self):
        cache = CacheControl()
        cache.allow_browser()
        cache.allow_shared()
        self.assertEqual([], cache.get_headers())

    # -----------------------------------------------------------------------

    def test_durations(self):
        cache = CacheControl()
        cache.allow_shared(3600)
        self.assertEqual([("Cache-Control", "must-revalidate,max-age=0,s-maxage=3600")], cache.get_headers())
        cache.allow_browser()
        self.assertEqual([("Cache-Control", "public,s-maxage=3600")], cache.get_headers())
        cache.allow_browser(60)
        self.assertEqual([("Cache-Control", "public,max-age=60,s-maxage=3600")], cache.get_headers())
        cache.allow_shared()
        self.assertEqual([("Cache-Control", "public,max-age=60")], cache.get_headers())

        cache = CacheControl()
        cache.allow_browser(0)
        self.assertEqual([("Cache-Control", "private,max-age=0")], cache.get_headers())

    # -----------------------------------------------------------------------

    def test_wrong_duration(self):
        cache = CacheControl()
        expected = cache.get_headers()
        for allow in (cache.allow_browser, cache.allow_shared):
            with self.assertRaises(TypeError):
                allow("60")
        self.assertEqual(expected, cache.get_headers())

# ---------------------------------------------------------------------------


class TestAnswers(_FolderTestCase):

    def test_empty_answer(self):
        answer = HTTPDAnswer(403)
        self.assertEqual(403, answer.get_status().code)
        self.assertEqual(b"", answer.get_content())
        self.assertIsNone(answer.get_mime_type())
        self.assertEqual(0, answer.get_length())
        self.assertEqual([], answer.get_headers())

    # -----------------------------------------------------------------------

    def test_headers(self):
        cache = CacheControl()
        cache.allow_browser()
        answer = HTTPDAnswer(HTTPDStatus(200), b"abc", "text/css", cache)
        self.assertEqual(3, answer.get_length())
        self.assertEqual([("Content-Type", "text/css"), ("Cache-Control", "private")], answer.get_headers())
        # An iterator is never read to get its length.
        self.assertIsNone(HTTPDAnswer(200, iter([b"abc"])).get_length())

    # -----------------------------------------------------------------------

    def test_changes(self):
        answer = HTTPDAnswer(205, b"abc", "text/css")
        self.assertIsNone(answer.get_cache())
        answer.set_status(200)
        self.assertEqual(200, answer.get_status().code)
        answer.set_content(b"abcd")
        self.assertEqual(b"abcd", answer.get_content())
        self.assertEqual(4, answer.get_length())
        cache = CacheControl()
        cache.allow_browser()
        answer.set_cache(cache)
        self.assertIs(cache, answer.get_cache())
        self.assertEqual([("Content-Type", "text/css"), ("Cache-Control", "private")], answer.get_headers())
        with self.assertRaises(TypeError):
            answer.set_status("200")
        self.assertEqual(200, answer.get_status().code)

    # -----------------------------------------------------------------------

    def test_head(self):
        cache = CacheControl()
        cache.allow_browser()
        for content, length, expected in ((b"abc", None, [("Content-Length", "3")]),
                                          (iter([b"abc"]), 3, [("Content-Length", "3")]),
                                          (iter([b"abc"]), None, [])):
            answer = HeadAnswer(HTTPDAnswer(201, content, "text/css", cache, length))
            self.assertEqual(201, answer.get_status().code)
            self.assertEqual(b"", answer.get_content())
            self.assertEqual("text/css", answer.get_mime_type())
            self.assertIs(cache, answer.get_cache())
            self.assertEqual([("Content-Type", "text/css"), ("Cache-Control", "private")] + expected,
                             answer.get_headers())

    # -----------------------------------------------------------------------

    def test_wrong_status(self):
        with self.assertRaises(TypeError):
            HTTPDAnswer("200")
        with self.assertRaises(HTTPDValueError):
            HTTPDAnswer(999)

    # -----------------------------------------------------------------------

    def test_error_is_escaped(self):
        answer = ErrorAnswer(404, "It can't be <b>", "<img src='x'>")
        self.assertEqual(404, answer.get_status().code)
        self.assertEqual("text/html", answer.get_mime_type())
        self.assertIn(b"It can't be &lt;b&gt;: &lt;img src=&#x27;x&#x27;&gt;", answer.get_content())

    # -----------------------------------------------------------------------

    def test_file(self):
        cache = CacheControl()
        cache.allow_browser()
        cache.allow_shared()
        answer = FileAnswer(StaticFile(self.path), cache)
        self.assertEqual(200, answer.get_status().code)
        self.assertEqual(b"body {}\r\n", answer.get_content())
        self.assertEqual([("Content-Type", "text/css")], answer.get_headers())

    # -----------------------------------------------------------------------

    def test_file_which_is_not_sent(self):
        not_readable = os.path.join(self.folder, "secret.css")
        shutil.copyfile(self.path, not_readable)
        os.chmod(not_readable, 0o600)
        for path, status, message in ((os.path.join(self.folder, "missing.css"), 404, b"File not found: missing.css"),
                                      (self.folder, 403, b"Folder access is not granted"),
                                      (not_readable, 403, b"Attempted access to non-allowed file: secret.css")):
            answer = FileAnswer(StaticFile(path))
            self.assertEqual(status, answer.get_status().code)
            self.assertEqual("text/html", answer.get_mime_type())
            self.assertIn(message, answer.get_content())
            # The path of the file on the disk is not given to the client.
            self.assertNotIn(os.path.dirname(path).encode("utf-8") + b"/", answer.get_content())

    # -----------------------------------------------------------------------

    def test_file_with_a_reading_error(self):
        with mock.patch.object(StaticFile, "get_content", side_effect=PermissionError(13, "Permission denied", "/x")):
            answer = FileAnswer(StaticFile(self.path))
        self.assertEqual(500, answer.get_status().code)
        self.assertIn(b"Permission denied: style.css", answer.get_content())

# ---------------------------------------------------------------------------


class _EventsRecipe(BaseResponseRecipe):
    """A page which keeps what it receives, and changes its status and its data."""

    def _process_events(self, events, **kwargs) -> bool:
        self.received = (events, kwargs["headers"])
        self._status.code = 201
        self._data = {"key": "value"}
        return False

# ---------------------------------------------------------------------------


class TestPageSet(unittest.TestCase):

    def create(self, name: str, method: str = "POST", accept: str = "text/html", data: bytes = b"a=1") -> HTTPDRequest:
        """Return a request of the given page."""
        self.headers = {"Accept": accept, "Content-Type": "text/plain", "Content-Length": str(len(data))}
        return HTTPDRequest(method, RequestPath("/" + name), RequestHeaders(self.headers), "", BytesIO(data))

    # -----------------------------------------------------------------------

    def test_used_like_a_dictionary(self):
        pages = PageSet()
        page = BaseResponseRecipe("index.html")
        pages["index.html"] = page
        self.assertIn("index.html", pages)
        self.assertIs(page, pages["index.html"])
        self.assertIsNone(pages.get("other.html"))
        self.assertEqual(["index.html"], list(pages.keys()))
        self.assertEqual(1, len(pages))
        del pages["index.html"]
        self.assertEqual(0, len(pages))

    # -----------------------------------------------------------------------

    def test_add_and_remove(self):
        pages = PageSet()
        self.assertTrue(pages.add("index.html", BaseResponseRecipe("index.html")))
        self.assertFalse(pages.add("index.html", BaseResponseRecipe("index.html")))
        self.assertFalse(pages.add("other.html", "not a page"))
        pages.remove("index.html")
        pages.remove("index.html")
        self.assertEqual(0, len(pages))

    # -----------------------------------------------------------------------

    def test_bake_html(self):
        pages = PageSet()
        pages["page.html"] = _EventsRecipe("page.html")
        answer = pages.bake(self.create("page.html"))
        self.assertIsInstance(answer, PageAnswer)
        self.assertEqual(({"a": "1"}, self.headers), pages["page.html"].received)
        self.assertEqual(201, answer.get_status().code)
        self.assertEqual("text/html", answer.get_mime_type())
        self.assertTrue(answer.get_content().startswith(b"<!DOCTYPE html>"))
        # The status of the answer is not the one of the next request.
        pages["page.html"].status.code = 404
        self.assertEqual(201, answer.get_status().code)

    # -----------------------------------------------------------------------

    def test_bake_data(self):
        pages = PageSet()
        pages["page.html"] = _EventsRecipe("page.html")
        answer = pages.bake(self.create("page.html", accept="application/json"))
        self.assertEqual(b'{"key": "value"}', answer.get_content())
        self.assertEqual("application/json", answer.get_mime_type())
        # The data are sent only once.
        self.assertEqual("{}", pages["page.html"].get_data())

    # -----------------------------------------------------------------------

    def test_bake_data_which_are_not_a_dictionary(self):
        class DataRecipe(BaseResponseRecipe):
            def _process_events(self, events, **kwargs):
                self._data = self.sent
                return False

        pages = PageSet()
        pages["page.html"] = DataRecipe("page.html")
        for sent, content in (("A text.", b"A text."), (b"\x00\xff", b"\x00\xff")):
            pages["page.html"].sent = sent
            answer = pages.bake(self.create("page.html", accept="application/json"))
            self.assertEqual(content, answer.get_content())
            self.assertEqual("text/html", answer.get_mime_type())

    # -----------------------------------------------------------------------

    def test_bake_page_with_the_type_of_its_name(self):
        pages = PageSet()
        for name, mime_type in (("page.html", "text/html"), ("style.css", "text/css")):
            pages[name] = BaseResponseRecipe(name)
            self.assertEqual(mime_type, pages.bake(self.create(name)).get_mime_type())

    # -----------------------------------------------------------------------

    def test_bake_unknown_page(self):
        answer = PageSet().bake(self.create("missing.html"))
        self.assertIsInstance(answer, ErrorAnswer)
        self.assertEqual(404, answer.get_status().code)
        self.assertIn(b"Page not found: missing.html", answer.get_content())

    # -----------------------------------------------------------------------

    def test_bake_with_an_unreadable_body(self):
        pages = PageSet()
        pages["page.html"] = _EventsRecipe("page.html")
        request = self.create("page.html", data=b"{")
        self.headers["Content-Type"] = "application/json"
        with self.assertRaises(RequestBodyError):
            pages.bake(request)

    # -----------------------------------------------------------------------

    def test_bake_with_a_wrong_status(self):
        class WrongStatusRecipe(BaseResponseRecipe):
            def _process_events(self, events, **kwargs):
                self._status = "not-a-status"
                return False

        pages = PageSet()
        pages["page.html"] = WrongStatusRecipe("page.html")
        with self.assertRaises(TypeError):
            pages.bake(self.create("page.html"))
