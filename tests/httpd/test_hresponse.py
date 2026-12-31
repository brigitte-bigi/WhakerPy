"""
:filename: tests.httpd.test_hresponse.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the BaseResponseRecipe in package httpd.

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
import threading
import unittest

from whakerpy.htmlmaker import HTMLTree
from whakerpy.httpd.hresponse import BaseResponseRecipe

# ---------------------------------------------------------------------------


class _DirtyResponse(BaseResponseRecipe):
    """A response whose events always ask to re-create the page content."""

    def __init__(self):
        self.calls = list()
        super(_DirtyResponse, self).__init__(name="dirty.html")

    def _process_events(self, events, **kwargs):
        return True

    def _invalidate(self):
        super(_DirtyResponse, self)._invalidate()
        self.calls.append("invalidate")

    def _bake(self):
        super(_DirtyResponse, self)._bake()
        self.calls.append("bake")

# ---------------------------------------------------------------------------


class _CleanResponse(BaseResponseRecipe):
    """A response which keeps the events processing of the base class."""

    def __init__(self):
        self.calls = list()
        super(_CleanResponse, self).__init__(name="clean.html")

    def _invalidate(self):
        self.calls.append("invalidate")

    def _bake(self):
        self.calls.append("bake")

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


class _LockResponse(BaseResponseRecipe):
    """A response which looks at its lock when its fixed content is created."""

    def create(self):
        self.locked = is_locked(self.get_lock())

# ---------------------------------------------------------------------------


class TestBaseResponseRecipe(unittest.TestCase):

    def test_init(self):
        response = BaseResponseRecipe()
        self.assertEqual("Undefined", response.name)
        self.assertEqual("Undefined", response.get_pagename())
        self.assertEqual(200, response.status.code)
        self.assertEqual(json.dumps(dict()), response.get_data())

    # -----------------------------------------------------------------------

    def test_init_with_path(self):
        response = BaseResponseRecipe(name="pages/index.html")
        self.assertEqual("pages/index.html", response.name)
        self.assertEqual("index.html", response.get_pagename())

    # -----------------------------------------------------------------------

    def test_init_without_name(self):
        response = BaseResponseRecipe(name=None)
        self.assertEqual("undefined", response.name)
        self.assertEqual("", response.get_pagename())

    # -----------------------------------------------------------------------

    def test_init_with_tree(self):
        tree = HTMLTree("home")
        response = BaseResponseRecipe(tree=tree)
        self.assertEqual(tree.serialize(), response.bake(dict()))

    # -----------------------------------------------------------------------

    def test_init_with_title_and_description(self):
        response = BaseResponseRecipe(title="A title", description="A description.")
        self.assertEqual("A title", response._title)
        self.assertEqual("A description.", response._description)

    # -----------------------------------------------------------------------

    def test_init_without_title_and_description(self):
        response = BaseResponseRecipe()
        self.assertEqual("", response._title)
        self.assertEqual("", response._description)

    # -----------------------------------------------------------------------

    def test_init_with_a_tree_of_another_type(self):
        response = BaseResponseRecipe(name="index.html", tree="not a tree")
        self.assertIn("<!DOCTYPE html>", response.bake(dict()))

    # -----------------------------------------------------------------------

    def test_init_with_a_name_with_spaces(self):
        response = BaseResponseRecipe(name="my page.html")
        self.assertEqual("my page.html", response.name)
        self.assertIn("<!DOCTYPE html>", response.bake(dict()))

    # -----------------------------------------------------------------------

    def test_get_lock(self):
        tree = HTMLTree("shared")
        lock = BaseResponseRecipe("one.html", tree).get_lock()
        self.assertIs(lock, BaseResponseRecipe("two.html", tree).get_lock())
        self.assertIsNot(lock, BaseResponseRecipe("three.html").get_lock())

    # -----------------------------------------------------------------------

    def test_create_holds_the_lock(self):
        response = _LockResponse("lock.html")
        self.assertTrue(response.locked)
        self.assertFalse(is_locked(response.get_lock()))

    # -----------------------------------------------------------------------

    def test_page(self):
        self.assertEqual("", BaseResponseRecipe.page())

    # -----------------------------------------------------------------------

    def test_get_data(self):
        response = BaseResponseRecipe()
        response._data = {"key": "value"}
        self.assertEqual(json.dumps({"key": "value"}), response.get_data())

        response._data = "A text."
        self.assertEqual("A text.", response.get_data())

        response._data = b"Some bytes."
        self.assertEqual(b"Some bytes.", response.get_data())

        response._data = bytearray(b"Some bytes.")
        self.assertEqual(bytearray(b"Some bytes."), response.get_data())

        response._data = 3
        with self.assertRaises(ValueError):
            response.get_data()

    # -----------------------------------------------------------------------

    def test_is_json_data(self):
        response = BaseResponseRecipe()
        self.assertTrue(response.is_json_data())
        for data in ("A text.", b"Some bytes.", bytearray(b"Some bytes.")):
            response._data = data
            self.assertFalse(response.is_json_data())

    # -----------------------------------------------------------------------

    def test_reset_data(self):
        response = BaseResponseRecipe()
        response._data = "A text."
        response.reset_data()
        self.assertEqual(json.dumps(dict()), response.get_data())

    # -----------------------------------------------------------------------

    def test_set_pagename(self):
        response = BaseResponseRecipe()
        response.set_pagename("other.html")
        self.assertEqual("other.html", response.get_pagename())

        with self.assertRaises(TypeError):
            response.set_pagename(3)

    # -----------------------------------------------------------------------

    def test_comment(self):
        response = BaseResponseRecipe()
        response.comment("A comment")
        self.assertIn("A comment", response.bake(dict()))

    # -----------------------------------------------------------------------

    def test_element(self):
        response = BaseResponseRecipe()
        node = response.element("p", "intro", "note")
        self.assertEqual("p", node.tag)
        self.assertEqual("intro", node.get_attribute_value("id"))
        self.assertEqual("note", node.get_attribute_value("class"))
        self.assertIn('<p id="intro" class="note">', response.bake(dict()))

    # -----------------------------------------------------------------------

    def test_element_default_tag(self):
        response = BaseResponseRecipe()
        node = response.element()
        self.assertEqual("div", node.tag)

    # -----------------------------------------------------------------------

    def test_bake(self):
        response = BaseResponseRecipe()
        response.status.code = 404
        html = response.bake(dict())
        self.assertEqual(200, response.status.code)
        self.assertIn("<!DOCTYPE html>", html)

    # -----------------------------------------------------------------------

    def test_bake_dirty(self):
        response = _DirtyResponse()
        html = response.bake(dict())
        self.assertEqual(["invalidate", "bake"], response.calls)
        self.assertIn("<!DOCTYPE html>", html)

    # -----------------------------------------------------------------------

    def test_bake_clean(self):
        response = _CleanResponse()
        response.bake(dict())
        self.assertEqual([], response.calls)
