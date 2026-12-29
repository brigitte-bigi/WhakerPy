"""
:filename: tests.httpd.test_hhandler.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the HTTPDHandler in package httpd.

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
import tempfile
import unittest
from io import BytesIO

from whakerpy.httpd import BaseHTTPDServer
from whakerpy.httpd import BaseResponseRecipe
from whakerpy.httpd.handler import HTTPDHandler
from whakerpy.httpd.hstatus import HTTPDStatus

# ---------------------------------------------------------------------------


def make_handler(server, command: str, path: str, headers: dict = None, body: bytes = b""):
    """Instantiate an HTTPDHandler without going through a real socket.

    BaseHTTPRequestHandler.__init__ parses a request straight off a socket,
    which does not exist in a unit test. Bypassing __init__ and setting the
    attributes it would normally have set is the standard way to unit test
    a http.server handler.

    """
    handler = HTTPDHandler.__new__(HTTPDHandler)
    handler.server = server
    handler.client_address = ("127.0.0.1", 0)
    handler.command = command
    handler.path = path
    handler.request_version = "HTTP/1.1"
    handler.headers = headers if headers is not None else {}
    handler.rfile = BytesIO(body)
    handler.wfile = BytesIO()
    handler.close_connection = True
    return handler

# ---------------------------------------------------------------------------


class FakeBakeryServer:
    """A minimal WhakerPy-like server exposing page_bakery()."""

    def __init__(self, content: bytes = b"<html>baked</html>", status: int = 200):
        self.content = content
        self.status = status
        self.received = None

    def page_bakery(self, page_name, headers, events, has_to_return_data):
        self.received = (page_name, events, has_to_return_data)
        return self.content, HTTPDStatus(self.status)

# ---------------------------------------------------------------------------


class TestHTTPDHandler(unittest.TestCase):

    def test_do_head(self):
        handler = make_handler(object(), "HEAD", "/tests/httpd/test_hhandler.py")
        handler.do_HEAD()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------

    def test_get_default_page_from_server(self):
        class ServerWithDefault:
            def default(self):
                return "home.html"

        handler = make_handler(ServerWithDefault(), "GET", "/")
        self.assertEqual(handler.get_default_page(), "home.html")

    # -----------------------------------------------------------------------

    def test_get_default_page_fallback(self):
        handler = make_handler(object(), "GET", "/")
        self.assertEqual(handler.get_default_page("index.html"), "index.html")

    # -----------------------------------------------------------------------

    def test_do_get_static_file(self):
        handler = make_handler(object(), "GET", "/tests/httpd/test_hhandler.py")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 200 OK"))
        self.assertIn(b"Content-Type: text/x-python", response)

    # -----------------------------------------------------------------------

    def test_do_get_static_file_missing(self):
        handler = make_handler(object(), "GET", "/tests/httpd/no_such_file.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 404 Not Found"))

    # -----------------------------------------------------------------------

    def test_do_get_static_file_missing_escapes_the_file(self):
        handler = make_handler(object(), "GET", "/%3Cimg%20src=x%20onerror=alert(1)%3E.txt")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 404 Not Found"))
        self.assertIn(b"&lt;img src=x onerror=alert(1)&gt;.txt", response)
        self.assertNotIn(b"<img", response)

    # -----------------------------------------------------------------------

    def test_do_get_static_file_missing_is_an_html_page(self):
        handler = make_handler(object(), "GET", "/tests/httpd/no_such_file.txt")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 404 Not Found"))
        self.assertIn(b"Content-Type: text/html\r\n", response)

    # -----------------------------------------------------------------------

    def test_do_get_dynamic_page_via_bakery(self):
        server = FakeBakeryServer(content=b"<html>dynamic</html>", status=200)
        handler = make_handler(server, "GET", "/somepage.html")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 200 OK"))
        self.assertTrue(response.endswith(b"<html>dynamic</html>"))
        self.assertEqual(server.received[0], "somepage.html")

    # -----------------------------------------------------------------------

    def test_do_get_query_string_parsed_as_events(self):
        server = FakeBakeryServer()
        handler = make_handler(server, "GET", "/somepage.html?name=Brigitte")
        handler.do_GET()
        self.assertEqual(server.received[1], {"name": "Brigitte"})

    # -----------------------------------------------------------------------

    def test_do_get_unhandled_events_status_205_becomes_200(self):
        server = FakeBakeryServer(status=205)
        handler = make_handler(server, "GET", "/somepage.html?unknown=1")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------

    def test_do_get_rejected_by_policy(self):
        class PolicyServer:
            def policy_check(self, path, query_string, headers, client_address):
                return False, b"blocked", HTTPDStatus(418), "text/html"

        handler = make_handler(PolicyServer(), "GET", "/admin.html")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 418 I'm a Teapot"))
        self.assertTrue(response.endswith(b"blocked"))

    # -----------------------------------------------------------------------

    def test_do_get_allowed_by_policy(self):
        class PolicyServer(FakeBakeryServer):
            def policy_check(self, path, query_string, headers, client_address):
                return True, None, None, None

        server = PolicyServer()
        handler = make_handler(server, "GET", "/somepage.html")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------

    def test_do_get_shutdown_on_status_410(self):
        class GoneServer(FakeBakeryServer):
            def __init__(self):
                super().__init__(content=b"bye", status=410)
                self.shutdown_called = False

            def shutdown(self):
                self.shutdown_called = True

        server = GoneServer()
        handler = make_handler(server, "GET", "/bye.html")
        handler.do_GET()
        self.assertTrue(server.shutdown_called)

    # -----------------------------------------------------------------------

    def test_do_post_dynamic_page_via_bakery(self):
        server = FakeBakeryServer(content=b"<html>posted</html>", status=200)
        body = b"a=1&b=2"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": str(len(body))}
        handler = make_handler(server, "POST", "/form.html", headers=headers, body=body)
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 200 OK"))
        self.assertTrue(response.endswith(b"<html>posted</html>"))
        page_name, events, has_to_return_data = server.received
        self.assertEqual(page_name, "form.html")
        self.assertEqual(events, {"a": "1", "b": "2"})
        self.assertFalse(has_to_return_data)

    # -----------------------------------------------------------------------

    def test_method_given_to_policy(self):
        class PolicyServer(FakeBakeryServer):
            def __init__(self):
                super().__init__()
                self.method = None

            def policy_check(self, path, query_string, headers, client_address, method="GET"):
                self.method = method
                return True, None, None, None

        server = PolicyServer()
        handler = make_handler(server, "POST", "/form.html")
        handler.do_POST()
        self.assertEqual("POST", server.method)
        handler = make_handler(server, "GET", "/form.html")
        handler.do_GET()
        self.assertEqual("GET", server.method)

    # -----------------------------------------------------------------------

    def test_do_post_rejected_by_policy(self):
        class PolicyServer:
            def policy_check(self, path, query_string, headers, client_address, method):
                return False, b"blocked", HTTPDStatus(418), "text/html"

        handler = make_handler(PolicyServer(), "POST", "/admin.html")
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 418 I'm a Teapot"))

    # -----------------------------------------------------------------------

    def test_do_post_unreadable_body_is_a_bad_request(self):
        server = FakeBakeryServer()
        filename = "été.bin".encode("cp1252")
        body = b"".join([
            b"------WebKitFormBoundaryABC--\r\n",
            b'Content-Disposition: form-data; name="file"; filename="' + filename + b'"\r\n',
            b"Content-Type: application/octet-stream\r\n",
            b"\r\n",
            bytes([0, 1, 2, 255, 254, 253]),
            b"\r\n------WebKitFormBoundaryABC--\r\n"])
        headers = {"Content-Type": "multipart/form-data; boundary=----WebKitFormBoundaryABC",
                   "Content-Length": str(len(body))}
        handler = make_handler(server, "POST", "/upload.html", headers=headers, body=body)
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
        self.assertIn(b"The body of the POST request can't be read.", response)
        self.assertIsNone(server.received)

    # -----------------------------------------------------------------------

    def test_do_post_invalid_json_is_a_bad_request(self):
        server = FakeBakeryServer()
        body = b"{not valid json"
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body))}
        handler = make_handler(server, "POST", "/form.html", headers=headers, body=body)
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
        self.assertIn(b"The body of the POST request can't be read.", response)
        self.assertIsNone(server.received)

    # -----------------------------------------------------------------------

    def test_do_post_invalid_json_with_token_is_a_bad_request(self):
        server = FakeBakeryServer()
        body = b"{not valid json"
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body)),
                   "X-Auth-Token": "Bearer abc123"}
        handler = make_handler(server, "POST", "/form.html", headers=headers, body=body)
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
        self.assertIsNone(server.received)

    # -----------------------------------------------------------------------

    def test_do_post_json_not_an_object_is_a_bad_request(self):
        for body in (b"5", b"null", b"[1, 2]"):
            with self.subTest(body=body):
                server = FakeBakeryServer()
                headers = {"Content-Type": "application/json",
                           "Content-Length": str(len(body))}
                handler = make_handler(server, "POST", "/form.html", headers=headers, body=body)
                handler.do_POST()
                response = handler.wfile.getvalue()
                self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
                self.assertIsNone(server.received)

    # -----------------------------------------------------------------------

    def test_do_post_json_upload_file_member_is_given_to_the_page(self):
        server = FakeBakeryServer()
        body = b'{"upload_file": "x"}'
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body))}
        handler = make_handler(server, "POST", "/form.html", headers=headers, body=body)
        handler.do_POST()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))
        self.assertEqual(server.received[1], {"upload_file": "x"})

    # -----------------------------------------------------------------------

    def test_do_post_multipart_fields_and_file_are_given_to_the_page(self):
        server = FakeBakeryServer()
        body = b"".join([
            b"------WebKitFormBoundaryABC\r\n",
            b'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n',
            b"Content-Type: application/octet-stream\r\n",
            b"\r\n",
            bytes([0, 1, 2, 255, 254, 253]),
            b"\r\n------WebKitFormBoundaryABC\r\n",
            b'Content-Disposition: form-data; name="task"\r\n',
            b"\r\n",
            b"send",
            b"\r\n------WebKitFormBoundaryABC--\r\n"])
        headers = {"Content-Type": "multipart/form-data; boundary=----WebKitFormBoundaryABC",
                   "Content-Length": str(len(body))}
        handler = make_handler(server, "POST", "/upload.html", headers=headers, body=body)
        handler.do_POST()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))
        self.assertEqual(server.received[1], {
            "task": "send",
            "upload_file": {"filename": "img.bin",
                            "mime_type": "application/octet-stream",
                            "file_content": bytes([0, 1, 2, 255, 254, 253])}})

    # -----------------------------------------------------------------------

    def test_do_post_binary_multipart_without_content_type_is_a_bad_request(self):
        server = FakeBakeryServer()
        body = b"".join([
            b"------WebKitFormBoundaryABC--\r\n",
            b'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n',
            b"\r\n",
            bytes([0, 1, 2, 255, 254, 253]),
            b"\r\n------WebKitFormBoundaryABC--\r\n"])
        headers = {"Content-Type": "multipart/form-data; boundary=----WebKitFormBoundaryABC",
                   "Content-Length": str(len(body))}
        handler = make_handler(server, "POST", "/upload.html", headers=headers, body=body)
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
        self.assertIsNone(server.received)

    # -----------------------------------------------------------------------

    def test_do_post_binary_multipart_without_closing_boundary_is_a_bad_request(self):
        server = FakeBakeryServer()
        body = b"".join([
            b"------WebKitFormBoundaryABC--\r\n",
            b'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n',
            b"Content-Type: application/octet-stream\r\n",
            b"\r\n",
            bytes([0, 1, 2, 255, 254, 253])])
        headers = {"Content-Type": "multipart/form-data; boundary=----WebKitFormBoundaryABC",
                   "Content-Length": str(len(body))}
        handler = make_handler(server, "POST", "/upload.html", headers=headers, body=body)
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
        self.assertIsNone(server.received)

    # -----------------------------------------------------------------------

    def test_do_post_negative_content_length_body_is_not_read(self):
        server = FakeBakeryServer()
        body = b"a=1"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Content-Length": "-1"}
        handler = make_handler(server, "POST", "/form.html", headers=headers, body=body)
        handler.do_POST()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))
        self.assertEqual(server.received[1], dict())

    # -----------------------------------------------------------------------

    def test_do_get_no_bakery_server_serves_static_content(self):
        handler = make_handler(object(), "GET", "/tests/httpd/test_hhandler.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------

    def test_log_request_is_silent(self):
        handler = make_handler(object(), "GET", "/index.html")
        # Must not raise and must not print anything to stdout/stderr.
        handler.log_request()

    # -----------------------------------------------------------------------

    def test_do_get_generator_content(self):
        def chunks():
            yield b"<html>"
            yield b"chunked</html>"

        server = FakeBakeryServer(content=chunks())
        handler = make_handler(server, "GET", "/somepage.html")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().endswith(b"<html>chunked</html>"))

    # -----------------------------------------------------------------------

    def test_do_get_static_file_allowed_by_policy(self):
        class PolicyServer:
            def __init__(self):
                self.checked = None

            def policy_check_file(self, filepath):
                self.checked = filepath
                return True, None, None, None

        server = PolicyServer()
        handler = make_handler(server, "GET", "/tests/httpd/test_hhandler.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))
        self.assertEqual(server.checked, "tests/httpd/test_hhandler.py")

    # -----------------------------------------------------------------------

    def test_do_get_static_file_refused_by_policy(self):
        class PolicyServer:
            def policy_check_file(self, filepath):
                return False, b"", HTTPDStatus(403), None

        handler = make_handler(PolicyServer(), "GET", "/tests/httpd/test_hhandler.py")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 403 Forbidden"))
        self.assertNotIn(b"Content-Type", response)

    # -----------------------------------------------------------------------

    def test_do_get_missing_page_without_bakery_server(self):
        handler = make_handler(object(), "GET", "/no_such_page.html")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 404 Not Found"))

    # -----------------------------------------------------------------------

    def test_do_post_query_string_given_to_policy(self):
        class PolicyServer(FakeBakeryServer):
            def __init__(self):
                super().__init__()
                self.query_string = None

            def policy_check(self, path, query_string, headers, client_address, method):
                self.query_string = query_string
                return True, None, None, None

        server = PolicyServer()
        handler = make_handler(server, "POST", "/form.html?ts=1&sig=abc")
        handler.do_POST()
        self.assertEqual(server.query_string, "ts=1&sig=abc")
        self.assertEqual(server.received[0], "form.html")

    # -----------------------------------------------------------------------

    def test_do_get_query_string_with_a_question_mark(self):
        server = FakeBakeryServer()
        handler = make_handler(server, "GET", "/somepage.html?next=/a?b")
        handler.do_GET()
        self.assertEqual(server.received[1], {"next": "/a?b"})

    # -----------------------------------------------------------------------

    def test_do_get_root_is_the_default_page_of_the_server(self):
        class ServerWithDefault(FakeBakeryServer):
            def default(self):
                return "home.html"

        server = ServerWithDefault()
        handler = make_handler(server, "GET", "/")
        handler.do_GET()
        self.assertEqual(server.received[0], "home.html")

    # -----------------------------------------------------------------------

    def test_do_get_headers_given_to_policy_and_bakery(self):
        class RecordingServer(FakeBakeryServer):
            def __init__(self):
                super().__init__()
                self.policy_headers = None
                self.bakery_headers = None

            def policy_check(self, path, query_string, headers, client_address):
                self.policy_headers = headers
                return True, None, None, None

            def page_bakery(self, page_name, headers, events, has_to_return_data):
                self.bakery_headers = headers
                return super().page_bakery(page_name, headers, events, has_to_return_data)

        server = RecordingServer()
        handler = make_handler(server, "GET", "/somepage.html", headers={"Accept": "text/html"})
        handler.do_GET()
        self.assertEqual(server.policy_headers, {"Accept": "text/html"})
        self.assertEqual(server.bakery_headers, {"Accept": "text/html"})

    # -----------------------------------------------------------------------

    def test_do_get_static_html_file_is_served_before_the_bakery(self):
        fd, path = tempfile.mkstemp(suffix=".html", dir=os.path.join("tests", "httpd"))
        with os.fdopen(fd, "wb") as fp:
            fp.write(b"<p>static</p>")
        self.addCleanup(os.remove, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)

        server = FakeBakeryServer()
        handler = make_handler(server, "GET", "/tests/httpd/" + os.path.basename(path))
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 200 OK"))
        self.assertTrue(response.endswith(b"<p>static</p>"))
        self.assertIsNone(server.received)

    # -----------------------------------------------------------------------

    def test_do_get_rejected_by_policy_has_the_mime_type_of_the_policy(self):
        class PolicyServer:
            def policy_check(self, path, query_string, headers, client_address):
                return False, b"blocked", HTTPDStatus(418), "text/plain"

        handler = make_handler(PolicyServer(), "GET", "/admin.html")
        handler.do_GET()
        self.assertIn(b"Content-Type: text/plain\r\n", handler.wfile.getvalue())

    # -----------------------------------------------------------------------

    def test_do_post_query_string_with_a_question_mark_given_to_policy(self):
        class PolicyServer(FakeBakeryServer):
            def __init__(self):
                super().__init__()
                self.query_string = None

            def policy_check(self, path, query_string, headers, client_address, method):
                self.query_string = query_string
                return True, None, None, None

        server = PolicyServer()
        handler = make_handler(server, "POST", "/form.html?next=/a?b")
        handler.do_POST()
        self.assertEqual(server.query_string, "next=/a?b")

    # -----------------------------------------------------------------------

    def test_do_post_root_is_the_default_page_of_the_server(self):
        class ServerWithDefault(FakeBakeryServer):
            def default(self):
                return "home.html"

        server = ServerWithDefault()
        handler = make_handler(server, "POST", "/")
        handler.do_POST()
        self.assertEqual(server.received[0], "home.html")

    # -----------------------------------------------------------------------

    def test_do_post_headers_given_to_policy(self):
        class PolicyServer(FakeBakeryServer):
            def __init__(self):
                super().__init__()
                self.policy_headers = None

            def policy_check(self, path, query_string, headers, client_address, method):
                self.policy_headers = headers
                return True, None, None, None

        server = PolicyServer()
        handler = make_handler(server, "POST", "/form.html", headers={"Accept": "text/html"})
        handler.do_POST()
        self.assertEqual(server.policy_headers, {"Accept": "text/html"})

    # -----------------------------------------------------------------------

    def test_do_post_rejected_by_policy_has_the_mime_type_of_the_policy(self):
        class PolicyServer:
            def policy_check(self, path, query_string, headers, client_address, method):
                return False, b"blocked", HTTPDStatus(418), "text/plain"

        handler = make_handler(PolicyServer(), "POST", "/admin.html")
        handler.do_POST()
        self.assertIn(b"Content-Type: text/plain\r\n", handler.wfile.getvalue())

    # -----------------------------------------------------------------------

    def test_do_post_dynamic_page_is_an_html_page(self):
        server = FakeBakeryServer()
        handler = make_handler(server, "POST", "/form.html")
        handler.do_POST()
        self.assertIn(b"Content-Type: text/html\r\n", handler.wfile.getvalue())

    # -----------------------------------------------------------------------

    def test_do_post_accept_json_asks_the_bakery_for_data(self):
        server = FakeBakeryServer(content=b'{"a": 1}')
        body = b"{}"
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body)),
                   "Accept": "application/json"}
        handler = make_handler(server, "POST", "/form.html", headers=headers, body=body)
        handler.do_POST()
        self.assertIs(server.received[2], True)

    # -----------------------------------------------------------------------

    def test_do_post_static_file_without_bakery_server(self):
        handler = make_handler(object(), "POST", "/tests/httpd/test_hhandler.py")
        handler.do_POST()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------


class SiteServer(BaseHTTPDServer):
    """A server with one page, created by the bakery system."""

    def _create_pages(self, **kwargs):
        self._pages["index.html"] = BaseResponseRecipe(name="index.html")

# ---------------------------------------------------------------------------


class TestHTTPDHandlerWithServer(unittest.TestCase):

    def setUp(self):
        self.server = SiteServer(("localhost", 0), HTTPDHandler)
        self.server.configure(staticspath=["tests"])

    def tearDown(self):
        self.server.server_close()

    # -----------------------------------------------------------------------

    def test_do_get_dynamic_page(self):
        handler = make_handler(self.server, "GET", "/index.html")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------

    def test_do_head_dynamic_page(self):
        handler = make_handler(self.server, "HEAD", "/index.html")
        handler.do_HEAD()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 200 OK"))
        self.assertIn(b"Content-Type: text/html\r\n", response)
        self.assertTrue(response.endswith(b"\r\n\r\n"))

    # -----------------------------------------------------------------------

    def test_do_get_missing_page_escapes_the_page(self):
        handler = make_handler(self.server, "GET", "/%3Cimg%20src=x%20onerror=alert(1)%3E.html")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 404 Not Found"))
        self.assertIn(b"Page not found: &lt;img src=x onerror=alert(1)&gt;.html", response)
        self.assertNotIn(b"<img", response)

    # -----------------------------------------------------------------------

    def test_do_head_missing_page(self):
        handler = make_handler(self.server, "HEAD", "/no_such_page.html")
        handler.do_HEAD()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 404 Not Found"))
        self.assertIn(b"Content-Type: text/html\r\n", response)
        self.assertTrue(response.endswith(b"\r\n\r\n"))

    # -----------------------------------------------------------------------

    def test_do_head_static_file(self):
        handler = make_handler(self.server, "HEAD", "/tests/httpd/test_hhandler.py")
        handler.do_HEAD()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 200 OK"))
        self.assertIn(b"Content-Type: text/x-python\r\n", response)
        self.assertTrue(response.endswith(b"\r\n\r\n"))

    # -----------------------------------------------------------------------

    def test_do_head_missing_static_file(self):
        handler = make_handler(self.server, "HEAD", "/tests/httpd/no_such_file.txt")
        handler.do_HEAD()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 404 Not Found"))
        self.assertIn(b"Content-Type: text/html\r\n", response)
        self.assertTrue(response.endswith(b"\r\n\r\n"))

    # -----------------------------------------------------------------------

    def test_do_get_static_file_in_declared_folder(self):
        handler = make_handler(self.server, "GET", "/tests/httpd/test_hhandler.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------

    def test_do_get_static_file_out_of_declared_folders(self):
        handler = make_handler(self.server, "GET", "/whakerpy/httpd/handler.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 403 Forbidden"))

    # -----------------------------------------------------------------------

    def test_do_get_path_with_null_character_is_a_bad_request(self):
        for path in ("/%00", "/index%00.html", "/tests/httpd/test_hhandler.py%00"):
            with self.subTest(path=path):
                handler = make_handler(self.server, "GET", path)
                handler.do_GET()
                response = handler.wfile.getvalue()
                self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
                self.assertIn(b"The path of the request contains a null character.", response)

    # -----------------------------------------------------------------------

    def test_do_post_path_with_null_character_is_a_bad_request(self):
        handler = make_handler(self.server, "POST", "/index%00.html")
        handler.do_POST()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 400 Bad Request"))
        self.assertIn(b"The path of the request contains a null character.", response)

    # -----------------------------------------------------------------------


class TestHTTPDHandlerWithDefaultPath(unittest.TestCase):

    def setUp(self):
        self.server = SiteServer(("localhost", 0), HTTPDHandler)
        self.server.configure(default_path="tests", staticspath=["tests"])

    def tearDown(self):
        self.server.server_close()

    # -----------------------------------------------------------------------

    def test_do_get_static_file_out_of_the_declared_folder_of_the_root(self):
        # The declared folder is "tests/tests", in the root of the web site,
        # and not the "tests" folder of the current directory.
        handler = make_handler(self.server, "GET", "/tests/httpd/test_hhandler.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 403 Forbidden"))

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
