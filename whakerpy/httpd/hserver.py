"""
:filename: whakerpy.httpd.server.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: This is the Web-based application HTTPD server.

.. _This file was initially part of SPPAS: https://sppas.org/
.. _This file is now part of WhakerPy: https://whakerpy.sourceforge.io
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

from __future__ import annotations
import http.server

from .answer import HTTPDAnswer
from .hpolicy import HTTPDPolicy
from .page_set import PageSet
from .request import HTTPDRequest

# ---------------------------------------------------------------------------


class BaseHTTPDServer(http.server.ThreadingHTTPServer):
    """A base class for any custom HTTPD server.

     It adds the set of the HTML page's bakery this server can handle
     and the name of the default page.

     :Example:
     >>> s = BaseHTTPDServer(server_address, app_handler)
     >>> s.configure(app="AppName", blacklist=["SomeBot"])

    This server stores:
    - dynamic pages ("_pages") used by the bakery system,
    - the default page name ("_default"),
    - the root of the web site ("_default_path"),
    - an optional HTTP policy with:
        1. a persistent blacklist of user agents and a persistent blacklist
          of URL paths, used by HTTPDHandler to reject abusive requests as
          early as possible.
        2. a set of signed URLs
        3. a temporary list of banned client addresses

    """

    def __init__(self, *args, **kwargs):
        """Create the server instance and add custom members.

        """
        super(BaseHTTPDServer, self).__init__(*args, **kwargs)
        self._pages = PageSet()
        self._default = "index.html"
        self._default_path = ""
        self._policy = HTTPDPolicy()

    # -----------------------------------------------------------------------

    def configure(self, **kwargs) -> None:
        """Configure the server.

        1. Configure policy....
        2. Add bakeries for dynamic HTML pages : The created pages are instances
        of the BaseResponseRecipe class.

        Optional keys in config dict:
            - "app": application name
            - "blacklist": list of blacklisted user agents
            - "blacklistpath": list of blacklisted URL paths
            - "banlist": file and duration of the temporary ban of addresses
            - "signedurl": dict of the signed URLs (secret, ttl, pagettl, protect, querykeys)
            - "config_file": the configuration file of the web site, never served
            - "entry_file": the file that launches the server, never served
            - "default_path": the root of the web site
            - "staticspath": list of the folders of the web site to be served

        :param kwargs: (dict) Configuration dictionary.

        """
        self._default_path = ""
        if kwargs.get("default_path", None) is not None:
            self._default_path = kwargs["default_path"]

        self._policy.configure({
                "blacklist": kwargs.get("blacklist", None),
                "blacklistpath": kwargs.get("blacklistpath", None),
                "banlist": kwargs.get("banlist", None),
                "signedurl": kwargs.get("signedurl", None),
                "config_file": kwargs.get("config_file", None),
                "entry_file": kwargs.get("entry_file", None),
                "static_root": kwargs.get("default_path", ""),
                "staticspath": kwargs.get("staticspath", None)
                })
        self._create_pages(**kwargs)

    # -----------------------------------------------------------------------

    def policy_check(self, path: str, query_string: str, headers, client_address: str, method: str = "GET") \
            -> HTTPDAnswer | None:
        """Check the request against policies and return its refusal.

        :param path: (str) Normalized URL path (without query).
        :param query_string: (str) Raw query string (without '?').
        :param headers: (Any) Request headers or environ. Must support ".get(...)".
        :param client_address: (str) The address of the client of the request.
        :param method: (str) The HTTP method of the request.
        :return: (HTTPDAnswer|None) The answer to a refused request, or None if it is accepted

        """
        return self._policy.check(path, query_string, headers, client_address, method)

    # -----------------------------------------------------------------------

    def policy_check_file(self, filepath: str) -> HTTPDAnswer | None:
        """Check a static file against policies and return its refusal.

        :param filepath: (str) Path of the file to be served.
        :return: (HTTPDAnswer|None) The answer to a refused file, or None if it can be served

        """
        return self._policy.check_file(filepath)

    # -----------------------------------------------------------------------
    # The pages this server is serving
    # -----------------------------------------------------------------------

    def default(self):
        """Return the default page name, used when a URL ends with '/'."""
        return self._default

    # -----------------------------------------------------------------------

    def get_default_path(self) -> str:
        """Return the root of the web site. An empty string is the current folder."""
        return self._default_path

    # -----------------------------------------------------------------------

    def page_bakery(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Return the answer of the requested page.

        This method bakes a page and optionally finalizes outgoing HTML.

        :param request: (HTTPDRequest) The request to be answered.
        :raises: RequestBodyError: The body of the request can't be read.
        :return: (HTTPDAnswer) The page or its data, or an error page if there is no such page.

        """
        answer = self._pages.bake(request)
        if request.is_data_expected() is False:
            answer.set_content(self._policy.finalize_html(answer.get_content(), self.default()))
        return answer

    # -----------------------------------------------------------------------

    def _create_pages(self, **kwargs):
        """To be overridden. Add bakeries for dynamic HTML pages.

        The created pages are instances of the BaseResponseRecipe class.
        Below is an example on how to override this method:

        :example:
        if app == "main":
            self._pages["index.html"] = BaseResponseRecipe("index.html", HTMLTree("Index"))
            self._pages["foo.html"] = WebResponseRecipe("foo.html", HTMLTree("Foo"))
        elif app == "test":
            self._pages["test.html"] = BaseResponseRecipe("test.html", HTMLTree("test"))

        """
        raise NotImplementedError
