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


if __name__ == "__main__":
    unittest.main()
