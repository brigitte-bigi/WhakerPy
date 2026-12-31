"""
:filename: test_tagnodes.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for HTML tag nodes in package htmlmaker.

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

import contextlib
import io
import logging
import unittest

from whakerpy.htmlmaker import HTML_FOREIGN_TAGS
from whakerpy.htmlmaker import HTML_TAGS
from whakerpy.htmlmaker import NodeAttributeError
from whakerpy.htmlmaker import NodeTagError
from whakerpy.htmlmaker import NodeKeyError
from whakerpy.htmlmaker import NodeParentIdentifierError

from whakerpy.htmlmaker.basenodes import BaseNode
from whakerpy.htmlmaker.htmnodes import TagNode
from whakerpy.htmlmaker.htmnodes import HTMLNode
from whakerpy.htmlmaker.htmnodes import HTMLRadioBox
from whakerpy.htmlmaker.htmnodes import HTMLButtonNode

# ---------------------------------------------------------------------------


class TestTagNode(unittest.TestCase):

    def test_init_successfully(self):
        HTMLNode(parent=None, identifier="id01", tag="p")

    def test_init_with_the_latest_elements(self):
        for tag in ("search", "selectedcontent"):
            self.assertEqual(tag, HTMLNode(parent=None, identifier=None, tag=tag).tag)

    def test_foreign_elements(self):
        # The names of the attributes are not checked, and they are written as they are given.
        node = HTMLNode(None, "logo", "SVG", attributes={"viewBox": "0 0 10 10"}, value='<circle r="4" />')
        self.assertEqual("svg", node.tag)
        self.assertEqual("preserveAspectRatio", node.set_attribute("preserveAspectRatio", "none"))
        node.add_attribute("fill", "red")
        self.assertEqual("0 0 10 10", node.get_attribute_value("viewBox"))
        self.assertEqual('<svg viewBox="0 0 10 10" preserveAspectRatio="none" fill="red"> <circle r="4" /> </svg>',
                         " ".join(node.serialize(0).split()))
        node = HTMLNode(None, None, "math")
        self.assertEqual("alttext", node.set_attribute("alttext", "x + y"))

    def test_aria_attributes_of_the_foreign_elements(self):
        for tag in ("math", "svg"):
            node = HTMLNode(None, None, tag)
            self.assertEqual("aria-label", node.set_attribute("aria-label", "value"))
            with self.assertRaises(NodeAttributeError):
                node.set_attribute("aria-labeledby", "value")

    def test_attributes_of_the_foreign_elements_only(self):
        for name in ("viewBox", "alttext"):
            with self.assertRaises(NodeAttributeError):
                HTMLNode(None, None, "p").set_attribute(name, "value")

    def test_foreign_elements_are_not_html(self):
        self.assertEqual({"math", "svg"}, set(HTML_FOREIGN_TAGS))
        for tag in HTML_FOREIGN_TAGS:
            self.assertNotIn(tag, HTML_TAGS)

    def test_init_error(self):
        with self.assertRaises(NodeTagError):
            HTMLNode(parent=None, identifier="id01", tag="tag")

    # -----------------------------------------------------------------------

    def test_has_child(self):
        node1 = BaseNode()
        node2 = HTMLNode(parent=None, identifier="parent_id", tag="p")
        node3 = BaseNode(parent="parent_id", identifier="test_id")
        node2.append_child(node3)
        # Check that has_child returns True for node3 (as it has a parent)
        self.assertFalse(node3.has_child(node1.identifier))
        self.assertFalse(node1.has_child(node2.identifier))
        self.assertTrue(node2.has_child(node3.identifier))

    # -----------------------------------------------------------------------

    def test_get_child(self):
        pnode = HTMLNode(parent=None, identifier="parent_id", tag="p")
        cnode = HTMLNode(parent=pnode.identifier, identifier="child", tag="p")

        # get child from its identifier
        self.assertIsNone(pnode.get_child(cnode))
        self.assertIsNone(pnode.get_child(cnode.identifier))
        pnode.append_child(cnode)
        self.assertIs(cnode, pnode.get_child("child"))

        # get child from its index
        self.assertIs(cnode, pnode.get_nidx_child(0))
        with self.assertRaises(IndexError):
            pnode.get_nidx_child(1)

    # -----------------------------------------------------------------------

    def test_append_child(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        cnode = HTMLNode(parent=pnode.identifier, identifier="child", tag="p")

        # Append a child into the node
        self.assertEqual(0, pnode.children_size())
        pnode.append_child(cnode)
        self.assertEqual(1, pnode.children_size())
        # Append the same child twice... nothing is done, silently.
        pnode.append_child(cnode)
        self.assertEqual(1, pnode.children_size())

        # test raised exceptions
        with self.assertRaises(NodeKeyError):
            pnode.append_child(pnode)
        with self.assertRaises(NodeKeyError):
            cnode.append_child(pnode)
        with self.assertRaises(TypeError):
            cnode.append_child(pnode.identifier)

    # -----------------------------------------------------------------------

    def test_insert_child(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        cnode = HTMLNode(parent=pnode.identifier, identifier="child", tag="p")
        anode = HTMLNode(parent="another_parent", identifier="child", tag="p")

        # Insert a child into the node
        self.assertEqual(0, pnode.children_size())
        pnode.insert_child(0, cnode)
        self.assertEqual(1, pnode.children_size())

        # test raised exceptions
        with self.assertRaises(NodeKeyError):
            pnode.insert_child(0, pnode)
        with self.assertRaises(NodeKeyError):
            cnode.insert_child(0, pnode)
        with self.assertRaises(TypeError):
            cnode.insert_child(0, pnode.identifier)

    # -----------------------------------------------------------------------

    def test_remove_child(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        cnode = HTMLNode(parent=pnode.identifier, identifier="childc", tag="p")
        anode = HTMLNode(parent=pnode.identifier, identifier="childa", tag="p")
        pnode.append_child(cnode)
        pnode.insert_child(0, anode)
        self.assertEqual(2, pnode.children_size())

        # Remove non existing child. do nothing silently.
        self.assertIsNone(pnode.remove_child("children"))
        # Remove child
        self.assertIsNone(pnode.remove_child("childa"))
        self.assertEqual(1, pnode.children_size())
        self.assertTrue(pnode.has_child("childc"))
        self.assertFalse(pnode.has_child("childa"))
        # Pop child
        with self.assertRaises(IndexError):
            pnode.pop_child(12)
        self.assertEqual(1, pnode.children_size())
        self.assertIsNone(pnode.pop_child(0))

    # -----------------------------------------------------------------------

    def test_various(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        self.assertTrue(pnode.is_root())
        self.assertTrue(pnode.is_leaf())
        cnode = HTMLNode(parent=pnode.identifier, identifier="childc", tag="p")
        self.assertFalse(cnode.is_root())
        anode = HTMLNode(parent=pnode.identifier, identifier="childa", tag="p")
        pnode.append_child(cnode)
        pnode.insert_child(0, anode)
        self.assertEqual(2, pnode.children_size())
        self.assertFalse(pnode.is_leaf())
        pnode.clear_children()
        self.assertEqual(0, pnode.children_size())
        self.assertTrue(pnode.is_leaf())

    # -----------------------------------------------------------------------

    def test_attribute(self):
        node = HTMLNode(parent=None, identifier="id01", tag="p")
        self.assertFalse(node.has_attribute("class"))
        self.assertIsNone(node.get_attribute_value("class"))

        node.add_attribute("class", None)
        self.assertTrue(node.has_attribute("class"))
        self.assertIsNone(node.get_attribute_value("class"))

        node.set_attribute("class", "toto")
        self.assertTrue(node.has_attribute("class"))
        self.assertEqual(node.get_attribute_value("class"), "toto")

        node.add_attribute("class", "titi")
        self.assertEqual(node.get_attribute_value("class"), "toto titi")

        node.set_attribute("class", "tata")
        self.assertEqual(node.get_attribute_value("class"), "tata")

    def test_value(self):
        node = HTMLNode(parent=None, identifier="id01", tag="p")
        self.assertIsNone(node.get_value())

        node.set_value("text")
        self.assertEqual("text", node.get_value())

        node.set_value(3)
        self.assertEqual("3", node.get_value())

    # -----------------------------------------------------------------------

    def test_element(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")

        # The created node is appended as a direct child and returned.
        child = pnode.element("p", value="This is a paragraph")
        self.assertEqual(1, pnode.children_size())
        self.assertTrue(pnode.has_child(child.identifier))
        self.assertIs(child, pnode.get_nidx_child(0))

        # The created node has the requested tag and value.
        self.assertIsInstance(child, HTMLNode)
        self.assertEqual("p", child.tag)
        self.assertEqual("This is a paragraph", child.get_value())
        self.assertEqual("parent", child.get_parent())

        # Optional identifier and class attributes are set.
        img = pnode.element("img", ident="logo", class_name="thumb")
        self.assertEqual(2, pnode.children_size())
        self.assertEqual("logo", img.get_attribute_value("id"))
        self.assertEqual("thumb", img.get_attribute_value("class"))

        # The default tag is a div.
        self.assertEqual("div", pnode.element().tag)

        # An unknown tag is refused, exactly like the HTMLNode constructor.
        with self.assertRaises(NodeTagError):
            pnode.element("notatag")

    # -----------------------------------------------------------------------

    def test_element_with_an_identifier(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        child = pnode.element("p", ident="intro")
        self.assertEqual("intro", child.identifier)
        self.assertIs(child, pnode.get_child("intro"))

    # -----------------------------------------------------------------------

    def test_append_child_of_another_parent(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        anode = HTMLNode(parent="another_parent", identifier="child", tag="p")
        with self.assertRaises(NodeParentIdentifierError):
            pnode.append_child(anode)
        self.assertEqual(0, pnode.children_size())

    # -----------------------------------------------------------------------

    def test_insert_child_of_another_parent(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        anode = HTMLNode(parent="another_parent", identifier="child", tag="p")
        with self.assertRaises(NodeParentIdentifierError):
            pnode.insert_child(0, anode)
        self.assertEqual(0, pnode.children_size())

    # -----------------------------------------------------------------------

    def test_insert_child_twice(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        cnode = HTMLNode(parent=pnode.identifier, identifier="child", tag="p")
        pnode.insert_child(0, cnode)
        pnode.insert_child(0, cnode)
        self.assertEqual(1, pnode.children_size())

    # -----------------------------------------------------------------------

    def test_serialize_attribute_without_value(self):
        node = HTMLNode(parent=None, identifier="id01", tag="div", attributes={"hidden": None})
        self.assertEqual("    <div hidden></div>\n", node.serialize())

    # -----------------------------------------------------------------------

    def test_serialize_value_of_pre_and_textarea(self):
        node = HTMLNode(parent=None, identifier="id01", tag="pre", value="  An indented line.")
        self.assertEqual("    <pre>\n  An indented line.\n    </pre>\n", node.serialize())

        node = HTMLNode(parent=None, identifier="id02", tag="textarea", value="  An indented line.")
        self.assertEqual("    <textarea>\n  An indented line.\n    </textarea>\n", node.serialize())

    # -----------------------------------------------------------------------

    def test_set_value_none(self):
        node = HTMLNode(parent=None, identifier="id01", tag="p", value="text")
        node.set_value(None)
        self.assertIsNone(node.get_value())
        self.assertEqual("    <p></p>\n", node.serialize())

    # -----------------------------------------------------------------------

    def test_init_value_not_a_string(self):
        node = HTMLNode(parent=None, identifier="id01", tag="p", value=5)
        self.assertEqual("5", node.get_value())
        self.assertEqual("    <p>\n        5\n    </p>\n", node.serialize())

        node = TagNode(parent=None, identifier="id02", tag="p", value=5)
        self.assertEqual("5", node.get_value())

    # -----------------------------------------------------------------------

    def test_tag_node_without_value(self):
        node = TagNode(parent=None, identifier="id01", tag="p")
        self.assertIsNone(node.get_value())
        self.assertEqual("    <p></p>\n", node.serialize())

    # -----------------------------------------------------------------------

    def test_serialize_children(self):
        pnode = HTMLNode(parent=None, identifier="parent", tag="div")
        pnode.element("p", value="a")
        pnode.element("p", value="b")
        expected = ("    <div>\n"
                    "        <p>\n"
                    "                a\n"
                    "        </p>\n"
                    "        <p>\n"
                    "                b\n"
                    "        </p>\n"
                    "    </div>\n")
        self.assertEqual(expected, pnode.serialize())

    # -----------------------------------------------------------------------

    def test_serialize_value_not_a_string(self):
        node = HTMLNode(parent=None, identifier="id01", tag="p")
        # The value is stored without the conversion into a string made by
        # the constructor and by set_value().
        node._value = 5
        with self.assertLogs(level="ERROR"):
            html = node.serialize()
        self.assertIn("'Unexpected data type'", html)

    # -----------------------------------------------------------------------

    def test_serialize_value_not_a_string_prints_the_traceback(self):
        node = HTMLNode(parent=None, identifier="id01", tag="p")
        # The value is stored without the conversion into a string made by
        # the constructor and by set_value().
        node._value = 5
        logger = logging.getLogger()
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.NOTSET)

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            node.serialize()
        self.assertIn("Traceback", stderr.getvalue())

    # -----------------------------------------------------------------------

    def test_str(self):
        node = HTMLNode(parent=None, identifier="parent", tag="div", attributes={"hidden": None})
        self.assertEqual("HTMLNode(tag=div, identifier=parent, attributes={'hidden': None})", str(node))

# ---------------------------------------------------------------------------


class TestElements(unittest.TestCase):

    def test_init_tags(self):

        node = HTMLRadioBox(parent="parent_id", identifier="radiobox")
        self.assertEqual("POST", node.get_attribute_value("method"))
        self.assertEqual("radiobox", node.get_attribute_value("id"))
        self.assertEqual("radiobox", node.get_attribute_value("name"))

        node1 = HTMLButtonNode(parent="parent_id", identifier="button1")
        self.assertEqual("button", node1.get_attribute_value("type"))
        self.assertEqual("button1", node1.get_attribute_value("id"))
        self.assertEqual("button1", node1.get_attribute_value("name"))

        node2 = HTMLButtonNode(parent="parent_id", identifier="button2", attributes={"type": "submit"})
        self.assertEqual("submit", node2.get_attribute_value("type"))
        self.assertEqual("button2", node2.get_attribute_value("id"))
        self.assertEqual("button2", node2.get_attribute_value("name"))

        node3 = HTMLButtonNode(parent="parent_id", identifier="button3", attributes={"id": "but3"})
        self.assertEqual("button", node3.get_attribute_value("type"))
        self.assertEqual("but3", node3.get_attribute_value("id"))
        self.assertEqual("button3", node3.get_attribute_value("name"))

        node4 = HTMLButtonNode(parent="parent_id", identifier="button4", attributes={"name": "but4"})
        self.assertEqual("button", node4.get_attribute_value("type"))
        self.assertEqual("button4", node4.get_attribute_value("id"))
        self.assertEqual("but4", node4.get_attribute_value("name"))

    # -----------------------------------------------------------------------

    def test_radiobox(self):
        node = HTMLRadioBox(parent="parent_id", identifier="radiobox")
        node.append_input("nice", "Input value", "Input text", checked=False)
        self.assertEqual(1, node.children_size())

    def test_button(self):
        node = HTMLButtonNode(parent="parent_id", identifier="button")
        node.set_text("button_text", "Click me")
        self.assertEqual(1, node.children_size())
        node.set_icon("/path/to/icon.png")
        self.assertEqual(2, node.children_size())

    # -----------------------------------------------------------------------

    def test_radiobox_checked_input(self):
        node = HTMLRadioBox(parent="parent_id", identifier="radiobox")
        node.append_input("button nice", "Input value", checked=True)

        label = node.get_nidx_child(0)
        self.assertEqual("button nice checked", label.get_attribute_value("class"))
        radio = label.get_nidx_child(0)
        self.assertTrue(radio.has_attribute("checked"))
        self.assertIsNone(radio.get_attribute_value("checked"))
        span = label.get_nidx_child(1)
        self.assertEqual("Input value", span.get_value())

    # -----------------------------------------------------------------------

    def test_button_icon_with_attributes(self):
        node = HTMLButtonNode(parent="parent_id", identifier="button")
        icon = node.set_icon("/path/to/icon.png", attributes={"alt": "Icon"})
        self.assertEqual("Icon", icon.get_attribute_value("alt"))

    # -----------------------------------------------------------------------

    def test_button_text_without_identifier(self):
        node = HTMLButtonNode(parent="parent_id", identifier="button")
        span = node.set_text(None, "Click me")
        self.assertEqual(1, node.children_size())
        self.assertIsNone(span.get_attribute_value("id"))
        self.assertIsNone(node.get_attribute_value("aria-labelledby"))

    # -----------------------------------------------------------------------

    def test_button_text_with_identifier(self):
        node = HTMLButtonNode(parent="parent_id", identifier="button")
        span = node.set_text("button_text", "Click me", attributes={"class": "label"})
        self.assertEqual("button_text", span.identifier)
        self.assertEqual("button_text", span.get_attribute_value("id"))
        self.assertEqual("Click me", span.get_value())
        self.assertEqual("label", span.get_attribute_value("class"))
        self.assertEqual("button_text", node.get_attribute_value("aria-labelledby"))

    # -----------------------------------------------------------------------

    def test_button_icon_source(self):
        node = HTMLButtonNode(parent="parent_id", identifier="button")
        icon = node.set_icon("/path/to/icon.png")
        self.assertEqual("/path/to/icon.png", icon.get_attribute_value("src"))

    # -----------------------------------------------------------------------

    def test_button_parent(self):
        node = HTMLButtonNode(parent="parent_id", identifier="button")
        self.assertEqual("parent_id", node.get_parent())

    # -----------------------------------------------------------------------

    def test_radiobox_parent_and_identifier(self):
        node = HTMLRadioBox(parent="parent_id", identifier="radiobox")
        self.assertEqual("parent_id", node.get_parent())
        self.assertEqual("radiobox", node.identifier)

    # -----------------------------------------------------------------------

    def test_radiobox_input_not_checked_by_default(self):
        node = HTMLRadioBox(parent="parent_id", identifier="radiobox")
        node.append_input("nice", "Input value", "Input text")

        label = node.get_nidx_child(0)
        self.assertEqual("button nice", label.get_attribute_value("class"))
        radio = label.get_nidx_child(0)
        self.assertEqual("radio", radio.get_attribute_value("type"))
        self.assertEqual("nice", radio.get_attribute_value("name"))
        self.assertEqual("Input value", radio.get_attribute_value("value"))
        self.assertFalse(radio.has_attribute("checked"))
        span = label.get_nidx_child(1)
        self.assertEqual("Input text", span.get_value())
