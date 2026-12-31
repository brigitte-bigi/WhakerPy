"""
:filename: tests.htmlmaker.test_htree.py
:author: Brigitte Bigi
:contact:  contact@sppas.org
:summary: Tests for HTMLTree in package htmlmaker.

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

import os
import tempfile
import unittest

from whakerpy.htmlmaker.hexc import NodeChildTagError
from whakerpy.htmlmaker.hexc import NodeTypeError
from whakerpy.htmlmaker.hexc import NodeIdentifierError
from whakerpy.htmlmaker.basenodes import HTMLComment
from whakerpy.htmlmaker.emptynodes import EmptyNode
from whakerpy.htmlmaker.htmnodes import HTMLNode

from whakerpy.htmlmaker.treeelts import HTMLHeadNode
from whakerpy.htmlmaker.treeelts import HTMLHeaderNode
from whakerpy.htmlmaker.treeelts import HTMLNavNode
from whakerpy.htmlmaker.treeelts import HTMLFooterNode
from whakerpy.htmlmaker.treeelts import HTMLScriptNode
from whakerpy.htmlmaker.treenode import HTMLTree
from whakerpy.htmlmaker.treeerror import HTMLTreeError

from whakerpy.httpd.hstatus import HTTPDStatus

# ---------------------------------------------------------------------------


class TestHeadNode(unittest.TestCase):

    def test_init(self):
        node = HTMLHeadNode(parent=None)
        self.assertEqual("head", node.identifier)

    def test_error(self):
        node = HTMLHeadNode(parent=None)
        with self.assertRaises(NodeChildTagError):
            node.append_child(HTMLNode(parent=node.identifier, identifier=None, tag="p"))

    def test_append(self):
        node = HTMLHeadNode(parent=None)
        child_node = EmptyNode(node.identifier, None, "meta")
        node.append_child(child_node)
        with self.assertRaises(NodeChildTagError):
            node.append_child(EmptyNode(node.identifier, None, "img"))

    def test_append_each_element_of_a_head(self):
        node = HTMLHeadNode(parent=None)
        node.append_child(EmptyNode(node.identifier, None, "base", {"href": "/"}))
        for tag in ("noscript", "script", "style", "template", "title"):
            node.append_child(HTMLNode(node.identifier, None, tag))
        for tag in ("link", "meta"):
            node.append_child(EmptyNode(node.identifier, None, tag))
        self.assertEqual(8, node.children_size())

    def test_append_a_comment(self):
        node = HTMLHeadNode(parent=None)
        node.append_child(HTMLComment(node.identifier, "The style sheets"))
        node.title("A title")
        self.assertEqual(2, node.children_size())
        self.assertIn(" The style sheets ", node.serialize())

    def test_insert_a_comment(self):
        node = HTMLHeadNode(parent=None)
        node.title("A title")
        comment = HTMLComment(node.identifier, "The title")
        node.insert_child(0, comment)
        self.assertIs(comment, node.get_nidx_child(0))

    def test_insert(self):
        node = HTMLHeadNode(parent=None)
        child_node = EmptyNode(node.identifier, None, "meta")
        node.insert_child(1, child_node)
        with self.assertRaises(NodeChildTagError):
            node.insert_child(0, EmptyNode(node.identifier, None, "img"))

    def test_title(self):
        node = HTMLHeadNode(parent=None)
        node.title("A title")
        self.assertIn("A title", node.serialize())

        node.title("Another title")
        html = node.serialize()
        self.assertEqual(1, html.count("<title>"))
        self.assertIn("Another title", html)
        self.assertNotIn("A title", html)

    def test_meta(self):
        node = HTMLHeadNode(parent=None)
        node.meta({"charset": "utf-8"})
        self.assertIn('<meta charset="utf-8" />', node.serialize())

        with self.assertRaises(TypeError):
            node.meta("charset")

    def test_description(self):
        node = HTMLHeadNode(parent=None)
        node.description("A short description.")
        self.assertIn('<meta name="description" content="A short description." />', node.serialize())

        node.description("Another description.")
        html = node.serialize()
        self.assertEqual(1, html.count("<meta"))
        self.assertIn('<meta name="description" content="Another description." />', html)

    def test_link(self):
        node = HTMLHeadNode(parent=None)
        node.link("icon", "static/favicon.ico")
        self.assertIn('<link rel="icon" href="' + os.sep + 'static/favicon.ico" />', node.serialize())

        node = HTMLHeadNode(parent=None)
        node.link("stylesheet", "/static/main.css", link_type="text/css")
        self.assertIn('<link rel="stylesheet" href="/static/main.css" type="text/css" />', node.serialize())

    def test_script(self):
        node = HTMLHeadNode(parent=None)
        node.script("static/main.js", "application/javascript")
        expected = '<script type="application/javascript" src="' + os.sep + 'static/main.js"></script>'
        self.assertIn(expected, node.serialize())

        node = HTMLHeadNode(parent=None)
        node.script("var a = 1;", None)
        html = node.serialize()
        self.assertIn("var a = 1;", html)
        self.assertNotIn("type=", html)

    def test_css(self):
        node = HTMLHeadNode(parent=None)
        node.css("body { color: red; }")
        html = node.serialize()
        self.assertIn("<style>", html)
        self.assertIn("body { color: red; }", html)

    # -----------------------------------------------------------------------

    def test_children_have_the_head_as_parent(self):
        node = HTMLHeadNode(parent=None)
        node.title("A title")
        node.description("A short description.")
        node.meta({"charset": "utf-8"})
        node.link("icon", "/static/favicon.ico")
        node.script("/static/main.js", "application/javascript")
        node.script("var a = 1;", None)
        node.css("body { color: red; }")
        self.assertEqual(7, node.children_size())
        for i in range(node.children_size()):
            self.assertEqual("head", node.get_nidx_child(i).get_parent())

    # -----------------------------------------------------------------------

    def test_link_with_an_empty_href(self):
        node = HTMLHeadNode(parent=None)
        node.link("icon", "")
        self.assertIn('<link rel="icon" href="" />', node.serialize())

    # -----------------------------------------------------------------------

    def test_link_with_a_one_letter_href(self):
        node = HTMLHeadNode(parent=None)
        node.link("icon", "a")
        self.assertIn('<link rel="icon" href="' + os.sep + 'a" />', node.serialize())

    # -----------------------------------------------------------------------

    def test_script_with_an_empty_src(self):
        node = HTMLHeadNode(parent=None)
        node.script("", "application/javascript")
        self.assertIn('<script type="application/javascript" src=""></script>', node.serialize())

    # -----------------------------------------------------------------------

    def test_script_with_a_one_letter_src(self):
        node = HTMLHeadNode(parent=None)
        node.script("a", "application/javascript")
        expected = '<script type="application/javascript" src="' + os.sep + 'a"></script>'
        self.assertIn(expected, node.serialize())

# ---------------------------------------------------------------------------


class TestTree(unittest.TestCase):

    def test_init(self):
        tree = HTMLTree("home")
        self.assertTrue(tree.is_root())
        self.assertFalse(tree.is_leaf())
        self.assertTrue(tree.has_child("html"))
        self.assertIsInstance(tree.head, HTMLNode)
        self.assertIsInstance(tree._get_body(), HTMLNode)
        self.assertIsInstance(tree.body_header, HTMLNode)
        self.assertIsInstance(tree.body_main, HTMLNode)
        self.assertIsInstance(tree.body_footer, HTMLNode)

        self.assertEqual(tree.body_header.identifier, "body_header")
        self.assertEqual(tree.body_main.identifier, "body_main")
        self.assertEqual(tree.body_footer.identifier, "body_footer")

    def test_add_html_attribute(self):
        tree = HTMLTree("home")
        tree.add_html_attribute("lang", "en")
        self.assertEqual(tree._HTMLTree__html.get_attribute_value("lang"), "en")
        with self.assertRaises(TypeError):
            tree.add_html_attribute("lang", 3)
        with self.assertRaises(ValueError):
            # NodeAttributeError.
            # The attribute can't be assigned to this element.
            tree.add_html_attribute("language", "en")

    def test_add_body_attribute(self):
        tree = HTMLTree("home")
        tree.add_body_attribute("class", "container")
        self.assertEqual(tree.get_body_attribute_value("class"), "container")

    def test_set_body_attribute(self):
        tree = HTMLTree("home")
        tree.set_body_attribute("id", "main-content")
        self.assertEqual(tree.get_body_attribute_value("id"), "main-content")

    def test_set_head(self):
        tree = HTMLTree("home")
        head_node = HTMLNode(tree.identifier, "head", "head")
        tree.set_head(head_node)
        self.assertIs(tree.get_head(), head_node)

    def test_set_head_error(self):
        tree = HTMLTree("home")
        with self.assertRaises(NodeTypeError):
            tree.set_head("head")
        with self.assertRaises(NodeIdentifierError):
            tree.set_head(HTMLNode(None, "other", "head"))

    def test_get_body_identifier(self):
        tree = HTMLTree("home")
        self.assertEqual("body", tree.get_body_identifier())

    def test_insert_body_child(self):
        tree = HTMLTree("home")
        node = HTMLNode(tree.get_body_identifier(), "intro", "div")
        tree.insert_body_child(node)
        self.assertIs(node, tree._get_body().get_nidx_child(0))

        with self.assertRaises(ValueError):
            tree.insert_body_child(HTMLNode(tree.get_body_identifier(), None, "div"), -1)

    def check_order(self, tree, texts):
        """Check that the texts are in the serialized tree, in the given order."""
        html = tree.serialize()
        for text in texts:
            self.assertEqual(1, html.count(text), text)
        positions = [html.index(text) for text in texts]
        self.assertEqual(sorted(positions), positions)

    def test_insert_body_child_is_serialized(self):
        tree = HTMLTree("home")
        tree.body_header.element("p", value="Header")
        tree.element("p").set_value("Main")
        tree.body_footer.element("p", value="Footer")
        body = tree.get_body_identifier()
        tree.insert_body_child(HTMLNode(body, "skip", "a", value="Skip"))
        # Its index is the one after the skip link, the header, the nav and the main.
        tree.insert_body_child(HTMLNode(body, "aside", "aside", value="Aside"), 4)
        self.check_order(tree, ("<body>", "Skip", "Header", "Main", "Aside", "Footer", "</body>"))
        # The nav has no content: it is not serialized.
        self.assertNotIn("<nav>", tree.serialize())

    def test_insert_body_child_without_content_is_serialized(self):
        tree = HTMLTree("home")
        tree.insert_body_child(HTMLNode(tree.get_body_identifier(), None, "dialog"))
        tree.insert_body_child(HTMLComment(tree.get_body_identifier(), "Dialogs"))
        self.check_order(tree, ("<body>", "Dialogs", "<dialog></dialog>", "<main>"))

    def test_replaced_body_children_keep_their_place(self):
        tree = HTMLTree("home")
        tree.insert_body_child(HTMLNode(tree.get_body_identifier(), "skip", "a", value="Skip"))
        tree.set_body_script(HTMLNode(None, "body_script", "script", value="Script"))
        tree.set_body_footer(HTMLNode(None, "body_footer", "footer", value="Footer"))
        tree.set_body_nav(HTMLNode(None, "body_nav", "nav", value="Nav"))
        tree.set_body_header(HTMLNode(None, "body_header", "header", value="Header"))
        self.check_order(tree, ("Skip", "Header", "Nav", "<main>", "Footer", "Script"))

    def test_has_child(self):
        # The direct children of the tree are the doctype and the html element.
        tree = HTMLTree("home")
        self.assertTrue(tree.has_child("html"))
        self.assertTrue(tree.has_child(tree.head.get_parent()))
        self.assertFalse(tree.has_child("body_main"))
        self.assertFalse(tree.has_child("unknown"))

    def test_set_body_header(self):
        tree = HTMLTree("home")
        node = HTMLHeaderNode(parent=None)
        tree.set_body_header(node)
        self.assertIs(node, tree.body_header)
        self.assertEqual("body", node.get_parent())
        self.assertIs(node, tree._get_body().get_nidx_child(0))

        with self.assertRaises(NodeTypeError):
            tree.set_body_header("body_header")
        with self.assertRaises(NodeIdentifierError):
            tree.set_body_header(HTMLNode(None, "other", "header"))

    def test_set_body_nav(self):
        tree = HTMLTree("home")
        node = HTMLNavNode(parent=None)
        tree.set_body_nav(node)
        self.assertIs(node, tree.body_nav)
        self.assertEqual("body", node.get_parent())
        self.assertIs(node, tree._get_body().get_nidx_child(1))

        with self.assertRaises(NodeTypeError):
            tree.set_body_nav("body_nav")
        with self.assertRaises(NodeIdentifierError):
            tree.set_body_nav(HTMLNode(None, "other", "nav"))

    def test_set_body_footer(self):
        tree = HTMLTree("home")
        node = HTMLFooterNode(parent=None)
        tree.set_body_footer(node)
        self.assertIs(node, tree.body_footer)
        self.assertEqual("body", node.get_parent())

        with self.assertRaises(NodeTypeError):
            tree.set_body_footer("body_footer")
        with self.assertRaises(NodeIdentifierError):
            tree.set_body_footer(HTMLNode(None, "other", "footer"))

    def test_set_body_script(self):
        tree = HTMLTree("home")
        node = HTMLScriptNode(parent=None)
        tree.set_body_script(node)
        self.assertIs(node, tree.body_script)
        self.assertEqual("body", node.get_parent())

        with self.assertRaises(NodeTypeError):
            tree.set_body_script("body_script")
        with self.assertRaises(NodeIdentifierError):
            tree.set_body_script(HTMLNode(None, "other", "script"))

    def test_comment(self):
        tree = HTMLTree("home")
        node = tree.comment("A comment")
        self.assertTrue(tree.body_main.has_child(node.identifier))
        self.assertIn("A comment", tree.serialize())

    def test_element(self):
        tree = HTMLTree("home")
        node = tree.element("p", ident="intro", class_name="note")
        self.assertIs(node, tree.body_main.get_child("intro"))
        self.assertEqual("intro", node.get_attribute_value("id"))
        self.assertEqual("note", node.get_attribute_value("class"))

    def test_image(self):
        tree = HTMLTree("home")
        node = tree.image("static/logo.png", "The logo", identifier="logo", class_name="small")
        self.assertIs(node, tree.body_main.get_child("logo"))
        self.assertEqual("static/logo.png", node.get_attribute_value("src"))
        self.assertEqual("The logo", node.get_attribute_value("alt"))
        self.assertEqual("logo", node.get_attribute_value("id"))
        self.assertEqual("small", node.get_attribute_value("class"))

        expected = '<img src="static/logo.png" alt="The logo" id="logo" class="small" />'
        self.assertIn(expected, tree.serialize())
        self.assertNotIn("</img>", tree.serialize())

    def test_button(self):
        tree = HTMLTree("home")
        node = tree.button("Go", "go();", identifier="go", class_name="big")
        self.assertIs(node, tree.body_main.get_child("go"))
        self.assertEqual("Go", node.get_value())
        self.assertEqual("go();", node.get_attribute_value("onclick"))
        self.assertEqual("go", node.get_attribute_value("id"))
        self.assertEqual("big", node.get_attribute_value("class"))

    def test_set_title(self):
        tree = HTMLTree("home")
        tree.set_title("A title")
        self.assertIn("A title", tree.head.serialize())

    def test_add_meta(self):
        tree = HTMLTree("home")
        tree.add_meta({"charset": "utf-8"})
        self.assertIn('<meta charset="utf-8" />', tree.head.serialize())

    def test_add_link(self):
        tree = HTMLTree("home")
        tree.add_link("icon", "/static/favicon.ico")
        self.assertIn('<link rel="icon" href="/static/favicon.ico" />', tree.head.serialize())

    def test_add_link_with_a_type(self):
        tree = HTMLTree("home")
        tree.add_link("stylesheet", "/static/main.css", "text/css")
        expected = '<link rel="stylesheet" href="/static/main.css" type="text/css" />'
        self.assertIn(expected, tree.head.serialize())

    def test_add_css(self):
        tree = HTMLTree("home")
        with tempfile.TemporaryDirectory() as folder:
            filename = os.path.join(folder, "main.css")
            with open(filename, "w") as fp:
                fp.write("body {\n    color: red;\n}\n")
            tree.add_css(filename)
        self.assertIn("body {\n    color: red;\n}\n", tree.head.serialize())

    def test_add_css_link(self):
        tree = HTMLTree("home")
        tree.add_css_link("/static/main.css")
        self.assertIn('<link rel="stylesheet" href="/static/main.css" type="text/css" />', tree.head.serialize())

    def test_add_script(self):
        tree = HTMLTree("home")
        tree.add_script("var a = 1;")
        html = tree.head.serialize()
        self.assertIn('<script type="application/javascript">', html)
        self.assertIn("var a = 1;", html)

    def test_add_script_file(self):
        tree = HTMLTree("home")
        tree.add_script_file("/static/main.js")
        expected = '<script type="application/javascript" src="/static/main.js"></script>'
        self.assertIn(expected, tree.head.serialize())

    def test_serialize_element(self):
        self.assertEqual("", HTMLTree.serialize_element(None))
        with self.assertRaises(NodeTypeError):
            HTMLTree.serialize_element("body_main")

        node = HTMLNode(None, None, "p")
        self.assertEqual("", HTMLTree.serialize_element(node))
        node.set_value("A text.")
        self.assertEqual(node.serialize(), HTMLTree.serialize_element(node))

    def test_serialize_element_with_one_child(self):
        node = HTMLNode(None, "intro", "div")
        node.append_child(HTMLNode(node.identifier, None, "p", value="A text."))
        self.assertEqual(node.serialize(), HTMLTree.serialize_element(node))

    def test_serialize_the_body_sections(self):
        tree = HTMLTree("home")
        sections = (tree.body_header, tree.body_nav, tree.body_main, tree.body_footer, tree.body_script)
        for section in sections:
            section.append_child(HTMLNode(section.identifier, None, "p", value=section.identifier))

        html = tree.serialize(2)

        positions = list()
        for section in sections:
            self.assertIn(section.serialize(2), html)
            positions.append(html.index(section.serialize(2)))
        self.assertEqual(sorted(positions), positions)

    def test_serialize_attributes(self):
        tree = HTMLTree("home")
        tree.add_html_attribute("lang", "en")
        tree.add_body_attribute("class", "dark")
        html = tree.serialize()
        self.assertIn('<html lang="en">', html)
        self.assertIn('<body class="dark">', html)

    def test_serialize_to_file(self):
        tree = HTMLTree("home")
        with tempfile.TemporaryDirectory() as folder:
            filename = os.path.join(folder, "home.html")
            url = tree.serialize_to_file(filename)
            with open(filename) as fp:
                content = fp.read()
        self.assertEqual("file://" + os.path.abspath(filename), url)
        self.assertEqual(tree.serialize(), content)

    def test_set_parent(self):
        tree = HTMLTree("home")
        # create a div with no parent
        node = HTMLNode(None, None, 'div')
        # set the parent to the div
        node.set_parent(tree.body_header.identifier)
        self.assertTrue(node.get_parent() is tree.body_header.identifier)
        # append the div to the tree
        tree.body_header.append_child(node)

    def test_serialize(self):
        value = """<!DOCTYPE html>

<html>
    <head></head>
<body>
    <main></main>

</body>
</html>
"""
        tree = HTMLTree("home")
        self.assertEqual("HTMLTree (home)", str(tree))
        self.assertEqual(tree.serialize(), value)
        self.assertEqual(value, repr(tree))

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
