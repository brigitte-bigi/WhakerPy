"""
:filename: tests.httpd.test_hbanlist.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the BanList manager in package httpd.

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

import logging
import os
import shutil
import tempfile
import time
import unittest

from whakerpy.httpd.hbanlist import BanList

# ---------------------------------------------------------------------------


class TestBanList(unittest.TestCase):

    def setUp(self):
        fd, self.filename = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        os.remove(self.filename)

    def tearDown(self):
        if os.path.exists(self.filename) is True:
            os.remove(self.filename)

    def banlist(self, duration: int = 60) -> BanList:
        b = BanList()
        b.configure({"banlist": {"file": self.filename, "duration": duration}})
        return b

    # -----------------------------------------------------------------------

    def test_configure_returns_the_settings(self):
        b = BanList()
        cfg = b.configure({"banlist": {"file": self.filename, "duration": 60}})
        self.assertEqual(cfg, {"file": self.filename, "duration": 60})

    # -----------------------------------------------------------------------

    def test_configure_missing_key_disables(self):
        b = BanList()
        cfg = b.configure({})
        self.assertEqual(cfg, {"file": "", "duration": 0})
        b.add("192.0.2.4")
        self.assertFalse(b.match("192.0.2.4"))
        self.assertFalse(os.path.exists(self.filename))

    # -----------------------------------------------------------------------

    def test_configure_not_a_dict_raises(self):
        b = BanList()
        with self.assertRaises(TypeError):
            b.configure({"banlist": ["not", "a", "dict"]})

    # -----------------------------------------------------------------------

    def test_configure_missing_file_raises(self):
        b = BanList()
        with self.assertRaises(ValueError):
            b.configure({"banlist": {"duration": 60}})

    # -----------------------------------------------------------------------

    def test_configure_wrong_duration_raises(self):
        b = BanList()
        with self.assertRaises(ValueError):
            b.configure({"banlist": {"file": self.filename, "duration": 0}})
        with self.assertRaises(ValueError):
            b.configure({"banlist": {"file": self.filename, "duration": "two hours"}})

    # -----------------------------------------------------------------------

    def test_add_then_match(self):
        b = self.banlist()
        self.assertFalse(b.match("192.0.2.4"))
        b.add("192.0.2.4")
        self.assertTrue(b.match("192.0.2.4"))
        self.assertFalse(b.match("192.0.2.5"))

    # -----------------------------------------------------------------------

    def test_match_is_an_exact_comparison(self):
        b = self.banlist()
        b.add("1.2.3.4")
        self.assertTrue(b.match("1.2.3.4"))
        self.assertFalse(b.match("11.2.3.45"))

    # -----------------------------------------------------------------------

    def test_add_is_shared_by_two_instances(self):
        self.banlist().add("192.0.2.4")
        self.assertTrue(self.banlist().match("192.0.2.4"))

    # -----------------------------------------------------------------------

    def test_match_ignores_an_expired_address(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("192.0.2.4 1.0\n")
        b = self.banlist()
        self.assertFalse(b.match("192.0.2.4"))

    # -----------------------------------------------------------------------

    def test_match_cleans_the_expired_addresses(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("192.0.2.4 1.0\n")
            fp.write("192.0.2.5 1.0\n")
        b = self.banlist()
        self.assertFalse(b.match("192.0.2.4"))
        with open(self.filename, "r", encoding="utf-8") as fp:
            self.assertEqual(fp.read(), "")

    # -----------------------------------------------------------------------

    def test_match_cleans_an_invalid_line(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("192.0.2.4\n")
            fp.write("192.0.2.6 not-a-time\n")
        b = self.banlist()
        self.assertFalse(b.match("192.0.2.4"))
        with open(self.filename, "r", encoding="utf-8") as fp:
            self.assertEqual(fp.read(), "")

    # -----------------------------------------------------------------------

    def test_match_leaves_a_clean_file_untouched(self):
        b = self.banlist()
        b.add("192.0.2.4")
        with open(self.filename, "r", encoding="utf-8") as fp:
            before = fp.read()
        self.assertTrue(b.match("192.0.2.4"))
        with open(self.filename, "r", encoding="utf-8") as fp:
            self.assertEqual(fp.read(), before)

    # -----------------------------------------------------------------------

    def test_add_drops_the_expired_addresses(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("192.0.2.4 1.0\n")
        b = self.banlist()
        b.add("192.0.2.5")
        with open(self.filename, "r", encoding="utf-8") as fp:
            lines = fp.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("192.0.2.5 "))

    # -----------------------------------------------------------------------

    def test_match_ignores_an_invalid_line(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("\n")
            fp.write("192.0.2.4\n")
            fp.write("192.0.2.6 not-a-time\n")
        b = self.banlist()
        self.assertFalse(b.match("192.0.2.4"))
        self.assertFalse(b.match("192.0.2.6"))

    # -----------------------------------------------------------------------

    def test_empty_address_is_never_banned(self):
        b = self.banlist()
        b.add("")
        self.assertFalse(b.match(""))

    # -----------------------------------------------------------------------

    def test_not_a_string_raises(self):
        b = self.banlist()
        with self.assertRaises(TypeError):
            b.match(123)
        with self.assertRaises(TypeError):
            b.add(123)

    # -----------------------------------------------------------------------

    def test_configure_missing_duration_raises(self):
        b = BanList()
        with self.assertRaises(ValueError):
            b.configure({"banlist": {"file": self.filename}})

    # -----------------------------------------------------------------------

    def test_configure_duration_of_one_second(self):
        b = BanList()
        cfg = b.configure({"banlist": {"file": self.filename, "duration": 1}})
        self.assertEqual(cfg, {"file": self.filename, "duration": 1})

    # -----------------------------------------------------------------------

    def test_match_cleans_only_the_expired_addresses(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("192.0.2.4 1.0\n")
            fp.write("192.0.2.5 " + str(time.time()) + "\n")
        b = self.banlist()
        self.assertTrue(b.match("192.0.2.5"))
        with open(self.filename, "r", encoding="utf-8") as fp:
            lines = fp.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("192.0.2.5 "))

    # -----------------------------------------------------------------------

    def test_match_does_not_rewrite_a_clean_file(self):
        b = self.banlist()
        b.add("192.0.2.4")
        before = os.stat(self.filename).st_ino
        self.assertTrue(b.match("192.0.2.4"))
        self.assertEqual(os.stat(self.filename).st_ino, before)

    # -----------------------------------------------------------------------

    def test_match_reads_the_lines_after_an_invalid_one(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("\n")
            fp.write("192.0.2.6 not-a-time\n")
            fp.write("192.0.2.4 " + str(time.time()) + "\n")
        b = self.banlist()
        self.assertTrue(b.match("192.0.2.4"))

    # -----------------------------------------------------------------------

    def test_add_keeps_the_addresses_already_banned(self):
        b = self.banlist()
        b.add("192.0.2.4")
        b.add("192.0.2.5")
        self.assertTrue(b.match("192.0.2.4"))
        self.assertTrue(b.match("192.0.2.5"))

    # -----------------------------------------------------------------------

    def test_add_leaves_no_temporary_file_when_the_file_cant_be_written(self):
        folder = tempfile.mkdtemp()
        try:
            filename = os.path.join(folder, "banlist")
            os.mkdir(filename)
            b = BanList()
            b.configure({"banlist": {"file": filename, "duration": 60}})
            with self.assertLogs(level="ERROR"):
                b.add("192.0.2.4")
            self.assertEqual(os.listdir(folder), ["banlist"])
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_add_on_a_disabled_list_does_nothing(self):
        b = BanList()
        b.configure({})
        with self.assertLogs(level="INFO") as captured:
            logging.info("no other message")
            b.add("192.0.2.4")
        self.assertEqual(captured.output, ["INFO:root:no other message"])

    # -----------------------------------------------------------------------

    def test_add_of_an_empty_address_writes_nothing(self):
        b = self.banlist()
        b.add("")
        self.assertFalse(os.path.exists(self.filename))

    # -----------------------------------------------------------------------

    def test_an_address_of_one_character_is_banned(self):
        b = self.banlist()
        b.add("x")
        self.assertTrue(b.match("x"))

    # -----------------------------------------------------------------------

    def test_match_at_the_end_of_the_duration(self):
        with open(self.filename, "w", encoding="utf-8") as fp:
            fp.write("192.0.2.4 1000000.0\n")
        b = self.banlist(60)
        real_time = time.time
        try:
            time.time = lambda: 1000060.0
            self.assertTrue(b.match("192.0.2.4"))
            time.time = lambda: 1000061.0
            self.assertFalse(b.match("192.0.2.4"))
        finally:
            time.time = real_time

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
