"""
:filename: tests.webapp.test_webresponse.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the WebSiteResponse in package webapp.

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
import threading
import unittest

from whakerpy.htmlmaker import HTMLTree
from whakerpy.webapp.webresponse import WebSiteResponse

# ---------------------------------------------------------------------------


def is_locked(lock) -> bool:
    """Return True if another thread can't acquire the given lock."""
    acquired = list()

    def try_to_acquire():
        acquired.append(lock.acquire(blocking=False))
        if acquired[0] is True:
            lock.release()

    thread = threading.Thread(target=try_to_acquire)
    thread.start()
    thread.join()
    return acquired[0] is False

# ---------------------------------------------------------------------------


class _LockResponse(WebSiteResponse):
    """A response which looks at its lock when its body main is loaded."""

    def _bake(self):
        self.locked = is_locked(self.get_lock())
        super(_LockResponse, self)._bake()

# ---------------------------------------------------------------------------


class TestWebSiteResponse(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.filename = os.path.join(self.folder, "index.htm")
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("<p>First content.</p>")

    def tearDown(self):
        shutil.rmtree(self.folder)

    # -----------------------------------------------------------------------

    def test_init(self):
        tree = HTMLTree("home")
        response = WebSiteResponse(self.filename, tree)
        self.assertEqual(self.filename, response.name)
        self.assertEqual(200, response.status.code)
        self.assertEqual("<p>First content.</p>", tree.body_main.get_value())

    # -----------------------------------------------------------------------

    def test_init_holds_the_lock(self):
        response = _LockResponse(self.filename)
        self.assertTrue(response.locked)
        self.assertFalse(is_locked(response.get_lock()))

    # -----------------------------------------------------------------------

    def test_init_with_several_lines(self):
        content = "<p>First line.</p>\n<pre>\n  An indented line.\nA line.\n</pre>\n"
        with open(self.filename, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(content)

        tree = HTMLTree("home")
        WebSiteResponse(self.filename, tree)
        self.assertEqual(content, tree.body_main.get_value())

    # -----------------------------------------------------------------------

    def test_init_keeps_the_line_endings(self):
        content = "<p>First line.</p>\r\n<p>Second line.</p>\r\n"
        with open(self.filename, "w", encoding="utf-8", newline="") as fp:
            fp.write(content)

        tree = HTMLTree("home")
        WebSiteResponse(self.filename, tree)
        self.assertEqual(content, tree.body_main.get_value())

    # -----------------------------------------------------------------------

    def test_init_default_name(self):
        with open(os.path.join(self.folder, "index.html"), "w", encoding="utf-8") as fp:
            fp.write("<p>Default page.</p>")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.folder)

        response = WebSiteResponse()
        self.assertEqual("index.html", response.page())
        self.assertIn("<p>Default page.</p>", response.bake(dict()))

    # -----------------------------------------------------------------------

    def test_page(self):
        response = WebSiteResponse(self.filename)
        self.assertEqual(self.filename, response.page())

    # -----------------------------------------------------------------------

    def test_bake(self):
        tree = HTMLTree("home")
        response = WebSiteResponse(self.filename, tree)
        tree.body_main.element("p", value="A child of the main.")
        response.status.code = 404
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("<p>Second content.</p>")

        html = response.bake(dict())
        self.assertEqual(200, response.status.code)
        self.assertEqual(0, tree.body_main.children_size())
        self.assertIn("<p>Second content.</p>", html)
        self.assertNotIn("First content.", html)
        self.assertNotIn("A child of the main.", html)

    # -----------------------------------------------------------------------

    def test_bake_with_a_shared_tree(self):
        other_filename = os.path.join(self.folder, "other.htm")
        with open(other_filename, "w", encoding="utf-8") as fp:
            fp.write("<p>Other content.</p>")

        tree = HTMLTree("home")
        index = WebSiteResponse(self.filename, tree)
        other = WebSiteResponse(other_filename, tree)

        html = index.bake(dict())
        self.assertIn("<p>First content.</p>", html)
        self.assertNotIn("Other content.", html)

        html = other.bake(dict())
        self.assertIn("<p>Other content.</p>", html)
        self.assertNotIn("First content.", html)
