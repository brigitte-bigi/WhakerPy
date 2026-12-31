# HTMLMaker package

## Scope

The `htmlmaker` package implements the **HTML layer** of WhakerPy.

It builds an HTML page as a tree of nodes and serializes it into a string
or a file. There is no templating engine: the HTML content is created
**fully dynamically** from Python.

> Neither the integrity of the tree nor the compliance with the HTML
> standard are verified.

Only the name of an attribute is checked: a name which is neither an HTML
attribute nor an attribute of [WAI-ARIA 1.2](https://www.w3.org/TR/wai-aria-1.2/)
raises a `NodeAttributeError`. For example, `aria-labeledby` is refused: the
right name is `aria-labelledby`.

The `svg` and `math` elements have their own standard: the names of their
attributes are not checked, except the `aria-*` ones, and they are written as
they are given. Their content is given as a value, because its elements are not
HTML ones:

```python
>>> from whakerpy.htmlmaker import HTMLNode
>>> logo = HTMLNode(None, "logo", "svg", value='<circle cx="5" cy="5" r="4" />')
>>> logo.set_attribute("viewBox", "0 0 10 10")
'viewBox'
```

The `aria-*` attributes are not checked against
[ARIA in HTML](https://www.w3.org/TR/html-aria/), which lists, element by
element, the `aria-*` attributes allowed: `BaseTagNode` accepts any `aria-*`
attribute of WAI-ARIA 1.2 on any element. For example, an `EmptyNode` with the tag `br`
accepts `aria-label`, which ARIA in HTML does not allow on `br`; only
`HTMLBr` refuses it.

This package has **no dependency** on the `httpd` or `webapp` packages.


## Node hierarchy

Every element of a page is a node. All nodes derive from `BaseNode`:

```
BaseNode
├── Doctype                 (leaf, no attribute)
├── HTMLComment             (leaf, no attribute)
├── HTMLTree                (the page: a Doctype and an <html> node)
│   └── HTMLTreeError       (a tree serializing an HTTP error page)
└── BaseTagNode             (a tag with attributes)
    ├── EmptyNode           (a self-closing tag, no child)
    │   ├── HTMLInputText
    │   ├── HTMLImage
    │   ├── HTMLHr
    │   └── HTMLBr
    └── TagNode             (a tag with children)
        └── HTMLNode
            ├── HTMLRadioBox
            ├── HTMLButtonNode
            ├── HTMLHeadNode
            ├── HTMLHeaderNode
            ├── HTMLNavNode
            ├── HTMLMainNode
            ├── HTMLFooterNode
            └── HTMLScriptNode
```

## Modules

| Module | Content |
|--------|---------|
| `basenodes/` | `BaseNode`, `Doctype`, `HTMLComment` |
| `emptynodes/` | `BaseTagNode`, `EmptyNode` and the self-closing tags |
| `htmnodes/` | `TagNode`, `HTMLNode`, `HTMLRadioBox`, `HTMLButtonNode` |
| `treeelts.py` | the body sections: head, header, nav, main, footer, script |
| `treenode.py` | `HTMLTree`, the page assembling all the nodes |
| `treeerror.py` | `HTMLTreeError`, a tree for HTTP error pages |
| `hconsts.py` | the known tags, the self-closing (empty) ones, and the known attributes |
| `hexc.py` | the node exceptions (`NodeTagError`, `NodeKeyError`, ...) |


## Typical usage example

```python
>>> # Create a tree. By default, it contains a head node and a body.
>>> # The body is made of several children:
>>> #   body_header, body_nav, body_main, body_footer, body_script
>>> tree = HTMLTree("home")
>>> # Add a title node to the main of the body with the generic method 'element'
>>> tree.element("h1")
>>> # Add a paragraph node to the main of the body. The generic method
>>> # 'element' creates the node and appends it as a child in a single call.
>>> p_node = tree.body_main.element("p", value="This is a paragraph.")
>>> # Serialize the HTML tree into a string
>>> html_content = tree.serialize()
>>> # Serialize the HTML tree into a file
>>> tree.serialize_to_file("/path/to/my/file.html")
```


## Escaping the values

The value of a node and the values of its attributes are serialized **as they
are given**. They can contain HTML code, so this package never escapes them:
escaping a text is up to the code that creates the node.

Any text that this code did not write itself has to be escaped with
`html.escape()`, of the Python standard library, before it is given to a node:
an event of a request, the content of a file, a field of a database, etc.
Without it, a visitor can inject a script into the page (XSS).

```python
>>> import html
>>> text = '<img src="x" onerror="alert(1)">'
>>> p_node = tree.body_main.element("p", value=html.escape(text))
>>> p_node.set_attribute("title", html.escape(text))
```

`html.escape()` expects a string, and has to be applied only once. It is not
enough in two cases:

- the URL of a `href` or `src` attribute: its scheme has to be checked too,
  because `javascript:...` is left unchanged;
- the content of a `script` or `style` element: the entities are not decoded
  there by the browser.
