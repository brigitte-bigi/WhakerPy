"""
:filename: whakerpy.webapp.webwsgi.py
:author: Brigitte Bigi
:contributor: Florian Lopitaux
:contact: contact@sppas.org
:summary: Create a WSGI application for a web site.

.. _This file is part of WhakerPy: https://whakerpy.sourceforge.io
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

import html
import os
import time
import types
import logging
from urllib.parse import quote

from ..httpd import HTTPDStatus
from ..httpd import HTTPDHandlerUtils
from ..httpd import BaseResponseRecipe
from ..httpd import HTTPDPolicy

from .webconfig import WebSiteData
from .webentry import get_entry_file
from .webresponse import WebSiteResponse

# ---------------------------------------------------------------------------
# A wsgi application, for the web.
# ---------------------------------------------------------------------------


class WSGIApplication(object):
    """Create the default application for an UWSGI server.

    WSGI response is created from given "environ" parameters and communicated
    with start_response.

    This class checks if the request comes from a blacklisted URL ASAP.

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
        self._pages = dict()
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
            status = HTTPDStatus(501)
            content = status.to_html(encode=True, msg_error="The method of the request is not supported.")
            start_response(repr(status), [('Content-Type', 'text/html')])
            return [content]

        if method == "HEAD":
            return self.__answer_head(environ, start_response)
        return self.__answer(environ, start_response)

    # -----------------------------------------------------------------------

    def __answer_head(self, environ, start_response) -> list:
        """Answer a HEAD request.

        The response has the status and the headers of the response to a GET
        request of the same path, and the length of its content, without the
        content itself.

        :param environ: (dict) WSGI environment dictionary with request data
        :param start_response: (callable) Function to start the HTTP response
        :return: (list) An empty response content

        """
        response_to_get = dict()

        def keep_status_and_headers(status, headers):
            response_to_get["status"] = status
            response_to_get["headers"] = headers

        content = self.__answer(environ, keep_status_and_headers)

        headers = response_to_get["headers"]
        if "Content-Length" not in dict(headers):
            length = 0
            for chunk in content:
                length += len(chunk)
            headers.append(('Content-Length', str(length)))

        start_response(response_to_get["status"], headers)
        return [b""]

    # -----------------------------------------------------------------------

    def __answer(self, environ, start_response) -> list:
        """Answer a request with the status, the headers and the content of its response.

        :param environ: (dict) WSGI environment dictionary with request data
        :param start_response: (callable) Function to start the HTTP response
        :return: (list|iterator) Response content to send back to the client

        """
        if 'HTTP_ACCEPT' in environ:
            environ['Accept'] = environ['HTTP_ACCEPT']

        # PATH_INFO is already decoded by the WSGI server, and it has no query
        # string: it is encoded again, so that filter_path() finds the same path,
        # even with a '?' in a file name. Its characters are the bytes of the
        # path, decoded with latin-1 (see the PEP 3333): these bytes are the
        # ones to be encoded, and filter_path() decodes them with UTF-8.
        path_info = quote(environ["PATH_INFO"], encoding="latin-1")
        handler_utils = HTTPDHandlerUtils(environ, path_info, self.__default_file)

        # Resolve the requested file path and page name
        requested_path = handler_utils.get_path()
        filepath = self.__site_path(handler_utils.get_path()[1:])
        page_name = handler_utils.get_page_name()

        content = self.__check_policy_compliance(requested_path, filepath, environ, start_response)
        if content is not None:
            return [content]

        # If the requested file is a static one
        use_cache = True
        # The path of the static file which is read, if any.
        static_path = None
        if os.path.exists(filepath) is True:
            static_path = filepath
            content, status, mime_type = self.__static_content(handler_utils, static_path)

        # If the requested file doesn't exist in the given default path
        elif os.path.isfile(handler_utils.get_path()[1:]) is True:
            refused = self.__refused_file(handler_utils.get_path()[1:], start_response)
            if refused is not None:
                return [refused]
            static_path = handler_utils.get_path()[1:]
            content, status, mime_type = self.__static_content(handler_utils, static_path)

        # else, it's a dynamic page
        else:
            content, status, mime_type = self.__serve_dynamic_content(page_name, filepath, environ, handler_utils)
            use_cache = False

        # Check if content is a generator (created with 'yield' for large files)
        if isinstance(content, types.GeneratorType):
            headers = HTTPDHandlerUtils.build_default_headers(
                filepath, browser_cache=use_cache, varnish=use_cache, mime_type=mime_type)
            # The length of a large file is its size on the disk: the file is not read before being sent.
            headers.append(('Content-Length', str(os.path.getsize(static_path))))
            start_response(repr(status), headers)
            # The iterator is returned: the WSGI server sends its chunks one after the other.
            return content

        # Return bytes
        headers = HTTPDHandlerUtils.build_default_headers(
            filepath, content, browser_cache=use_cache, varnish=use_cache, mime_type=mime_type)
        start_response(repr(status), headers)
        return [content]

    # -----------------------------------------------------------------------

    def __static_content(self, handler_utils, filepath: str) -> tuple:
        """Return the content of a static file, its status and the MIME type of an error page.

        :param handler_utils: (HTTPDHandlerUtils) Handler utils
        :param filepath: (str) Path of the static file
        :return: (tuple) (content, status, mime_type) -- mime_type is None for the content of the file

        """
        content, status = handler_utils.static_content(filepath)
        # An error page is an HTML page, whatever the type of the requested file.
        if status.code != 200:
            return content, status, "text/html"
        return content, status, None

    # -----------------------------------------------------------------------

    def add_page(self, page_name: str, response: BaseResponseRecipe) -> bool:
        """Add a page to the list of available pages.

        False is returned if the page already exists or the response has a wrong type.

        :param page_name: (str) the name of the page
        :param response: (BaseResponseRecipe) the response object of the page (has to inherited of BaseResponseRecipe)
        :return: (bool) True if we successfully added the page

        """
        if page_name in self._pages.keys():
            return False

        if isinstance(response, BaseResponseRecipe) is False:
            return False

        self._pages[page_name] = response
        return True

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

    def __serve_dynamic_content(self, page_name: str, filepath: str, environ, handler_utils) -> tuple:
        """Handle requests for dynamic content or return a 404 if not found.

        :param page_name: (str) Name of the page to bake
        :param filepath: (str) Path to the file to bake
        :param environ: (dict) WSGI environment dictionary with request data
        :param handler_utils: (HTTPDHandlerUtils) Handler utils
        :return: (tuple) Return content, status code and the MIME type of an error
                 page -- the MIME type is None for a baked page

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

        # Return 404 if the page does not exist or the path is invalid
        if page_name not in self._pages or filepath != self.__site_path(page_name):
            status = HTTPDStatus(404)
            # Only the page is named: the path of the file is on the disk of the server.
            # Its name is given by the client: it is escaped, so that it is
            # displayed as a text and never interpreted as HTML.
            msg = html.escape(f"Page not found: {page_name}")
            content = status.to_html(encode=True, msg_error=msg)
            mime_type = "text/html"
        else:
            mime_type = None
            # Process dynamic content. Events are empty if POST request.
            try:
                events, accept = handler_utils.process_post(environ['wsgi.input'])
            except ValueError:
                # A body that can't be read is answered with an error page.
                status = HTTPDStatus(400)
                content = status.to_html(encode=True, msg_error="The body of the POST request can't be read.")
                return content, status, "text/html"

            # A GET carries its data in the query string, the very same way a
            # POST carries it in its body -- e.g. for a plain HTML form using
            # method="get" (see do_GET() of the httpd request handler).
            # A HEAD is answered like a GET.
            is_get = environ.get("REQUEST_METHOD", "GET").upper() in ("GET", "HEAD")
            if is_get is True:
                events = HTTPDHandlerUtils.parse_query_string(environ.get("QUERY_STRING", ""))

            has_to_return_data = HTTPDHandlerUtils.has_to_return_data(accept)
            # The headers of a WSGI request are in its environ.
            content, status = HTTPDHandlerUtils.bakery(
                self._pages,
                page_name,
                environ,
                events,
                has_to_return_data
            )

            # A GET is a navigation, not a form submission: query parameters
            # the recipe does not handle (status 205) must not prevent the
            # page from being served. The baked content is complete: serve
            # it with a 200.
            if is_get is True and status.code == 205:
                logging.warning("Ignored unknown GET events {} for page {}"
                                "".format(events, page_name))
                status = HTTPDStatus(200)

            if has_to_return_data is False:
                content = self.__policy.finalize_html(content, self.__default_file)
        return content, status, mime_type

    # ---------------------------------------------------------------------------

    def __site_path(self, name: str) -> str:
        """Return the path of a file of the web site.

        The default path is the root of the web site: an empty default path
        is the current folder, not the root of the disk.

        :param name: (str) Path of the file, relative to the root of the web site
        :return: (str) Path of the file in the default path

        """
        filepath = os.path.join(self.__default_path, name)
        # Normalize paths with multiple slashes
        return filepath.replace("//", "/")

    # ---------------------------------------------------------------------------

    def __check_policy_compliance(self, requested_path: str, filepath: str, environ: dict, start_response):
        query = environ.get("QUERY_STRING", "")
        address = environ.get("REMOTE_ADDR", "")
        method = environ.get("REQUEST_METHOD", "GET")
        allowed, content, status, mime = self.__policy.check(requested_path, query, environ, address, method)
        if allowed is False:
            headers = list()
            if mime is not None:
                headers.append(('Content-Type', mime))
            start_response(repr(status), headers)
            return content

        return self.__refused_file(filepath, start_response)

    # ---------------------------------------------------------------------------

    def __refused_file(self, filepath: str, start_response):
        """Return the response of a refused file, or None if it can be served.

        :param filepath: (str) Path of the file to be served
        :param start_response: (callable) Function to start the HTTP response
        :return: (bytes|None) Response content if the file is refused

        """
        allowed, content, status, mime = self.__policy.check_file(filepath)
        if allowed is False:
            headers = list()
            if mime is not None:
                headers.append(('Content-Type', mime))
            start_response(repr(status), headers)
            return content

        return None

    # ---------------------------------------------------------------------------
    # Overloads
    # ---------------------------------------------------------------------------

    def __contains__(self, page_name: str) -> bool:
        """Check if a page name exists in the application.

        :param page_name: (str) Name of the page to check
        :return: (bool) True if the page exists, False otherwise

        """
        return page_name in self._pages
