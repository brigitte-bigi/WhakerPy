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

from __future__ import annotations
import logging
import types
import http.server
import os.path

from .answer import ErrorAnswer
from .answer import FileAnswer
from .answer import HTTPDAnswer
from .answer import StaticFile
from .hstatus import HTTPDStatus
from .request import HTTPDRequest
from .request import RequestBodyError
from .request import RequestHeaders
from .request import RequestPath

# ---------------------------------------------------------------------------


class HTTPDHandler(http.server.BaseHTTPRequestHandler):
    """Web-based application HTTPD handler.

    This class is used to handle the HTTP requests that arrive at the server.

    This class is instantiated by the server each time a request is received
    and then a response is created. This is an HTTPD handler for any Web-based
    application server. It parses the request and the headers, then call a
    specific method depending on the request type.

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

    def _set_headers(self, status: int, mime_type: str = None) -> None:
        """Set the HTTPD response headers.

        :param status: (int) A response status.
        :param mime_type: (str) The mime type of the file response
        :raises: sppasHTTPDValueError

        """
        status = HTTPDStatus.check(status)
        self.send_response(status)

        if mime_type is not None:
            self.send_header('Content-Type', mime_type)

        self.end_headers()

    # -----------------------------------------------------------------------

    def _response(self, content, status: int, mime_type: str = None) -> None:
        """Make the appropriate HTTPD response.

        :param content: (bytes|iterator) The HTML response content or an iterator
                        yielding chunks of bytes.
        :param status: (int) The HTTPD status code of the response.
        :param mime_type: (str) The mime type of the file response.

        """
        self._set_headers(status, mime_type)

        if isinstance(content, types.GeneratorType) is True:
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

    def _static_content(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Return the answer of a requested static file.

        The server policy is asked before the file is read, so that a file
        out of the served paths is refused.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer) The content of the file, or an error page

        """
        filepath = request.get_path().get_path()[1:]

        if hasattr(self.server, 'policy_check_file') is True:
            allowed, content, status, mime = self.server.policy_check_file(filepath)
            if allowed is False:
                return HTTPDAnswer(status, content, mime)

        return FileAnswer(StaticFile(filepath))

    # -----------------------------------------------------------------------

    def _bakery(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Process the events and return the html page content or its data.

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
        GET request of the same path, without its content.

        """
        logging.debug("HEAD -- requested: {}".format(self.path))
        answer = self.__response_to_get()
        # Only the status and the headers are sent: not the content.
        self._response(b"", answer.get_status().code, answer.get_mime_type())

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
        answer = self.__response_to_get()

        # content can be either ['bytes'] or an iterator (depending on file size).
        self._response(answer.get_content(), answer.get_status().code, answer.get_mime_type())

    # -----------------------------------------------------------------------

    def __response_to_get(self) -> HTTPDAnswer:
        """Return the answer to a GET request.

        :return: (HTTPDAnswer)

        """
        # 1) Normalize path (this will drop the query part from the path).
        request, query_string = self.__create_request("GET")

        # 2) Check policy compliance
        if hasattr(self.server, 'policy_check') is True:
            allowed, content, status, mime = self.server.policy_check(
                self.path, query_string, self.headers, self.client_address[0])
            if allowed is False:
                return HTTPDAnswer(status, content, mime)

        # 3) Serve content
        # Static file first (even if HTML) when the file exists.
        if os.path.exists(self.path) or os.path.exists(self.path[1:]):
            return self._static_content(request)

        # Unknown mime type: try to get a static file anyway.
        if StaticFile(self.path).get_mime_type() != "text/html":
            return self._static_content(request)

        # Dynamic HTML page generated by the server.
        answer = self._bakery(request)
        # A GET is a navigation, not a form submission: query
        # parameters the recipe does not handle (status 205) must
        # not prevent the page from being served. The baked content
        # is complete: serve it with a 200.
        if answer.get_status().code == 205:
            logging.warning("Ignored unknown GET events {} for page {}"
                            "".format(request.get_events(), self.path))
            return HTTPDAnswer(200, answer.get_content(), answer.get_mime_type())
        return answer

    # -----------------------------------------------------------------------

    def __create_request(self, method: str) -> tuple:
        """Return the received request, and set the path without its query string.

        :param method: (str) HTTP method of the request
        :return: (tuple) The HTTPDRequest and its raw query string

        """
        # Extract the query string (everything after '?'), or empty string if none.
        query_string = ""
        if "?" in self.path:
            query_string = self.path.split("?", 1)[1]

        path = RequestPath.from_url(self.path, self.get_default_page())
        self.path = path.get_path()
        headers = RequestHeaders(self.headers)
        return HTTPDRequest(method, path, headers, query_string, self.rfile), query_string

    # -----------------------------------------------------------------------

    def do_POST(self) -> None:
        """Prepare the response to a POST request.

        This method:
        - extracts the query string (before path normalization),
        - applies blacklist (if enabled),
        - applies signed URL verification (if enabled),
        - reads POST body and generates the HTML response.

        """
        logging.debug(" ----- DO POST -- requested: {}".format(self.path))

        # 1) Normalize path (this will drop the query part from the path).
        request, query_string = self.__create_request("POST")

        # 2) Check policy compliance
        allowed = True
        if hasattr(self.server, 'policy_check') is True:
            allowed, content, status, mime = self.server.policy_check(
                self.path, query_string, self.headers, self.client_address[0], "POST")

        if allowed is True:
            # 3) Process POST body and build the dynamic page.
            try:
                request.get_events()
                is_body_read = True
            except RequestBodyError:
                is_body_read = False

            if is_body_read is True:
                answer = self._bakery(request)
            else:
                # A body that can't be read is answered with an error page.
                answer = ErrorAnswer(400, "The body of the POST request can't be read.")
        else:
            answer = HTTPDAnswer(status, content, mime)

        self._response(answer.get_content(), answer.get_status().code, answer.get_mime_type())

    # -----------------------------------------------------------------------

    def log_request(self, code='-', size='-') -> None:
        """Override. For a quiet handler pls!!!."""
        pass

