"""
:filename: tests.httpd.test_treeerror.py
:author: Brigitte Bigi
:contact:  contact@sppas.org
:summary: Tests of the HTML page of an HTTP error.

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

from whakerpy.httpd.hstatus import HTTPDStatus
from whakerpy.httpd.treeerror import HTMLTreeError

# ---------------------------------------------------------------------------


class TestTreeError(unittest.TestCase):

    def test_identifier(self):
        tree = HTMLTreeError(HTTPDStatus(404))
        self.assertEqual("tree_404", tree.identifier)

    # -----------------------------------------------------------------------

    def test_title(self):
        tree = HTMLTreeError(HTTPDStatus(404))
        self.assertEqual("404 : Not Found", tree.head.get_child("title").get_value())

    # -----------------------------------------------------------------------

    def test_heading(self):
        tree = HTMLTreeError(HTTPDStatus(404))
        h1 = tree.body_main.get_nidx_child(0)
        self.assertEqual("h1", h1.tag)
        self.assertEqual("404 : Not Found", h1.get_value())
