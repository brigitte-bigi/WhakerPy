"""
:filename: tests.httpd.test_hsignedurl.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the SignedURL manager in package httpd.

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
import time
import unittest

from whakerpy.httpd.hsignedurl import SignedURL

# ---------------------------------------------------------------------------


class TestSignedURL(unittest.TestCase):

    def setUp(self):
        self.config = {
            "signedurl": {
                "secret": "top-secret",
                "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        }

    # -----------------------------------------------------------------------

    def test_configure(self):
        signer = SignedURL()
        settings = signer.configure(self.config)
        self.assertEqual(settings["ttl"], 60)
        self.assertEqual(settings["protect"], [{"prefix": "/private/", "suffix": ""}])

    # -----------------------------------------------------------------------

    def test_get_query_keys(self):
        signer = SignedURL()
        self.assertEqual(("", ""), signer.get_query_keys())
        self.config["signedurl"]["querykeys"] = {"ts": "t", "sig": "s"}
        signer.configure(self.config)
        self.assertEqual(("t", "s"), signer.get_query_keys())

    # -----------------------------------------------------------------------

    def test_configure_pagettl(self):
        signer = SignedURL()
        self.config["signedurl"]["pagettl"] = 3600
        settings = signer.configure(self.config)
        self.assertEqual(settings["ttl"], 60)
        self.assertEqual(settings["pagettl"], 3600)

    # -----------------------------------------------------------------------

    def test_configure_missing_pagettl_is_the_ttl(self):
        signer = SignedURL()
        settings = signer.configure(self.config)
        self.assertEqual(settings["pagettl"], 60)

    # -----------------------------------------------------------------------

    def test_configure_wrong_pagettl_raises(self):
        signer = SignedURL()
        self.config["signedurl"]["pagettl"] = 59
        with self.assertRaises(ValueError):
            signer.configure(self.config)
        self.config["signedurl"]["pagettl"] = "3600"
        with self.assertRaises(TypeError):
            signer.configure(self.config)
        self.config["signedurl"]["pagettl"] = None
        with self.assertRaises(TypeError):
            signer.configure(self.config)

    # -----------------------------------------------------------------------

    def test_configure_disabled_when_key_missing(self):
        signer = SignedURL()
        settings = signer.configure({})
        self.assertIsNone(settings["ttl"])
        self.assertIsNone(settings["pagettl"])
        self.assertEqual(settings["protect"], [])
        with self.assertRaises(ValueError):
            signer.sign("/text.html")

    # -----------------------------------------------------------------------

    def test_configure_not_a_dict_raises(self):
        signer = SignedURL()
        with self.assertRaises(TypeError):
            signer.configure({"signedurl": "not-a-dict"})

    # -----------------------------------------------------------------------

    def test_configure_missing_secret_raises(self):
        signer = SignedURL()
        with self.assertRaises((TypeError, ValueError)):
            signer.configure({"signedurl": {"ttl": 60, "protect": []}})

    # -----------------------------------------------------------------------

    def test_configure_missing_ttl_raises(self):
        signer = SignedURL()
        with self.assertRaises((TypeError, ValueError)):
            signer.configure({"signedurl": {"secret": "s", "protect": []}})

    # -----------------------------------------------------------------------

    def test_configure_protect_not_a_list_raises(self):
        signer = SignedURL()
        with self.assertRaises(ValueError):
            signer.configure({"signedurl": {"secret": "s", "ttl": 60, "protect": "nope"}})

    # -----------------------------------------------------------------------

    def test_configure_custom_query_keys(self):
        signer = SignedURL()
        cfg = {
            "signedurl": {
                "secret": "s", "ttl": 60, "protect": [],
                "querykeys": {"ts": "t", "sig": "s2"}
            }
        }
        signer.configure(cfg)
        signed = signer.sign("/text.html")
        self.assertIn("t=", signed)
        self.assertIn("s2=", signed)

    # -----------------------------------------------------------------------

    def test_match_protect(self):
        signer = SignedURL()
        self.config["signedurl"]["protect"] = [{"prefix": "/private/", "suffix": ".html"}]
        signer.configure(self.config)
        self.assertTrue(signer.match_protect("/private/page.html"))
        self.assertFalse(signer.match_protect("/private/page.js"))
        self.assertFalse(signer.match_protect("/public/page.html"))

    # -----------------------------------------------------------------------

    def test_match_protect_whatever_the_spelling(self):
        signer = SignedURL()
        self.config["signedurl"]["protect"] = [{"prefix": "/private/", "suffix": ".html"}]
        signer.configure(self.config)
        spellings = ["/./private/page.html",
                     "/x/../private/page.html",
                     "//private/page.html",
                     "private/page.html",
                     "/private/./page.html"]
        for path in spellings:
            self.assertTrue(signer.match_protect(path), path)

    # -----------------------------------------------------------------------

    def test_verify_whatever_the_spelling(self):
        signer = SignedURL()
        signer.configure(self.config)
        signed = signer.sign("/private/page.html")
        path, query = signed.split("?", 1)
        self.assertTrue(signer.verify("/./private/page.html", query))
        self.assertTrue(signer.verify("/x/../private/page.html", query))

    # -----------------------------------------------------------------------

    def test_match_protect_ignores_invalid_rules(self):
        signer = SignedURL()
        self.config["signedurl"]["protect"] = ["not-a-dict", {"prefix": 1, "suffix": 2}]
        signer.configure(self.config)
        self.assertFalse(signer.match_protect("/private/page.html"))

    # -----------------------------------------------------------------------

    def test_match_protect_wrong_types_raise(self):
        signer = SignedURL()
        with self.assertRaises(TypeError):
            signer.match_protect(123)

    # -----------------------------------------------------------------------

    def test_sign_and_verify_round_trip(self):
        signer = SignedURL()
        signer.configure(self.config)
        signed = signer.sign("/private/page.html")
        path, query = signed.split("?", 1)
        self.assertEqual(path, "/private/page.html")
        self.assertTrue(signer.verify(path, query))

    # -----------------------------------------------------------------------

    def test_sign_not_configured_raises(self):
        signer = SignedURL()
        with self.assertRaises(ValueError):
            signer.sign("/page.html")

    # -----------------------------------------------------------------------

    def test_sign_invalid_path_raises(self):
        signer = SignedURL()
        signer.configure(self.config)
        with self.assertRaises(ValueError):
            signer.sign("")

    # -----------------------------------------------------------------------

    def test_configure_invalid_ttl_raises(self):
        signer = SignedURL()
        self.config["signedurl"]["ttl"] = 0
        with self.assertRaises((TypeError, ValueError)):
            signer.configure(self.config)
        self.config["signedurl"]["ttl"] = "60"
        with self.assertRaises(TypeError):
            signer.configure(self.config)

    # -----------------------------------------------------------------------

    def test_verify_not_configured_raises(self):
        signer = SignedURL()
        with self.assertRaises(ValueError):
            signer.verify("/page.html", "ts=1&sig=abc")

    # -----------------------------------------------------------------------

    def test_verify_wrong_types_raise(self):
        signer = SignedURL()
        signer.configure(self.config)
        with self.assertRaises(TypeError):
            signer.verify(123, "")
        with self.assertRaises(TypeError):
            signer.verify("/page.html", 123)

    # -----------------------------------------------------------------------

    def test_verify_missing_query_params(self):
        signer = SignedURL()
        signer.configure(self.config)
        self.assertFalse(signer.verify("/page.html", ""))
        self.assertFalse(signer.verify("/page.html", "ts=123"))
        self.assertFalse(signer.verify("/page.html", "sig=abc"))

    # -----------------------------------------------------------------------

    def test_verify_malformed_timestamp(self):
        signer = SignedURL()
        signer.configure(self.config)
        self.assertFalse(signer.verify("/page.html", "ts=notanumber&sig=abc"))

    # -----------------------------------------------------------------------

    def test_verify_tampered_signature(self):
        signer = SignedURL()
        signer.configure(self.config)
        signed = signer.sign("/private/page.html")
        path, query = signed.split("?", 1)
        tampered_query = query[:-1] + ("0" if query[-1] != "0" else "1")
        self.assertFalse(signer.verify(path, tampered_query))

    # -----------------------------------------------------------------------

    def test_verify_tampered_path(self):
        signer = SignedURL()
        signer.configure(self.config)
        signed = signer.sign("/private/page.html")
        _, query = signed.split("?", 1)
        self.assertFalse(signer.verify("/private/other.html", query))

    # -----------------------------------------------------------------------

    def test_verify_expired(self):
        signer = SignedURL()
        signer.configure(self.config)
        real_time = time.time
        try:
            time.time = lambda: real_time() - 120
            signed = signer.sign("/private/page.html")
        finally:
            time.time = real_time
        path, query = signed.split("?", 1)
        self.assertFalse(signer.verify(path, query))

    # -----------------------------------------------------------------------

    def test_verify_future_timestamp_rejected(self):
        signer = SignedURL()
        signer.configure(self.config)
        real_time = time.time
        try:
            time.time = lambda: real_time() + 120
            signed = signer.sign("/private/page.html")
        finally:
            time.time = real_time
        path, query = signed.split("?", 1)
        self.assertFalse(signer.verify(path, query))

    # -----------------------------------------------------------------------

    def test_load_missing_file_raises(self):
        signer = SignedURL()
        with self.assertRaises(IOError):
            signer.load("/no/such/file.json")

    # -----------------------------------------------------------------------

    def test_load_invalid_argument_types_raise(self):
        signer = SignedURL()
        with self.assertRaises((TypeError, ValueError)):
            signer.load(123)

    # -----------------------------------------------------------------------

    def test_load_json_file(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"WhakerPy": self.config}, f)
        try:
            signer = SignedURL()
            settings = signer.load(path)
            self.assertEqual(settings["ttl"], 60)
            signed = signer.sign("/private/page.html")
            path_part, query = signed.split("?", 1)
            self.assertTrue(signer.verify(path_part, query))
        finally:
            os.remove(path)

    # -----------------------------------------------------------------------

    def test_load_json_file_with_another_key(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"WhakerPy": {"mykey": self.config["signedurl"]}}, f)
        try:
            signer = SignedURL()
            settings = signer.load(path, "mykey")
            self.assertEqual(settings["ttl"], 60)
            signed = signer.sign("/private/page.html")
            path_part, query = signed.split("?", 1)
            self.assertTrue(signer.verify(path_part, query))
        finally:
            os.remove(path)

    # -----------------------------------------------------------------------

    def test_load_json_file_invalid_json_raises(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("{not valid json")
        try:
            signer = SignedURL()
            with self.assertRaises(ValueError):
                signer.load(path)
        finally:
            os.remove(path)

    # -----------------------------------------------------------------------

    def test_load_json_file_missing_whakerpy_section_raises(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.config, f)
        try:
            signer = SignedURL()
            with self.assertRaises(KeyError):
                signer.load(path)
        finally:
            os.remove(path)

    # -----------------------------------------------------------------------

    def test_load_json_file_whakerpy_not_a_dict_raises(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"WhakerPy": ["not", "a", "dict"]}, f)
        try:
            signer = SignedURL()
            with self.assertRaises(TypeError):
                signer.load(path)
        finally:
            os.remove(path)

    # -----------------------------------------------------------------------

    def test_check_ttl_seconds(self):
        with self.assertRaises(TypeError):
            SignedURL.check_ttl_seconds("60")
        with self.assertRaises(ValueError):
            SignedURL.check_ttl_seconds(0)
        with self.assertRaises(ValueError):
            SignedURL.check_ttl_seconds(-1)
        SignedURL.check_ttl_seconds(60)  # no raise

    # -----------------------------------------------------------------------

    def test_check_non_empty_string(self):
        with self.assertRaises(TypeError):
            SignedURL.check_non_empty_string(123)
        with self.assertRaises(ValueError):
            SignedURL.check_non_empty_string("")
        SignedURL.check_non_empty_string("ok")  # no raise

    # -----------------------------------------------------------------------

    def test_check_ttl_seconds_of_one_second(self):
        SignedURL.check_ttl_seconds(1)

    # -----------------------------------------------------------------------

    def test_configure_missing_secret_raises_value_error(self):
        signer = SignedURL()
        with self.assertRaises(ValueError):
            signer.configure({"signedurl": {"ttl": 60, "protect": [],
                                            "querykeys": {"ts": "ts", "sig": "sig"}}})

    # -----------------------------------------------------------------------

    def test_configure_missing_query_key_raises_value_error(self):
        signer = SignedURL()
        with self.assertRaises(ValueError):
            signer.configure({"signedurl": {"secret": "s", "ttl": 60, "protect": [],
                                            "querykeys": {"sig": "sig"}}})
        with self.assertRaises(ValueError):
            signer.configure({"signedurl": {"secret": "s", "ttl": 60, "protect": [],
                                            "querykeys": {"ts": "ts"}}})

    # -----------------------------------------------------------------------

    def test_configure_missing_query_keys_raises_on_a_configured_instance(self):
        signer = SignedURL()
        signer.configure(self.config)
        with self.assertRaises(ValueError):
            signer.configure({"signedurl": {"secret": "s", "ttl": 60, "protect": []}})
        with self.assertRaises(ValueError):
            signer.configure({"signedurl": {"secret": "s", "ttl": 60, "protect": [],
                                            "querykeys": {"sig": "sig"}}})

    # -----------------------------------------------------------------------

    def test_match_protect_reads_the_rule_after_an_invalid_one(self):
        signer = SignedURL()
        for wrong_rule in ("not-a-dict", {"prefix": 1, "suffix": ""}):
            self.config["signedurl"]["protect"] = [wrong_rule, {"prefix": "/private/", "suffix": ""}]
            signer.configure(self.config)
            self.assertTrue(signer.match_protect("/private/page.html"))

    # -----------------------------------------------------------------------

    def test_match_protect_without_prefix_or_suffix(self):
        signer = SignedURL()
        self.config["signedurl"]["protect"] = [{"suffix": ".pdf"}]
        signer.configure(self.config)
        self.assertTrue(signer.match_protect("/doc.pdf"))
        self.config["signedurl"]["protect"] = [{"prefix": "/private/"}]
        signer.configure(self.config)
        self.assertTrue(signer.match_protect("/private/page.html"))

    # -----------------------------------------------------------------------

    def test_sign_ignores_the_query_of_the_path(self):
        signer = SignedURL()
        signer.configure(self.config)
        signed = signer.sign("/private/page.html?lang=fr?x")
        path, query = signed.split("?", 1)
        self.assertEqual(path, "/private/page.html")
        self.assertTrue(signer.verify("/private/page.html", query))

    # -----------------------------------------------------------------------

    def test_verify_rejects_a_repeated_parameter(self):
        signer = SignedURL()
        signer.configure(self.config)
        signed = signer.sign("/private/page.html")
        path, query = signed.split("?", 1)
        ts_param, sig_param = query.split("&")
        self.assertFalse(signer.verify(path, ts_param + "&" + query))
        self.assertFalse(signer.verify(path, "ts=&" + query))

    # -----------------------------------------------------------------------

    def test_verify_at_the_end_of_the_ttl(self):
        signer = SignedURL()
        signer.configure(self.config)
        real_time = time.time
        try:
            time.time = lambda: 1000000.0
            signed = signer.sign("/private/page.html")
            path, query = signed.split("?", 1)
            time.time = lambda: 1000060.0
            self.assertTrue(signer.verify(path, query))
            time.time = lambda: 1000061.0
            self.assertFalse(signer.verify(path, query))
        finally:
            time.time = real_time

    # -----------------------------------------------------------------------

    def test_verify_open_page_at_the_end_of_the_pagettl(self):
        signer = SignedURL()
        self.config["signedurl"]["pagettl"] = 3600
        signer.configure(self.config)
        real_time = time.time
        try:
            time.time = lambda: 1000000.0
            path, query = signer.sign("/private/page.html").split("?", 1)
            time.time = lambda: 1003600.0
            self.assertFalse(signer.verify(path, query))
            self.assertTrue(signer.verify_open_page(path, query))
            time.time = lambda: 1003601.0
            self.assertFalse(signer.verify_open_page(path, query))
        finally:
            time.time = real_time

    # -----------------------------------------------------------------------

    def test_verify_open_page_not_configured_raises(self):
        with self.assertRaises(ValueError):
            SignedURL().verify_open_page("/page.html", "ts=1&sig=abc")

    # -----------------------------------------------------------------------

    def test_is_enabled(self):
        signer = SignedURL()
        self.assertFalse(signer.is_enabled())
        self.assertFalse(signer.match_protect("/private/page.html"))
        signer.configure(self.config)
        self.assertTrue(signer.is_enabled())
        self.config["signedurl"]["protect"] = []
        signer.configure(self.config)
        self.assertFalse(signer.is_enabled())
        signer.configure({})
        self.assertFalse(signer.is_enabled())

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
