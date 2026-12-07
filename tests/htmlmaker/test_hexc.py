"""
:filename: tests.htmlmaker.test_hexc.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for exceptions in package whakerpy.htmlmaker.

.. _This file is part of WhakerPy: https://whakerpy.sourceforge.io
..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2024 Brigitte Bigi, CNRS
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

from whakerpy.htmlmaker.hexc import NodeTypeError
from whakerpy.htmlmaker.hexc import NodeInvalidIdentifierError
from whakerpy.htmlmaker.hexc import NodeTagError
from whakerpy.htmlmaker.hexc import NodeChildTagError
from whakerpy.htmlmaker.hexc import NodeKeyError
from whakerpy.htmlmaker.hexc import NodeIdentifierError
from whakerpy.htmlmaker.hexc import NodeAttributeError
from whakerpy.htmlmaker.hexc import NodeParentIdentifierError

# ---------------------------------------------------------------------------


class TestExceptions(unittest.TestCase):

    def test_node_errors(self):
        try:
            raise NodeTypeError(None)
        except TypeError as e:
            self.assertTrue(isinstance(e, NodeTypeError))
            self.assertTrue("9110" in str(e))
            self.assertEqual(9110, e.status)

        try:
            raise NodeInvalidIdentifierError("invalid identifier")
        except ValueError as e:
            self.assertTrue(isinstance(e, NodeInvalidIdentifierError))
            self.assertTrue("9310" in str(e))
            self.assertEqual(9310,  e.status)

        try:
            raise NodeParentIdentifierError("invalid identifier", "expected one")
        except ValueError as e:
            self.assertTrue(isinstance(e, NodeParentIdentifierError))
            self.assertTrue(isinstance(e, ValueError))
            self.assertTrue("9312" in str(e))
            self.assertEqual(9312,  e.status)

        try:
            raise NodeTagError("invalid tag")
        except ValueError as e:
            self.assertTrue(isinstance(e, NodeTagError))
            self.assertTrue("9320" in str(e))
            self.assertEqual(9320, e.status)

        try:
            raise NodeChildTagError("invalid child tag")
        except ValueError as e:
            self.assertTrue(isinstance(e, NodeChildTagError))
            self.assertTrue("9325" in str(e))
            self.assertEqual(9325, e.status)

        try:
            raise NodeAttributeError("invalid child tag")
        except ValueError as e:
            self.assertTrue(isinstance(e, NodeAttributeError))
            self.assertTrue(isinstance(e, ValueError))
            self.assertTrue("9330" in str(e))
            self.assertEqual(9330, e.status)

        try:
            raise NodeKeyError("data name", "key")
        except KeyError as e:
            self.assertTrue(isinstance(e, NodeKeyError))
            self.assertTrue("9400" in str(e))
            self.assertEqual(9400, e.status)

        try:
            raise NodeIdentifierError("data name", "key")
        except KeyError as e:
            self.assertTrue(isinstance(e, NodeIdentifierError))
            self.assertTrue(isinstance(e, KeyError))
            self.assertTrue("9410" in str(e))
            self.assertEqual(9410, e.status)

    # -----------------------------------------------------------------------

    def test_node_type_error_message(self):
        expected = ":ERROR 9110: abc is not of the expected type 'HTMLNode'."
        self.assertEqual(repr(expected), str(NodeTypeError("abc")))

    # -----------------------------------------------------------------------

    def test_node_invalid_identifier_error_message(self):
        expected = ":ERROR 9310: Invalid HTML node identifier 'my id'."
        self.assertEqual(repr(expected), str(NodeInvalidIdentifierError("my id")))

    # -----------------------------------------------------------------------

    def test_node_identifier_error_message(self):
        expected = ":ERROR 9410: Expected HTML node identifier head. Got 'body' instead."
        self.assertEqual(repr(expected), str(NodeIdentifierError("head", "body")))

    # -----------------------------------------------------------------------

    def test_node_parent_identifier_error_message(self):
        expected = ":ERROR 9312: Expected HTML Parent node identifier head. Got 'body' instead."
        self.assertEqual(repr(expected), str(NodeParentIdentifierError("head", "body")))

    # -----------------------------------------------------------------------

    def test_node_tag_error_message(self):
        expected = ":ERROR 9320: Invalid HTML node tag 'abc'."
        self.assertEqual(repr(expected), str(NodeTagError("abc")))

    # -----------------------------------------------------------------------

    def test_node_child_tag_error_message(self):
        expected = ":ERROR 9325: Invalid HTML child node tag 'abc'."
        self.assertEqual(repr(expected), str(NodeChildTagError("abc")))

    # -----------------------------------------------------------------------

    def test_node_attribute_error_message(self):
        expected = ":ERROR 9330: Invalid HTML node attribute 'abc'."
        self.assertEqual(repr(expected), str(NodeAttributeError("abc")))

    # -----------------------------------------------------------------------

    def test_node_key_error_message(self):
        expected = ":ERROR 9400: Invalid node 'key' for data 'data name'."
        self.assertEqual(repr(expected), str(NodeKeyError("data name", "key")))
