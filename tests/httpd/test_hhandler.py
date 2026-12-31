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
from whakerpy.httpd import HTTPDAnswer
from whakerpy.httpd.handler import HTTPDHandler
from whakerpy.httpd.hstatus import HTTPDStatus
from whakerpy.httpd.treeerror import HTMLTreeError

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

    def page_bakery(self, request):
        self.received = (request.get_path().get_page_name(), request.get_events(), request.is_data_expected())
        return HTTPDAnswer(self.status, self.content, "text/html")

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
                return HTTPDAnswer(418, b"blocked", "text/html")

        handler = make_handler(PolicyServer(), "GET", "/admin.html")
        handler.do_GET()
        response = handler.wfile.getvalue()
        self.assertTrue(response.startswith(b"HTTP/1.0 418 I'm a Teapot"))
        self.assertTrue(response.endswith(b"blocked"))

    # -----------------------------------------------------------------------

    def test_do_get_allowed_by_policy(self):
        class PolicyServer(FakeBakeryServer):
            def policy_check(self, path, query_string, headers, client_address):
                return None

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
                return None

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
                return HTTPDAnswer(418, b"blocked", "text/html")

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
                return None

        server = PolicyServer()
        handler = make_handler(server, "GET", "/tests/httpd/test_hhandler.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))
        self.assertEqual(server.checked, "tests/httpd/test_hhandler.py")

    # -----------------------------------------------------------------------

    def test_do_get_static_file_refused_by_policy(self):
        class PolicyServer:
            def policy_check_file(self, filepath):
                return HTTPDAnswer(403, b"", None)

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
                return None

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
                return None

            def page_bakery(self, request):
                self.bakery_headers = request.get_headers().get_all()
                return super().page_bakery(request)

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
                return HTTPDAnswer(418, b"blocked", "text/plain")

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
                return None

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
                return None

        server = PolicyServer()
        handler = make_handler(server, "POST", "/form.html", headers={"Accept": "text/html"})
        handler.do_POST()
        self.assertEqual(server.policy_headers, {"Accept": "text/html"})

    # -----------------------------------------------------------------------

    def test_do_post_rejected_by_policy_has_the_mime_type_of_the_policy(self):
        class PolicyServer:
            def policy_check(self, path, query_string, headers, client_address, method):
                return HTTPDAnswer(418, b"blocked", "text/plain")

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
        # The type is the one of the file, like in the answer to a GET.
        self.assertIn(b"Content-Type: text/x-python\r\n", handler.wfile.getvalue())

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


class _AnswerRecipe(BaseResponseRecipe):
    """A page whose status and data are the ones given by the events."""

    def _process_events(self, events, **kwargs) -> bool:
        self._status.code = int(events.get("status", 200))
        self._data = events
        return False

# ---------------------------------------------------------------------------


class AnswerServer(BaseHTTPDServer):
    """A server with two pages, whose names have different extensions."""

    def _create_pages(self, **kwargs):
        self._pages["index.html"] = _AnswerRecipe(name="index.html")
        self._pages["data.json"] = _AnswerRecipe(name="data.json")

# ---------------------------------------------------------------------------


class TestHTTPDHandlerAnswers(unittest.TestCase):
    """The whole answer of each request: its status, its headers and its content."""

    FORM = "application/x-www-form-urlencoded"
    # The headers of an answer which is never kept in a cache.
    NEVER_KEPT = {"Cache-Control": "no-cache,no-store,must-revalidate,max-age=0", "Pragma": "no-cache", "Expires": "0"}
    HTML = {"Content-Type": "text/html"}
    PAGE = dict(HTML, **NEVER_KEPT)
    JSON = dict({"Content-Type": "application/json"}, **NEVER_KEPT)

    def setUp(self):
        self.server = AnswerServer(("localhost", 0), HTTPDHandler)
        self.server.configure(staticspath=["tests"])

    def tearDown(self):
        self.server.server_close()

    # -----------------------------------------------------------------------

    def answer(self, method: str, path: str, content_type: str = None, body: bytes = b"", accept: str = None) -> tuple:
        """Return the status, the headers and the content of the answer of a request."""
        headers = {"Content-Length": str(len(body))}
        if content_type is not None:
            headers["Content-Type"] = content_type
        if accept is not None:
            headers["Accept"] = accept
        handler = make_handler(self.server, method, path, headers=headers, body=body)
        getattr(handler, "do_" + method)()

        head, _, content = handler.wfile.getvalue().partition(b"\r\n\r\n")
        lines = head.decode("latin-1").split("\r\n")
        sent = dict(line.split(": ", 1) for line in lines[1:])
        del sent["Server"]
        del sent["Date"]
        return int(lines[0].split(" ")[1]), sent, content

    # -----------------------------------------------------------------------

    @staticmethod
    def error(status: int, message: str, headers: dict) -> tuple:
        """Return the expected answer of an error page."""
        return status, headers, HTMLTreeError(HTTPDStatus(status), message).serialize().encode("utf-8")

    # -----------------------------------------------------------------------

    def test_answers_of_a_get(self):
        page = BaseResponseRecipe(name="index.html").bake({}).encode("utf-8")
        with open(os.path.join("tests", "httpd", "test_hhandler.py"), "rb") as fp:
            source = fp.read()
        for path, expected in (
                ("/index.html", (200, self.PAGE, page)),
                ("/", (200, self.PAGE, page)),
                ("/index.html?a=1&status=201", (201, self.PAGE, page)),
                ("/index.html?status=205", (200, self.PAGE, page)),
                # The type of a page is the one of its name.
                ("/data.json", (200, self.JSON, page)),
                ("/tests/httpd/test_hhandler.py?a=1", (200, {"Content-Type": "text/x-python"}, source)),
                ("/whakerpy/httpd/handler.py", (403, dict(), b"")),
                ("/tests/httpd", self.error(403, "Folder access is not granted: httpd", self.HTML)),
                # A page is in the root of the web site, never in one of its folders.
                ("/tests/httpd/", self.error(404, "Page not found: index.html", self.PAGE)),
                ("/tests/httpd/index.html", self.error(404, "Page not found: index.html", self.PAGE)),
                ("/tests/it's.txt", self.error(404, "Page not found: it&#x27;s.txt", self.PAGE)),
                ("/it's.html", self.error(404, "Page not found: it&#x27;s.html", self.PAGE)),
                ("/%3Cb%3E.html", self.error(404, "Page not found: &lt;b&gt;.html", self.PAGE)),
                ("/a%00.html", self.error(400, "The path of the request contains a null character.", self.HTML))):
            with self.subTest(path=path):
                self.assertEqual(expected, self.answer("GET", path))
                # A HEAD has the headers of the GET, and the length of its content.
                headers = dict(expected[1], **{"Content-Length": str(len(expected[2]))})
                self.assertEqual((expected[0], headers, b""), self.answer("HEAD", path))

    # -----------------------------------------------------------------------

    def test_answers_of_a_post(self):
        page = BaseResponseRecipe(name="index.html").bake({}).encode("utf-8")
        with open(os.path.join("tests", "httpd", "test_hhandler.py"), "rb") as fp:
            source = fp.read()
        unreadable = self.error(400, "The body of the POST request can't be read.", self.PAGE)
        missing = self.error(404, "Page not found: missing.html", self.PAGE)
        for path, args, expected in (
                ("/index.html", (self.FORM, b"a=1"), (200, self.PAGE, page)),
                ("/", (None, b""), (200, self.PAGE, page)),
                ("/data.json", (self.FORM, b"a=1"), (200, self.JSON, page)),
                ("/index.html", (self.FORM, b"status=205"), (205, self.PAGE, page)),
                ("/index.html?b=2", (self.FORM, b"a=1", "application/json"), (200, self.JSON, b'{"a": "1"}')),
                ("/index.html", (self.FORM, b"a=1", "image/png"), (200, self.JSON, b'{"a": "1"}')),
                ("/index.html", (self.FORM, b"a=1", "application/json,text/html"), (200, self.PAGE, page)),
                ("/index.html", ("application/json", b"{"), unreadable),
                # The page is searched before the body is read.
                ("/missing.html", ("application/json", b"{"), missing),
                ("/missing.html", ("application/json", b"{}"), missing),
                ("/missing.html", (None, b"", "application/json"), missing),
                ("/tests/httpd/index.html", (self.FORM, b"a=1"),
                 self.error(404, "Page not found: index.html", self.PAGE)),
                # A static file is served, whatever the method.
                ("/tests/httpd/test_hhandler.py", (None, b""), (200, {"Content-Type": "text/x-python"}, source)),
                ("/a%00.html", (None, b""),
                 self.error(400, "The path of the request contains a null character.", self.HTML))):
            with self.subTest(path=path, args=args):
                self.assertEqual(expected, self.answer("POST", path, *args))

    # -----------------------------------------------------------------------

    def test_body_is_always_received(self):
        headers = {"Content-Type": self.FORM, "Content-Length": "3"}
        for path in ("/index.html", "/missing.html", "/tests/httpd/test_hhandler.py", "/whakerpy/httpd/handler.py"):
            with self.subTest(path=path):
                handler = make_handler(self.server, "POST", path, headers=headers, body=b"a=1")
                handler.do_POST()
                self.assertEqual(3, handler.rfile.tell())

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

    def test_do_get_static_file_of_the_root(self):
        self.server.configure(default_path="tests", staticspath=["httpd"])
        handler = make_handler(self.server, "GET", "/httpd/test_hhandler.py")
        handler.do_GET()
        self.assertTrue(handler.wfile.getvalue().startswith(b"HTTP/1.0 200 OK"))

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
