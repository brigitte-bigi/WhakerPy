# -*- coding: UTF-8 -*-
"""
:filename: whakerpy.httpd.handler.py
:author:  Brigitte Bigi
:contributor: Florian Lopitaux
:contact: contact@sppas.org
:summary: Manage an HTTPD handler for any web-based application.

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
import logging
import http.server
from collections.abc import Iterator

from .answer import FileAnswer
from .answer import HTTPDAnswer
from .answer import StaticFile
from .hstatus import HTTPDStatus
from .httpd_responder import HTTPDResponder
from .request import HTTPDRequest
from .request import RequestHeaders
from .request import RequestPath

# ---------------------------------------------------------------------------


class HTTPDHandler(HTTPDResponder, http.server.BaseHTTPRequestHandler):
    """Web-based application HTTPD handler.

    This class is used to handle the HTTP requests that arrive at the server.

    This class is instantiated by the server each time a request is received
    and then a response is created. This is an HTTPD handler for any Web-based
    application server. It parses the request and the headers, then call a
    specific method depending on the request type. The answer is chosen by
    the parent class, like the one of any other server of a web site.

    In this handler, an HTML file that exists on the disk is served like any
    other static file. Otherwise, the HTML page is serialized from an
    HTMLTree instance.
    The server contains the page's bakery, the handler is then asking the
    server page's bakery to get the html content and response status.

    The parent server is supposed to have all the pages as members in a
    dictionary, i.e. it's a sppasBaseHTTPDServer. Each page has a bakery
    to create the response content. However, this handler can also be used
    with any other http.server.ThreadingHTTPServer.

    The currently supported HTTPD responses status are:

        - 200: OK
        - 205: Reset Content
        - 400: Bad Request -- the body of a POST request can't be read
        - 403: Forbidden
        - 404: Not Found -- also used for "expired"
        - 410: Gone
        - 500: Internal Server Error -- a static file can't be read

    """

    def get_default_page(self, default: str = "index.html") -> str:
        """Retrieve the server default page name.

        This method first checks if the server has a callable 'default' method
        to determine the default page name. If not, it falls back to the
        provided default value.

        :param default: (str) The fallback default page name, if no server-specific
                               method is found. Defaults to "index.html".
        :return: (str) The name of the default page.

        """
        # Check if the server has a callable 'default' method.
        if hasattr(self.server, 'default') and callable(self.server.default):
            return self.server.default()

        # Fallback to the provided default page name.
        return default

    # -----------------------------------------------------------------------

    def _set_headers(self, status: int, mime_type: str = None, headers: list = None) -> None:
        """Set the HTTPD response headers.

        :param status: (int) A response status.
        :param mime_type: (str) The mime type of the file response
        :param headers: (list|None) Tuples with the name and the value of each other header
        :raises: sppasHTTPDValueError

        """
        status = HTTPDStatus.check(status)
        self.send_response(status)

        if mime_type is not None:
            self.send_header('Content-Type', mime_type)

        if headers is not None:
            for name, value in headers:
                self.send_header(name, value)

        self.end_headers()

    # -----------------------------------------------------------------------

    def _response(self, content, status: int, mime_type: str = None, headers: list = None) -> None:
        """Make the appropriate HTTPD response.

        :param content: (bytes|iterator) The HTML response content or an iterator
                        yielding chunks of bytes.
        :param status: (int) The HTTPD status code of the response.
        :param mime_type: (str) The mime type of the file response.
        :param headers: (list|None) Tuples with the name and the value of each other header.

        """
        self._set_headers(status, mime_type, headers)

        if isinstance(content, Iterator) is True:
            # Write one chunk at a time
            for chunk in content:
                self.wfile.write(chunk)
        else:
            # Write the whole bytes content in once
            self.wfile.write(content)

        # Shutdown the server if status is 410.
        if status == 410:
            self.server.shutdown()

    # -----------------------------------------------------------------------

    def _get_root(self) -> str:
        """Override. Return the root of the web site of the server.

        :return: (str) An empty string is the current folder

        """
        if hasattr(self.server, 'get_default_path') is True:
            return self.server.get_default_path()

        return super(HTTPDHandler, self)._get_root()

    # -----------------------------------------------------------------------

    def _check_request(self, request: HTTPDRequest) -> HTTPDAnswer | None:
        """Override. Return the refusal of a request by the server policy.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer|None) The answer to a refused request, or None if it is accepted

        """
        if hasattr(self.server, 'policy_check') is False:
            return super(HTTPDHandler, self)._check_request(request)

        path = request.get_path().get_path()
        query_string = request.get_query_string()
        if request.get_method() == "POST":
            return self.server.policy_check(path, query_string, self.headers, self.client_address[0], "POST")
        return self.server.policy_check(path, query_string, self.headers, self.client_address[0])

    # -----------------------------------------------------------------------

    def _check_file(self, filepath: str) -> HTTPDAnswer | None:
        """Override. Return the refusal of a file by the server policy.

        :param filepath: (str) Path of the requested file, even if it does not exist
        :return: (HTTPDAnswer|None) The answer to a refused file, or None if it can be served

        """
        if hasattr(self.server, 'policy_check_file') is False:
            return super(HTTPDHandler, self)._check_file(filepath)

        return self.server.policy_check_file(filepath)

    # -----------------------------------------------------------------------

    def _bakery(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Override. Process the events and return the html page content or its data.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer) The page or its data, or an error page

        """
        # The server is not the custom one for a WhakerPy application.
        if hasattr(self.server, 'page_bakery') is False:
            return FileAnswer(StaticFile(request.get_path().get_path()[1:]))

        # Get the response from any WhakerPy Bakery system
        return self.server.page_bakery(request)

    # -----------------------------------------------------------------------
    # Override BaseHTTPRequestHandler classes.
    # -----------------------------------------------------------------------

    def do_HEAD(self) -> None:
        """Prepare the response to a HEAD request.

        The response has the status and the headers of the response to a
        GET request of the same path, and the length of its content, without
        the content itself.

        """
        logging.debug("HEAD -- requested: {}".format(self.path))
        self.__respond("HEAD")

    # -----------------------------------------------------------------------

    def do_GET(self) -> None:
        """Prepare the response to a GET request.

        This method:
        - extracts the query string (before path normalization),
        - applies blacklist (if enabled),
        - applies signed URL verification (if enabled),
        - serves static files or generated HTML pages, with the query
          string parsed into events exactly like a POST request body
          (e.g. for a plain HTML form using method="get").

        """
        logging.debug(" ---- DO GET -- requested: {}".format(self.path))
        self.__respond("GET")

    # -----------------------------------------------------------------------

    def do_POST(self) -> None:
        """Prepare the response to a POST request.

        This method:
        - extracts the query string (before path normalization),
        - applies blacklist (if enabled),
        - applies signed URL verification (if enabled),
        - reads POST body,
        - serves static files or generated HTML pages.

        """
        logging.debug(" ----- DO POST -- requested: {}".format(self.path))
        self.__respond("POST")

    # -----------------------------------------------------------------------

    def __respond(self, method: str) -> None:
        """Send the answer to the received request.

        :param method: (str) HTTP method of the request

        """
        # The query string is dropped from the path, but kept in the request.
        query_string = ""
        if "?" in self.path:
            query_string = self.path.split("?", 1)[1]
        path = RequestPath.from_url(self.path, self.get_default_page())
        self.path = path.get_path()

        request = HTTPDRequest(method, path, RequestHeaders(self.headers), query_string, self.rfile)
        answer = self._get_answer(request)

        # The connection is closed once the answer is sent: the client could
        # lose this answer if its request was not entirely received.
        request.discard_body()

        # The type is sent first, then the other headers.
        headers = list()
        for name, value in answer.get_headers():
            if name != "Content-Type":
                headers.append((name, value))
        self._response(answer.get_content(), answer.get_status().code, answer.get_mime_type(), headers)

    # -----------------------------------------------------------------------

    def log_request(self, code='-', size='-') -> None:
        """Override. For a quiet handler pls!!!."""
        pass

