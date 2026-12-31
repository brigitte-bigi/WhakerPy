"""
:filename: tests.httpd.test_request.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the classes of a request in package httpd.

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

import unittest
from http.client import HTTPMessage
from io import BytesIO

from whakerpy.httpd.request import FormBody
from whakerpy.httpd.request import HTTPDRequest
from whakerpy.httpd.request import JsonBody
from whakerpy.httpd.request import MultipartBody
from whakerpy.httpd.request import MultipartPart
from whakerpy.httpd.request import RequestBody
from whakerpy.httpd.request import RequestBodyError
from whakerpy.httpd.request import RequestHeaders
from whakerpy.httpd.request import RequestPath

# ---------------------------------------------------------------------------


class TestRequestPath(unittest.TestCase):

    def test_is_page(self):
        for url, expected in (("/", True), ("/page.html?a=1", True), ("/home.html", True), ("/data.json", True),
                              ("/folder", False), ("/folder/", False), ("/folder/page.html", False),
                              ("//page.html", False)):
            self.assertIs(expected, RequestPath.from_url(url, "home.html").is_page(), url)

    # -----------------------------------------------------------------------

    def test_from_url(self):
        for url, path, name in (
                ("/", "/home.html", "home.html"),
                ("", "/home.html", "home.html"),
                ("/?lang=fr", "/home.html", "home.html"),
                ("/page.html?a=1?b=2", "/page.html", "page.html"),
                ("/folder/", "/folder/home.html", "home.html"),
                ("/folder", "/folder", "home.html"),
                ("/a%20b/caf%C3%A9.html", "/a b/caf\u00e9.html", "caf\u00e9.html"),
                ("/what%3F.html?x=1", "/what?.html", "what?.html")):
            request_path = RequestPath.from_url(url, "home.html")
            self.assertEqual(path, request_path.get_path(), url)
            self.assertEqual(name, request_path.get_page_name(), url)

    # -----------------------------------------------------------------------

    def test_decoded_path_is_not_decoded_again(self):
        self.assertEqual("/100%25.html", RequestPath("/100%25.html").get_path())
        self.assertEqual("/what?.html", RequestPath("/what?.html").get_path())

    # -----------------------------------------------------------------------

    def test_get_canonical(self):
        for path in ("/a/b.html", "a/b.html", "//a///b.html", "/a/./b.html", "/a/c/../b.html", "/../a/b.html"):
            self.assertEqual("/a/b.html", RequestPath(path).get_canonical(), path)
        self.assertEqual("/a", RequestPath("/a/").get_canonical())
        self.assertEqual("/", RequestPath("").get_canonical())

    # -----------------------------------------------------------------------

    def test_wrong_types(self):
        for create in (RequestPath, RequestPath.from_url):
            with self.assertRaises(TypeError):
                create(None)
            with self.assertRaises(TypeError):
                create("/", None)

# ---------------------------------------------------------------------------


class TestRequestHeaders(unittest.TestCase):

    def test_names_of_each_server(self):
        message = HTTPMessage()
        message["content-type"] = "text/css"
        message["accept"] = "image/png"
        environ = {"CONTENT_TYPE": "text/css", "HTTP_ACCEPT": "image/png"}
        for given in (message, environ, {"Content-Type": "text/css", "Accept": "image/png"}):
            headers = RequestHeaders(given)
            self.assertEqual("text/css", headers.get_content_type())
            self.assertEqual("image/png", headers.get_accept())
            self.assertIsNone(headers.get_value("X-Unknown"))
            self.assertIs(given, headers.get_all())

    # -----------------------------------------------------------------------

    def test_missing_headers(self):
        headers = RequestHeaders(dict())
        self.assertEqual("", headers.get_content_type())
        self.assertEqual(0, headers.get_content_length())
        self.assertEqual("text/html", headers.get_accept())
        self.assertEqual("", headers.get_token())

    # -----------------------------------------------------------------------

    def test_get_content_length(self):
        for value, length in (("12", 12), (12, 12), ("-1", 0), ("abc", 0), ("", 0)):
            self.assertEqual(length, RequestHeaders({"Content-Length": value}).get_content_length())

    # -----------------------------------------------------------------------

    def test_get_accept_prefers_html(self):
        self.assertEqual("text/html", RequestHeaders({"Accept": "image/png,text/html"}).get_accept())

    # -----------------------------------------------------------------------

    def test_get_token(self):
        self.assertEqual("abc123", RequestHeaders({"HTTP_X_AUTH_TOKEN": "Bearer abc123"}).get_token())

    # -----------------------------------------------------------------------

    def test_wrong_type(self):
        with self.assertRaises(TypeError):
            RequestHeaders("Content-Type: text/css")

# ---------------------------------------------------------------------------


class TestRequestBody(unittest.TestCase):

    def test_base_class(self):
        with self.assertRaises(NotImplementedError):
            RequestBody(b"").get_events()
        with self.assertRaises(TypeError):
            RequestBody(None)

    # -----------------------------------------------------------------------

    def test_error_is_a_value_error(self):
        self.assertTrue(issubclass(RequestBodyError, ValueError))

    # -----------------------------------------------------------------------

    def test_json(self):
        self.assertEqual({"a": 1, "b": "\u00e9"}, JsonBody('{"a": 1, "b": "\u00e9"}'.encode("utf-8")).get_events())
        for data in (b"{not valid json", b"5", b"null", b"[1, 2]", b"", b"\xff\xfe\xfd"):
            with self.assertRaises(RequestBodyError, msg=data):
                JsonBody(data).get_events()

    # -----------------------------------------------------------------------

    def test_form(self):
        self.assertEqual({"a": "2", "empty": "", "c": "\u00e9 ?"}, FormBody("a=1&a=2&empty=&c=%C3%A9+?").get_events())
        self.assertEqual({"a": "1"}, FormBody(b"a=1").get_events())
        self.assertEqual(dict(), FormBody("").get_events())

# ---------------------------------------------------------------------------


class TestMultipart(unittest.TestCase):

    CONTENT_TYPE = "multipart/form-data; boundary=XYZ"
    FIELD = b'\r\nContent-Disposition: form-data; name="task"\r\n\r\nsend\r\n'
    FILE = b'\r\nContent-Disposition: form-data; name="file"; filename="a.bin"\r\n' \
           b'Content-Type: image/png\r\n\r\n\x00\xff\r\n\r\n'

    def get_events(self, *parts, end=b"--XYZ--\r\n") -> dict:
        """Return the events of the form with the given parts."""
        data = b"".join(b"--XYZ" + part for part in parts) + end
        return MultipartBody(data, self.CONTENT_TYPE).get_events()

    # -----------------------------------------------------------------------

    def test_part_is_a_field(self):
        part = MultipartPart(self.FIELD)
        self.assertFalse(part.is_file())
        self.assertTrue(part.is_field())
        self.assertEqual("task", part.get_name())
        self.assertEqual("", part.get_filename())
        self.assertEqual("", part.get_mime_type())
        self.assertEqual(b"send", part.get_content())

    # -----------------------------------------------------------------------

    def test_part_is_a_file(self):
        part = MultipartPart(self.FILE)
        self.assertTrue(part.is_file())
        self.assertFalse(part.is_field())
        self.assertEqual("file", part.get_name())
        self.assertEqual("a.bin", part.get_filename())
        self.assertEqual("image/png", part.get_mime_type())
        self.assertEqual(b"\x00\xff\r\n", part.get_content())

    # -----------------------------------------------------------------------

    def test_names_of_the_headers_in_lower_case(self):
        part = MultipartPart(self.FILE.replace(b"Content-", b"content-"))
        self.assertEqual("a.bin", part.get_filename())
        self.assertEqual("image/png", part.get_mime_type())

    # -----------------------------------------------------------------------

    def test_part_without_name(self):
        nameless = b"\r\nContent-Disposition: form-data\r\n\r\n1\r\n"
        self.assertFalse(MultipartPart(nameless).is_file())
        self.assertFalse(MultipartPart(nameless).is_field())
        # It is ignored if a file is sent, else the form is refused.
        expected = self.get_events(self.FIELD, self.FILE)
        for parts in ((nameless, self.FIELD, self.FILE), (self.FIELD, self.FILE, nameless)):
            self.assertEqual(expected, self.get_events(*parts))
        for parts in ((nameless,), (self.FIELD, nameless)):
            with self.assertRaises(RequestBodyError):
                self.get_events(*parts)

    # -----------------------------------------------------------------------

    def test_events(self):
        file_event = {"filename": "a.bin", "mime_type": "image/png", "file_content": b"\x00\xff\r\n"}
        self.assertEqual({"task": "send"}, self.get_events(self.FIELD))
        self.assertEqual({"upload_file": file_event}, self.get_events(self.FILE))
        for parts in ((self.FIELD, self.FILE), (self.FILE, self.FIELD)):
            self.assertEqual({"task": "send", "upload_file": file_event}, self.get_events(*parts))

    # -----------------------------------------------------------------------

    def test_text_of_a_file_is_a_string(self):
        events = self.get_events(self.FILE.replace(b"\x00\xff", "\u00e9".encode("utf-8")))
        self.assertEqual("\u00e9\r\n", events["upload_file"]["file_content"])

    # -----------------------------------------------------------------------

    def test_first_file_is_kept(self):
        events = self.get_events(self.FILE, self.FILE.replace(b"a.bin", b"b.bin"))
        self.assertEqual("a.bin", events["upload_file"]["filename"])
        self.assertEqual(b"\x00\xff\r\n", events["upload_file"]["file_content"])

    # -----------------------------------------------------------------------

    def test_unreadable_forms(self):
        not_utf8 = self.FIELD.replace(b"send", b"\xe9")
        without_type = self.FILE.replace(b"Content-Type: image/png\r\n", b"")
        for parts, end in (((self.FIELD,), b""), ((), b"a=1"),
                           ((not_utf8,), b"--XYZ--"), ((without_type,), b"--XYZ--")):
            with self.assertRaises(RequestBodyError, msg=(parts, end)):
                self.get_events(*parts, end=end)
        with self.assertRaises(RequestBodyError):
            MultipartBody(b"", "multipart/form-data")

# ---------------------------------------------------------------------------


class TestHTTPDRequest(unittest.TestCase):

    def create(self, method: str, headers: dict, query_string: str = "", data: bytes = b"") -> HTTPDRequest:
        """Return a request with the given data in its body."""
        headers["Content-Length"] = str(len(data))
        return HTTPDRequest(method, RequestPath("/page.html"), RequestHeaders(headers), query_string, BytesIO(data))

    # -----------------------------------------------------------------------

    def test_events_of_a_get(self):
        for method in ("GET", "head"):
            request = self.create(method, {"X-Auth-Token": "Bearer abc"}, "a=1&b=", b"c=3")
            self.assertEqual(method.upper(), request.get_method())
            self.assertEqual({"a": "1", "b": ""}, request.get_events())

    # -----------------------------------------------------------------------

    def test_events_of_a_post(self):
        multipart = b"--XYZ" + TestMultipart.FIELD + b"--XYZ--"
        for content_type, data, events in (
                ("application/json; charset=utf-8", b'{"a": 1}', {"a": 1}),
                (TestMultipart.CONTENT_TYPE, multipart, {"task": "send"}),
                ("application/x-www-form-urlencoded", b"a=1", {"a": "1"}),
                ("", b"a=1", {"a": "1"}),
                ("application/json", b"", dict())):
            request = self.create("POST", {"Content-Type": content_type}, "ignored=1", data)
            self.assertEqual(events, request.get_events(), content_type)
            # The body is read only once, and its events are always available.
            self.assertEqual(events, request.get_events(), content_type)
        self.assertEqual(dict(), self.create("POST", dict(), "", b"a=1").get_events())

    # -----------------------------------------------------------------------

    def test_token_of_a_post(self):
        headers = {"Content-Type": "application/json", "X-Auth-Token": "Bearer abc"}
        self.assertEqual({"a": 1, "token": "abc"}, self.create("POST", headers, "", b'{"a": 1}').get_events())

    # -----------------------------------------------------------------------

    def test_unreadable_body(self):
        for content_type, data in (("application/json", b"{"), (TestMultipart.CONTENT_TYPE, b"--XYZ")):
            request = self.create("POST", {"Content-Type": content_type}, "", data)
            # The body is read only once, and its error is always the same.
            errors = list()
            for i in range(2):
                with self.assertRaises(RequestBodyError) as context:
                    request.get_events()
                errors.append(str(context.exception))
            self.assertEqual(errors[0], errors[1])

    # -----------------------------------------------------------------------

    def test_body_shorter_than_its_length(self):
        headers = RequestHeaders({"Content-Type": "application/json", "Content-Length": "2"})
        with self.assertRaises(RequestBodyError):
            HTTPDRequest("POST", RequestPath("/"), headers, "", BytesIO(b"")).get_events()

    # -----------------------------------------------------------------------

    def test_get_query_string(self):
        self.assertEqual("a=%20&b=", self.create("POST", dict(), "a=%20&b=").get_query_string())

    # -----------------------------------------------------------------------

    def test_discard_body(self):
        data = b"a=" + b"1" * 20000
        for method, length, received in (("POST", 20002, 20002), ("POST", 3, 3), ("POST", 30000, 20002),
                                         ("GET", 20002, 0)):
            stream = BytesIO(data)
            headers = RequestHeaders({"Content-Type": "text/plain", "Content-Length": str(length)})
            HTTPDRequest(method, RequestPath("/"), headers, "", stream).discard_body()
            self.assertEqual(received, stream.tell())
        HTTPDRequest("POST", RequestPath("/"), RequestHeaders({"Content-Length": "3"})).discard_body()

    # -----------------------------------------------------------------------

    def test_discard_body_already_read(self):
        request = self.create("POST", {"Content-Type": "text/plain"}, "", b"a=1")
        self.assertEqual({"a": "1"}, request.get_events())
        request.discard_body()
        self.assertEqual({"a": "1"}, request.get_events())

    # -----------------------------------------------------------------------

    def test_body_is_read_with_the_events_only(self):
        stream = BytesIO(b"a=1")
        headers = RequestHeaders({"Content-Type": "text/plain", "Content-Length": "3"})
        request = HTTPDRequest("POST", RequestPath("/"), headers, "", stream)
        self.assertEqual(0, stream.tell())
        request.get_events()
        self.assertEqual(3, stream.tell())

    # -----------------------------------------------------------------------

    def test_is_data_expected(self):
        for accept, expected in (("application/json", True), ("image/png", True), ("text/html", False),
                                 ("application/json, text/html", False), ("text/css", False)):
            self.assertIs(expected, self.create("POST", {"Accept": accept}).is_data_expected(), accept)
        self.assertFalse(self.create("GET", {"Accept": "application/json"}).is_data_expected())

    # -----------------------------------------------------------------------

    def test_wrong_types(self):
        path, headers = RequestPath("/"), RequestHeaders(dict())
        for args in ((None, path, headers), ("GET", "/", headers),
                     ("GET", path, dict()), ("GET", path, headers, None)):
            with self.assertRaises(TypeError):
                HTTPDRequest(*args)
