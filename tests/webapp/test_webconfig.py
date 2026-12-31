"""
:filename: tests.webapp.test_webconfig.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for WebSiteData.

.. _This file is part of WhakerPy: https://whakerpy.sourceforge.io
..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2026 Brigitte Bigi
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
import unittest
import json
import shutil
import tempfile

from whakerpy.webapp.webconfig import WebSiteData
from whakerpy.webapp.webresponse import WebSiteResponse

# ---------------------------------------------------------------------------


class TestWebSiteData(unittest.TestCase):

    def setUp(self):
        self.new_fd, self.new_path = tempfile.mkstemp(suffix='.json')
        new_data = {
            "WhakerPy": {
                "pagespath": "html",
                "pages": {
                    "index.html": {"title": "Home", "main": "index.htm", "header": True, "footer": False},
                    "about.html": {"title": "About", "main": "about.htm", "header": False, "footer": True}
                }
            }
        }
        with os.fdopen(self.new_fd, 'w', encoding='utf-8') as f:
            json.dump(new_data, f)

    def tearDown(self):
        os.remove(self.new_path)

    # -----------------------------------------------------------------------

    def test_get_default_page(self):
        data = WebSiteData(self.new_path)
        self.assertEqual(data.get_default_page(), "index.html")

    # -----------------------------------------------------------------------

    def test_filename(self):
        data = WebSiteData(self.new_path)
        # main_path defaults to "", so result should end with the main filename
        self.assertTrue(data.filename("index.html").endswith("index.htm"))
        self.assertEqual(data.filename("missing.html"), "")

    # -----------------------------------------------------------------------

    def test_title(self):
        data = WebSiteData(self.new_path)
        self.assertEqual(data.title("index.html"), "Home")
        self.assertEqual(data.title("missing.html"), "")

    # -----------------------------------------------------------------------

    def test_has_header(self):
        data = WebSiteData(self.new_path)
        self.assertTrue(data.has_header("index.html"))
        self.assertFalse(data.has_header("about.html"))
        self.assertFalse(data.has_header("missing.html"))

    # -----------------------------------------------------------------------

    def test_has_footer(self):
        data = WebSiteData(self.new_path)
        self.assertFalse(data.has_footer("index.html"))
        self.assertTrue(data.has_footer("about.html"))
        self.assertFalse(data.has_footer("missing.html"))

    # -----------------------------------------------------------------------

    def test_is_page(self):
        """Test that is_page returns True for existing pages and False otherwise."""
        data = WebSiteData(self.new_path)
        self.assertTrue(data.is_page("index.html"))
        self.assertFalse(data.is_page("missing.html"))

    # -----------------------------------------------------------------------

    def test_dunder_contains(self):
        data = WebSiteData(self.new_path)
        self.assertIn("index.html", data)
        self.assertNotIn("unknown.html", data)

    # -----------------------------------------------------------------------

    def test_dunder_len(self):
        data = WebSiteData(self.new_path)
        self.assertEqual(len(data), 2)

    # -----------------------------------------------------------------------

    def test_dunder_iter(self):
        data = WebSiteData(self.new_path)
        self.assertListEqual(list(data), ["index.html", "about.html"] )

    # -----------------------------------------------------------------------

    def test_dunder_format(self):
        data = WebSiteData(self.new_path)
        self.assertEqual(format(data), str(data))

    # -----------------------------------------------------------------------

    def test_bake_response(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        os.mkdir(os.path.join(folder, "html"))
        with open(os.path.join(folder, "html", "index.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>Home.</p>")
        data = WebSiteData(self.new_path)
        page = data.bake_response("index.html", default=folder)
        self.assertIsInstance(page, WebSiteResponse)
        self.assertIn("<p>Home.</p>", page.bake(dict()))
        self.assertIsNone(data.bake_response("missing.html", default=folder))

    # -----------------------------------------------------------------------

    def test_whakerpy_section_not_a_dict_raises(self):
        with self.assertRaises(TypeError):
            WebSiteData(self._write_config(["not", "a", "dict"]))

    # -----------------------------------------------------------------------

    def test_invalid_json_raises(self):
        fd, path = tempfile.mkstemp(suffix='.json')
        self.addCleanup(os.remove, path)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write("{not valid json")
        with self.assertRaises(json.JSONDecodeError):
            WebSiteData(path)

    # -----------------------------------------------------------------------

    def test_missing_whakerpy_section_raises(self):
        # JSON without the top-level "WhakerPy" key
        fd, path = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump({"pagespath": "html", "pages": {}}, f)
        with self.assertRaises(ValueError):
            WebSiteData(path)
        os.remove(path)

    # -----------------------------------------------------------------------

    def test_missing_pagespath_raises(self):
        # JSON with "WhakerPy" section but without "pagespath"
        fd, path = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump({"WhakerPy": {"pages": {}}}, f)
        with self.assertRaises(ValueError):
            WebSiteData(path)
        os.remove(path)

    # -----------------------------------------------------------------------

    def test_missing_pages_raises(self):
        path = self._write_config({"pagespath": "html"})
        with self.assertRaises(ValueError):
            WebSiteData(path)

    # -----------------------------------------------------------------------

    def test_sections(self):
        signed_url = {"secret": "a-secret", "ttl": 60,
                      "protect": [{"prefix": "/p_", "suffix": ".html"}],
                      "querykeys": {"ts": "ts", "sig": "sig"}}
        section = {"pagespath": "html",
                   "pages": {},
                   "blacklist": ["SomeBot"],
                   "blacklistpath": ["/wp-admin"],
                   "banlist": {"file": "ban.json", "duration": 60},
                   "signedurl": signed_url,
                   "pagesduration": 120,
                   "staticspath": ["statics"]}
        data = WebSiteData(self._write_config(section))
        self.assertEqual(["SomeBot"], data.blacklist)
        self.assertEqual(["/wp-admin"], data.blacklist_path)
        self.assertEqual({"file": "ban.json", "duration": 60}, data.banlist)
        self.assertEqual(signed_url, data.signed_url)
        self.assertEqual(120, data.pagesduration)
        self.assertEqual(["statics"], data.staticspath)

    # -----------------------------------------------------------------------

    def test_default_values(self):
        data = WebSiteData(self.new_path)
        self.assertEqual("No description provided.", data.description())
        self.assertEqual("", data.icon())
        self.assertEqual("NoName", data.name())

    # -----------------------------------------------------------------------

    def test_short_description(self):
        section = {"pagespath": "html",
                   "pages": {"index.html": {"main": "index.htm", "description": "  The home page.  "},
                             "long.html": {"main": "long.htm", "description": "A" * 200},
                             "about.html": {"main": "about.htm"}}}
        data = WebSiteData(self._write_config(section))
        self.assertEqual("The home page.", data.short_description("index.html"))
        self.assertEqual("A" * 160, data.short_description("long.html"))
        self.assertEqual("", data.short_description("about.html"))
        self.assertEqual("", data.short_description("missing.html"))

    # -----------------------------------------------------------------------

    def test_create_pages(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        os.mkdir(os.path.join(folder, "html"))
        with open(os.path.join(folder, "html", "index.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>Home.</p>")
        with open(os.path.join(folder, "html", "about.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>About.</p>")

        data = WebSiteData(self.new_path)
        pages = data.create_pages(default_path=folder)
        self.assertEqual(["index.html", "about.html"], list(pages))
        self.assertIsInstance(pages["index.html"], WebSiteResponse)
        self.assertIsInstance(pages["about.html"], WebSiteResponse)
        self.assertEqual(os.path.join(folder, "html", "index.htm"), pages["index.html"].page())
        self.assertIn("<p>Home.</p>", pages["index.html"].bake(dict()))
        self.assertIn("<p>About.</p>", pages["about.html"].bake(dict()))

    # -----------------------------------------------------------------------

    def test_create_pages_without_default_path(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        os.mkdir(os.path.join(folder, "html"))
        with open(os.path.join(folder, "html", "index.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>Home.</p>")
        with open(os.path.join(folder, "html", "about.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>About.</p>")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder)

        data = WebSiteData(self.new_path)
        pages = data.create_pages()
        self.assertEqual(os.path.join("html", "index.htm"), pages["index.html"].page())
        self.assertIn("<p>Home.</p>", pages["index.html"].bake(dict()))

    # -----------------------------------------------------------------------

    def test_create_pages_share_one_tree(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        os.mkdir(os.path.join(folder, "html"))
        with open(os.path.join(folder, "html", "index.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>Home.</p>")
        with open(os.path.join(folder, "html", "about.htm"), "w", encoding="utf-8") as fp:
            fp.write("<p>About.</p>")

        data = WebSiteData(self.new_path)
        pages = data.create_pages(default_path=folder)
        self.assertIs(pages["index.html"]._htree, pages["about.html"]._htree)

    # -----------------------------------------------------------------------

    def _write_config(self, section):
        """Write a JSON configuration file with the given WhakerPy section.

        :param section: (dict) Content of the "WhakerPy" section
        :return: (str) Path of the JSON file, removed at the end of the test

        """
        fd, path = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump({"WhakerPy": section}, f)
        self.addCleanup(os.remove, path)
        return path

    # -----------------------------------------------------------------------

if __name__ == '__main__':
    unittest.main()




