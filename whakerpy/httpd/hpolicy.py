# -*- coding: UTF-8 -*-
"""
:filename: whakerpy.httpd.hpolicy.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Central HTTP policy (blacklist + signed URL) for both HTTPD and WSGI.

..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2025 Brigitte Bigi, CNRS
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

from __future__ import annotations
import logging
import os
import re
from html import escape
from html import unescape
from html.entities import html5
from urllib.parse import urlsplit
from urllib.parse import urlunsplit
from urllib.parse import parse_qsl
from urllib.parse import urlencode

from .answer import ErrorAnswer
from .answer import HTTPDAnswer
from .hbanlist import BanList
from .hblacklist import BlackListAgent
from .hblacklist import BlackListPath
from .hsignedurl import SignedURL
from .request import RequestPath

# ---------------------------------------------------------------------------


class HTTPDPolicy:
    """Apply HTTP security policies consistently in HTTPD and WSGI.

    This class centralizes the decision to accept or reject a request,
    based on:
    - refusal of a path with a null character
    - temporary ban of the addresses that met a forbidden URL path
    - blacklist of user agents
    - blacklist of URL paths, compared on the canonical form of the path
    - signed URL verification (missing/invalid/expired)
    - refusal of the configuration file and of the entry file of a web site
    
    It must be instantiated once and configured once. The temporary list of
    banned addresses is the only state: it is written in a file while the
    server runs, not in this instance.

    """

    def __init__(self):
        """Create the policy with default (disabled) configuration.
        
        """
        # Persistent set of user agents to reject early in the handler.
        self.__blacklist_agent = BlackListAgent()
        # Persistent set of URL paths to reject early in the handler.
        self.__blacklist_path = BlackListPath()
        # Temporary list of client addresses to reject early in the handler.
        self.__banlist = BanList()
        # Signed URLs
        self.__signed_url = SignedURL()

        self.__blacklist_agent_enabled = False
        self.__blacklist_path_enabled = False
        self.__banlist_enabled = False
        self.__never_served = list()
        self.__static_root = ""
        self.__static_paths = list()
        self.__signed_url_cfg = {"ttl": None, "pagettl": None, "protect": []}

    # -----------------------------------------------------------------------

    def configure(self, config: dict) -> None:
        """Configure the policy from a configuration dict.

        Expected keys:
        - "blacklist": optional, the user agents to reject
        - "blacklistpath": optional, the URL paths to reject
        - "banlist": optional, the file and the duration of the temporary ban
        - "signedurl": optional, the dict of the signed URLs (secret, ttl, pagettl, protect, querykeys)
        - "config_file": optional, the configuration file to never serve
        - "entry_file": optional, the file that built the application
        - "static_root": optional, the root of the web site
        - "staticspath": optional, the folders of the web site to be served
        
        If a key is missing, the corresponding policy is disabled.

        :param config: (dict) The configuration data.

        """
        if type(config) is not dict:
            raise TypeError("HTTPDPolicy.configure: config must be a dict.")

        self.__blacklist_agent_enabled = False
        if "blacklist" in config and config["blacklist"] is not None:
            self.__blacklist_agent.configure(config, "blacklist")
            self.__blacklist_agent_enabled = True

        self.__blacklist_path_enabled = False
        if "blacklistpath" in config and config["blacklistpath"] is not None:
            self.__blacklist_path.configure(config, "blacklistpath")
            self.__blacklist_path_enabled = True

        self.__banlist_enabled = False
        if "banlist" in config and config["banlist"] is not None:
            self.__banlist.configure(config, "banlist")
            self.__banlist_enabled = True

        self.__signed_url_cfg = {"ttl": None, "pagettl": None, "protect": []}
        if "signedurl" in config and config["signedurl"] is not None:
            self.__signed_url_cfg = self.__signed_url.configure(config, "signedurl")

        self.__never_served = list()
        for key in ("config_file", "entry_file"):
            if key in config and config[key] is not None:
                self.__never_served.append(os.path.realpath(config[key]))

        self.__static_root = ""
        self.__static_paths = list()
        if "static_root" in config and config["static_root"] is not None:
            self.__static_root = os.path.realpath(config["static_root"])
            self.__static_paths = self.__served_paths(config.get("staticspath", None))

    # -----------------------------------------------------------------------

    def check(self, path: str, query_string: str, headers, client_address: str, method: str = "GET") -> tuple:
        """Check the request against policies and return decision and response.

        A signed URL opens a page during its "ttl". A POST is sent by a page
        which is already open: its signature is accepted during "pagettl".

        Returned values are:
            - allowed: (bool) True if request is accepted
            - content: (bytes|None) Response body if rejected, otherwise None
            - status: (HTTPDStatus|None) Status if rejected, otherwise None
            - mime_type: (str|None) Mime of the body, None if the body is empty

        :param path: (str) Normalized URL path (without query).
        :param query_string: (str) Raw query string (without '?').
        :param headers: (Any) Request headers or environ. Must support ".get(...)".
        :param client_address: (str) The address of the client of the request.
        :param method: (str) The HTTP method of the request.
        :raises: TypeError: invalid argument type.
        :return: (tuple) (allowed, content, status, mime_type)

        """
        if type(path) is not str:
            raise TypeError("HTTPDPolicy.check: path must be a string.")
        if type(query_string) is not str:
            raise TypeError("HTTPDPolicy.check: query_string must be a string.")
        if type(client_address) is not str:
            raise TypeError("HTTPDPolicy.check: client_address must be a string.")
        if type(method) is not str:
            raise TypeError("HTTPDPolicy.check: method must be a string.")

        user_agent = self._get_user_agent(headers)
        client = self._get_client_address(headers, client_address)

        # 1) Path with a null character
        if "\x00" in path:
            # No file nor page can have such a path: the request is malformed.
            return self.__refuse(ErrorAnswer(400, "The path of the request contains a null character."))

        # 2) Temporary ban of a client address
        if self.__banlist_enabled is True:
            if self.__banlist.match(client_address) is True:
                logging.warning("Banned address rejected: '{:s}' "
                                "for path '{:s}'".format(client_address, path))
                return self.__refuse(HTTPDAnswer(403))

        # 3) Blacklist of user agents
        if self.__blacklist_agent_enabled is True:
            if self.__blacklist_agent.match(user_agent) is True:
                logging.warning("Blacklisted user agent rejected: '{:s}' "
                                "for path '{:s}' from {:s}"
                                "".format(user_agent, path, client))
                return self.__refuse(HTTPDAnswer(403))

        # 4) Blacklist of URL paths
        if self.__blacklist_path_enabled is True:
            if self.__blacklist_path.match(RequestPath(path).get_canonical()) is True:
                logging.warning("Blacklisted path rejected: '{:s}' "
                                "for user agent '{:s}' from {:s}"
                                "".format(path, user_agent, client))
                if self.__banlist_enabled is True:
                    self.__banlist.add(client_address)
                return self.__refuse(HTTPDAnswer(403))

        # 5) Signed URLs
        ttl_seconds = self.__signed_url_cfg.get("ttl", None)
        if ttl_seconds is not None:
            if method == "POST":
                ttl_seconds = self.__signed_url_cfg["pagettl"]
            protect = self.__signed_url_cfg.get("protect", [])
            if self.__signed_url.match_protect(path, protect) is True:
                if self.__signed_url.verify(path, query_string, ttl_seconds) is False:
                    return self.__refuse(ErrorAnswer(404, "This page URL is invalid or has expired."))

        return True, None, None, None

    # -----------------------------------------------------------------------

    def check_file(self, filepath: str) -> tuple:
        """Check a static file against policies and return decision and response.

        Some files are never served: the configuration file of a web site,
        which holds the secret of the signed URLs, and the file that built
        the application. A file out of the served paths is refused too: only
        a file placed in the root
        of the web site, or in one of the declared folders, is allowed. A
        hidden file is allowed in a declared folder, never in the root.

        The refusal does not depend on the read permissions of the file. The
        path is resolved before being compared, so no other spelling of it
        is served, and a symbolic link out of the web site is refused.

        Returned values are:
            - allowed: (bool) True if the file can be served
            - content: (bytes|None) Response body if rejected, otherwise None
            - status: (HTTPDStatus|None) Status if rejected, otherwise None
            - mime_type: (str|None) Mime of the body, None if the body is empty

        :param filepath: (str) Path of the file to be served.
        :return: (tuple) (allowed, content, status, mime_type)

        """
        if type(filepath) is not str:
            raise TypeError("HTTPDPolicy.check_file: filepath must be a string.")

        realpath = os.path.realpath(filepath)

        if realpath in self.__never_served:
            logging.warning("Request of a file never served rejected: '{:s}'"
                            "".format(filepath))
            return self.__refuse(HTTPDAnswer(403))

        if len(self.__static_root) > 0 and self.__is_served(realpath) is False:
            logging.warning("File out of the served paths rejected: '{:s}'"
                            "".format(filepath))
            return self.__refuse(HTTPDAnswer(403))

        return True, None, None, None

    # -----------------------------------------------------------------------

    def finalize_html(self, content: bytes, default_page: str = "index.html") -> bytes:
        """Finalize an outgoing HTML page.

        This method applies outbound policies that must not be implemented
        inside Response classes.

        Current behavior:
        - If signed URLs are enabled, sign protected links found in:
          - href="..."
          - action="..."

        A link is signed as the browser reads it: its character references,
        like "&amp;", are decoded, and the signed link is written with
        references too. A link without references is signed as it is written.

        A link to a folder, like "/private/", is signed for the default page
        of this folder, which is the one the server answers with.

        :param content: (bytes) HTML content.
        :param default_page: (str) Page the server answers with when a path ends with '/'
        :return: (bytes) Updated HTML content.

        """
        if isinstance(content, (bytes, bytearray)) is False:
            raise TypeError("HTTPDPolicy.finalize_html: content must be bytes.")

        ttl_seconds = self.__signed_url_cfg.get("ttl", None)
        if ttl_seconds is None:
            return content

        protect = self.__signed_url_cfg.get("protect", [])
        if isinstance(protect, list) is False or len(protect) == 0:
            return content

        # The bytes that are not UTF-8 are kept unchanged: only the links to
        # be signed are rewritten, never the rest of the page.
        html = content.decode("utf-8", errors="surrogateescape")

        # The names of the parameters are chosen in the configuration.
        ts_key, sig_key = self.__signed_url.get_query_keys()

        def _should_skip(value: str) -> bool:
            if len(value) == 0:
                return True
            v = value.lower()
            if v.startswith("#"):
                return True
            if v.startswith("http://") or v.startswith("https://"):
                return True
            if v.startswith("ftp://"):
                return True
            if v.startswith("//"):
                return True
            if v.startswith("mailto:"):
                return True
            if v.startswith("javascript:"):
                return True
            if v.startswith("data:"):
                return True
            # A link that can't be read is left unchanged: a link with bytes
            # that are not UTF-8, or a link that urlsplit() can't parse.
            try:
                value.encode("utf-8")
                parts = urlsplit(value)
            except ValueError:
                return True
            # A link with a scheme or a host name is never signed, so that
            # the signature of the web site is not sent to another site.
            if len(parts.scheme) > 0 or len(parts.netloc) > 0:
                return True
            # A link without a path, such as "?lang=fr", is left unchanged:
            # the path of the page it refers to is not known here.
            if len(parts.path) == 0:
                return True
            return False

        def _is_already_signed(query: str) -> bool:
            if len(query) == 0:
                return False
            q = "&" + query
            return ("&" + ts_key + "=" in q) and ("&" + sig_key + "=" in q)

        def _sign_value(value: str) -> str:
            if _should_skip(value) is True:
                return value

            parts = urlsplit(value)
            # A path ended by a dot segment is the one of a folder too.
            link_path = parts.path
            if link_path.split("/")[-1] in (".", ".."):
                link_path += "/"

            # The server decodes the path of a request, and it adds the default
            # page to the one of a folder, before it is checked: this path is
            # signed, and the link keeps its own path.
            path = RequestPath.from_url(link_path, default_page).get_path()
            if self.__signed_url.match_protect(path, protect) is False:
                return value

            if _is_already_signed(parts.query) is True:
                return value

            extra_params = []
            if len(parts.query) > 0:
                for k, v in parse_qsl(parts.query, keep_blank_values=True):
                    if k in (ts_key, sig_key):
                        continue
                    extra_params.append((k, v))

            signed = self.__signed_url.sign(path, ttl_seconds)

            final_query = signed.split("?", 1)[1]
            if len(extra_params) > 0:
                extra = urlencode(extra_params, doseq=True)
                if len(final_query) > 0:
                    final_query = final_query + "&" + extra
                else:
                    final_query = extra

            signed_path = RequestPath(link_path).get_canonical()
            if link_path.endswith("/") is True and signed_path.endswith("/") is False:
                signed_path += "/"

            return urlunsplit((
                parts.scheme,
                parts.netloc,
                signed_path,
                final_query,
                parts.fragment
            ))

        def _repl(m):
            attr = m.group(1)
            quote = m.group(2)
            val = m.group(3)
            link = HTTPDPolicy.__decode_references(val)
            signed_link = _sign_value(link)
            if link == val:
                val = signed_link
            elif signed_link != link:
                val = HTTPDPolicy.__encode_references(signed_link)
            return attr + "=" + quote + val + quote

        html = re.sub(r'(href|action)\s*=\s*([\'"])(.*?)\2', _repl, html, flags=re.IGNORECASE)
        return html.encode("utf-8", errors="surrogateescape")

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    @staticmethod
    def __refuse(answer: HTTPDAnswer) -> tuple:
        """Return the decision to refuse a request, with its answer.

        :param answer: (HTTPDAnswer) The answer to a refused request.
        :return: (tuple) (allowed, content, status, mime_type)

        """
        return False, answer.get_content(), answer.get_status(), answer.get_mime_type()

    # -----------------------------------------------------------------------

    @staticmethod
    def __decode_references(value: str) -> str:
        """Return the value of an attribute without its character references.

        Only the references ended by a semicolon are decoded: in "?a=1&copy=2",
        "copy" is the name of a parameter.

        :param value: (str) Value of an attribute, as it is written in the page.
        :return: (str) Value of the attribute, as the browser reads it.

        """
        def _decode(m):
            reference = m.group(0)
            if reference.startswith("&#") is True or reference[1:] in html5:
                return unescape(reference)
            return reference

        return re.sub(r"&(#[0-9]+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);", _decode, value)

    # -----------------------------------------------------------------------

    @staticmethod
    def __encode_references(value: str) -> str:
        """Return the value of an attribute, with its character references.

        The characters that are not ASCII are written with references too: the
        encoding of the page is not known here.

        :param value: (str) Value of an attribute, as the browser reads it.
        :return: (str) Value of the attribute, to be written in the page.

        """
        return escape(value).encode("ascii", errors="xmlcharrefreplace").decode("ascii")

    # -----------------------------------------------------------------------

    def __served_paths(self, entries) -> list:
        """Return the resolved paths of the given folders of a web site.

        :param entries: (list|None) Folder names, relative to the root.
        :raises: TypeError: entries is not a list.
        :return: (list) Resolved paths of the folders to be served.

        """
        if entries is None:
            return list()
        if isinstance(entries, list) is False:
            raise TypeError("HTTPDPolicy.configure: 'staticspath' must be a list.")

        paths = list()
        for entry in entries:
            if isinstance(entry, str) is True and len(entry) > 0:
                paths.append(os.path.realpath(os.path.join(self.__static_root, entry)))

        return paths

    # -----------------------------------------------------------------------

    def __is_served(self, realpath: str) -> bool:
        """Return True if the given resolved path is in the served paths.

        A file placed in the root of a web site is served, unless its name
        starts with a dot: a hidden file of the root is never content to be
        published. A file in a sub-folder is served only if that folder was
        declared, or is inside a declared one.

        :param realpath: (str) Resolved path of a file.
        :return: (bool) True if the file can be served.

        """
        if os.path.dirname(realpath) == self.__static_root:
            return os.path.basename(realpath).startswith(".") is False

        for folder in self.__static_paths:
            if realpath.startswith(folder + os.sep) is True:
                return True

        return False

    # -----------------------------------------------------------------------

    def _get_client_address(self, headers, client_address: str) -> str:
        """Return the address of the client, and the relayed one if any.

        A relay in front of the server announces the address of the visitor
        in the "X-Forwarded-For" header. Both are returned, because only
        the first one is the address the ban list records.

        :param headers: (Any) Object or dict supporting get().
        :param client_address: (str) The address the request came from.
        :return: (str) The address, and the relayed one between parentheses.

        """
        forwarded = self._get_forwarded_for(headers)
        if len(forwarded) == 0:
            return client_address

        return client_address + " (X-Forwarded-For: " + forwarded + ")"

    # -----------------------------------------------------------------------

    def _get_forwarded_for(self, headers) -> str:
        """Extract X-Forwarded-For from headers/environ.

        :param headers: (Any) Object or dict supporting get().
        :return: (str) X-Forwarded-For or empty string.

        """
        if headers is None:
            return ""

        # http.server headers: "X-Forwarded-For"
        # WSGI environ: "HTTP_X_FORWARDED_FOR"
        for key in ("X-Forwarded-For", "HTTP_X_FORWARDED_FOR"):
            try:
                value = headers.get(key, "")
            except Exception:
                return ""
            if type(value) is str and len(value) > 0:
                return value

        return ""

    # -----------------------------------------------------------------------

    def _get_user_agent(self, headers) -> str:
        """Extract User-Agent from headers/environ.

        :param headers: (Any) Object or dict supporting get().
        :return: (str) User-Agent or empty string.

        """
        if headers is None:
            return ""

        # http.server headers: "User-Agent"
        try:
            ua = headers.get("User-Agent", "")
            if type(ua) is str and len(ua) > 0:
                return ua
        except:
            pass

        # WSGI environ: "HTTP_USER_AGENT"
        try:
            ua = headers.get("HTTP_USER_AGENT", "")
            if type(ua) is str and len(ua) > 0:
                return ua
        except:
            pass

        return ""
