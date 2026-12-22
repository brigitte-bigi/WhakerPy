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

from .hstatus import HTTPDStatus
from .hutils import HTTPDHandlerUtils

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

    def _static_content(self, handler_utils: HTTPDHandlerUtils) -> tuple:
        """Return the content of the requested static file and its status.

        The server policy is asked before the file is read, so that a file
        out of the served paths is refused.

        :param handler_utils: (HTTPDhandlerUtils)
        :return: (tuple) (content, status, mime_type)

        """
        filepath = self.path[1:]

        if hasattr(self.server, 'policy_check_file') is True:
            allowed, content, status, mime = self.server.policy_check_file(filepath)
            if allowed is False:
                return content, status, mime

        content, status = handler_utils.static_content(filepath)
        # An error page is an HTML page, whatever the type of the requested file.
        if status.code != 200:
            return content, status, "text/html"
        return content, status, HTTPDHandlerUtils.get_mime_type(self.path)

    # -----------------------------------------------------------------------

    def _bakery(self, handler_utils: HTTPDHandlerUtils, events: dict, mime_type: str) -> tuple:
        """Process the events and return the html page content or json data and status.

        :param handler_utils: (HTTPDhandlerUtils)
        :param events: (dict) key=event name, value=event value
        :param mime_type: (str) The mime type of the file response
        :return: tuple(bytes, HTTPDStatus) the content of the response the httpd status

        """
        # The server is not the custom one for a WhakerPy application.
        if hasattr(self.server, 'page_bakery') is False:
            return handler_utils.static_content(self.path[1:])

        # Get the response from any WhakerPy Bakery system
        content, status = self.server.page_bakery(
            handler_utils.get_page_name(),
            self.headers,
            events,
            handler_utils.has_to_return_data(mime_type)
        )
        return content, status

    # -----------------------------------------------------------------------
    # Override BaseHTTPRequestHandler classes.
    # -----------------------------------------------------------------------

    def do_HEAD(self) -> None:
        """Prepare the response to a HEAD request.

        The response has the status and the headers of the response to a
        GET request of the same path, without its content.

        """
        logging.debug("HEAD -- requested: {}".format(self.path))
        content, status, mime_type = self.__response_to_get()
        # Only the status and the headers are sent: not the content.
        self._response(b"", status.code, mime_type)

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
        content, status, mime_type = self.__response_to_get()

        # content can be either ['bytes'] or an iterator (depending on file size).
        self._response(content, status.code, mime_type)

    # -----------------------------------------------------------------------

    def __response_to_get(self) -> tuple:
        """Return the response to a GET request: its content, status and mime type.

        :return: (tuple) (content, status, mime_type)

        """
        # Keep the raw request path because HTTPDHandlerUtils.get_path() removes "?..."
        raw_path = self.path

        # Extract the query string (everything after '?'), or empty string if none.
        query_string = ""
        if "?" in raw_path:
            query_string = raw_path.split("?", 1)[1]

        # 1) Normalize path and prepare utilities (this will drop the query part from the path).
        handler_utils = HTTPDHandlerUtils(self.headers, raw_path, self.get_default_page())
        self.path = handler_utils.get_path()
        mime_type = HTTPDHandlerUtils.get_mime_type(self.path)

        # 2) Check policy compliance
        allowed = True
        if hasattr(self.server, 'policy_check') is True:
            allowed, content, status, mime = self.server.policy_check(
                self.path, query_string, self.headers, self.client_address[0])

        if allowed is True:
            # 3) Serve content
            # Static file first (even if HTML) when the file exists.
            if os.path.exists(handler_utils.get_path()) or os.path.exists(handler_utils.get_path()[1:]):
                content, status, mime_type = self._static_content(handler_utils)

            # Dynamic HTML page generated by the server.
            elif mime_type == "text/html":
                events = HTTPDHandlerUtils.parse_query_string(query_string)
                content, status = self._bakery(handler_utils, events, mime_type)
                # A GET is a navigation, not a form submission: query
                # parameters the recipe does not handle (status 205) must
                # not prevent the page from being served. The baked content
                # is complete: serve it with a 200.
                if status.code == 205:
                    logging.warning("Ignored unknown GET events {} for page {}"
                                    "".format(events, self.path))
                    status = HTTPDStatus(200)

            # Unknown mime type: try to get a static file anyway.
            else:
                content, status, mime_type = self._static_content(handler_utils)
        else:
            mime_type = mime

        return content, status, mime_type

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

        # Keep the raw request path because HTTPDHandlerUtils.get_path() removes "?..."
        raw_path = self.path

        # Extract the query string (everything after '?'), or empty string if none.
        query_string = ""
        if "?" in raw_path:
            query_string = raw_path.split("?", 1)[1]

        # 1) Normalize path and prepare utilities (this will drop the query part from the path).
        handler_utils = HTTPDHandlerUtils(self.headers, raw_path, self.get_default_page())
        self.path = handler_utils.get_path()

        # 2) Check policy compliance
        allowed = True
        mime_type = "text/html"
        if hasattr(self.server, 'policy_check') is True:
            allowed, content, status, mime = self.server.policy_check(
                self.path, query_string, self.headers, self.client_address[0], "POST")

        if allowed is True:
            # 3) Process POST body and build the dynamic page.
            try:
                events, accept = handler_utils.process_post(self.rfile)
                is_body_read = True
            except ValueError:
                is_body_read = False

            if is_body_read is True:
                content, status = self._bakery(handler_utils, events, accept)
            else:
                # A body that can't be read is answered with an error page.
                status = HTTPDStatus(400)
                content = status.to_html(encode=True, msg_error="The body of the POST request can't be read.")
        else:
            mime_type = mime

        self._response(content, status.code, mime_type)

    # -----------------------------------------------------------------------

    def log_request(self, code='-', size='-') -> None:
        """Override. For a quiet handler pls!!!."""
        pass

