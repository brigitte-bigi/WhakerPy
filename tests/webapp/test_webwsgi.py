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
import sys
import tempfile
import time
import types
import unittest
from io import BytesIO
from unittest import mock

from whakerpy.webapp.webwsgi import WSGIApplication
from whakerpy.webapp.webconfig import WebSiteData
from whakerpy.webapp.webresponse import WebSiteResponse
from whakerpy.htmlmaker.treenode import HTMLTree
from whakerpy.httpd.hresponse import BaseResponseRecipe
from whakerpy.httpd.hstatus import HTTPDStatus
from whakerpy.httpd.treeerror import HTMLTreeError

from tests.webapp.derived_applications import DerivedWSGIApplication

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


class _HeadersRecipe(BaseResponseRecipe):
    """A recipe that keeps the headers of the request it receives."""

    def __init__(self, name="somepage.html"):
        self.received_headers = None
        super().__init__(name=name)

    def _process_events(self, events, **kwargs) -> bool:
        self.received_headers = kwargs["headers"]
        self._status.code = 200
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

        environ = make_get_environ("/README.md")
        environ["REQUEST_METHOD"] = "HEAD"
        content = application(environ, self.start_response)

        size = os.path.getsize("README.md")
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

    # -----------------------------------------------------------------------

    def test_root_is_the_default_page(self):
        recipe = FakeRecipe(name="home.html", forced_status=200)
        application = WSGIApplication(default_path="", default_filename="home.html")
        application.add_page("home.html", recipe)

        application(make_get_environ("/"), self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(recipe.received_events, dict())

    # -----------------------------------------------------------------------

    def test_get_without_query_string_key(self):
        # The QUERY_STRING key may be absent of the environ (PEP 3333).
        recipe = FakeRecipe(name="somepage.html", forced_status=200)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        environ = make_get_environ("/somepage.html")
        del environ["QUERY_STRING"]
        application(environ, self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(recipe.received_events, dict())

    # -----------------------------------------------------------------------

    def test_request_without_method_is_a_get(self):
        recipe = FakeRecipe(name="somepage.html", forced_status=200)
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        environ = make_get_environ("/somepage.html", "name=Brigitte")
        del environ["REQUEST_METHOD"]
        application(environ, self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(recipe.received_events, {"name": "Brigitte"})

    # -----------------------------------------------------------------------

    def test_page_receives_the_headers_of_the_request(self):
        recipe = _HeadersRecipe(name="somepage.html")
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", recipe)

        environ = make_get_environ("/somepage.html")
        environ["HTTP_ACCEPT_LANGUAGE"] = "fr"
        application(environ, self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(recipe.received_headers.get("HTTP_ACCEPT_LANGUAGE"), "fr")

    # -----------------------------------------------------------------------

    def test_dynamic_page_is_an_html_page(self):
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", FakeRecipe(name="somepage.html"))

        application(make_get_environ("/somepage.html"), self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(dict(self.captured_headers)["Content-Type"], "text/html")

    # -----------------------------------------------------------------------

    def test_dynamic_page_is_never_kept_in_a_cache(self):
        application = WSGIApplication(default_path="")
        application.add_page("somepage.html", FakeRecipe(name="somepage.html"))

        application(make_get_environ("/somepage.html"), self.start_response)

        headers = dict(self.captured_headers)
        self.assertEqual(headers["Cache-Control"], "no-cache,no-store,must-revalidate,max-age=0")
        self.assertEqual(headers["Pragma"], "no-cache")
        self.assertEqual(headers["Expires"], "0")

    # -----------------------------------------------------------------------

    def css_file_application(self):
        """Return an application serving a site with a CSS file."""
        site = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, site)
        with open(os.path.join(site, "page.css"), "w", encoding="utf-8") as fp:
            fp.write("body {}\n")
        return WSGIApplication(default_path=site)

    # -----------------------------------------------------------------------

    def test_static_file_has_its_mime_type(self):
        application = self.css_file_application()

        application(make_get_environ("/page.css"), self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(dict(self.captured_headers)["Content-Type"], "text/css")

    # -----------------------------------------------------------------------

    def test_static_file_can_be_kept_in_the_caches(self):
        application = self.css_file_application()

        application(make_get_environ("/page.css"), self.start_response)

        headers = dict(self.captured_headers)
        self.assertNotIn("Cache-Control", headers)
        self.assertNotIn("Pragma", headers)
        self.assertNotIn("Expires", headers)

    # -----------------------------------------------------------------------

    @unittest.skipIf(sys.platform == "win32", "A path of the disk can't be the path of a request.")
    def test_file_of_the_disk_is_not_served_with_an_empty_default_path(self):
        fd, filename = tempfile.mkstemp(suffix=".css")
        os.write(fd, b"secret\n")
        os.close(fd)
        self.addCleanup(os.remove, filename)
        application = WSGIApplication()

        content = application(make_get_environ(filename), self.start_response)

        # The path is searched in the current folder, where it does not exist.
        self.assertTrue(self.captured_status.startswith("404"))
        self.assertNotIn(b"secret", content[0])

    # -----------------------------------------------------------------------

    def test_file_out_of_the_default_path_is_refused(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        site = os.path.join(folder, "site")
        os.mkdir(site)
        with open(os.path.join(folder, "secret.txt"), "w", encoding="utf-8") as fp:
            fp.write("secret\n")
        application = WSGIApplication(default_path=site)

        content = application(make_get_environ("/../secret.txt"), self.start_response)

        self.assertTrue(self.captured_status.startswith("403"))
        self.assertEqual([b""], content)

    # -----------------------------------------------------------------------

    def test_file_of_a_sub_folder_is_served_without_a_configuration(self):
        site = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, site)
        os.mkdir(os.path.join(site, "statics"))
        with open(os.path.join(site, "statics", "style.css"), "w", encoding="utf-8") as fp:
            fp.write("body {}\n")
        application = WSGIApplication(default_path=site)

        content = application(make_get_environ("/statics/style.css"), self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual([b"body {}\n"], content)

    # -----------------------------------------------------------------------

    def test_default_path_ending_with_a_slash(self):
        site = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, site)
        application = WSGIApplication(default_path=site + "/")
        application.add_page("somepage.html", FakeRecipe(name="somepage.html"))

        application(make_get_environ("/somepage.html"), self.start_response)

        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_large_file_can_be_kept_in_the_caches(self):
        application, size = self.large_file_application()

        content = application(make_get_environ("/large.bin"), self.start_response)
        content.close()

        headers = dict(self.captured_headers)
        self.assertNotIn("Cache-Control", headers)
        self.assertNotIn("Pragma", headers)
        self.assertNotIn("Expires", headers)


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

    def request_at(self, application, page_name: str, seconds: float) -> None:
        """Send a GET request for the given page name at the given time.

        The given time is the one returned by time.time() during the request.

        """
        with mock.patch("time.time", return_value=seconds):
            self.request(application, page_name)

    # -----------------------------------------------------------------------

    def test_page_created_on_demand_is_forgotten_after_the_duration(self):
        application = self.application(duration=60)
        self.request_at(application, "created.html", 1000.)
        self.request_at(application, "other.html", 1061.)
        self.assertNotIn("created.html", application)

    # -----------------------------------------------------------------------

    def test_page_created_on_demand_is_kept_during_the_duration(self):
        application = self.application(duration=60)
        self.request_at(application, "created.html", 1000.)
        self.request_at(application, "other.html", 1060.)
        self.assertIn("created.html", application)

    # -----------------------------------------------------------------------

    def test_page_created_on_demand_is_forgotten_after_one_second(self):
        application = self.application(duration=1)
        self.request_at(application, "created.html", 1000.)
        self.request_at(application, "other.html", 1002.)
        self.assertNotIn("created.html", application)

    # -----------------------------------------------------------------------

    def test_page_declared_in_json_is_never_forgotten(self):
        application = self.application(duration=60)
        self.request_at(application, "declared.html", 1000.)
        self.request_at(application, "other.html", 1061.)
        self.assertIn("declared.html", application)

    # -----------------------------------------------------------------------

    def test_page_added_by_add_page_is_not_replaced_by_the_maker(self):
        application = self.application()
        recipe = FakeRecipe(name="added.html")
        application.add_page("added.html", recipe)
        application(make_get_environ("/added.html", "name=Brigitte"), self.start_response)
        self.assertEqual(recipe.received_events, {"name": "Brigitte"})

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


class _DefaultPathWebData(WebSiteData):
    """A web site data whose maker keeps the default path it receives."""

    received_default = None

    def bake_response(self, page_name, default=""):
        _DefaultPathWebData.received_default = default
        return FakeRecipe(name=page_name)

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

    # -----------------------------------------------------------------------

    def test_maker_receives_the_default_path(self):
        application = WSGIApplication(default_path=self.folder,
                                      default_filename="declared.html",
                                      web_page_maker=_DefaultPathWebData,
                                      default_web_json="webapp.json")
        application(make_get_environ("/created.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(_DefaultPathWebData.received_default, self.folder)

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

    # -----------------------------------------------------------------------

    @unittest.skipIf(sys.platform == "win32", "A file name can't contain '?'.")
    def test_file_with_a_question_mark_in_its_name_is_served(self):
        with open(os.path.join(self.folder, "what?.css"), "w", encoding="utf-8") as fp:
            fp.write("body {}\n")
        application = self.application()
        content = application(make_get_environ("/what?.css", "x=1"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(b"".join(content), b"body {}\n")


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

    def test_multipart_fields_and_file_are_given_to_the_page(self):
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
        environ = _make_post_environ("/somepage.html", body)
        environ["CONTENT_TYPE"] = "multipart/form-data; boundary=----WebKitFormBoundaryABC"
        self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertEqual(self.recipe.received_events, {
            "task": "send",
            "upload_file": {"filename": "img.bin",
                            "mime_type": "application/octet-stream",
                            "file_content": bytes([0, 1, 2, 255, 254, 253])}})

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

    # -----------------------------------------------------------------------

    def test_unhandled_events_status_205_is_kept(self):
        recipe = FakeRecipe(name="otherpage.html", forced_status=205)
        self.application.add_page("otherpage.html", recipe)
        environ = _make_post_environ("/otherpage.html", b'{"unknown": 1}')
        self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("205"))
        self.assertEqual(recipe.received_events, {"unknown": 1})

# ---------------------------------------------------------------------------


class _AnswerRecipe(BaseResponseRecipe):
    """A page whose status and data are the ones given by the events."""

    def _process_events(self, events, **kwargs) -> bool:
        self._status.code = int(events.get("status", 200))
        self._data = events
        return False

# ---------------------------------------------------------------------------


class TestWSGIApplicationAnswers(unittest.TestCase):
    """The whole answer of each request: its status, its headers and its content."""

    HTML = ("Content-Type", "text/html")
    NEVER_KEPT = [("Cache-Control", "no-cache,no-store,must-revalidate,max-age=0"),
                  ("Pragma", "no-cache"),
                  ("Expires", "0")]
    FORM = "application/x-www-form-urlencoded"

    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        site = os.path.join(folder, "site")
        os.makedirs(os.path.join(site, "folder"))
        for name, mode in (("style.css", 0o644), ("secret.css", 0o600), (os.path.join("..", "out.css"), 0o644)):
            filename = os.path.join(site, name)
            with open(filename, "wb") as fp:
                fp.write(b"body {}\n")
            os.chmod(filename, mode)
        self.application = WSGIApplication(default_path=site)
        for name in ("index.html", "data.json"):
            self.application.add_page(name, _AnswerRecipe(name=name))

    # -----------------------------------------------------------------------

    def answer(self, method: str, path: str, content_type: str = None, body: bytes = b"", accept: str = None) -> tuple:
        """Return the status, the headers and the content of the answer of a request."""
        path, _, query_string = path.partition("?")
        environ = make_get_environ(path, query_string)
        environ["REQUEST_METHOD"] = method
        environ["CONTENT_LENGTH"] = str(len(body))
        environ["wsgi.input"] = BytesIO(body)
        if content_type is not None:
            environ["CONTENT_TYPE"] = content_type
        if accept is not None:
            environ["HTTP_ACCEPT"] = accept
        sent = list()
        content = self.application(environ, lambda status, headers: sent.extend((status, headers)))
        return sent[0], sent[1], b"".join(content)

    # -----------------------------------------------------------------------

    def error(self, status: str, message: str, kept: bool = False) -> tuple:
        """Return the expected answer of an error page."""
        headers = [self.HTML]
        if kept is False:
            headers = headers + self.NEVER_KEPT
        return status, headers, HTMLTreeError(HTTPDStatus(int(status[:3])), message).serialize().encode("utf-8")

    # -----------------------------------------------------------------------

    def test_answers_of_a_get(self):
        page = BaseResponseRecipe(name="index.html").bake({}).encode("utf-8")
        for path, expected in (
                ("/index.html", ("200 OK", [self.HTML] + self.NEVER_KEPT, page)),
                ("/", ("200 OK", [self.HTML] + self.NEVER_KEPT, page)),
                ("/index.html?a=1&status=201", ("201 Created", [self.HTML] + self.NEVER_KEPT, page)),
                ("/index.html?status=205", ("200 OK", [self.HTML] + self.NEVER_KEPT, page)),
                ("/data.json", ("200 OK", [("Content-Type", "application/json")] + self.NEVER_KEPT, page)),
                ("/style.css?a=1", ("200 OK", [("Content-Type", "text/css")], b"body {}\n")),
                ("/../out.css", ("403 Forbidden", [], b"")),
                ("/folder", self.error("403 Forbidden", "Folder access is not granted: folder", True)),
                ("/secret.css",
                 self.error("403 Forbidden", "Attempted access to non-allowed file: secret.css", True)),
                ("/folder/", self.error("404 Not Found", "Page not found: index.html")),
                ("/folder/index.html", self.error("404 Not Found", "Page not found: index.html")),
                ("/missing.css", self.error("404 Not Found", "Page not found: missing.css")),
                ("/it's.html", self.error("404 Not Found", "Page not found: it&#x27;s.html")),
                ("/a\x00.html",
                 self.error("400 Bad Request", "The path of the request contains a null character.", True))):
            with self.subTest(path=path):
                self.assertEqual(expected, self.answer("GET", path))
                status, headers, content = expected
                headers = headers + [("Content-Length", str(len(content)))]
                self.assertEqual((status, headers, b""), self.answer("HEAD", path))

    # -----------------------------------------------------------------------

    def test_answers_of_a_post(self):
        page = BaseResponseRecipe(name="index.html").bake({}).encode("utf-8")
        html_headers = [self.HTML] + self.NEVER_KEPT
        json_headers = [("Content-Type", "application/json")] + self.NEVER_KEPT
        not_found = self.error("404 Not Found", "Page not found: missing.html")
        for path, args, expected in (
                ("/index.html", (self.FORM, b"a=1"), ("200 OK", html_headers, page)),
                ("/index.html", (self.FORM, b"status=205"), ("205 Reset Content", html_headers, page)),
                ("/index.html?b=2", (self.FORM, b"a=1", "application/json"), ("200 OK", json_headers, b'{"a": "1"}')),
                ("/index.html", (self.FORM, b"a=1", "image/png"), ("200 OK", json_headers, b'{"a": "1"}')),
                ("/data.json", (self.FORM, b"a=1", "application/json"),
                 ("200 OK", json_headers, b'{"a": "1"}')),
                ("/style.css", (None, b""), ("200 OK", [("Content-Type", "text/css")], b"body {}\n")),
                ("/index.html", ("application/json", b"{"),
                 self.error("400 Bad Request", "The body of the POST request can't be read.")),
                # The page is searched before the body is read.
                ("/missing.html", ("application/json", b"{"), not_found),
                ("/missing.html", (None, b"", "application/json"), not_found)):
            with self.subTest(path=path, args=args):
                self.assertEqual(expected, self.answer("POST", path, *args))

    # -----------------------------------------------------------------------

    def test_answer_of_an_unsupported_method(self):
        expected = self.error("501 Not Implemented", "The method of the request is not supported.", True)
        self.assertEqual(expected, self.answer("PUT", "/index.html"))

    # -----------------------------------------------------------------------

    def test_accept_header_given_to_the_page(self):
        recipe = _HeadersRecipe(name="headers.html")
        self.application.add_page("headers.html", recipe)
        self.answer("GET", "/headers.html", accept="text/css")
        self.assertEqual("text/css", recipe.received_headers["Accept"])
        self.assertEqual("text/css", recipe.received_headers["HTTP_ACCEPT"])

# ---------------------------------------------------------------------------


class _DeclaredWebData(WebSiteData):
    """A web site data whose maker bakes only the pages of the JSON file."""

    def bake_response(self, page_name, default=""):
        if page_name in self:
            return FakeRecipe(name=page_name)
        return None

# ---------------------------------------------------------------------------


class _LinkRecipe(BaseResponseRecipe):
    """A recipe whose page has a link to a protected page."""

    def create(self) -> None:
        link = self.element("a")
        link.set_attribute("href", "/p_secret.html")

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

    # -----------------------------------------------------------------------

    def test_unknown_page_names_the_page_only(self):
        content = self.application(make_get_environ("/unknown.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("404"))
        self.assertIn(b"Page not found: unknown.html", content[0])
        self.assertNotIn(self.folder.encode("utf-8"), content[0])

    # -----------------------------------------------------------------------

    def test_unknown_page_escapes_the_page(self):
        environ = make_get_environ("/<img src=x onerror=alert(1)>.html")
        content = self.application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("404"))
        self.assertIn(b"Page not found: &lt;img src=x onerror=alert(1)&gt;.html", content[0])
        self.assertNotIn(b"<img", content[0])

    # -----------------------------------------------------------------------

    def test_link_signed_by_the_application_is_accepted(self):
        self.application.add_page("links.html", _LinkRecipe(name="links.html"))
        content = self.application(make_get_environ("/links.html"), self.start_response)
        start = content[0].index(b"?ts=") + 1
        end = content[0].index(b'"', start)
        query = content[0][start:end].decode("utf-8")

        self.application(make_get_environ("/p_secret.html", query), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def ban_application(self):
        """Return an application with a blacklisted path and a ban list."""
        section = {"pagespath": "html",
                   "pages": {"declared.html": {"title": "D", "main": "d.htm"}},
                   "blacklistpath": ["/wp-login.php"],
                   "banlist": {"file": os.path.join(self.folder, "banned.txt"), "duration": 60}}
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)
        return WSGIApplication(default_path=self.folder,
                               default_filename="declared.html",
                               web_page_maker=_DeclaredWebData,
                               default_web_json="webapp.json")

    # -----------------------------------------------------------------------

    def test_address_of_a_blacklisted_path_is_banned(self):
        application = self.ban_application()

        environ = make_get_environ("/wp-login.php")
        environ["REMOTE_ADDR"] = "10.0.0.1"
        application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

        environ = make_get_environ("/declared.html")
        environ["REMOTE_ADDR"] = "10.0.0.1"
        application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

        environ = make_get_environ("/declared.html")
        environ["REMOTE_ADDR"] = "10.0.0.2"
        application(environ, self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_client_without_address_is_never_banned(self):
        application = self.ban_application()

        application(make_get_environ("/wp-login.php"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

        application(make_get_environ("/declared.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_refused_file_has_an_empty_answer(self):
        content = self.application(make_get_environ("/webapp.json"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))
        self.assertEqual(list(), self.captured_headers)
        self.assertEqual([b""], content)

    # -----------------------------------------------------------------------

    def test_open_page_is_answered_after_the_ttl(self):
        with open(os.path.join(self.folder, "webapp.json"), "r", encoding="utf-8") as fp:
            data = json.load(fp)
        data["WhakerPy"]["signedurl"]["pagettl"] = 3600
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump(data, fp)
        application = WSGIApplication(default_path=self.folder,
                                      default_filename="declared.html",
                                      web_page_maker=_DeclaredWebData,
                                      default_web_json="webapp.json")
        application.add_page("links.html", _LinkRecipe(name="links.html"))
        content = application(make_get_environ("/links.html"), self.start_response)
        start = content[0].index(b"?ts=") + 1
        end = content[0].index(b'"', start)
        query = content[0][start:end].decode("utf-8")
        opened = time.time()

        # Method of the request, seconds since the page was given, and status.
        requests = [("GET", 30, "200"), ("POST", 30, "200"),
                    ("GET", 1800, "404"), ("HEAD", 1800, "404"), ("POST", 1800, "200"),
                    ("POST", 3700, "404")]
        for method, seconds, status in requests:
            environ = make_get_environ("/p_secret.html", query)
            environ["REQUEST_METHOD"] = method
            with mock.patch("whakerpy.httpd.hsignedurl.time.time", return_value=opened + seconds):
                application(environ, self.start_response)
            self.assertTrue(self.captured_status.startswith(status), (method, seconds))

    # -----------------------------------------------------------------------

    def test_links_of_an_html_page_are_signed(self):
        self.application.add_page("links.html", _LinkRecipe(name="links.html"))
        content = self.application(make_get_environ("/links.html"), self.start_response)
        self.assertTrue(self.captured_status.startswith("200"))
        self.assertIn(b'href="/p_secret.html?ts=', content[0])

# ---------------------------------------------------------------------------


class TestWSGIApplicationPaths(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.captured_status = None
        os.mkdir(os.path.join(self.folder, "private"))
        for name in ("caf\u00e9.html", "\u65e5\u672c.html", os.path.join("private", "home.html")):
            with open(os.path.join(self.folder, name), "w", encoding="utf-8") as fp:
                fp.write("<p>" + os.path.basename(name) + "</p>")
        section = {"pagespath": "html", "pages": {}, "staticspath": ["private"],
                   "signedurl": {"secret": "a-secret", "ttl": 60,
                                 "protect": [{"prefix": "/private/", "suffix": ".html"}],
                                 "querykeys": {"ts": "ts", "sig": "sig"}}}
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)
        self.application = WSGIApplication(default_path=self.folder,
                                           default_filename="home.html",
                                           default_web_json="webapp.json")

    def tearDown(self):
        shutil.rmtree(self.folder)

    def start_response(self, status, headers):
        self.captured_status = status

    def get(self, path: bytes, query: str = "") -> bytes:
        """Return the content of a path, given like a WSGI server does.

        The bytes of the path are decoded with latin-1: see the PEP 3333.

        """
        content = self.application(make_get_environ(path.decode("latin-1"), query), self.start_response)
        return b"".join(content)

    # -----------------------------------------------------------------------

    def test_file_with_a_name_that_is_not_ascii(self):
        for name in ("caf\u00e9.html", "\u65e5\u672c.html"):
            content = self.get(("/" + name).encode("utf-8"))
            self.assertTrue(self.captured_status.startswith("200"), name)
            self.assertEqual("<p>" + name + "</p>", content.decode("utf-8"))

    # -----------------------------------------------------------------------

    def test_page_with_a_name_that_is_not_ascii(self):
        self.application.add_page("\u00e9t\u00e9.html", FakeRecipe(name="\u00e9t\u00e9.html"))
        self.get("/\u00e9t\u00e9.html".encode("utf-8"))
        self.assertTrue(self.captured_status.startswith("200"))

    # -----------------------------------------------------------------------

    def test_path_that_is_not_utf8_is_not_found(self):
        self.get("/caf\u00e9.html".encode("latin-1"))
        self.assertTrue(self.captured_status.startswith("404"))

    # -----------------------------------------------------------------------

    def test_link_to_a_protected_folder(self):
        tree = HTMLTree("links")
        tree.element("a").set_attribute("href", "/private/")
        self.application.add_page("links.html", BaseResponseRecipe("links.html", tree))
        content = self.get(b"/links.html").decode("utf-8")
        self.assertIn('href="/private/?ts=', content)
        query = content.split('href="/private/?')[1].split('"')[0]

        self.assertEqual(b"<p>home.html</p>", self.get(b"/private/", query))
        self.assertTrue(self.captured_status.startswith("200"))
        self.get(b"/private/")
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

    def test_file_of_the_current_folder_is_refused_without_a_configuration(self):
        application = WSGIApplication(default_path=self.folder)
        content = application(make_get_environ("/other.css"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))
        self.assertEqual([b""], content)

    # -----------------------------------------------------------------------

    def test_entry_file_is_never_served_without_a_configuration(self):
        test_folder = os.path.dirname(os.path.realpath(__file__))
        application = WSGIApplication(default_path=test_folder)
        application(make_get_environ("/" + os.path.basename(__file__)), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

    # -----------------------------------------------------------------------

    def test_entry_file_of_a_derived_class_is_never_served(self):
        test_folder = os.path.dirname(os.path.realpath(__file__))
        application = DerivedWSGIApplication(test_folder)
        application(make_get_environ("/" + os.path.basename(__file__)), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))

    # -----------------------------------------------------------------------

    def test_empty_default_path_is_the_current_folder(self):
        section = {"pagespath": "html", "pages": {}}
        with open(os.path.join(self.current_folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)
        application = WSGIApplication(default_path="", default_web_json="webapp.json")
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

    # -----------------------------------------------------------------------

    def test_config_file_of_the_current_folder_is_never_served(self):
        section = {"pagespath": "html", "pages": {}}
        with open(os.path.join(self.current_folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)
        application = WSGIApplication(default_path="", default_web_json="webapp.json")
        application(make_get_environ("/webapp.json"), self.start_response)
        self.assertTrue(self.captured_status.startswith("403"))


# ---------------------------------------------------------------------------


class TestWSGIApplicationWebPageMaker(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        os.mkdir(os.path.join(self.folder, "html"))
        with open(os.path.join(self.folder, "html", "home.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>Home.</p>")
        section = {"pagespath": "html", "pages": {"home.html": {"title": "Home", "main": "home.htm"}}}
        with open(os.path.join(self.folder, "webapp.json"), "w", encoding="utf-8") as fp:
            json.dump({"WhakerPy": section}, fp)

    # -----------------------------------------------------------------------

    def test_default_maker(self):
        application = WSGIApplication(default_path=self.folder, default_web_json="webapp.json")
        for path, status, text in (("/home.html", "200", b"<p>Home.</p>"),
                                   ("/missing.html", "404", b"Page not found: missing.html")):
            started = list()
            content = b"".join(application(make_get_environ(path), lambda *args: started.append(args)))
            self.assertTrue(started[0][0].startswith(status), path)
            self.assertIn(text, content)

    # -----------------------------------------------------------------------

    def test_maker_is_a_class_of_web_site_data(self):
        for maker in (WebSiteResponse, WebSiteData(), None):
            with self.assertRaises(TypeError):
                WSGIApplication(default_path=self.folder, web_page_maker=maker, default_web_json="webapp.json")


# ---------------------------------------------------------------------------


if __name__ == "__main__":
    unittest.main()
