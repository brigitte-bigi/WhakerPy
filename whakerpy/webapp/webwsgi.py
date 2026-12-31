"""
:filename: whakerpy.webapp.webwsgi.py
:author: Brigitte Bigi
:contributor: Florian Lopitaux
:contact: contact@sppas.org
:summary: Create a WSGI application for a web site.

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

The "environ" parameter is a dictionary. Here are examples of "environ"
key/values:

- 'REQUEST_METHOD': 'GET'
- 'REQUEST_URI': '/information.html',
- 'PATH_INFO': '/information.html',
- 'QUERY_STRING': '',
- 'SERVER_PROTOCOL': 'HTTP/1.1',
- 'SCRIPT_NAME': '',
- 'SERVER_NAME': 'macpro-1.home',
- 'SERVER_PORT': '9090',
- 'UWSGI_ROUTER': 'http',
- 'REMOTE_ADDR': '127.0.0.1',
- 'REMOTE_PORT': '26095',
- 'HTTP_HOST': 'localhost:9090',
- 'HTTP_USER_AGENT': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:109.0) Gecko/20100101 Firefox/115.0',
- 'HTTP_ACCEPT': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
- 'HTTP_ACCEPT_LANGUAGE': 'fr,fr-FR;q=0.8,en-US;q=0.5,en;q=0.3',
- 'HTTP_ACCEPT_ENCODING': 'gzip, deflate, br',
- 'HTTP_REFERER': 'http://localhost:9090/contributeurs.html',
- 'HTTP_DNT': '1', 'HTTP_CONNECTION': 'keep-alive',
- 'HTTP_UPGRADE_INSECURE_REQUESTS': '1',
- 'HTTP_SEC_FETCH_DEST': 'document',
- 'HTTP_SEC_FETCH_MODE': 'navigate',
- 'HTTP_SEC_FETCH_SITE': 'same-origin',
- 'HTTP_SEC_FETCH_USER': '?1',

"""

from __future__ import annotations
import os
import time
import logging

from ..httpd import BaseResponseRecipe
from ..httpd import HTTPDPolicy
from ..httpd import PageSet
from ..httpd import ErrorAnswer
from ..httpd import HTTPDAnswer
from ..httpd import HTTPDResponder
from ..httpd import HTTPDRequest
from ..httpd import RequestHeaders
from ..httpd import RequestPath

from .webconfig import WebSiteData
from .webentry import get_entry_file
from .webresponse import WebSiteResponse

# ---------------------------------------------------------------------------
# A wsgi application, for the web.
# ---------------------------------------------------------------------------


class WSGIApplication(HTTPDResponder):
    """Create the default application for an UWSGI server.

    WSGI response is created from given "environ" parameters and communicated
    with start_response.

    This class checks if the request comes from a blacklisted URL ASAP. The
    answer is chosen by the parent class, like the one of the local server.

    Only the GET, HEAD and POST methods are supported: any other method is
    answered with a 501.

    """

    def __init__(self, default_path: str = "", default_filename: str = "index.html",
                 web_page_maker=WebSiteResponse, default_web_json: str = None):
        """Initialize the WSGIApplication instance.

        :param default_path: (str) Default root path for static or dynamic pages
        :param default_filename: (str) Default filename to serve if none is provided
        :param web_page_maker: (callable) A callable used to generate dynamic pages
        :param default_web_json: (str) Path to the JSON file for dynamic page definitions

        """
        # The file that builds this application is never served: it is the
        # program of the web site, not one of its pages.
        self.__entry_file = get_entry_file(self)

        self.__default_path = default_path
        self.__default_file = default_filename
        self.__policy = HTTPDPolicy()

        web_json_path = None
        if default_web_json is not None:
            web_json_path = os.path.join(self.__default_path, default_web_json)
        self.__dynamic_pages = (web_page_maker, web_json_path)
        if hasattr(self.__dynamic_pages[0], 'bake_response'):
            self.__web_site_data = self.__dynamic_pages[0](self.__dynamic_pages[1])
        else:
            self.__web_site_data = WebSiteData(self.__dynamic_pages[1])
        self._pages = PageSet()
        # The time of the last request is kept for each page created on demand.
        self.__created_pages_time = dict()
        # A page created on demand is forgotten after this number of seconds.
        self.__pages_duration = 0

        if default_web_json is not None:
            self.__policy.configure(
                {
                "blacklist": self.__web_site_data.blacklist,
                "blacklistpath": self.__web_site_data.blacklist_path,
                "banlist": self.__web_site_data.banlist,
                "signedurl": self.__web_site_data.signed_url,
                "config_file": web_json_path,
                "entry_file": self.__entry_file,
                "static_root": self.__default_path,
                "staticspath": self.__web_site_data.staticspath
                })
            if self.__web_site_data.pagesduration is not None:
                self.__pages_duration = self.__web_site_data.pagesduration
        else:
            # Without a configuration file, every file of the default path is
            # served, in any of its folders, and no file out of it: the folder
            # "." is the root itself. The entry file is never served.
            self.__policy.configure(
                {
                "entry_file": self.__entry_file,
                "static_root": self.__default_path,
                "staticspath": ["."]
                })

    # -----------------------------------------------------------------------

    def __call__(self, environ, start_response):
        """Handle WSGI requests.

        Process the incoming "environ" dictionary and respond using the given
        start_response callable.

        :param environ: (dict) WSGI environment dictionary with request data
        :param start_response: (callable) Function to start the HTTP response
        :return: (bytes|iterable) Response content to send back to the client

        """
        method = environ.get("REQUEST_METHOD", "GET")

        # Only the GET, HEAD and POST methods are supported.
        if method not in ("GET", "HEAD", "POST"):
            answer = ErrorAnswer(501, "The method of the request is not supported.")
        else:
            answer = self.__answer(environ)

        start_response(repr(answer.get_status()), answer.get_headers())
        content = answer.get_content()
        if isinstance(content, (bytes, bytearray)) is True:
            return [content]
        # The iterator is returned: the WSGI server sends its chunks one after the other.
        return content

    # -----------------------------------------------------------------------

    def __answer(self, environ) -> HTTPDAnswer:
        """Return the answer to a request.

        :param environ: (dict) WSGI environment dictionary with request data
        :return: (HTTPDAnswer) The status, the headers and the content to send back to the client

        """
        if 'HTTP_ACCEPT' in environ:
            environ['Accept'] = environ['HTTP_ACCEPT']

        # PATH_INFO is already decoded by the WSGI server, and it has no query
        # string. Its characters are the bytes of the path, decoded with
        # latin-1 (see the PEP 3333): these bytes are the ones of UTF-8.
        path_info = environ["PATH_INFO"].encode("latin-1").decode("utf-8", errors="replace")
        request = HTTPDRequest(
            environ.get("REQUEST_METHOD", "GET"),
            RequestPath(path_info, self.__default_file),
            RequestHeaders(environ),
            environ.get("QUERY_STRING", ""),
            environ.get("wsgi.input", None))

        return self._get_answer(request)

    # -----------------------------------------------------------------------

    def add_page(self, page_name: str, response: BaseResponseRecipe) -> bool:
        """Add a page to the list of available pages.

        False is returned if the page already exists or the response has a wrong type.

        :param page_name: (str) the name of the page
        :param response: (BaseResponseRecipe) the response object of the page (has to inherited of BaseResponseRecipe)
        :return: (bool) True if we successfully added the page

        """
        return self._pages.add(page_name, response)

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __create_dynamic_page(self, page_name: str) -> None:
        """Create page dynamically from the json config file.

        :param page_name: (str) Name of the page to bake

        """
        web_data = self.__dynamic_pages[0]

        if hasattr(web_data, 'bake_response'):
            page = self.__web_site_data.bake_response(page_name, default=self.__default_path)
            if page is not None:
                self._pages[page_name] = page
        else:
            if page_name in self.__web_site_data:
                # The body->main content of the page is loaded from its file in the pages path.
                page_path = os.path.join(self.__default_path, self.__web_site_data.filename(page_name))
                self._pages[page_name] = web_data(page_path)

    # -----------------------------------------------------------------------

    def __forget_unused_pages(self) -> None:
        """Remove the pages created on demand and not requested lately.

        Such a page was created by the web page maker, which creates it again
        at the next request for its name. The pages declared in the JSON
        configuration file and the pages added by 'add_page()' are never
        removed: the first ones are pages of the web site, and the maker may
        not be able to create the second ones again.

        """
        if self.__pages_duration == 0:
            return

        oldest = time.time() - self.__pages_duration
        for page_name in list(self.__created_pages_time.keys()):
            if self.__created_pages_time[page_name] < oldest:
                del self.__created_pages_time[page_name]
                if page_name in self._pages:
                    del self._pages[page_name]

    # -----------------------------------------------------------------------

    def __update_pages(self, page_name: str) -> None:
        """Create the requested page if necessary, and forget the unused ones.

        :param page_name: (str) Name of the requested page

        """
        # Create dynamic page if necessary
        if self.__dynamic_pages[1] is not None and page_name not in self._pages:
            self.__create_dynamic_page(page_name)
            # The time of a page created on demand is recorded, unless that
            # page is declared in the JSON configuration file.
            if self.__pages_duration > 0 and page_name in self._pages \
                    and page_name not in self.__web_site_data:
                self.__created_pages_time[page_name] = time.time()

        # The time of a page already recorded is set to this request.
        elif page_name in self.__created_pages_time:
            self.__created_pages_time[page_name] = time.time()

        self.__forget_unused_pages()

    # ---------------------------------------------------------------------------
    # Choice of the answer
    # ---------------------------------------------------------------------------

    def _get_root(self) -> str:
        """Override. Return the root of the web site.

        :return: (str) An empty string is the current folder

        """
        return self.__default_path

    # ---------------------------------------------------------------------------

    def _check_request(self, request: HTTPDRequest) -> HTTPDAnswer | None:
        """Override. Return the refusal of a request by the policy.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer|None) The answer to a refused request, or None if it is accepted

        """
        environ = request.get_headers().get_all()
        return self.__policy.check(request.get_path().get_path(), request.get_query_string(), environ,
                                   environ.get("REMOTE_ADDR", ""), request.get_method())

    # ---------------------------------------------------------------------------

    def _check_file(self, filepath: str) -> HTTPDAnswer | None:
        """Override. Return the refusal of a file by the policy.

        :param filepath: (str) Path of the requested file, even if it does not exist
        :return: (HTTPDAnswer|None) The answer to a refused file, or None if it can be served

        """
        return self.__policy.check_file(filepath)

    # ---------------------------------------------------------------------------

    def _bakery(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Override. Return the answer of the requested page, created on demand.

        :param request: (HTTPDRequest) The request to be answered
        :raises: RequestBodyError: The body of the request can't be read
        :return: (HTTPDAnswer) The page or its data, or an error page if there is no such page

        """
        self.__update_pages(request.get_path().get_page_name())

        answer = self._pages.bake(request)
        if request.is_data_expected() is False:
            answer.set_content(self.__policy.finalize_html(answer.get_content(), self.__default_file))
        return answer

    # ---------------------------------------------------------------------------
    # Overloads
    # ---------------------------------------------------------------------------

    def __contains__(self, page_name: str) -> bool:
        """Check if a page name exists in the application.

        :param page_name: (str) Name of the page to check
        :return: (bool) True if the page exists, False otherwise

        """
        return page_name in self._pages
