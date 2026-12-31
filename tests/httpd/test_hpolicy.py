"""
:filename: tests.httpd.test_hpolicy.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the HTTPDPolicy in package httpd.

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

import html
import os
import shutil
import tempfile
import time
import unittest

from whakerpy.httpd.hutils import HTTPDHandlerUtils
from whakerpy.httpd.hpolicy import HTTPDPolicy
from whakerpy.httpd.hsignedurl import SignedURL

# ---------------------------------------------------------------------------


class TestHTTPDPolicy(unittest.TestCase):

    def setUp(self):
        self.policy = HTTPDPolicy()

    # -----------------------------------------------------------------------

    def test_configure_wrong_type_raises(self):
        with self.assertRaises(TypeError):
            self.policy.configure("not-a-dict")

    # -----------------------------------------------------------------------

    def test_configure_empty_disables_all(self):
        self.policy.configure({})
        allowed, content, status, mime_type = self.policy.check("/anything", "", {}, "")
        self.assertTrue(allowed)
        self.assertIsNone(content)
        self.assertIsNone(status)
        self.assertIsNone(mime_type)

    # -----------------------------------------------------------------------

    def test_configure_without_a_key_disables_its_policy(self):
        self.policy.configure({"blacklist": ["EvilBot"], "blacklistpath": ["/wp-login.php"]})
        self.policy.configure({})
        allowed, content, status, mime_type = self.policy.check(
            "/page.html", "", {"User-Agent": "EvilBot"}, "")
        self.assertTrue(allowed)
        allowed, content, status, mime_type = self.policy.check("/wp-login.php", "", {}, "")
        self.assertTrue(allowed)

    # -----------------------------------------------------------------------

    def test_configure_without_the_banlist_key_disables_the_ban(self):
        fd, filename = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        try:
            self.policy.configure({
                "blacklistpath": ["/wp-login.php"],
                "banlist": {"file": filename, "duration": 60}})
            self.policy.check("/wp-login.php", "", {}, "192.0.2.4")

            self.policy.configure({"blacklistpath": ["/wp-login.php"]})
            allowed, content, status, mime_type = self.policy.check(
                "/index.html", "", {}, "192.0.2.4")
            self.assertTrue(allowed)
        finally:
            os.remove(filename)

    # -----------------------------------------------------------------------

    def test_check_wrong_types_raise(self):
        self.policy.configure({})
        with self.assertRaises(TypeError):
            self.policy.check(123, "", {}, "")
        with self.assertRaises(TypeError):
            self.policy.check("/page.html", 123, {}, "")

    # -----------------------------------------------------------------------

    def test_check_blacklisted_path(self):
        self.policy.configure({"blacklistpath": ["/admin"]})
        allowed, content, status, mime_type = self.policy.check("/admin/panel", "", {}, "")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 403)
        self.assertIsNone(mime_type)
        self.assertEqual(content, b"")

    # -----------------------------------------------------------------------

    def test_check_blacklisted_user_agent(self):
        self.policy.configure({"blacklist": ["EvilBot"]})
        allowed, content, status, mime_type = self.policy.check(
            "/page.html", "", {"User-Agent": "Mozilla/5.0 EvilBot/1.0"}, "")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 403)

    # -----------------------------------------------------------------------

    def test_check_blacklisted_path_whatever_the_spelling(self):
        self.policy.configure({"blacklistpath": ["/wp-*", "/.git/", "/phpmyadmin"]})
        spellings = ["//wp-admin",
                     "/./wp-admin",
                     "/x/../wp-admin",
                     "/x/../.git/config",
                     "/./phpmyadmin/index.html",
                     "wp-admin"]
        for path in spellings:
            allowed, content, status, mime_type = self.policy.check(path, "", {}, "")
            self.assertFalse(allowed, path)
            self.assertEqual(status.code, 403)

    # -----------------------------------------------------------------------

    def test_check_not_blacklisted(self):
        self.policy.configure({"blacklistpath": ["/admin"]})
        allowed, content, status, mime_type = self.policy.check("/index.html", "", {}, "")
        self.assertTrue(allowed)
        self.assertIsNone(content)

    # -----------------------------------------------------------------------

    def test_check_agent_key_does_not_reject_a_path(self):
        self.policy.configure({"blacklist": ["/admin"]})
        allowed, content, status, mime_type = self.policy.check("/admin/panel", "", {}, "")
        self.assertTrue(allowed)
        self.assertIsNone(content)

    # -----------------------------------------------------------------------

    def test_check_path_key_does_not_reject_an_agent(self):
        self.policy.configure({"blacklistpath": ["EvilBot"]})
        allowed, content, status, mime_type = self.policy.check(
            "/page.html", "", {"User-Agent": "Mozilla/5.0 EvilBot/1.0"}, "")
        self.assertTrue(allowed)
        self.assertIsNone(content)

    # -----------------------------------------------------------------------

    def test_check_bans_the_address_of_a_forbidden_path(self):
        fd, filename = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        try:
            self.policy.configure({
                "blacklistpath": ["/wp-login.php"],
                "banlist": {"file": filename, "duration": 60}})

            # A forbidden path records the address of its client.
            allowed, content, status, mime_type = self.policy.check(
                "/wp-login.php", "", {}, "192.0.2.4")
            self.assertFalse(allowed)

            # Any other request of that address is rejected too.
            allowed, content, status, mime_type = self.policy.check(
                "/index.html", "", {}, "192.0.2.4")
            self.assertFalse(allowed)
            self.assertEqual(status.code, 403)

            # The request of another client is not.
            allowed, content, status, mime_type = self.policy.check(
                "/index.html", "", {}, "192.0.2.5")
            self.assertTrue(allowed)
        finally:
            os.remove(filename)

    # -----------------------------------------------------------------------

    def test_check_does_not_ban_without_the_banlist_key(self):
        self.policy.configure({"blacklistpath": ["/wp-login.php"]})
        allowed, content, status, mime_type = self.policy.check(
            "/wp-login.php", "", {}, "192.0.2.4")
        self.assertFalse(allowed)

        allowed, content, status, mime_type = self.policy.check(
            "/index.html", "", {}, "192.0.2.4")
        self.assertTrue(allowed)

    # -----------------------------------------------------------------------

    def test_check_logs_the_client_address(self):
        self.policy.configure({"blacklistpath": ["/wp-login.php"]})
        with self.assertLogs(level="WARNING") as captured:
            self.policy.check("/wp-login.php", "", {}, "198.51.100.7")
        self.assertIn("198.51.100.7", captured.output[0])

    # -----------------------------------------------------------------------

    def test_check_logs_the_relayed_address(self):
        self.policy.configure({"blacklist": ["EvilBot"]})
        with self.assertLogs(level="WARNING") as captured:
            self.policy.check("/index.html", "",
                              {"User-Agent": "EvilBot", "X-Forwarded-For": "203.0.113.9"},
                              "198.51.100.7")
        self.assertIn("198.51.100.7", captured.output[0])
        self.assertIn("203.0.113.9", captured.output[0])

    # -----------------------------------------------------------------------

    def test_check_logs_the_relayed_address_of_an_environ(self):
        self.policy.configure({"blacklistpath": ["/wp-login.php"]})
        with self.assertLogs(level="WARNING") as captured:
            self.policy.check("/wp-login.php", "",
                              {"HTTP_X_FORWARDED_FOR": "203.0.113.9"},
                              "198.51.100.7")
        self.assertIn("198.51.100.7", captured.output[0])
        self.assertIn("203.0.113.9", captured.output[0])

    # -----------------------------------------------------------------------

    def test_check_logs_no_relayed_address_without_the_header(self):
        self.policy.configure({"blacklistpath": ["/wp-login.php"]})
        with self.assertLogs(level="WARNING") as captured:
            self.policy.check("/wp-login.php", "", {}, "198.51.100.7")
        self.assertNotIn("X-Forwarded-For", captured.output[0])

    # -----------------------------------------------------------------------

    def test_check_logs_a_relayed_address_of_one_character(self):
        self.policy.configure({"blacklist": ["EvilBot"]})
        with self.assertLogs(level="WARNING") as captured:
            self.policy.check("/index.html", "",
                              {"User-Agent": "EvilBot", "X-Forwarded-For": "9"},
                              "198.51.100.7")
        self.assertIn("(X-Forwarded-For: 9)", captured.output[0])

    # -----------------------------------------------------------------------

    def test_check_file_without_a_config_file(self):
        self.policy.configure({})
        allowed, content, status, mime_type = self.policy.check_file("/any/file.html")
        self.assertTrue(allowed)
        self.assertIsNone(content)
        self.assertIsNone(status)

    # -----------------------------------------------------------------------

    def test_check_file_refuses_the_config_file(self):
        fd, filename = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            self.policy.configure({"config_file": filename})
            allowed, content, status, mime_type = self.policy.check_file(filename)
            self.assertFalse(allowed)
            self.assertEqual(status.code, 403)
            self.assertEqual(content, b"")
            self.assertIsNone(mime_type)
        finally:
            os.remove(filename)

    # -----------------------------------------------------------------------

    def test_check_file_refuses_the_entry_file(self):
        fd, filename = tempfile.mkstemp(suffix=".py")
        os.close(fd)
        try:
            self.policy.configure({"entry_file": filename})
            allowed, content, status, mime_type = self.policy.check_file(filename)
            self.assertFalse(allowed)
            self.assertEqual(status.code, 403)
            self.assertEqual(content, b"")
        finally:
            os.remove(filename)

    # -----------------------------------------------------------------------

    def test_check_file_refuses_any_spelling_of_the_config_file(self):
        fd, filename = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        folder = os.path.dirname(filename)
        name = os.path.basename(filename)
        try:
            self.policy.configure({"config_file": filename})
            spellings = [os.path.join(folder, ".", name),
                         os.path.join(folder, "sub", "..", name),
                         folder + "//" + name]
            for spelling in spellings:
                allowed, content, status, mime_type = self.policy.check_file(spelling)
                self.assertFalse(allowed, spelling)
                self.assertEqual(status.code, 403)
        finally:
            os.remove(filename)

    # -----------------------------------------------------------------------

    def test_check_file_serves_another_file(self):
        fd, filename = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            self.policy.configure({"config_file": filename})
            allowed, content, status, mime_type = self.policy.check_file(filename + ".html")
            self.assertTrue(allowed)
            self.assertIsNone(content)
        finally:
            os.remove(filename)

    # -----------------------------------------------------------------------

    def test_check_file_serves_the_root_of_the_web_site(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder})
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "index.html"))
            self.assertTrue(allowed)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_refuses_a_sub_folder_without_the_key(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder})
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "statics", "style.css"))
            self.assertFalse(allowed)
            self.assertEqual(status.code, 403)
            self.assertEqual(content, b"")
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_serves_a_declared_folder(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder,
                                   "staticspath": ["statics"]})
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "statics", "style.css"))
            self.assertTrue(allowed)
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "statics", "css", "deeper.css"))
            self.assertTrue(allowed)
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "other", "style.css"))
            self.assertFalse(allowed)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_ignores_an_empty_folder_name(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder,
                                   "staticspath": [""]})
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "statics", "style.css"))
            self.assertFalse(allowed)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_serves_a_folder_of_one_character(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder,
                                   "staticspath": ["s"]})
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "s", "style.css"))
            self.assertTrue(allowed)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_ignores_a_folder_name_which_is_not_a_string(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder,
                                   "staticspath": [5, "statics"]})
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "statics", "style.css"))
            self.assertTrue(allowed)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_refuses_a_hidden_file_of_the_root(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder,
                                   "staticspath": ["statics"]})
            for name in (".env", ".npmrc", ".DS_Store"):
                allowed, content, status, mime_type = self.policy.check_file(
                    os.path.join(folder, name))
                self.assertFalse(allowed, name)
                self.assertEqual(status.code, 403)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_serves_a_hidden_file_of_a_declared_folder(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder,
                                   "staticspath": ["statics"]})
            allowed, content, status, mime_type = self.policy.check_file(
                os.path.join(folder, "statics", ".hidden.css"))
            self.assertTrue(allowed)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_refuses_out_of_the_web_site(self):
        folder = tempfile.mkdtemp()
        try:
            self.policy.configure({"static_root": folder,
                                   "staticspath": ["statics"]})
            for filepath in (os.path.join(folder, "..", "..", "etc", "passwd"),
                             "/etc/passwd",
                             os.path.join(folder, "statics", "..", "..", "etc", "passwd")):
                allowed, content, status, mime_type = self.policy.check_file(filepath)
                self.assertFalse(allowed, filepath)
                self.assertEqual(status.code, 403)
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_staticspath_not_a_list_raises(self):
        folder = tempfile.mkdtemp()
        try:
            with self.assertRaises(TypeError):
                self.policy.configure({"static_root": folder,
                                       "staticspath": "statics"})
        finally:
            shutil.rmtree(folder)

    # -----------------------------------------------------------------------

    def test_check_file_not_a_string_raises(self):
        self.policy.configure({})
        with self.assertRaises(TypeError):
            self.policy.check_file(123)

    # -----------------------------------------------------------------------

    def test_check_client_address_not_a_string_raises(self):
        self.policy.configure({})
        with self.assertRaises(TypeError):
            self.policy.check("/page.html", "", {}, 123)

    # -----------------------------------------------------------------------

    def test_check_signed_url_required_and_missing(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t",
                "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        allowed, content, status, mime_type = self.policy.check("/private/doc.html", "", {}, "")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 404)
        self.assertEqual(mime_type, "text/html")

    # -----------------------------------------------------------------------

    def test_check_signed_url_required_whatever_the_spelling(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t",
                "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        spellings = ["/./private/doc.html",
                     "/x/../private/doc.html",
                     "//private/doc.html"]
        for path in spellings:
            allowed, content, status, mime_type = self.policy.check(path, "", {}, "")
            self.assertFalse(allowed, path)
            self.assertEqual(status.code, 404)

    # -----------------------------------------------------------------------

    def test_check_signed_url_valid(self):
        cfg = {
            "signedurl": {
                "secret": "s3cr3t",
                "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        }
        self.policy.configure(cfg)
        signer = SignedURL()
        signer.configure(cfg)
        signed = signer.sign("/private/doc.html", 60)
        path, query = signed.split("?", 1)
        allowed, content, status, mime_type = self.policy.check(path, query, {}, "")
        self.assertTrue(allowed)
        self.assertIsNone(content)

    # -----------------------------------------------------------------------

    def signed_policy(self, cfg, age):
        """Configure the policy, and return a path and its query signed some seconds ago."""
        self.policy.configure({"signedurl": cfg})
        signer = SignedURL()
        signer.configure({"signedurl": cfg})
        real_time = time.time
        try:
            time.time = lambda: real_time() - age
            signed = signer.sign("/private/doc.html", 60)
        finally:
            time.time = real_time
        return signed.split("?", 1)

    # -----------------------------------------------------------------------

    def test_check_signed_url_lifetime_of_an_open_page(self):
        cfg = {"secret": "s3cr3t", "ttl": 60, "pagettl": 3600,
               "protect": [{"prefix": "/private/", "suffix": ""}],
               "querykeys": {"ts": "ts", "sig": "sig"}}

        # The URL opens the page, and the page sends its requests.
        path, query = self.signed_policy(cfg, 30)
        self.assertTrue(self.policy.check(path, query, {}, "")[0])
        self.assertTrue(self.policy.check(path, query, {}, "", "GET")[0])
        self.assertTrue(self.policy.check(path, query, {}, "", "POST")[0])

        # The URL does not open the page any more, and the page is still answered.
        path, query = self.signed_policy(cfg, 1800)
        self.assertFalse(self.policy.check(path, query, {}, "")[0])
        self.assertFalse(self.policy.check(path, query, {}, "", "GET")[0])
        self.assertFalse(self.policy.check(path, query, {}, "", "HEAD")[0])
        self.assertTrue(self.policy.check(path, query, {}, "", "POST")[0])

        # The page is not answered any more.
        path, query = self.signed_policy(cfg, 3700)
        allowed, content, status, mime_type = self.policy.check(path, query, {}, "", "POST")
        self.assertFalse(allowed)
        self.assertEqual(status.code, 404)

    # -----------------------------------------------------------------------

    def test_check_signed_url_of_a_post_is_verified(self):
        cfg = {"secret": "s3cr3t", "ttl": 60, "pagettl": 3600,
               "protect": [{"prefix": "/private/", "suffix": ""}],
               "querykeys": {"ts": "ts", "sig": "sig"}}
        path, query = self.signed_policy(cfg, 30)
        self.assertFalse(self.policy.check(path, "", {}, "", "POST")[0])
        self.assertFalse(self.policy.check(path, query + "0", {}, "", "POST")[0])
        self.assertFalse(self.policy.check("/private/other.html", query, {}, "", "POST")[0])

    # -----------------------------------------------------------------------

    def test_check_signed_url_without_lifetime_of_an_open_page(self):
        cfg = {"secret": "s3cr3t", "ttl": 60,
               "protect": [{"prefix": "/private/", "suffix": ""}],
               "querykeys": {"ts": "ts", "sig": "sig"}}
        path, query = self.signed_policy(cfg, 30)
        self.assertTrue(self.policy.check(path, query, {}, "", "POST")[0])
        path, query = self.signed_policy(cfg, 90)
        self.assertFalse(self.policy.check(path, query, {}, "", "POST")[0])

    # -----------------------------------------------------------------------

    def test_check_wrong_type_of_the_method_raises(self):
        with self.assertRaises(TypeError):
            self.policy.check("/page.html", "", {}, "", None)

    # -----------------------------------------------------------------------

    def test_check_signed_url_unprotected_path_ignored(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t",
                "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        allowed, content, status, mime_type = self.policy.check("/public/doc.html", "", {}, "")
        self.assertTrue(allowed)

    # -----------------------------------------------------------------------

    def test_finalize_html_wrong_type_raises(self):
        with self.assertRaises(TypeError):
            self.policy.finalize_html("not-bytes")

    # -----------------------------------------------------------------------

    def test_finalize_html_disabled_returns_unchanged(self):
        self.policy.configure({})
        content = b'<a href="/private/doc.html">doc</a>'
        self.assertEqual(self.policy.finalize_html(content), content)

    # -----------------------------------------------------------------------

    def test_finalize_html_no_protect_returns_unchanged(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60, "protect": [],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html">doc</a>'
        self.assertEqual(self.policy.finalize_html(content), content)

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_protected_links(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("ts=", result)
        self.assertIn("sig=", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_action_attribute(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<form action="/private/submit.html"></form>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("ts=", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_skips_unprotected_links(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/public/doc.html">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertEqual(result, '<a href="/public/doc.html">doc</a>')

    # -----------------------------------------------------------------------

    def test_finalize_html_skips_special_link_schemes(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        cases = [
            '<a href="#anchor">a</a>',
            '<a href="https://example.org/private/">a</a>',
            '<a href="mailto:me@example.org">a</a>',
            '<a href="javascript:void(0)">a</a>',
            '<a href="data:text/plain,hi">a</a>',
            '<a href="">a</a>',
        ]
        for html in cases:
            content = html.encode("utf-8")
            self.assertEqual(self.policy.finalize_html(content).decode("utf-8"), html)

    # -----------------------------------------------------------------------

    def test_finalize_html_does_not_sign_a_link_to_another_site(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        cases = [
            '<a href="//example.org/private/doc.html">a</a>',
            '<a href="ftp://example.org/private/doc.html">a</a>',
            '<a href="sftp://example.org/private/doc.html">a</a>',
            '<a href="ws://example.org/private/doc.html">a</a>',
        ]
        for html in cases:
            content = html.encode("utf-8")
            self.assertEqual(self.policy.finalize_html(content).decode("utf-8"), html)

    # -----------------------------------------------------------------------

    def test_finalize_html_does_not_resign_already_signed_link(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html?ts=1&sig=abc">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertEqual(result, '<a href="/private/doc.html?ts=1&sig=abc">doc</a>')

    # -----------------------------------------------------------------------

    def test_finalize_html_with_other_names_of_the_signature(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "t", "sig": "s"}
            }
        })
        signed = self.policy.finalize_html(b'<a href="/private/doc.html">doc</a>')
        # A signed link is not signed again, and it is accepted.
        self.assertEqual(signed, self.policy.finalize_html(signed))
        query = signed.decode("utf-8").split("?")[1].split('"')[0]
        self.assertTrue(self.policy.check("/private/doc.html", query, {}, "")[0])
        # An old signature is replaced.
        result = self.policy.finalize_html(b'<a href="/private/doc.html?s=old">doc</a>').decode("utf-8")
        self.assertNotIn("s=old", result)
        # "ts" and "sig" are not the names of the signature: they are kept.
        result = self.policy.finalize_html(b'<a href="/private/doc.html?ts=1&sig=abc">doc</a>').decode("utf-8")
        self.assertIn("?t=", result)
        self.assertIn("&ts=1&sig=abc", result)

    # -----------------------------------------------------------------------

    def sign_link(self, link: str, default_page: str = "index.html") -> str:
        """Return the given link of a page, once the page is finalized."""
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = '<a href="' + link + '">doc</a>'
        result = self.policy.finalize_html(content.encode("utf-8"), default_page).decode("utf-8")
        return result.split('"')[1]

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_a_link_with_references(self):
        link = self.sign_link("/private/doc.html?a=1&amp;b=it&#x27;s#top")
        # The link is written like it was, with references.
        self.assertIn("&amp;sig=", link)
        self.assertTrue(link.endswith("&amp;a=1&amp;b=it%27s#top"), link)
        # The browser decodes the references, and does not send the fragment.
        path, query = html.unescape(link).split("#")[0].split("?")
        self.assertTrue(self.policy.check(path, query, {}, "")[0])

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_a_path_with_references(self):
        link = self.sign_link("/private/caf&eacute;&amp;th&#233;.html")
        # The encoding of the page is not known: the link is written in ASCII.
        self.assertTrue(link.startswith("/private/caf&#233;&amp;th&#233;.html?ts="), link)
        path, query = html.unescape(link).split("?")
        self.assertEqual("/private/caf\u00e9&th\u00e9.html", path)
        self.assertTrue(self.policy.check(path, query, {}, "")[0])

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_an_encoded_path(self):
        for path in ("/private/a%20b.html", "/private/caf%C3%A9.html", "/private/a%23b.html",
                     "/private/100%25.html", "/priv%61te/doc.html"):
            link = self.sign_link(path + "?lang=fr")
            # The path is written like it was.
            self.assertTrue(link.startswith(path + "?ts="), link)
            self.assertTrue(link.endswith("&lang=fr"), link)
            # The server decodes the path before it checks the signature.
            query = link.split("?")[1]
            requested_path = HTTPDHandlerUtils.filter_path(link)[0]
            self.assertTrue(self.policy.check(requested_path, query, {}, "")[0], path)

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_a_link_to_a_folder(self):
        for link, folder in (("/private/", "/private/"), ("/private/a%20b/", "/private/a%20b/"),
                             ("private/", "/private/"), ("/private/a/..", "/private/"),
                             ("/private/?lang=fr#top", "/private/")):
            for default_page in ("index.html", "home.html"):
                signed_link = self.sign_link(link, default_page)
                # The link is still the one of the folder.
                self.assertTrue(signed_link.startswith(folder + "?ts="), signed_link)
                # The server adds the default page before it checks the signature.
                path, query = signed_link.split("#")[0].split("?")
                requested_path = HTTPDHandlerUtils.filter_path(path, default_page)[0]
                self.assertTrue(self.policy.check(requested_path, query, {}, "")[0], signed_link)

    # -----------------------------------------------------------------------

    def test_finalize_html_does_not_resign_a_signed_link_with_references(self):
        link = "/private/doc.html?ts=1&amp;sig=abc"
        self.assertEqual(link, self.sign_link(link))

    # -----------------------------------------------------------------------

    def test_finalize_html_keeps_the_names_which_look_like_references(self):
        # Without a semicolon, "&copy" is the name of a parameter.
        link = self.sign_link("/private/doc.html?a=1&copy=2&amount=3")
        self.assertTrue(link.endswith("&a=1&copy=2&amount=3"), link)
        self.assertNotIn("&amp;", link)

    # -----------------------------------------------------------------------

    def test_finalize_html_preserves_extra_query_params(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html?lang=fr">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("lang=fr", result)
        self.assertIn("ts=", result)
        self.assertIn("sig=", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_a_link_with_a_timestamp_only(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html?ts=1">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("sig=", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_keeps_the_params_after_an_old_signature(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html?sig=old&lang=fr">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("lang=fr", result)
        self.assertNotIn("sig=old", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_keeps_a_param_without_value(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html?x">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("&x=", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_adds_no_separator_without_params(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("sig=", result)
        self.assertNotIn('&"', result)

    # -----------------------------------------------------------------------

    def test_finalize_html_signs_an_attribute_in_capital_letters(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a HREF="/private/doc.html">doc</a>'
        result = self.policy.finalize_html(content).decode("utf-8")
        self.assertIn("sig=", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_keeps_the_bytes_that_are_not_utf8(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="/private/doc.html">\xff</a>'
        result = self.policy.finalize_html(content)
        self.assertIn(b"sig=", result)
        self.assertTrue(result.endswith(b'">\xff</a>'))

    # -----------------------------------------------------------------------

    def test_finalize_html_leaves_an_unreadable_link_unchanged(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "/private/", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = (b'<a href="sftp://[x/private/doc.html">a</a>'
                   b'<a href="/private/\xff.html">b</a>'
                   b'<a href="/private/doc.html">c</a>')
        result = self.policy.finalize_html(content)
        self.assertTrue(result.startswith(b'<a href="sftp://[x/private/doc.html">a</a>'
                                          b'<a href="/private/\xff.html">b</a>'))
        self.assertIn(b"sig=", result)

    # -----------------------------------------------------------------------

    def test_finalize_html_leaves_a_link_without_path_unchanged(self):
        self.policy.configure({
            "signedurl": {
                "secret": "s3cr3t", "ttl": 60,
                "protect": [{"prefix": "", "suffix": ""}],
                "querykeys": {"ts": "ts", "sig": "sig"}
            }
        })
        content = b'<a href="?lang=fr">a</a><a href="/doc.html">b</a>'
        result = self.policy.finalize_html(content)
        self.assertTrue(result.startswith(b'<a href="?lang=fr">a</a>'))
        self.assertIn(b"sig=", result)

    # -----------------------------------------------------------------------

    def test_get_user_agent_from_http_server_headers(self):
        ua = self.policy._get_user_agent({"User-Agent": "Mozilla/5.0"})
        self.assertEqual(ua, "Mozilla/5.0")

    # -----------------------------------------------------------------------

    def test_get_user_agent_from_wsgi_environ(self):
        ua = self.policy._get_user_agent({"HTTP_USER_AGENT": "Mozilla/5.0"})
        self.assertEqual(ua, "Mozilla/5.0")

    # -----------------------------------------------------------------------

    def test_get_user_agent_none_headers(self):
        self.assertEqual(self.policy._get_user_agent(None), "")

    # -----------------------------------------------------------------------

    def test_get_user_agent_missing(self):
        self.assertEqual(self.policy._get_user_agent({}), "")

    # -----------------------------------------------------------------------

    def test_get_user_agent_object_without_get_returns_empty(self):
        self.assertEqual(self.policy._get_user_agent(object()), "")

    # -----------------------------------------------------------------------

    def test_get_user_agent_of_one_character(self):
        self.assertEqual(self.policy._get_user_agent({"User-Agent": "X"}), "X")
        self.assertEqual(self.policy._get_user_agent({"HTTP_USER_AGENT": "X"}), "X")

    # -----------------------------------------------------------------------


if __name__ == '__main__':
    unittest.main()
