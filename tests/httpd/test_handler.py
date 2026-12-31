"""
:filename: tests.httpd.test_handler.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for HTTPD handler in package httpd.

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
import stat
import sys
import tempfile
import types
import unittest
import threading
from io import BytesIO

from whakerpy.httpd import HTTPDHandlerUtils
from whakerpy.httpd import BaseResponseRecipe
from whakerpy.httpd.hstatus import HTTPDStatus

# ---------------------------------------------------------------------------


class TestHTTPDHandler(unittest.TestCase):

    def test_filter_path(self):
        default_path = "index.html"

        # Correct path
        path = "/documents/hello.html"
        filepath, page_name = HTTPDHandlerUtils.filter_path(path, default_path)
        self.assertEqual(filepath, path)
        self.assertEqual(page_name, "hello.html")

        # Path ending with '/'
        path = "/documents/"
        filepath, page_name = HTTPDHandlerUtils.filter_path(path, default_path)
        self.assertEqual(filepath, "/documents/index.html")
        self.assertEqual(page_name, default_path)

        # Other path ending with '/'
        path = "http://localhost:8080/documents/"
        filepath, page_name = HTTPDHandlerUtils.filter_path(path, default_path)
        self.assertEqual(filepath, "http://localhost:8080/documents/index.html")
        self.assertEqual(page_name, default_path)

        # Path ending with '/' with query string
        path = "/home/user/documents/?wexa_color=light"
        filepath, page_name = HTTPDHandlerUtils.filter_path(path, default_path)
        self.assertEqual(filepath, "/home/user/documents/index.html")
        self.assertEqual(page_name, default_path)

        # Existing path, not ending by '/'... is invalid.
        path = os.getcwd()
        filepath, page_name = HTTPDHandlerUtils.filter_path(path, default_path)
        self.assertEqual(filepath, path)
        self.assertEqual(page_name, default_path)

        # Non-existing path, not ending by '/'... is invalid
        path = "/home/user/documents"
        filepath, page_name = HTTPDHandlerUtils.filter_path(path, default_path)
        self.assertEqual(filepath, path)
        self.assertEqual(page_name, default_path)

        # No path
        filepath, page_name = HTTPDHandlerUtils.filter_path("", default_path)
        self.assertEqual(filepath, "/index.html")
        self.assertEqual(page_name, default_path)

    # ---------------------------------------------------------------------------

    def test_mime_type(self):
        default_value = "unknown"

        # empty path
        path = ""
        mime_type = HTTPDHandlerUtils.get_mime_type(path)
        self.assertEqual(mime_type, default_value)

        # basic files
        paths = [
            ("hello.txt", "text/plain"),
            ("style.css", "text/css"),
            ("index.html", "text/html"),
            ("data.json", "application/json"),
            ("app.js", "text/javascript"),
            ("logo.png", "image/png"),
            ("video.mp4", "video/mp4")
        ]

        for file, correct_type in paths:
            guess_type = HTTPDHandlerUtils.get_mime_type(file)
            self.assertEqual(guess_type, correct_type)

        # full path
        path = "/application/documents/dark.css"
        mime_type = HTTPDHandlerUtils.get_mime_type(path)
        self.assertEqual(mime_type, "text/css")

        # wrong path
        path = '/application/documents'
        mime_type = HTTPDHandlerUtils.get_mime_type(path)
        self.assertEqual(mime_type, default_value)

    # ---------------------------------------------------------------------------

    def test_static_content(self):
        path = "/application/example.html"

        # wrong header parameter type
        header = 92
        with self.assertRaises(TypeError):
            HTTPDHandlerUtils(header, path)

        # file doesn't exist
        header = {'CONTENT_TYPE': "text/html"}
        handler_utils = HTTPDHandlerUtils(header, path)
        content, status = handler_utils.static_content(path)
        self.assertEqual(status, 404)
        self.assertEqual(type(content), bytes)

        # file is a folder
        path = os.getcwd()
        handler_utils = HTTPDHandlerUtils(header, path)
        content, status = handler_utils.static_content(path)
        self.assertEqual(status, 403)
        self.assertEqual(type(content), bytes)

        # correct case
        path = os.path.join(os.getcwd(), __file__)
        header['CONTENT_TYPE'] = "application/x-python-code"
        handler_utils = HTTPDHandlerUtils(header, path)
        content, status = handler_utils.static_content(path)
        self.assertEqual(status, 200)
        self.assertEqual(type(content), bytes)

    # ---------------------------------------------------------------------------

    @unittest.skipIf(sys.platform == "win32", "Unix permissions are not available.")
    def test_static_content_not_readable_by_group_and_others(self):
        fd, path = tempfile.mkstemp(suffix=".css")
        os.close(fd)
        self.addCleanup(os.remove, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)

        handler_utils = HTTPDHandlerUtils({'CONTENT_TYPE': "text/css"}, path)
        content, status = handler_utils.static_content(path)
        self.assertEqual(status, 403)
        self.assertEqual(type(content), bytes)

    # ---------------------------------------------------------------------------

    def test_static_content_text_with_crlf(self):
        fd, path = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        self.addCleanup(os.remove, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        expected = "first line\r\nsecond line é\r\n".encode("utf-8")
        with open(path, "wb") as fp:
            fp.write(expected)

        handler_utils = HTTPDHandlerUtils({'CONTENT_TYPE': "text/plain"}, path)
        content, status = handler_utils.static_content(path)
        self.assertEqual(status, 200)
        self.assertEqual(content, expected)

    # ---------------------------------------------------------------------------

    def test_get_path_and_page_name(self):
        handler_utils = HTTPDHandlerUtils({}, "/documents/hello.html")
        self.assertEqual(handler_utils.get_path(), "/documents/hello.html")
        self.assertEqual(handler_utils.get_page_name(), "hello.html")

    # ---------------------------------------------------------------------------

    def test_has_to_return_data(self):
        self.assertTrue(HTTPDHandlerUtils.has_to_return_data("application/json"))
        self.assertTrue(HTTPDHandlerUtils.has_to_return_data("image/png"))
        self.assertTrue(HTTPDHandlerUtils.has_to_return_data("video/mp4"))
        self.assertTrue(HTTPDHandlerUtils.has_to_return_data("audio/mpeg"))
        self.assertTrue(HTTPDHandlerUtils.has_to_return_data("application/ogg"))
        self.assertFalse(HTTPDHandlerUtils.has_to_return_data("text/html"))

    # ---------------------------------------------------------------------------

    def test_parse_query_string(self):
        self.assertEqual(HTTPDHandlerUtils.parse_query_string(""), dict())
        self.assertEqual(HTTPDHandlerUtils.parse_query_string(None), dict())
        self.assertEqual(
            HTTPDHandlerUtils.parse_query_string("a=1&b=2"),
            {"a": "1", "b": "2"})
        self.assertEqual(
            HTTPDHandlerUtils.parse_query_string("a="),
            {"a": ""})

    # ---------------------------------------------------------------------------

    def test_canonical_path(self):
        self.assertEqual(HTTPDHandlerUtils.canonical_path("/index.html"), "/index.html")
        self.assertEqual(HTTPDHandlerUtils.canonical_path("index.html"), "/index.html")
        self.assertEqual(HTTPDHandlerUtils.canonical_path("//wp-admin"), "/wp-admin")
        self.assertEqual(HTTPDHandlerUtils.canonical_path("/./wp-admin"), "/wp-admin")
        self.assertEqual(HTTPDHandlerUtils.canonical_path("/x/../wp-admin"), "/wp-admin")
        self.assertEqual(HTTPDHandlerUtils.canonical_path("/../../etc/passwd"), "/etc/passwd")
        self.assertEqual(HTTPDHandlerUtils.canonical_path("/a/b/../c.html"), "/a/c.html")
        with self.assertRaises(TypeError):
            HTTPDHandlerUtils.canonical_path(123)

    # ---------------------------------------------------------------------------

    def test_blacklisted_page_answer(self):
        content, status = HTTPDHandlerUtils.blacklisted_page_answer()
        self.assertEqual(status.code, 403)
        self.assertEqual(content, b"")

    # ---------------------------------------------------------------------------

    def test_signed_url_page_answer(self):
        content, status = HTTPDHandlerUtils.signed_url_page_answer()
        self.assertEqual(status.code, 404)
        self.assertIsInstance(content, bytes)

    # ---------------------------------------------------------------------------

    def test_invalid_path_page_answer(self):
        content, status = HTTPDHandlerUtils.invalid_path_page_answer()
        self.assertEqual(status.code, 400)
        self.assertIn(b"The path of the request contains a null character.", content)

    # ---------------------------------------------------------------------------

    def test_getsize_from_iterator(self):
        def gen():
            yield b"hello "
            yield b"world"

        total_size, new_iterator = HTTPDHandlerUtils.getsize_from_iterator(gen())
        self.assertEqual(total_size, 11)
        self.assertEqual(b"".join(new_iterator), b"hello world")

    # ---------------------------------------------------------------------------

    def test_build_default_headers_no_cache(self):
        headers = dict(HTTPDHandlerUtils.build_default_headers("style.css"))
        self.assertEqual(headers["Content-Type"], "text/css")
        self.assertEqual(headers["Cache-Control"], "no-cache,no-store,must-revalidate,max-age=0")
        self.assertEqual(headers["Pragma"], "no-cache")
        self.assertEqual(headers["Expires"], "0")

    # ---------------------------------------------------------------------------

    def test_build_default_headers_browser_cache(self):
        headers = dict(HTTPDHandlerUtils.build_default_headers(
            "style.css", browser_cache=True, varnish=True))
        self.assertEqual(headers["Content-Type"], "text/css")
        self.assertNotIn("Cache-Control", headers)

    # ---------------------------------------------------------------------------

    def test_build_default_headers_with_generator_content(self):
        def gen():
            yield b"abcd"
            yield b"ef"

        headers = dict(HTTPDHandlerUtils.build_default_headers("data.bin", content=gen()))
        self.assertEqual(headers["Content-Length"], "6")

    # ---------------------------------------------------------------------------

    def test_build_default_headers_with_mime_type(self):
        headers = dict(HTTPDHandlerUtils.build_default_headers("absent.txt", mime_type="text/html"))
        self.assertEqual(headers["Content-Type"], "text/html")

    # ---------------------------------------------------------------------------

    def test_build_default_headers_without_mime_type(self):
        headers = dict(HTTPDHandlerUtils.build_default_headers("absent.txt", mime_type=None))
        self.assertEqual(headers["Content-Type"], "text/plain")

    # ---------------------------------------------------------------------------

    def test_process_post_get_method_in_wsgi_environ_is_ignored(self):
        handler_utils = HTTPDHandlerUtils({"REQUEST_METHOD": "GET"}, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(b""))
        self.assertEqual(events, dict())
        self.assertEqual(accept, "text/html")

    # ---------------------------------------------------------------------------

    def test_process_post_no_content_type(self):
        handler_utils = HTTPDHandlerUtils({}, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(b""))
        self.assertEqual(events, dict())

    # ---------------------------------------------------------------------------

    def test_process_post_urlencoded_form(self):
        body = b"name=Brigitte&city=Aix"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events, {"name": "Brigitte", "city": "Aix"})

    # ---------------------------------------------------------------------------

    def test_process_post_json_body(self):
        import json
        body = json.dumps({"a": 1, "b": "two"}).encode("utf-8")
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events, {"a": 1, "b": "two"})

    # ---------------------------------------------------------------------------

    def test_process_post_invalid_json_body_raises(self):
        body = b"{not valid json"
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        with self.assertRaises(ValueError):
            handler_utils.process_post(BytesIO(body))

    # ---------------------------------------------------------------------------

    def test_process_post_invalid_json_body_with_token_raises(self):
        body = b"{not valid json"
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body)),
                   "X-Auth-Token": "Bearer abc123"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        with self.assertRaises(ValueError):
            handler_utils.process_post(BytesIO(body))

    # ---------------------------------------------------------------------------

    def test_process_post_json_not_an_object_raises(self):
        for body in (b"5", b"null", b"[1, 2]", b'"text"'):
            with self.subTest(body=body):
                headers = {"Content-Type": "application/json",
                           "Content-Length": str(len(body))}
                handler_utils = HTTPDHandlerUtils(headers, "/page.html")
                with self.assertRaises(ValueError):
                    handler_utils.process_post(BytesIO(body))

    # ---------------------------------------------------------------------------

    def test_process_post_json_upload_file_member(self):
        body = b'{"upload_file": "x"}'
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events, {"upload_file": "x"})

    # ---------------------------------------------------------------------------

    def test_process_post_negative_content_length(self):
        body = b"a=1"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": "-1"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events, dict())

    # ---------------------------------------------------------------------------

    def test_process_post_invalid_content_length(self):
        body = b'{"a": 1}'
        headers = {"Content-Type": "application/json",
                   "Content-Length": "abc"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events, dict())

    # ---------------------------------------------------------------------------

    def test_process_post_auth_token_header(self):
        body = b"a=1"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": str(len(body)),
                   "X-Auth-Token": "Bearer abc123"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["token"], "abc123")

    # ---------------------------------------------------------------------------

    def test_process_post_accept_header_prefers_html(self):
        body = b"a=1"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": str(len(body)),
                   "Accept": "text/html,application/xhtml+xml"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(accept, "text/html")

    # ---------------------------------------------------------------------------

    def test_process_post_accept_header_json(self):
        body = b"{}"
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body)),
                   "Accept": "application/json"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(accept, "application/json")

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_text_file_upload(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        body = (
            "------WebKitFormBoundaryABC--\r\n"
            'Content-Disposition: form-data; name="file"; filename="hello.txt"\r\n'
            "Content-Type: text/plain\r\n"
            "\r\n"
            "Hello World\r\n"
            "------WebKitFormBoundaryABC--\r\n"
        ).encode("utf-8")
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "hello.txt")
        self.assertEqual(events["upload_file"]["mime_type"], "text/plain")
        self.assertEqual(events["upload_file"]["file_content"], "Hello World")

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_upload(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC--\r\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n'
            "Content-Type: application/octet-stream\r\n"
            "\r\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        footer_part = "\r\n------WebKitFormBoundaryABC--\r\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "img.bin")
        self.assertEqual(events["upload_file"]["mime_type"], "application/octet-stream")
        self.assertTrue(events["upload_file"]["file_content"].startswith(binary_payload))

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_upload_with_non_ascii_filename(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC--\r\n"
            'Content-Disposition: form-data; name="file"; filename="été.bin"\r\n'
            "Content-Type: application/octet-stream\r\n"
            "\r\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        footer_part = "\r\n------WebKitFormBoundaryABC--\r\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "été.bin")
        self.assertEqual(events["upload_file"]["mime_type"], "application/octet-stream")
        self.assertTrue(events["upload_file"]["file_content"].startswith(binary_payload))

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_without_content_type_raises(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC--\r\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n'
            "\r\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        footer_part = "\r\n------WebKitFormBoundaryABC--\r\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        with self.assertRaises(ValueError):
            handler_utils.process_post(BytesIO(body))

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_without_closing_boundary_raises(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC--\r\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n'
            "Content-Type: application/octet-stream\r\n"
            "\r\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        body = header_part + binary_payload
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        with self.assertRaises(ValueError):
            handler_utils.process_post(BytesIO(body))

    # ---------------------------------------------------------------------------

    def test_bakery_page_not_found(self):
        content, status = HTTPDHandlerUtils.bakery(dict(), "missing.html", {}, {})
        self.assertEqual(status.code, 404)
        self.assertIsInstance(content, bytes)

    # ---------------------------------------------------------------------------

    def test_bakery_returns_html_content(self):
        page = BaseResponseRecipe(name="index.html")
        pages = {"index.html": page}
        content, status = HTTPDHandlerUtils.bakery(pages, "index.html", {}, {})
        self.assertIsInstance(content, bytes)
        self.assertEqual(status.code, page.status.code)

    # ---------------------------------------------------------------------------

    def test_bakery_returns_data_content(self):
        page = BaseResponseRecipe(name="index.html")
        page._data = {"key": "value"}
        pages = {"index.html": page}
        content, status = HTTPDHandlerUtils.bakery(
            pages, "index.html", {}, {}, has_to_return_data=True)
        self.assertEqual(content, b'{"key": "value"}')
        self.assertEqual(page.get_data(), "{}")  # reset after baking

    # ---------------------------------------------------------------------------

    def test_bakery_status_as_plain_int(self):
        class PlainIntStatusRecipe(BaseResponseRecipe):
            def _process_events(self, events, **kwargs):
                self._status = 205
                return False

        page = PlainIntStatusRecipe(name="index.html")
        pages = {"index.html": page}
        content, status = HTTPDHandlerUtils.bakery(pages, "index.html", {}, {})
        self.assertIsInstance(status, HTTPDStatus)
        self.assertEqual(status.code, 205)

    # ---------------------------------------------------------------------------

    def test_bakery_keeps_the_status_and_the_data_of_the_recipe(self):
        class OnceRecipe(BaseResponseRecipe):
            def _process_events(self, events, **kwargs):
                if "set" in events:
                    self._status.code = 201
                    self._data["key"] = events["set"]
                return False

        pages = {"index.html": OnceRecipe(name="index.html")}
        HTTPDHandlerUtils.bakery(pages, "index.html", {}, {"set": "value"})
        # Nothing is set by this request: the answer has what was set before.
        content, status = HTTPDHandlerUtils.bakery(pages, "index.html", {}, {}, has_to_return_data=True)
        self.assertEqual(status.code, 201)
        self.assertEqual(content, b'{"key": "value"}')
        # The data are sent only once.
        content, status = HTTPDHandlerUtils.bakery(pages, "index.html", {}, {}, has_to_return_data=True)
        self.assertEqual(content, b"{}")

    # ---------------------------------------------------------------------------

    def test_bakery_request_does_not_restore_an_old_status_nor_old_data(self):
        class NestedRecipe(BaseResponseRecipe):
            def _process_events(self, events, **kwargs):
                if "set" in events:
                    self._status.code = 201
                    self._data = {"key": events["set"]}
                else:
                    # Another request is answered during this one.
                    args = (pages, "index.html", {}, {"set": "value"})
                    thread = threading.Thread(target=HTTPDHandlerUtils.bakery, args=args)
                    thread.start()
                    thread.join()
                return False

        page = NestedRecipe(name="index.html")
        pages = {"index.html": page}
        content, status = HTTPDHandlerUtils.bakery(pages, "index.html", {}, {})
        self.assertEqual(status.code, 200)
        self.assertEqual(page.status.code, 201)
        self.assertEqual(page.get_data(), '{"key": "value"}')

    # ---------------------------------------------------------------------------

    def test_bakery_status_is_not_changed_by_the_next_request(self):
        page = BaseResponseRecipe(name="index.html")
        content, status = HTTPDHandlerUtils.bakery({"index.html": page}, "index.html", {}, {})
        page.status.code = 404
        self.assertEqual(status.code, 200)

    # ---------------------------------------------------------------------------

    def test_bakery_invalid_status_type_raises(self):
        class InvalidStatusRecipe(BaseResponseRecipe):
            def _process_events(self, events, **kwargs):
                self._status = "not-a-status"
                return False

        page = InvalidStatusRecipe(name="index.html")
        pages = {"index.html": page}
        with self.assertRaises(TypeError):
            HTTPDHandlerUtils.bakery(pages, "index.html", {}, {})

    # ---------------------------------------------------------------------------

    def test_bakery_returns_html_by_default(self):
        page = BaseResponseRecipe(name="index.html")
        page._data = {"key": "value"}
        pages = {"index.html": page}
        content, status = HTTPDHandlerUtils.bakery(pages, "index.html", {}, {})
        self.assertTrue(content.startswith(b"<!DOCTYPE html>"))

    # ---------------------------------------------------------------------------

    def test_bakery_page_not_found_names_the_page(self):
        content, status = HTTPDHandlerUtils.bakery(dict(), "missing.html", {}, {})
        self.assertIn(b"Page not found: missing.html", content)

    # ---------------------------------------------------------------------------

    def test_bakery_page_not_found_escapes_the_page(self):
        content, status = HTTPDHandlerUtils.bakery(dict(), "<img src=x onerror=alert(1)>.html", {}, {})
        self.assertEqual(status.code, 404)
        self.assertIn(b"Page not found: &lt;img src=x onerror=alert(1)&gt;.html", content)
        self.assertNotIn(b"<img", content)

    # ---------------------------------------------------------------------------

    def test_bakery_gives_the_headers_to_the_page(self):
        class HeadersRecipe(BaseResponseRecipe):
            def _process_events(self, events, **kwargs):
                self.received_headers = kwargs["headers"]
                return False

        page = HeadersRecipe(name="index.html")
        pages = {"index.html": page}
        headers = {"Accept": "text/html"}
        HTTPDHandlerUtils.bakery(pages, "index.html", headers, {})
        self.assertEqual(page.received_headers, headers)

    # ---------------------------------------------------------------------------

    def test_constructor_with_a_default_page(self):
        handler_utils = HTTPDHandlerUtils({}, "/documents/", "home.html")
        self.assertEqual(handler_utils.get_path(), "/documents/home.html")
        self.assertEqual(handler_utils.get_page_name(), "home.html")

    # ---------------------------------------------------------------------------

    def test_filter_path_query_with_a_question_mark(self):
        filepath, page_name = HTTPDHandlerUtils.filter_path("/page.html?next=/a?b")
        self.assertEqual(filepath, "/page.html")
        self.assertEqual(page_name, "page.html")

    # ---------------------------------------------------------------------------

    def test_parse_query_string_field_without_value(self):
        self.assertEqual(HTTPDHandlerUtils.parse_query_string("a"), {"a": ""})
        self.assertEqual(
            HTTPDHandlerUtils.parse_query_string("a&b=&c=1"),
            {"a": "", "b": "", "c": "1"})

    # ---------------------------------------------------------------------------

    def test_signed_url_page_answer_gives_the_reason(self):
        content, status = HTTPDHandlerUtils.signed_url_page_answer()
        self.assertIn(b"This page URL is invalid or has expired.", content)

    # ---------------------------------------------------------------------------

    def test_static_content_not_found_names_the_file_only(self):
        handler_utils = HTTPDHandlerUtils({}, "/example.html")
        with self.assertLogs(level="ERROR"):
            content, status = handler_utils.static_content("/no/such/folder/example.html")
        self.assertEqual(status.code, 404)
        self.assertIn(b"File not found: example.html", content)
        self.assertNotIn(b"/no/such/folder", content)

    # ---------------------------------------------------------------------------

    def test_static_content_not_found_escapes_the_file(self):
        handler_utils = HTTPDHandlerUtils({}, "/example.html")
        with self.assertLogs(level="ERROR"):
            content, status = handler_utils.static_content("<img src=x onerror=alert(1)>.txt")
        self.assertEqual(status.code, 404)
        self.assertIn(b"File not found: &lt;img src=x onerror=alert(1)&gt;.txt", content)
        self.assertNotIn(b"<img", content)

    # ---------------------------------------------------------------------------

    @unittest.skipIf(sys.platform == "win32" or os.geteuid() == 0,
                     "Unix permissions are not available, or they don't apply to root.")
    def test_static_content_not_readable_by_its_owner(self):
        fd, path = tempfile.mkstemp(suffix=".bin")
        os.close(fd)
        self.addCleanup(os.remove, path)
        os.chmod(path, stat.S_IRGRP | stat.S_IROTH)

        handler_utils = HTTPDHandlerUtils({}, path)
        with self.assertLogs(level="ERROR"):
            content, status = handler_utils.static_content(path)
        self.assertEqual(status.code, 500)
        self.assertIsInstance(content, bytes)
        self.assertIn(b"Permission denied", content)
        self.assertIn(os.path.basename(path).encode("utf-8"), content)
        self.assertNotIn(os.path.dirname(path).encode("utf-8"), content)

    # ---------------------------------------------------------------------------

    def test_static_content_of_100_mib_is_streamed(self):
        fd, path = tempfile.mkstemp(suffix=".bin")
        os.close(fd)
        self.addCleanup(os.remove, path)
        with open(path, "wb") as fp:
            fp.truncate(100 * 1024 * 1024)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)

        handler_utils = HTTPDHandlerUtils({}, path)
        content, status = handler_utils.static_content(path)
        self.assertEqual(status.code, 200)
        self.assertIsInstance(content, types.GeneratorType)
        size = 0
        for chunk in content:
            size += len(chunk)
        self.assertEqual(size, 100 * 1024 * 1024)

    # ---------------------------------------------------------------------------

    def test_process_post_form_field_without_value(self):
        body = b"a&b=&c=1"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events, {"a": "", "b": "", "c": "1"})

    # ---------------------------------------------------------------------------

    def test_process_post_reads_content_length_bytes_only(self):
        body = b"a=1&b=2"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": "3"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events, {"a": "1"})

    # ---------------------------------------------------------------------------

    def test_process_post_wsgi_header_names(self):
        body = b"{}"
        headers = {"CONTENT_TYPE": "application/json",
                   "CONTENT_LENGTH": str(len(body)),
                   "HTTP_ACCEPT": "application/json",
                   "HTTP_X_AUTH_TOKEN": "Bearer abc123"}
        handler_utils = HTTPDHandlerUtils(headers, "/page.html")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(accept, "application/json")
        self.assertEqual(events, {"token": "abc123"})

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_text_file_that_looks_like_headers(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        body = (
            "------WebKitFormBoundaryABC\r\n"
            'Content-Disposition: form-data; name="file"; filename="hello.txt"\r\n'
            "Content-Type: text/plain\r\n"
            "\r\n"
            'filename="other.txt" Content-Type: text/x\r\n'
            "------WebKitFormBoundaryABC--\r\n"
        ).encode("utf-8")
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "hello.txt")
        self.assertEqual(events["upload_file"]["mime_type"], "text/plain")
        self.assertEqual(events["upload_file"]["file_content"], 'filename="other.txt" Content-Type: text/x')

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_text_file_with_lf_line_ends(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        body = (
            "------WebKitFormBoundaryABC\n"
            'Content-Disposition: form-data; name="file"; filename="hello.txt"\n'
            "Content-Type: text/plain\n"
            "\n"
            "Hello World\n"
            "------WebKitFormBoundaryABC--\n"
        ).encode("utf-8")
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "hello.txt")
        self.assertEqual(events["upload_file"]["mime_type"], "text/plain")
        self.assertEqual(events["upload_file"]["file_content"], "Hello World")

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_after_a_form_field(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC\r\n"
            'Content-Disposition: form-data; name="title"\r\n'
            "\r\n"
            "My title\r\n"
            "------WebKitFormBoundaryABC\r\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n'
            "Content-Type: application/octet-stream\r\n"
            "\r\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        footer_part = "\r\n------WebKitFormBoundaryABC--\r\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "img.bin")
        self.assertEqual(events["upload_file"]["mime_type"], "application/octet-stream")
        self.assertTrue(events["upload_file"]["file_content"].startswith(binary_payload))

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_with_lf_line_ends(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\n'
            "Content-Type: application/octet-stream\n"
            "\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        footer_part = "\n------WebKitFormBoundaryABC--\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "img.bin")
        self.assertEqual(events["upload_file"]["mime_type"], "application/octet-stream")
        self.assertTrue(events["upload_file"]["file_content"].startswith(binary_payload))

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_without_final_line_end(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC\r\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n'
            "Content-Type: application/octet-stream\r\n"
            "\r\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        footer_part = "\r\n------WebKitFormBoundaryABC--".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["filename"], "img.bin")
        self.assertTrue(events["upload_file"]["file_content"].startswith(binary_payload))

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_part_without_empty_line(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC\r\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n'
            "Content-Type: application/octet-stream\r\n"
        ).encode("utf-8")
        binary_payload = bytes([127, 128, 129])
        footer_part = "\r\n------WebKitFormBoundaryABC--\r\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["mime_type"], "application/octet-stream")
        self.assertTrue(events["upload_file"]["file_content"].startswith(bytes([128, 129])))

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_is_received_byte_for_byte(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC\r\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n'
            "Content-Type: application/octet-stream\r\n"
            "\r\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253]) + b"\r\n"
        footer_part = "\r\n------WebKitFormBoundaryABC--\r\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["file_content"], binary_payload)

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_binary_file_with_lf_is_received_byte_for_byte(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        header_part = (
            "------WebKitFormBoundaryABC\n"
            'Content-Disposition: form-data; name="file"; filename="img.bin"\n'
            "Content-Type: application/octet-stream\n"
            "\n"
        ).encode("utf-8")
        binary_payload = bytes([0, 1, 2, 255, 254, 253])
        footer_part = "\n------WebKitFormBoundaryABC--\n".encode("utf-8")
        body = header_part + binary_payload + footer_part
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["file_content"], binary_payload)

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_text_file_is_received_byte_for_byte(self):
        boundary = "----WebKitFormBoundaryABC"
        content_type = "multipart/form-data; boundary=" + boundary
        body = (
            "------WebKitFormBoundaryABC\r\n"
            'Content-Disposition: form-data; name="file"; filename="hello.txt"\r\n'
            "Content-Type: text/plain\r\n"
            "\r\n"
            "line 1\r\nline 2\r\n"
            "\r\n------WebKitFormBoundaryABC--\r\n"
        ).encode("utf-8")
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        self.assertEqual(events["upload_file"]["file_content"], "line 1\r\nline 2\r\n")

    # ---------------------------------------------------------------------------

    @staticmethod
    def form_data(parts: list, line_end: bytes = b"\r\n") -> bytes:
        """Return the body of a form, each part being given with its headers.

        :param parts: (list of tuple) The headers and the content of each part
        :param line_end: (bytes) The line break of the body
        :return: (bytes) The body, with its closing boundary

        """
        body = b""
        for headers, content in parts:
            body += b"------WebKitFormBoundaryABC" + line_end
            for header in headers:
                body += header.encode("utf-8") + line_end
            body += line_end + content + line_end
        return body + b"------WebKitFormBoundaryABC--" + line_end

    # ---------------------------------------------------------------------------

    @staticmethod
    def posted_events(body: bytes) -> dict:
        """Return the events of a form which is posted with the given body."""
        headers = {"Content-Type": "multipart/form-data; boundary=----WebKitFormBoundaryABC",
                   "Content-Length": str(len(body))}
        handler_utils = HTTPDHandlerUtils(headers, "/upload")
        events, accept = handler_utils.process_post(BytesIO(body))
        return events

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_fields_are_events(self):
        """The fields are given beside the file, wherever the file stands in the form."""
        task = (['Content-Disposition: form-data; name="task"'], b"send")
        title = (['Content-Disposition: form-data; name="title"'], "L'été".encode("utf-8"))
        contents = (
            (bytes([0, 1, 2, 255, 254, 253]) + b"\r\n", bytes([0, 1, 2, 255, 254, 253]) + b"\r\n"),
            (b"line 1\r\n\r\nline 2\r\n", "line 1\r\n\r\nline 2\r\n"),
            (b"", ""))
        for sent, expected in contents:
            file = (['Content-Disposition: form-data; name="file"; filename="a.bin"',
                     "Content-Type: application/octet-stream"], sent)
            for parts in ([task, title, file], [task, file, title], [file, task, title]):
                for line_end in (b"\r\n", b"\n"):
                    with self.subTest(sent=sent, position=parts.index(file), line_end=line_end):
                        events = self.posted_events(self.form_data(parts, line_end))
                        self.assertEqual(events, {
                            "task": "send",
                            "title": "L'été",
                            "upload_file": {"filename": "a.bin",
                                            "mime_type": "application/octet-stream",
                                            "file_content": expected}})

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_without_file(self):
        """A form without a file gives its fields, and no uploaded file."""
        events = self.posted_events(self.form_data([
            (['Content-Disposition: form-data; name="task"'], b"send"),
            (['Content-Disposition: form-data; name="empty"'], b"")]))
        self.assertEqual(events, {"task": "send", "empty": ""})

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_field_value_is_received_as_it_is(self):
        """The value of a field is never read as the headers of a part."""
        value = 'line 1\r\n\r\nfilename="other.txt"\r\nContent-Type: text/x\r\n\r\n{"name": "é"}\r\n'
        for content in (b"Hello World", bytes([0, 1, 2, 255, 254, 253])):
            with self.subTest(content=content):
                events = self.posted_events(self.form_data([
                    (['Content-Disposition: form-data; name="filename"'], value.encode("utf-8")),
                    (['Content-Disposition: form-data; name="file"; filename="a.bin"',
                      "Content-Type: application/octet-stream"], content)]))
                self.assertEqual(events["filename"], value)
                self.assertEqual(events["upload_file"]["filename"], "a.bin")
                self.assertEqual(events["upload_file"]["mime_type"], "application/octet-stream")

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_field_given_several_times(self):
        """The last value is kept, like the one of an url-encoded form."""
        events = self.posted_events(self.form_data([
            (['Content-Disposition: form-data; name="a"'], b"1"),
            (['Content-Disposition: form-data; name="a"'], b"2")]))
        self.assertEqual(events, {"a": "2"})

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_field_never_replaces_the_file(self):
        file = (['Content-Disposition: form-data; name="file"; filename="hello.txt"',
                 "Content-Type: text/plain"], b"Hello World")
        field = (['Content-Disposition: form-data; name="upload_file"'], b"x")
        for parts in ([file, field], [field, file]):
            with self.subTest(position=parts.index(file)):
                events = self.posted_events(self.form_data(parts))
                self.assertEqual(events["upload_file"]["file_content"], "Hello World")

    # ---------------------------------------------------------------------------

    def test_process_post_multipart_unreadable_fields_raise(self):
        field = (['Content-Disposition: form-data; name="a"'], b"1")
        not_utf8 = self.form_data([(['Content-Disposition: form-data; name="a"'], "é".encode("cp1252"))])
        not_closed = self.form_data([field, field])[:-len(b"------WebKitFormBoundaryABC--\r\n")]
        without_name = self.form_data([(["Content-Disposition: form-data"], b"1")])
        without_boundary = b"a=1"
        for body in (not_utf8, not_closed, without_name, without_boundary):
            with self.subTest(body=body):
                with self.assertRaises(ValueError):
                    self.posted_events(body)

    # ---------------------------------------------------------------------------

    def test_static_content_text_file_not_in_utf8(self):
        fd, path = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        self.addCleanup(os.remove, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        expected = "café\n".encode("latin-1")
        with open(path, "wb") as fp:
            fp.write(expected)

        handler_utils = HTTPDHandlerUtils({}, path)
        content, status = handler_utils.static_content(path)
        self.assertEqual(status.code, 200)
        self.assertEqual(content, expected)

    # ---------------------------------------------------------------------------

    def test_build_default_headers_browser_cache_without_varnish(self):
        headers = HTTPDHandlerUtils.build_default_headers("style.css", browser_cache=True, varnish=False)
        self.assertEqual(headers, [("Content-Type", "text/css"), ("Cache-Control", "private")])

    # ---------------------------------------------------------------------------

    def test_filter_path_question_mark_in_a_file_name(self):
        filepath, page_name = HTTPDHandlerUtils.filter_path("/what%3F.html?x=1")
        self.assertEqual(filepath, "/what?.html")
        self.assertEqual(page_name, "what?.html")
