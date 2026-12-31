"""
:filename: tests.htmlmaker.test_emptynodes.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for HTML empty nodes in package htmlmaker.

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

from whakerpy.htmlmaker import NodeAttributeError
from whakerpy.htmlmaker import NodeTagError
from whakerpy.htmlmaker import NodeKeyError

from whakerpy.htmlmaker.basenodes import BaseNode
from whakerpy.htmlmaker.hconsts import HTML_TAGS
from whakerpy.htmlmaker.hconsts import HTML_TAG_ATTR
from whakerpy.htmlmaker.emptynodes import BaseTagNode
from whakerpy.htmlmaker.emptynodes import EmptyNode
from whakerpy.htmlmaker.emptynodes import HTMLHr
from whakerpy.htmlmaker.emptynodes import HTMLBr
from whakerpy.htmlmaker.emptynodes import HTMLImage
from whakerpy.htmlmaker.emptynodes import HTMLInputText

# ---------------------------------------------------------------------------


class _UnconvertibleKey(object):
    """An attribute key that can't be converted to a string."""

    def __str__(self):
        raise RuntimeError("This key can't be converted to a string.")

# ---------------------------------------------------------------------------


class TestEmptyNode(unittest.TestCase):

    def test_init_successfully(self):
        node = BaseTagNode(None, None, "br")
        node = BaseTagNode(None, None, "div")
        node = EmptyNode(None, None, "br")
        self.assertEqual(36, len(node.identifier))
        self.assertTrue(node.is_leaf())
        self.assertTrue(node.is_root())
        self.assertFalse(node.has_child("lol"))
        self.assertIsNone(node.get_parent())
        self.assertEqual(0, node.nb_attributes())

        node = EmptyNode(None, None, "img", {"src": "path/file"})
        self.assertEqual(1, node.nb_attributes())

    # -----------------------------------------------------------------------

    def test_check_attribute(self):
        node = BaseTagNode(None, None, "div")

        # Valid attribute
        key = "class"
        result = node.check_attribute(key)
        self.assertEqual(result, key)

        # Lower/upper case
        key = "CLASS"
        result = node.check_attribute(key)
        self.assertEqual(result, key.lower())

        # Global HTML attribute
        key = "accesskey"
        result = node.check_attribute(key)
        self.assertEqual(result, key)

        # data- Global HTML Attribute
        key = "data-attribute"
        result = node.check_attribute(key)
        self.assertEqual(result, key)

        # Tag specific HTML attribute
        e = BaseTagNode(None, None, "img")
        self.assertTrue(e.check_attribute("src"))
        self.assertTrue(e.check_attribute("alt"))

        # None attribute
        key = None
        with self.assertRaises(NodeAttributeError):
            node.check_attribute(key)

        # Wrong type
        with self.assertRaises(NodeAttributeError):
            node.check_attribute(BaseNode())
        with self.assertRaises(NodeAttributeError):
            node.check_attribute(123)
        with self.assertRaises(NodeAttributeError):
            node.check_attribute(_UnconvertibleKey())

        # Unknown attribute
        with self.assertRaises(NodeAttributeError):
            e = BaseTagNode(None, None, "img")
            e.check_attribute("toto")

        # API ERROR -------
        self.assertTrue(e.check_attribute("loop"))  # Should be False

    # -----------------------------------------------------------------------

    def test_init_errors(self):
        with self.assertRaises(NodeTagError):
            EmptyNode(None, None, "invented")

        with self.assertRaises(TypeError):
            EmptyNode(None, None, "img", "src")

        with self.assertRaises(ValueError):
            EmptyNode(None, None, "img", {"key": "value"})

    # -----------------------------------------------------------------------

    def test_tag(self):
        # Check if tag property returns the correct tag
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        self.assertEqual(empty_node.tag, "a")

        # Upper/Lower
        empty_node = BaseTagNode(None, None, "BR")
        self.assertEqual(empty_node.tag, "br")

    # -----------------------------------------------------------------------

    def test_add_attribute(self):
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        # Check if add_attribute method adds the attribute correctly
        empty_node.add_attribute("rel", "nofollow")
        self.assertTrue(empty_node.has_attribute("rel"))
        self.assertEqual(empty_node.get_attribute_value("rel"), "nofollow")

        # Add another one
        empty_node.add_attribute("required", None)
        self.assertTrue(empty_node.has_attribute("required"))
        self.assertEqual(empty_node.get_attribute_value("required"), None)
        # Set the value to an existing un-valued attribute
        empty_node.add_attribute("required", "true")
        self.assertEqual(empty_node.get_attribute_value("required"), "true")

        # Add another one
        empty_node.add_attribute("class", "nice")
        self.assertTrue(empty_node.has_attribute("class"))
        self.assertEqual(empty_node.get_attribute_value("class"), "nice")
        # Append a new value to an existing attribute
        empty_node.add_attribute("class", "pretty")
        self.assertEqual(empty_node.get_attribute_value("class"), "nice pretty")

    def test_remove_attribute(self):
        empty_node = EmptyNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})

        empty_node.add_attribute("required", None)
        empty_node.remove_attribute("required")
        self.assertFalse(empty_node.has_attribute("rel"))

        empty_node.add_attribute("class", "nice")
        empty_node.remove_attribute("class")
        self.assertFalse(empty_node.has_attribute("class"))

    def test_get_set_attribute(self):
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        # Check if set_attribute method sets the attribute correctly and replaces existing one
        empty_node.set_attribute("href", "https://example.org")
        self.assertEqual(empty_node.get_attribute_value("href"), "https://example.org")
        # Check if get_attribute_keys method returns the list of attribute keys
        self.assertEqual(empty_node.get_attribute_keys(), ["href", "target"])

        # Attribute values given as list
        empty_node.set_attribute("class", ["nice", "pretty"])
        self.assertEqual(empty_node.get_attribute_value("class"), "nice pretty")

    def test_has_attribute(self):
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        # Check if has_attribute method returns True for existing attribute, False otherwise
        self.assertTrue(empty_node.has_attribute("href"))
        self.assertFalse(empty_node.has_attribute("class"))

    def test_remove_attribute(self):
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        # Check if remove_attribute method removes the attribute correctly
        empty_node.remove_attribute("href")
        self.assertFalse(empty_node.has_attribute("href"))

    def test_remove_attribute_value(self):
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        # Check if remove_attribute_value method removes the value from the attribute correctly
        empty_node.add_attribute("class", "active selected")
        empty_node.remove_attribute_value("class", "active")
        self.assertTrue(empty_node.has_attribute("class"))
        self.assertEqual(empty_node.get_attribute_value("class"), "selected")

    # -----------------------------------------------------------------------

    def test_remove_attribute_value_in_the_middle(self):
        node = BaseTagNode(None, None, "div", {"class": "a b c"})
        node.remove_attribute_value("class", "b")
        self.assertEqual("a c", node.get_attribute_value("class"))

    def test_add_attribute_key_in_uppercase(self):
        node = BaseTagNode(None, None, "div")
        node.add_attribute("Class", "a")
        self.assertEqual("class", node.add_attribute("Class", "b"))
        self.assertEqual("a b", node.get_attribute_value("class"))

    def test_nb_attributes(self):
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        # Check if nb_attributes method returns the correct number of attributes
        self.assertEqual(empty_node.nb_attributes(), 2)

    def test_browse_attributes(self):
        node = EmptyNode(None, None, "img", {"src": "path/file"})
        self.assertEqual(1, len(node.get_attribute_keys()))
        node.add_attribute("alt", "")
        self.assertEqual(2, len(node.get_attribute_keys()))

    # -----------------------------------------------------------------------

    def test_elements_without_end_tag(self):
        # The whole list of the void elements of the HTML standard.
        for tag in ("area", "base", "br", "col", "embed", "hr", "img", "input",
                    "link", "meta", "source", "track", "wbr"):
            node = EmptyNode(None, None, tag)
            self.assertEqual("<" + tag + " />", node.serialize(0).strip())

    # -----------------------------------------------------------------------

    def test_attributes_of_the_html_standard(self):
        attributes = {
            "a": ("ping", "referrerpolicy"),
            "button": ("command", "commandfor", "formenctype", "formmethod", "formnovalidate",
                       "formtarget", "popovertarget", "popovertargetaction"),
            "dialog": ("closedby", "slot"),
            "iframe": ("allow", "allowfullscreen", "loading", "referrerpolicy"),
            "img": ("crossorigin", "decoding", "fetchpriority", "loading"),
            "input": ("alpha", "colorspace", "minlength", "switch"),
            "link": ("as", "blocking", "color", "imagesizes", "imagesrcset", "integrity"),
            "script": ("blocking", "crossorigin", "integrity", "nomodule"),
            "template": ("shadowrootclonable", "shadowrootcustomelementregistry", "shadowrootdelegatesfocus",
                         "shadowrootmode", "shadowrootserializable", "shadowrootslotassignment"),
            "th": ("abbr",),
            "video": ("crossorigin", "loading", "playsinline")
        }
        for tag in attributes:
            node = BaseTagNode(None, None, tag)
            for name in attributes[tag]:
                self.assertEqual(name, node.set_attribute(name, "value"))

    # -----------------------------------------------------------------------

    def test_events_of_the_html_standard(self):
        node = BaseTagNode(None, None, "div")
        for name in ("onauxclick", "onbeforeinput", "onbeforematch", "onbeforetoggle", "oncancel",
                     "onclose", "oncommand", "oncontextlost", "oncontextrestored", "onformdata",
                     "onmouseenter", "onmouseleave", "onscrollend", "onsecuritypolicyviolation",
                     "onslotchange"):
            self.assertEqual(name, node.set_attribute(name, "run();"))
        node = BaseTagNode(None, None, "body")
        for name in ("onlanguagechange", "onmessage", "onmessageerror", "onpagereveal", "onpageswap",
                     "onrejectionhandled", "onunhandledrejection"):
            self.assertEqual(name, node.set_attribute(name, "run();"))

    # -----------------------------------------------------------------------

    def test_elements_of_each_attribute(self):
        for name in HTML_TAG_ATTR:
            self.assertIsInstance(HTML_TAG_ATTR[name], tuple, name)
            for tag in HTML_TAG_ATTR[name]:
                self.assertIn(tag, HTML_TAGS, name)
        for name, tag in (("autocomplete", "select"), ("autocomplete", "textarea"), ("disabled", "link"),
                          ("for", "template"), ("height", "source"), ("media", "meta"), ("name", "details"),
                          ("name", "slot"), ("onpopstate", "body"), ("open", "dialog"), ("optimum", "meter"),
                          ("type", "ol"), ("value", "data"), ("width", "source")):
            self.assertIn(tag, HTML_TAG_ATTR[name], name)

    # -----------------------------------------------------------------------

    def test_serialize_attributes(self):
        node = BaseTagNode(None, None, "input")
        self.assertEqual("", node.serialize_attributes())
        node.set_attribute("class", "a b")
        node.set_attribute("title", "")
        node.set_attribute("disabled", None)
        self.assertEqual(' class="a b" title="" disabled', node.serialize_attributes())

    # -----------------------------------------------------------------------

    def test_serialize(self):
        empty_node = BaseTagNode("parent_id", "test_id", "a", {"href": "https://example.com", "target": "_blank"})
        # Check if serialize method generates the correct HTML string
        expected_html = '    <a href="https://example.com" target="_blank" />\n'
        self.assertEqual(empty_node.serialize(), expected_html)


# ---------------------------------------------------------------------------


class TestElements(unittest.TestCase):

    def test_input_text(self):
        # test init
        node = HTMLInputText(parent="parent_id", identifier="input0")
        self.assertTrue(node.has_attribute("type"))
        self.assertEqual("text", node.get_attribute_value("type"))
        self.assertEqual("input0", node.get_attribute_value("id"))
        self.assertEqual("input0", node.get_attribute_value("name"))
        # test name
        node = HTMLInputText(parent="parent_id", identifier="input0")
        node.set_name("newname")
        self.assertEqual("newname", node.get_attribute_value("name"))

    def test_image(self):
        i = HTMLImage("parent_id", "img_id", src="/path/to/image.png")
        self.assertTrue(i.has_attribute("src"))
        self.assertTrue(i.has_attribute("alt"))

    def test_hr(self):
        hr = HTMLHr("parent_id")

        # An HTML Global attribute
        hr.set_attribute("class", "nicehr")

        # A "data-*" HTML Global attribute
        hr.set_attribute("data-tooltip", "center")
        self.assertTrue(hr.has_attribute("data-tooltip"))

        # An invalid attribute
        self.assertTrue(hr.has_attribute("class"))
        with self.assertRaises(NodeAttributeError):
            hr.set_attribute("required", None)
        with self.assertRaises(NodeAttributeError):
            hr.check_attribute(_UnconvertibleKey())

    def test_br(self):
        br = HTMLBr("parent_id")
        self.assertEqual("br", br.tag)
        self.assertEqual("    <br />\n", br.serialize())

        # An HTML Global attribute
        br.set_attribute("class", "newline")
        self.assertTrue(br.has_attribute("class"))

    # -----------------------------------------------------------------------

    def test_input_text_parent_and_identifier(self):
        node = HTMLInputText(parent="parent_id", identifier="input0")
        self.assertEqual("parent_id", node.get_parent())
        self.assertEqual("input0", node.identifier)

    # -----------------------------------------------------------------------

    def test_input_text_set_name_sets_the_id(self):
        node = HTMLInputText(parent="parent_id", identifier="input0")
        node.set_name("newname")
        self.assertEqual("newname", node.get_attribute_value("id"))

    # -----------------------------------------------------------------------

    def test_image_identifier(self):
        i = HTMLImage("parent_id", "img_id", src="/path/to/image.png")
        self.assertEqual("img_id", i.identifier)

    # -----------------------------------------------------------------------

    def test_image_serialize(self):
        i = HTMLImage("parent_id", "img_id", src="/path/to/image.png")
        self.assertEqual('    <img src="/path/to/image.png" alt="" />\n', i.serialize())

    # -----------------------------------------------------------------------

    def test_hr_parent(self):
        hr = HTMLHr("parent_id")
        self.assertEqual("parent_id", hr.get_parent())

    # -----------------------------------------------------------------------

    def test_br_parent(self):
        br = HTMLBr("parent_id")
        self.assertEqual("parent_id", br.get_parent())

    # -----------------------------------------------------------------------

    def test_hr_attribute_name_in_upper_case(self):
        hr = HTMLHr("parent_id")
        hr.set_attribute("CLASS", "nicehr")
        self.assertEqual("nicehr", hr.get_attribute_value("class"))

    # -----------------------------------------------------------------------

    def test_hr_aria_attributes(self):
        hr = HTMLHr("parent_id")
        hr.set_attribute("role", "presentation")
        hr.set_attribute("aria-hidden", "true")
        self.assertTrue(hr.has_attribute("role"))
        self.assertTrue(hr.has_attribute("aria-hidden"))

    # -----------------------------------------------------------------------

    def test_hr_inert_attribute(self):
        hr = HTMLHr("parent_id")
        hr.set_attribute("inert", None)
        self.assertTrue(hr.has_attribute("inert"))

    # -----------------------------------------------------------------------

    def test_br_aria_attributes(self):
        br = HTMLBr("parent_id")
        br.set_attribute("role", "presentation")
        br.set_attribute("aria-hidden", "true")
        self.assertTrue(br.has_attribute("role"))
        self.assertTrue(br.has_attribute("aria-hidden"))
        # ARIA in HTML allows no other aria-* attribute on br
        with self.assertRaises(NodeAttributeError):
            br.set_attribute("aria-label", "new line")

    # -----------------------------------------------------------------------

    def test_br_data_attribute(self):
        br = HTMLBr("parent_id")
        br.set_attribute("data-tooltip", "center")
        self.assertTrue(br.has_attribute("data-tooltip"))

    # -----------------------------------------------------------------------

    def test_div_aria_and_global_attributes(self):
        div = BaseTagNode(None, None, "div")
        self.assertEqual("aria-hidden", div.check_attribute("aria-hidden"))
        self.assertEqual("popover", div.check_attribute("popover"))

    # -----------------------------------------------------------------------

    def test_every_aria_attribute_of_the_standard(self):
        # The states and properties of WAI-ARIA 1.2.
        names = ("activedescendant", "atomic", "autocomplete", "busy", "checked", "colcount", "colindex",
                 "colspan", "controls", "current", "describedby", "details", "disabled", "dropeffect",
                 "errormessage", "expanded", "flowto", "grabbed", "haspopup", "hidden", "invalid",
                 "keyshortcuts", "label", "labelledby", "level", "live", "modal", "multiline",
                 "multiselectable", "orientation", "owns", "placeholder", "posinset", "pressed",
                 "readonly", "relevant", "required", "roledescription", "rowcount", "rowindex",
                 "rowspan", "selected", "setsize", "sort", "valuemax", "valuemin", "valuenow", "valuetext")
        self.assertEqual(48, len(names))
        for node in (BaseTagNode(None, None, "div"), HTMLHr(None)):
            for name in names:
                self.assertEqual("aria-" + name, node.check_attribute("ARIA-" + name))
            self.assertEqual("role", node.check_attribute("role"))

    # -----------------------------------------------------------------------

    def test_unknown_aria_attribute(self):
        for node in (BaseTagNode(None, None, "div"), HTMLHr(None), HTMLBr(None)):
            for name in ("aria-labeledby", "aria-", "aria-foo", "ARIA-Foo"):
                with self.assertRaises(NodeAttributeError):
                    node.set_attribute(name, "value")
                self.assertFalse(node.has_attribute(name.lower()))

    # -----------------------------------------------------------------------

    def test_div_any_aria_attribute(self):
        div = BaseTagNode(None, None, "div")
        self.assertEqual("aria-describedby", div.check_attribute("aria-describedby"))
