"""
:filename: tests.test_messages.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the error messages of WhakerPy.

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

from whakerpy.messages import error

# ---------------------------------------------------------------------------


class TestMessages(unittest.TestCase):

    def test_known_identifier(self):
        self.assertEqual(":ERROR 0377: Invalid HTTPD status code value '{!s:s}'.", error(377))

    # -----------------------------------------------------------------------

    def test_unknown_identifier(self):
        self.assertEqual(":ERROR 0001: ", error(1))

    # -----------------------------------------------------------------------

    def test_identifier_is_not_an_integer(self):
        self.assertEqual(":ERROR abc: ", error("abc"))


# ---------------------------------------------------------------------------


if __name__ == "__main__":
    unittest.main()
