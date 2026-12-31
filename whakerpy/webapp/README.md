# WebApp package

## Scope

The `webapp` package implements the **application layer** of WhakerPy.

It is responsible for:

- loading and validating web application configuration
- launching a local HTTP server
- connecting applications to the HTTPD engine
- providing a clean interface between **applications** and **HTTP transport**

This package **does not** implement HTTP mechanics or security logic.
Those belong to `httpd`.


## Design principles

### 1. Clear separation from HTTPD

| Concern | Package |
|------|---------|
| HTTP protocol, handlers, policies | `httpd` |
| Application configuration and launch | `webapp` |
| HTML tree and serialization | `htmlmaker` |
| UI / HTML response recipe | `WebSiteResponse` (subclass of `httpd.BaseResponseRecipe`) |

`webapp` glues **applications** to the **HTTP engine**.


### 2. One application = one configuration

Each web application is described by:

- a JSON configuration file
- parsed once into a `WebSiteData` object

That object becomes the **single source of truth** for:

- page tree
- static paths
- blacklist rules
- signed URL rules

No duplicated parsing.


### 3. Same application, two execution modes

The same application can run:
- locally with its built-in HTTP server;
- in production or locally with uWSGI / WSGI service.

`webapp` ensures:

- identical configuration
- identical policy behavior
- no application-side branching


## Main modules and roles

### WebSiteData

Role:

- configuration loader and validator

Main class:

- `WebSiteData`

Responsibilities:

- parse JSON configuration
- expose structured attributes (pages, static paths, blacklist, signed_url)
- create the dynamic page tree

It does **not**:

- serve HTTP
- apply policies
- generate responses

It is a **data container**, not a controller.

Title and description of a page:

A page entry of the JSON file can give the `"title"` and the `"description"`
of the page. They are returned by `title(page)` and `short_description(page)`;
the description is cut to 160 characters.

`WebSiteData` does not put them into the page: a response recipe can place
them into the head of its tree with `head.title()` and `head.description()`.
The latter creates `<meta name="description" content="...">`.

### WebSiteApplication

Role:

- local application launcher

Main class:

- `WebSiteApplication`

Responsibilities:

- instantiate the HTTP server (`BaseHTTPDServer`)
- pass configuration to the server
- start / stop the local server
- compute client URL

This is the **only place** where:

- server lifecycle is managed, except the shutdown of the server by
  `HTTPDHandler` when a page answers with the status 410
- configuration is injected into the server

It does **not**:

- handle requests
- implement policies
- generate HTML


### WebSiteResponse

Role:

- base interface between applications and the server

Responsibilities:

- define how an application exposes pages
- load the body->main content of a page from its file
- provide default behaviors

This module defines the **contract** an application must satisfy
to be served by WhakerPy.

It does **not**:

- know routing rules
- know security policies
- access configuration directly


### WSGIApplication

Role:

- WSGI entry point for production deployment

Main class:

- `WSGIApplication`

Responsibilities:

- adapt WhakerPy to the WSGI interface
- register pages (`add_page`)
- forward requests to the same HTTPD logic
- apply the same policies as the local server
- forget the pages created on demand and no longer requested

Guarantees:

- identical behavior local / production
- no duplicated logic: the answer is chosen by `HTTPDResponder`, the parent
  class of `WSGIApplication` and of the local `HTTPDHandler`
- a `GET` request carries its parameters the same way a `POST` does, and an
  unhandled `GET` event (status `205`) still serves the page with a `200`,
  exactly like the local `HTTPDHandler`
- a `HEAD` request gets the status and the headers of a `GET`, with the
  length of its content but without the content
- a method other than `GET`, `HEAD` and `POST` gets a `501`, like in the
  local server

Pages created on demand:

The web page maker is `WebSiteData` or a class which inherits from it. Its
`bake_response()` returns the recipe of the requested page, and this recipe is
kept under the name of the page. By default, it is a `WebSiteResponse` for a
page declared in the JSON configuration file, and any other name gets a 404.

A subclass overrides `bake_response()` to use another recipe:

```python
class MySiteData(WebSiteData):

    def bake_response(self, page_name, default=""):
        if page_name in self:
            return MyResponse(os.path.join(default, self.filename(page_name)))
        return None

application = WSGIApplication(web_page_maker=MySiteData, default_web_json="webapp.json")
```

It can also create the pages which are not declared. Robots ask for names
nobody will ask for again, so the number of kept recipes grows with no limit.

The `"pagesduration"` key of the `"WhakerPy"` section is a number of
seconds: a page created on demand is removed when that many seconds elapsed
since the last request for its name. Without the key, nothing is removed.

Only the pages created on demand are removed:

- a page declared in the JSON file is kept: it is a page of the web site
- a page added by `add_page()` is kept: the application chose to serve it,
  and the web page maker may not be able to create it again
- a page created on demand was created by the web page maker, which creates
  it again at the next request for its name

The duration is counted from the last request and not from the creation, so
a page in use keeps its recipe.


## Extensibility

This package is the right place to add:

- new application launchers
- alternative configuration sources
- new application descriptors

Without touching:

- HTTP handlers
- security policies
- application code


## Summary

- `webapp` is the **application orchestration layer**
- it loads configuration once
- it launches applications consistently
- it bridges applications and HTTPD cleanly
- it keeps application code independent of transport details

This package defines **how an application becomes a website**.





