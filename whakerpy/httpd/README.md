# HTTPD package

## Scope

The `httpd` package implements the **HTTP layer** of WhakerPy.

It provides:

- a local HTTP server (based on `http.server`)
- a WSGI-compatible execution path
- a unified policy mechanism for request filtering and response post-processing

This package **does not** implement application logic.
It implements **transport, routing, and security policies**.



## Design principles

### 1. Strict separation of responsibilities

| Concern | Location |
|------|---------|
| HTTP protocol handling | `HTTPDHandler`, `BaseHTTPDServer` |
| Web application data | `WebSiteData` (outside this package) |
| HTML generation | `BaseResponseRecipe` (outside this package) |
| Security / routing policies | `HTTPDPolicy`, `BlackListAgent`, `BlackListPath`, `BanList`, `SignedURL` |
| Static file access control | `FileAccessChecker`, `UnixPermissions` |
| What a client sends | `HTTPDRequest`, `RequestPath`, `RequestHeaders`, `RequestBody` |
| What a client receives | `HTTPDAnswer`, `ErrorAnswer`, `FileAnswer`, `PageAnswer`, `HeadAnswer`, `HTTPDStatus`, `HTMLTreeError` |
| Choice of the answer | `HTTPDResponder` |
| Dynamic pages of an application | `PageSet` |
| File of the disk | `StaticFile` |
| JSON configuration file | `ConfigFile` |

No class mixes **data**, **business logic**, and **transport policy**.


### 2. One decision point

All request filtering and security decisions are centralized in **one class**:
`HTTPD Policy`. Neither handlers nor responses implement:

- blacklist checks
- signed URL verification
- security decisions

They delegate **once** to the policy.


### 3. Identical behavior in local HTTPD and WSGI

`HTTPDResponder` chooses the answer to a request, and it asks the policy. It is
the parent class of:

- `HTTPDHandler` (local server)
- `WSGIApplication` (uWSGI / production)

This guarantees:

- same access rules
- same answers: status, headers and content
- same error responses
- same security semantics



## Main classes and relationships

### BaseHTTPDServer

Role:

- orchestrates request handling
- stores baked pages
- owns the policy instance

Responsibilities:

- page creation (`_create_pages`)
- page baking (`page_bakery`, which receives an `HTTPDRequest` and returns an
  `HTTPDAnswer`)
- policy configuration (`configure`)
- delegation to `HTTPDPolicy`

It **does not**:

- inspect requests
- apply security rules
- know blacklist or signed URL details


### HTTPDResponder

Role:

- choose the answer to a request, whatever the server

The answer is the first one of this list, for a `GET`, a `HEAD` and a `POST`:

1. the refusal of the request by the policy
2. the refusal of the requested file by the policy, even if this file does not
   exist
3. the static file, if it exists
4. the dynamic page
5. an error page, if there is neither such a file nor such a page

A dynamic page is in the root of the web site: `/index.html` is the page
`"index.html"`, but `/folder/index.html` is not, and it is answered with a 404.

A static file can be kept in the caches. A dynamic page is never kept, unless
its answer has its own `CacheControl`, and neither is the error page of a
missing one.

A server inherits from this class, and it overrides what depends on it: the
root of the web site, its policy and its pages.


### HTTPDHandler

Role:

- receive HTTP requests
- normalize paths and queries
- delegate decisions to the server policy

Flow (GET / HEAD / POST):

1. extract the query string, then normalize the path
2. get the answer chosen by `HTTPDResponder`, its parent class: the policy
   (`policy_check`, `policy_check_file`) and the pages (`page_bakery`) are the
   ones of the server
3. send the response

The static files are searched in the root of the web site, which is the
`default_path` key of `BaseHTTPDServer.configure()`, or the current folder
without this key.

A `GET` carries its data in the query string exactly the way a `POST`
carries it in its body: both are parsed into the same `events` dictionary
(see `HTTPDRequest.get_events()`). Because a `GET` is a navigation and not a form
submission, query parameters the recipe does not handle (status `205`) do
not prevent the page from being served: the baked page is returned with a
`200`.

The server answers several requests at the same time, even with the same
recipe. The events of a request never wait for the ones of another request:
while a long event is processed, the page still answers, for example to give
its progress. Each request has its own status and its own data. The tree is
changed and serialized by one request at a time, once the events are
processed. The recipes created with the same tree, like the ones of
`WebSiteData.create_pages()`, share the lock of this tree. A recipe that
changes its tree elsewhere than in `_invalidate()` and `_bake()` can hold this
lock, given by `get_lock()`. The other members of a recipe are shared by all
the requests of its page.

The events hold what the client sent, unchanged. A recipe that writes one of
them into its page has to escape it with `html.escape()`: see "Escaping the
values" in the README of the `htmlmaker` package.

A `HEAD` is answered with the status and the headers of a `GET` of the same
path, and with the length of the content, but without the content.

No security logic exists here.


### HTTPDPolicy

Role:

- central decision engine
- transport-level security and routing policy

Current policies implemented:

- refusal of a path with a null character, answered with a 400 page
- temporary ban of the client addresses that met a forbidden URL path
- blacklist of user agents
- blacklist of URL paths
- signed URLs (time-limited access)
- refusal of the configuration file and of the entry file of a web site
- refusal of a static file out of the served paths

A static file is served only if it is placed in the root of the web site, or
in one of the folders of the `"staticspath"` key. Without that key, no
sub-folder is served. The root of the web site, which holds the folders of
the `"staticspath"` key, is its `default_path` folder: the `default_path`
parameter of `WSGIApplication`, or the `default_path` key of
`BaseHTTPDServer.configure()`. A hidden file of the root, whose name starts with a
dot, is never served, except in a declared folder.

Two files are never served, whatever their read permissions: the
configuration file of a web site, because it holds the secret of the signed
URLs, and the file that built the WSGI application, the one that calls its
constructor. The application gives both paths to the policy — it knows the file
that built it without being told its name, even if its class is derived in
another file — and `check_file()` compares the
resolved path of a static file with them before that file is served.
The local server receives both paths from the `config_file` and `entry_file`
keys of `BaseHTTPDServer.configure()`; `WebSiteApplication` gives the entry
file, the one that calls its constructor.

Responsibilities:

- accept or reject a request: `check()` and `check_file()` return the answer to
  what is refused, which is an `HTTPDAnswer`, or `None` if it is accepted
- generate standard rejection responses
- post-process outgoing HTML (`finalize_html`): a protected link is signed as
  the browser reads it, whether its `&` is written `&` or `&amp;`, and a link
  to a protected folder is signed for the default page of this folder

This is the **only** place where:

- blacklist logic exists
- signed URL verification exists
- HTML rewriting for signed URLs exists
- the files never served are refused


### ConfigFile

Role:

- read the JSON configuration file of a web site

`get_section()` returns its `"WhakerPy"` section. It is the only place where
this file is read: `Blacklist`, `SignedURL` and `WebSiteData` use it.


### Blacklist, BlackListAgent, BlackListPath

Role:

- store and match forbidden entries

`Blacklist` stores the entries and reads them from a dict or from a file.
It is the base class of the two blacklists of the package. Each subclass
tells what an entry is tested against, and with which rule:

| Class | Tested against | Rule |
|------|---------|------|
| `BlackListAgent` | the `User-Agent` header | the entry is a substring of the header |
| `BlackListPath` | the URL path | the path starts with the entry as a whole name, starts with an entry ended by `*` without its `*`, or ends with the entry |

The two lists are configured by two distinct keys of the `"WhakerPy"`
section: `"blacklist"` holds the user agents, `"blacklistpath"` holds the
URL paths. The `"blacklist"` key is tested against the `User-Agent` only:
a path fragment written there has no effect any more, and has to be moved
to `"blacklistpath"`.

An entry of `"blacklistpath"` is written the way it appears in the path:
`/wp-login.php`, `/.git/`, `.php`. The middle of a path is never tested, so
an entry rejects what it names and nothing else: `/admin` rejects `/admin`,
`/admin/` and `/admin/page.html`, but not `/administration.html`. An entry
ended by `*` rejects every path that starts with what precedes the `*`, like
in the rules of robots.txt (RFC 9309): `/wp-*` rejects `/wp-admin` and
`/wp-login.php`. An entry that is the start of a name has to be ended by `*`:
written without it, like `/wp-`, it rejects `/wp-` and `/wp-/...` only, not
`/wp-admin` any more.

Characteristics:

- configuration-based
- supports file-based or dict-based configuration
- pure matching logic

It does **not**:

- decide responses
- know HTTP semantics


### BanList

Role:

- reject, during a short duration, the addresses that met a forbidden path

Characteristics:

- an address is recorded by `HTTPDPolicy` when `BlackListPath` matched
- the comparison is exact: an address is never a part of another one
- the entries are stored in a file, shared by the processes of a server
- an entry older than the duration is dropped by the first reading that
  finds it, so no address is kept longer than the duration

The `"banlist"` key of the `"WhakerPy"` section holds the path of that file
and the duration in seconds:

```json
"banlist": {"file": "banned.txt", "duration": 7200}
```

The path is used as it is written, so a relative one depends on the working
directory of the server. This list is the only state the package keeps
while a server runs, and a site has three conditions to check before it
enables the key:

- the file is placed outside what the server serves, because it holds the
  addresses of the visitors
- `REMOTE_ADDR` must carry the address of the visitor and not the one of a
  relay of the hosting, otherwise a single ban reaches every reader
- the duration stays short, because a campus or a mobile operator shares
  one address between many readers

It does **not**:

- decide responses
- know HTTP semantics


### SignedURL

Role:

- stateless signed URL mechanism

Characteristics:

- HMAC-based
- time-limited (TTL)
- no cookies
- no server-side state
- standard library only

The `"signedurl"` key of the `"WhakerPy"` section holds the secret, the paths
to be protected, the names of the two parameters of the query, and two
lifetimes in seconds:

```json
"signedurl": {"secret": "...", "ttl": 120, "pagettl": 86400,
              "protect": [{"prefix": "/text_", "suffix": ".html"}],
              "querykeys": {"ts": "ts", "sig": "sig"}}
```

- `"ttl"` is how long a signed URL opens a page: a GET or a HEAD is refused
  after it, so a URL which was copied does not open the page any more
- `"pagettl"` is how long that page, once it is open, is answered: a POST is
  sent by a page which is already open, and it is refused after it

Both run from the signature: `verify()` checks the first one, and
`verify_open_page()` checks the second one. `HTTPDPolicy` chooses between them
with the method of the request. The `"pagettl"` key is optional: it is `"ttl"` if it is
missing. It is never less than `"ttl"`.

The paths and the lifetimes are known by `SignedURL` only: `match_protect()`
tells if a path is protected, and `sign()` returns the signed URL of a path.

It does **not**:

- know request context
- know HTML
- apply policy decisions


### HTTPDRequest

Role:

- a request, whatever the server which received it

| Class | What it represents |
|------|---------|
| `HTTPDRequest` | the request: its method, its path, its headers and its events |
| `RequestPath` | the decoded path of the URL, without its query string |
| `RequestHeaders` | the headers, with the same names for the local server and for WSGI |
| `JsonBody`, `FormBody`, `MultipartBody` | the received data, in one of the three formats which can be read; `FormBody` reads the query string too |
| `MultipartPart` | a field or a file of a multipart form |

A path of a URL is not a path of a file: the first one is a `RequestPath`, and
the second one is a `StaticFile`.

The body is read when the events are requested, and only once: a request which
is refused by the policy is never read. The local server receives a body which
was not read, without keeping it, before it sends the answer: the client could
lose this answer otherwise. A body that can't be read raises a
`RequestBodyError`, and it is answered with a 400 page.

If a form has several files, only the first one is given in the event
`"upload_file"`.


### HTTPDAnswer

Role:

- an answer: its status, its content, and its headers

| Class | Created with | Content |
|------|---------|------|
| `HTTPDAnswer` | a status and a content | the given one, empty for a refusal |
| `ErrorAnswer` | a status and a message | an error page, whose message is escaped |
| `FileAnswer` | a `StaticFile` | the file, or an error page if it can't be sent |
| `PageAnswer` | a page and a request | the HTML page, or its data |
| `HeadAnswer` | another answer | empty: only the status and the headers are sent |

The data of a page are sent with the type `application/json` if they are a
dictionary. The format of a string or of bytes is unknown: they are sent with
the type of the page.

A `CacheControl` is the right to keep an answer. Nobody has it when the object
is created: `allow_browser()` gives it to the browser, and `allow_shared()` to a
shared cache like Varnish. Both can be given a duration, in seconds. It is
required to give the right to a shared cache only: `allow_shared(3600)`.

A `StaticFile` knows its type, its size, its permissions and its content, and
nothing about HTTP. A file of 100 MiB or more is never read at once: its
content is an iterator.


### PageSet

Role:

- the dynamic pages of an application, each one with its name

It is used like a dictionary: `self._pages["index.html"] = page`. Its `bake()`
method receives an `HTTPDRequest`, and returns the answer of the requested page,
or a 404 page if there is no such page.

No policy logic in any of these classes.


### FileAccessChecker / UnixPermissions

Role:

- static file access control, before any file is served

Characteristics:

- `UnixPermissions` reads the owner / group / others read bits of a file
- `FileAccessChecker` answers `read_allowed(who)` for a given file
- used by `StaticFile` to refuse unreadable files

It does **not**:

- know HTTP semantics
- apply routing or blacklist rules


### HTTPDStatus

Role:

- HTTP status abstraction
- generation of consistent HTML error pages


## Request lifecycle (simplified)

HTTP request
↓
HTTPDHandler / WSGIApplication
↓
HTTPDResponder
↓
HTTPDPolicy.check(path, query, headers, client_address), then HTTPDPolicy.check_file(filepath)
↓
├─ rejected → error response (an empty body for a blacklisted or banned request)
└─ allowed → content resolution
├─ static file
└─ dynamic page (bakery)
↓
HTTPDPolicy.finalize_html (HTML of a dynamic page only)
↓
response sent



## Why policies are not in Responses

Responses:

- generate HTML content
- express application UI logic

They must **not**:

- know routing rules
- know security constraints
- modify URLs for transport reasons

Signed URLs, blacklist, and access rules are **transport policies**, not UI logic.


## Extensibility

New policies can be added by extending `HTTPDPolicy`, for example:

- rate limiting
- authentication
- CSP headers
- referer rules

Without modifying:

- handlers
- responses
- applications



## Summary

- `httpd` implements the **HTTP engine**
- policies are centralized, explicit, and testable
- no hidden coupling between UI and security
- same behavior in local and production environments
- no cookies, no sessions, no external dependencies
- one state only, on disk: the temporary list of banned addresses

This package is the **boundary** between applications and the web.

