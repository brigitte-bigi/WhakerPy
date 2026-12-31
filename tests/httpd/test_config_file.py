"""
:filename: tests.httpd.test_config_file.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests of the JSON configuration file of a web site.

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
import tempfile
import unittest

from whakerpy.httpd import ConfigFile

# ---------------------------------------------------------------------------


class TestConfigFile(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "webapp.json")

    # -----------------------------------------------------------------------

    def write(self, text: str) -> None:
        """Write the content of the configuration file."""
        with open(self.path, "w", encoding="utf-8") as fp:
            fp.write(text)

    # -----------------------------------------------------------------------

    def test_get_section(self):
        section = {"pagespath": "\u00e9t\u00e9", "pages": {}}
        self.write(json.dumps({"WhakerPy": section, "Other": {"a": 1}}, ensure_ascii=False))
        self.assertEqual(section, ConfigFile(self.path).get_section())

    # -----------------------------------------------------------------------

    def test_missing_file_raises(self):
        with self.assertRaises(OSError):
            ConfigFile(self.path).get_section()

    # -----------------------------------------------------------------------

    def test_invalid_json_raises(self):
        self.write("{not valid json")
        with self.assertRaises(json.JSONDecodeError) as raised:
            ConfigFile(self.path).get_section()
        self.assertIn(self.path, str(raised.exception))

    # -----------------------------------------------------------------------

    def test_wrong_section_raises(self):
        self.write('{"pages": {}}')
        with self.assertRaises(KeyError):
            ConfigFile(self.path).get_section()
        self.write('{"WhakerPy": ["not", "a", "dict"]}')
        with self.assertRaises(TypeError):
            ConfigFile(self.path).get_section()

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
