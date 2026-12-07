"""
:filename: tests.webapp.test_webwsgi.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the WSGIApplication in package webapp.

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

import json
import os
import shutil
import tempfile
import types
import unittest
from io import BytesIO

from whakerpy.webapp.webwsgi import WSGIApplication
from whakerpy.webapp.webconfig import WebSiteData
from whakerpy.httpd.hresponse import BaseResponseRecipe

# ---------------------------------------------------------------------------


class FakeRecipe(BaseResponseRecipe):
    """A minimal recipe whose baked status can be forced.

    It exercises the GET handling of the WSGI application without relying on
    a real page: the events it receives are recorded and the status returned
    when baking is the one requested at construction time.

    """

    def __init__(self, name="somepage.html", forced_status=200):
        self._forced_status = forced_status
        self.received_events = None
        super().__init__(name=name)

    def _process_events(self, events, **kwargs) -> bool:
        self.received_events = events
        self._status.code = self._forced_status
        return False

# ---------------------------------------------------------------------------


def make_get_environ(path: str, query_string: str = ""):
    """Build the minimal WSGI environ dictionary for a GET request.

    :param path: (str) The requested path (PATH_INFO)
    :param query_string: (str) The query string, without the leading '?'
    :return: (dict) A WSGI environment dictionary

    """
    return {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": query_string,
        "wsgi.input": BytesIO(b""),
    }

# ---------------------------------------------------------------------------


class TestWSGIApplicationGet(unittest.TestCase):

    def setUp(self):
        self.captured_status = None
        self.captured_headers = None

    def start_response(self, status, headers):
        self.captured_status = status
        self.captured_headers = headers

    # -----------------------------------------------------------------------

    def test_get_query_string_parsed_as_events(self):
        recipe = FakeRecipe(name="somepage.html", forced_status=200)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        environ = make_get_environ("/somepage.html", "name=Brigitte")
        content = application(environ, self.start_response)

        self.assertEqual(recipe.received_events, {"name": "Brigitte"})
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertIsInstance(content[0], bytes)

    # -----------------------------------------------------------------------

    def test_get_unhandled_events_status_205_becomes_200(self):
        recipe = FakeRecipe(name="somepage.html", forced_status=205)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        environ = make_get_environ("/somepage.html", "unknown=1")
        application(environ, self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_get_without_query_string_has_empty_events(self):
        recipe = FakeRecipe(name="somepage.html", forced_status=200)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        environ = make_get_environ("/somepage.html", "")
        application(environ, self.start_response)

        self.assertEqual(recipe.received_events, dict())
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_head_has_the_status_and_headers_of_get(self):
        recipe = FakeRecipe(name="somepage.html", forced_status=200)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        content = application(make_get_environ("/somepage.html"), self.start_response)
        get_status = self.captured_status
        get_headers = dict(self.captured_headers)

        environ = make_get_environ("/somepage.html")
        environ["REQUEST_METHOD"] = "HEAD"
        head_content = application(environ, self.start_response)
        head_headers = dict(self.captured_headers)

        self.assertEqual(head_content, [b""])
        self.assertEqual(self.captured_status, get_status)
        self.assertEqual(head_headers["Content-Type"], get_headers["Content-Type"])
        self.assertEqual(head_headers["Content-Length"], str(len(content[0])))

    # -----------------------------------------------------------------------

    def test_head_query_string_parsed_as_events(self):
        recipe = FakeRecipe(name="somepage.html", forced_status=200)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        environ = make_get_environ("/somepage.html", "name=Brigitte")
        environ["REQUEST_METHOD"] = "HEAD"
        application(environ, self.start_response)

        self.assertEqual(recipe.received_events, {"name": "Brigitte"})

    # -----------------------------------------------------------------------

    def test_head_of_a_missing_page(self):
        application = WSGIApplication(default_path="")

        environ = make_get_environ("/no_such_page.html")
        environ["REQUEST_METHOD"] = "HEAD"
        content = application(environ, self.start_response)

        self.assertEqual(content, [b""])
        self.assertTrue(self.captured_status.startswith("404"))
        self.assertIn("Content-Length", dict(self.captured_headers))

    # -----------------------------------------------------------------------

    def test_head_of_a_static_file(self):
        application = WSGIApplication(default_path="")

        environ = make_get_environ("/tests/webapp/test_webwsgi.py")
        environ["REQUEST_METHOD"] = "HEAD"
        content = application(environ, self.start_response)

        size = os.path.getsize("tests/webapp/test_webwsgi.py")
        self.assertEqual(content, [b""])
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(dict(self.captured_headers)["Content-Length"], str(size))

    # -----------------------------------------------------------------------

    def test_missing_page_with_a_text_extension_is_an_html_page(self):
        application = WSGIApplication(default_path="")

        application(make_get_environ("/no_such_page.txt"), self.start_response)

        self.assertTrue(self.captured_status.startswith("404"))
        self.assertEqual(dict(self.captured_headers)["Content-Type"], "text/html")

    # -----------------------------------------------------------------------

    def test_folder_is_an_html_page(self):
        site = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, site)
        os.mkdir(os.path.join(site, "folder"))
        application = WSGIApplication(default_path=site)

        application(make_get_environ("/folder"), self.start_response)

        self.assertTrue(self.captured_status.startswith("403"))
        self.assertEqual(dict(self.captured_headers)["Content-Type"], "text/html")

    # -----------------------------------------------------------------------

    def large_file_application(self):
        """Return an application serving a site with a file of more than 100 Mo, and its size."""
        site = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, site)
        size = 100 * 1024 * 1024 + 1
        with open(os.path.join(site, "large.bin"), "wb") as fp:
            fp.truncate(size)
        return WSGIApplication(default_path=site), size

    # -----------------------------------------------------------------------

    def test_large_file_is_sent_without_being_read(self):
        application, size = self.large_file_application()

        content = application(make_get_environ("/large.bin"), self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(dict(self.captured_headers)["Content-Length"], str(size))
        self.assertIsInstance(content, types.GeneratorType)
        self.assertEqual(next(content), bytes(8192))
        content.close()

    # -----------------------------------------------------------------------

    def test_head_of_a_large_file(self):
        application, size = self.large_file_application()

        environ = make_get_environ("/large.bin")
        environ["REQUEST_METHOD"] = "HEAD"
        content = application(environ, self.start_response)

        self.assertEqual(content, [b""])
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(dict(self.captured_headers)["Content-Length"], str(size))

    # -----------------------------------------------------------------------

    def test_unsupported_method_is_not_implemented(self):
        recipe = FakeRecipe(name="somepage.html", forced_status=200)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        for method in ("PUT", "DELETE", "PATCH", "OPTIONS", "get"):
            with self.subTest(method=method):
                environ = make_get_environ("/somepage.html")
                environ["REQUEST_METHOD"] = method
                content = application(environ, self.start_response)
                self.assertTrue(self.captured_status.startswith("501"))
                self.assertEqual(dict(self.captured_headers)["Content-Type"], "text/html")
                self.assertIn(b"The method of the request is not supported.", content[0])
                self.assertIsNone(recipe.received_events)

    # -----------------------------------------------------------------------

    def test_get_path_with_null_character_is_a_bad_request(self):
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", FakeRecipe(name="somepage.html"))

        for path in ("/\x00", "/somepage\x00.html", "/tests/webapp/test_webwsgi.py\x00"):
            with self.subTest(path=path):
                content = application(make_get_environ(path), self.start_response)
                self.assertTrue(self.captured_status.startswith("400"))
                self.assertIn(b"The path of the request contains a null character.", content[0])


# ---------------------------------------------------------------------------


class FakeWebData(WebSiteData):
    """A web site data whose maker bakes any requested page name.

    It makes the application create a page on demand for a name the JSON
    configuration file does not declare.

    """

    def bake_response(self, page_name: str, default: str = "") -> BaseResponseRecipe:
        return FakeRecipe(name=page_name)

# ---------------------------------------------------------------------------


class TestWSGIApplicationPagesDuration(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.captured_status = None

    def tearDown(self):
        shutil.rmtree(self.folder)

    def start_response(self, status, headers):
        self.captured_status = status

    # -----------------------------------------------------------------------

    def application(self, duration=None):
        """Return an application whose maker bakes any page name.

        :param duration: (int) Value of the "pagesduration" key, or None
        :return: (WSGIApplication)

        """
        section = {"pagespath": "html",
                   "pages": {"declared.html": {"title": "D", "main": "d.htm"}}}
        if duration is not None:
            section["pagesduration"] = duration

        filename = os.path.join(self.folder, "webapp.json")
        with open(filename, "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)

        return WSGIApplication(default_path=self.folder,
                               default_filename="declared.html",
                               web_page_maker=FakeWebData,
                               default_web_json="webapp.json")

    # -----------------------------------------------------------------------

    def request(self, application, page_name: str) -> None:
        """Send a GET request for the given page name."""
        application(make_get_environ("/" + page_name), self.start_response)

    # -----------------------------------------------------------------------

    def age(self, application, page_name: str) -> None:
        """Set to the epoch the time of the last request to a page.

        The expiration is then observed without waiting for the duration.

        """
        times = application._WSGIApplication__created_pages_time
        times[page_name] = 0.

    # -----------------------------------------------------------------------

    def test_page_created_on_demand_is_forgotten(self):
        application = self.application(duration=60)
        self.request(application, "created.html")
        self.assertIn("created.html", application)

        self.age(application, "created.html")
        self.request(application, "other.html")
        self.assertNotIn("created.html", application)

    # -----------------------------------------------------------------------

    def test_page_created_on_demand_is_kept_while_requested(self):
        application = self.application(duration=60)
        self.request(application, "created.html")
        self.age(application, "created.html")
        self.request(application, "created.html")
        self.assertIn("created.html", application)

    # -----------------------------------------------------------------------

    def test_page_declared_in_json_is_kept(self):
        application = self.application(duration=60)
        self.request(application, "declared.html")
        self.request(application, "created.html")
        self.age(application, "created.html")
        self.request(application, "other.html")
        self.assertIn("declared.html", application)
        self.assertNotIn("created.html", application)

    # -----------------------------------------------------------------------

    def test_page_added_by_add_page_is_kept(self):
        application = self.application(duration=60)
        application.add_page("added.html", FakeRecipe(name="added.html"))
        self.request(application, "added.html")
        self.request(application, "created.html")
        self.age(application, "created.html")
        self.request(application, "other.html")
        self.assertIn("added.html", application)
        self.assertNotIn("created.html", application)

    # -----------------------------------------------------------------------

    def test_nothing_is_forgotten_without_the_key(self):
        application = self.application()
        self.request(application, "created.html")
        self.age(application, "created.html")
        self.request(application, "other.html")
        self.assertIn("created.html", application)


# ---------------------------------------------------------------------------


class TestWSGIApplicationConfigFile(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.captured_status = None
        section = {"pagespath": "html",
                   "pages": {"declared.html": {"title": "D", "main": "d.htm"}},
                   "signedurl": {"secret": "a-secret", "ttl": 60,
                                  "protect": [{"prefix": "/p_", "suffix": ".html"}],
                                  "querykeys": {"ts": "ts", "sig": "sig"}}}
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)
        self.application = WSGIApplication(default_path=self.folder,
                                           default_filename="declared.html",
                                           web_page_maker=FakeWebData,
                                           default_web_json="webapp.json")

    def tearDown(self):
        shutil.rmtree(self.folder)

    def start_response(self, status, headers):
        self.captured_status = status

    # -----------------------------------------------------------------------

    def test_entry_file_is_the_file_that_built_the_application(self):
        entry = self.application._WSGIApplication__entry_file
        self.assertTrue(entry.endswith("test_webwsgi.py"), entry)

    # -----------------------------------------------------------------------

    def test_config_file_is_never_served(self):
        self.application(make_get_environ("/webapp.json"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

    # -----------------------------------------------------------------------

    def test_config_file_is_never_served_whatever_the_spelling(self):
        for path in ("/./webapp.json", "/sub/../webapp.json", "/html/../webapp.json"):
            self.application(make_get_environ(path), self.start_response)
            self.assertTrue(self.captured_status.startswith("403"), path)

    # -----------------------------------------------------------------------

    def test_another_page_is_served(self):
        self.application(make_get_environ("/declared.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))

# ---------------------------------------------------------------------------


class TestWSGIApplicationStaticPaths(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.captured_status = None
        os.mkdir(os.path.join(self.folder, "statics"))
        for name in ("page.css", ".env",
                     os.path.join("statics", "style.css"),
                     os.path.join("statics", ".hidden.css")):
            with open(os.path.join(self.folder, name), "w", encoding="utf-8") as fp:
                fp.write("body {}\n")

    def tearDown(self):
        shutil.rmtree(self.folder)

    def start_response(self, status, headers):
        self.captured_status = status

    # -----------------------------------------------------------------------

    def application(self, staticspath=None):
        """Return an application whose web site is the temporary folder.

        :param staticspath: (list) Value of the "staticspath" key, or None
        :return: (WSGIApplication)

        """
        section = {"pagespath": "html",
                   "pages": {"declared.html": {"title": "D", "main": "d.htm"}}}
        if staticspath is not None:
            section["staticspath"] = staticspath

        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)

        return WSGIApplication(default_path=self.folder,
                               default_filename="declared.html",
                               web_page_maker=FakeWebData,
                               default_web_json="webapp.json")

    # -----------------------------------------------------------------------

    def test_file_of_the_root_is_served(self):
        application = self.application()
        application(make_get_environ("/page.css"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_file_of_a_sub_folder_is_refused_without_the_key(self):
        application = self.application()
        application(make_get_environ("/statics/style.css"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

    # -----------------------------------------------------------------------

    def test_file_of_a_declared_folder_is_served(self):
        application = self.application(staticspath=["statics"])
        application(make_get_environ("/statics/style.css"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_file_out_of_the_web_site_is_refused(self):
        application = self.application()
        application(make_get_environ("/../../../../../../etc/passwd"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

    # -----------------------------------------------------------------------

    def test_hidden_file_of_the_root_is_refused(self):
        application = self.application(staticspath=["statics"])
        application(make_get_environ("/.env"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

    # -----------------------------------------------------------------------

    def test_hidden_file_of_a_declared_folder_is_served(self):
        application = self.application(staticspath=["statics"])
        application(make_get_environ("/statics/.hidden.css"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))


# ---------------------------------------------------------------------------


class TestWSGIApplicationAddPage(unittest.TestCase):

    def test_add_page(self):
        application = WSGIApplication(default_path="")
        self.assertTrue(application.add_page("somepage.html", FakeRecipe(name="somepage.html")))
        self.assertIn("somepage.html", application)

        self.assertFalse(application.add_page("somepage.html", FakeRecipe(name="somepage.html")))
        self.assertFalse(application.add_page("other.html", "not a recipe"))
        self.assertNotIn("other.html", application)

# ---------------------------------------------------------------------------


def _make_post_environ(path, body):
    """Build the minimal WSGI environ dictionary for a POST of JSON data.

    :param path: (str) The requested path (PATH_INFO)
    :param body: (bytes) The posted JSON data
    :return: (dict) A WSGI environment dictionary

    """
    return {
        "REQUEST_METHOD": "POST",
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": BytesIO(body),
    }

# ---------------------------------------------------------------------------


class TestWSGIApplicationPost(unittest.TestCase):

    def setUp(self):
        self.captured_status = None
        self.application = WSGIApplication(default_path="")
        self.recipe = FakeRecipe(name="somepage.html")
        self.application.add_page("somepage.html", self.recipe)

    def start_response(self, status, headers):
        self.captured_status = status

    # -----------------------------------------------------------------------

    def test_accept_header_asks_for_data(self):
        environ = _make_post_environ("/somepage.html", b'{"a": 1}')
        environ["HTTP_ACCEPT"] = "application/json"
        content = self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual([b"{}"], content)

    # -----------------------------------------------------------------------

    def test_without_accept_header_the_page_is_returned(self):
        environ = _make_post_environ("/somepage.html", b'{"a": 1}')
        content = self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertTrue(content[0].startswith(b"<!DOCTYPE html>"))

    # -----------------------------------------------------------------------

    def test_unreadable_body_is_a_bad_request(self):
        filename = "été.bin".encode("cp1252")
        body = b"".join([
            b"------WebKitFormBoundaryABC--\r\n",
            b'Content-Disposition: form-data; name="file"; filename="' + filename + b'"\r\n',
            b"Content-Type: application/octet-stream\r\n",
            b"\r\n",
            bytes([0, 1, 2, 255, 254, 253]),
            b"\r\n------WebKitFormBoundaryABC--\r\n"])
        environ = _make_post_environ("/somepage.html", body)
        environ["CONTENT_TYPE"] = "multipart/form-data; boundary=----WebKitFormBoundaryABC"
        content = self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("400"))
        self.assertIn(b"The body of the POST request can't be read.", content[0])

    # -----------------------------------------------------------------------

    def test_invalid_json_is_a_bad_request(self):
        environ = _make_post_environ("/somepage.html", b"{not valid json")
        content = self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("400"))
        self.assertIn(b"The body of the POST request can't be read.", content[0])
        self.assertIsNone(self.recipe.received_events)

    # -----------------------------------------------------------------------

    def test_invalid_json_with_token_is_a_bad_request(self):
        environ = _make_post_environ("/somepage.html", b"{not valid json")
        environ["HTTP_X_AUTH_TOKEN"] = "Bearer abc123"
        self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("400"))
        self.assertIsNone(self.recipe.received_events)

    # -----------------------------------------------------------------------

    def test_json_not_an_object_is_a_bad_request(self):
        for body in (b"5", b"null", b"[1, 2]"):
            with self.subTest(body=body):
                environ = _make_post_environ("/somepage.html", body)
                self.application(environ, self.start_response)
                self.assertTrue(self.captured_status.startswith("400"))
                self.assertIsNone(self.recipe.received_events)

    # -----------------------------------------------------------------------

    def test_json_upload_file_member_is_given_to_the_page(self):
        environ = _make_post_environ("/somepage.html", b'{"upload_file": "x"}')
        self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(self.recipe.received_events, {"upload_file": "x"})

    # -----------------------------------------------------------------------

    def test_binary_multipart_without_content_type_is_a_bad_request(self):
        body = b"".join([
            b"------WebKitFormBoundaryABC--\r\n",
            b'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n',
            b"\r\n",
            bytes([0, 1, 2, 255, 254, 253]),
            b"\r\n------WebKitFormBoundaryABC--\r\n"])
        environ = _make_post_environ("/somepage.html", body)
        environ["CONTENT_TYPE"] = "multipart/form-data; boundary=----WebKitFormBoundaryABC"
        self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("400"))
        self.assertIsNone(self.recipe.received_events)

    # -----------------------------------------------------------------------

    def test_binary_multipart_without_closing_boundary_is_a_bad_request(self):
        body = b"".join([
            b"------WebKitFormBoundaryABC--\r\n",
            b'Content-Disposition: form-data; name="file"; filename="img.bin"\r\n',
            b"Content-Type: application/octet-stream\r\n",
            b"\r\n",
            bytes([0, 1, 2, 255, 254, 253])])
        environ = _make_post_environ("/somepage.html", body)
        environ["CONTENT_TYPE"] = "multipart/form-data; boundary=----WebKitFormBoundaryABC"
        self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("400"))
        self.assertIsNone(self.recipe.received_events)

    # -----------------------------------------------------------------------

    def test_negative_content_length_body_is_not_read(self):
        environ = _make_post_environ("/somepage.html", b'{"a": 1}')
        environ["CONTENT_LENGTH"] = "-1"
        self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(self.recipe.received_events, dict())

    # -----------------------------------------------------------------------

    def test_path_with_null_character_is_a_bad_request(self):
        environ = _make_post_environ("/somepage\x00.html", b'{"a": 1}')
        content = self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("400"))
        self.assertIn(b"The path of the request contains a null character.", content[0])
        self.assertIsNone(self.recipe.received_events)

# ---------------------------------------------------------------------------


class _DeclaredWebData(WebSiteData):
    """A web site data whose maker bakes only the pages of the JSON file."""

    def bake_response(self, page_name, default=""):
        if page_name in self:
            return FakeRecipe(name=page_name)
        return None

# ---------------------------------------------------------------------------


class TestWSGIApplicationRefusals(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.captured_status = None
        self.captured_headers = None
        section = {"pagespath": "html",
                   "pages": {"declared.html": {"title": "D", "main": "d.htm"},
                             "p_secret.html": {"title": "S", "main": "s.htm"}},
                   "blacklist": ["SomeBot"],
                   "signedurl": {"secret": "a-secret", "ttl": 60,
                                 "protect": [{"prefix": "/p_", "suffix": ".html"}],
                                 "querykeys": {"ts": "ts", "sig": "sig"}}}
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)
        self.application = WSGIApplication(default_path=self.folder,
                                           default_filename="declared.html",
                                           web_page_maker=_DeclaredWebData,
                                           default_web_json="webapp.json")

    def tearDown(self):
        shutil.rmtree(self.folder)

    def start_response(self, status, headers):
        self.captured_status = status
        self.captured_headers = headers

    # -----------------------------------------------------------------------

    def test_declared_page_is_served(self):
        self.application(make_get_environ("/declared.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_blacklisted_user_agent_is_refused(self):
        environ = make_get_environ("/declared.html")
        environ["HTTP_USER_AGENT"] = "SomeBot/1.0"
        content = self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))
        self.assertEqual(list(), self.captured_headers)
        self.assertEqual([b""], content)

    # -----------------------------------------------------------------------

    def test_unsigned_url_is_refused(self):
        self.application(make_get_environ("/p_secret.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("404"))
        self.assertEqual([("Content-Type", "text/html")], self.captured_headers)

    # -----------------------------------------------------------------------

    def test_unknown_page_is_not_found(self):
        self.application(make_get_environ("/unknown.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("404"))

# ---------------------------------------------------------------------------


class TestWSGIApplicationDefaultPageMaker(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.captured_status = None
        os.mkdir(os.path.join(self.folder, "html"))
        with open(os.path.join(self.folder, "html", "d.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>Declared.</p>")
        section = {"pagespath": "html",
                   "pages": {"declared.html": {"title": "D", "main": "d.htm"}}}
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)

    def tearDown(self):
        shutil.rmtree(self.folder)

    def start_response(self, status, headers):
        self.captured_status = status

    # -----------------------------------------------------------------------

    def test_declared_page_is_served(self):
        application = WSGIApplication(default_path=self.folder,
                                      default_filename="declared.html",
                                      default_web_json="webapp.json")
        content = application(make_get_environ("/declared.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertIn(b"<p>Declared.</p>", content[0])

    # -----------------------------------------------------------------------

    def test_undeclared_page_is_not_found(self):
        application = WSGIApplication(default_path=self.folder,
                                      default_filename="declared.html",
                                      default_web_json="webapp.json")
        application(make_get_environ("/unknown.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("404"))

# ---------------------------------------------------------------------------


class TestWSGIApplicationCurrentFolder(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.current_folder = tempfile.mkdtemp()
        self.previous_folder = os.getcwd()
        self.captured_status = None
        with open(os.path.join(self.current_folder, "other.css"), "w", encoding="utf-8") as fp:
            fp.write("body {}\n")
        os.chdir(self.current_folder)

    def tearDown(self):
        os.chdir(self.previous_folder)
        shutil.rmtree(self.folder)
        shutil.rmtree(self.current_folder)

    def start_response(self, status, headers):
        self.captured_status = status

    # -----------------------------------------------------------------------

    def test_file_of_the_current_folder_is_served(self):
        application = WSGIApplication(default_path=self.folder)
        content = application(make_get_environ("/other.css"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual([b"body {}\n"], content)

    # -----------------------------------------------------------------------

    def test_file_of_the_current_folder_is_refused_with_a_configuration(self):
        section = {"pagespath": "html", "pages": {}}
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)
        application = WSGIApplication(default_path=self.folder, default_web_json="webapp.json")
        application(make_get_environ("/other.css"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))


# ---------------------------------------------------------------------------


if __name__ == "__main__":
    unittest.main()
