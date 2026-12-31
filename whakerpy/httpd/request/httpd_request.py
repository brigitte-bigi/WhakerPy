"""
:filename: whakerpy.httpd.request.httpd_request.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: A request received by a server.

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

"""

from __future__ import annotations

from .form_body import FormBody
from .json_body import JsonBody
from .multipart_body import MultipartBody
from .request_headers import RequestHeaders
from .request_path import RequestPath

# ---------------------------------------------------------------------------


class HTTPDRequest:
    """A request, whatever the server which received it.

    The body is not read when the request is created: it is read when the
    events are requested, so that a refused request is never read.

    """

    # The beginning of the types to be answered with data instead of HTML.
    __DATA_TYPES = ("application/json", "image/", "video/", "audio/", "application/ogg")
    # The number of bytes received at once when the body is not kept.
    __CHUNK_SIZE = 8192

    def __init__(self, method: str, path: RequestPath, headers: RequestHeaders, query_string: str = "", body=None):
        """Create a request.

        :param method: (str) HTTP method, like "GET" or "POST"
        :param path: (RequestPath) Path of the requested URL
        :param headers: (RequestHeaders) Headers of the request
        :param query_string: (str) What follows the question mark in the URL
        :param body: (BufferedReader|None) The stream to read the body, if any
        :raises: TypeError: The type of a parameter is not the expected one

        """
        if isinstance(method, str) is False or isinstance(query_string, str) is False:
            raise TypeError("The method and the query string of a request must be strings.")
        if isinstance(path, RequestPath) is False:
            raise TypeError("The path of a request must be a RequestPath.")
        if isinstance(headers, RequestHeaders) is False:
            raise TypeError("The headers of a request must be a RequestHeaders.")

        self.__method = method.upper()
        self.__path = path
        self.__headers = headers
        self.__query_string = query_string
        self.__stream = body
        # The received data and their events, when they are read.
        self.__data = None
        self.__events = None

    # -----------------------------------------------------------------------

    def get_method(self) -> str:
        """Return the HTTP method, in upper case."""
        return self.__method

    # -----------------------------------------------------------------------

    def get_path(self) -> RequestPath:
        """Return the path of the requested URL."""
        return self.__path

    # -----------------------------------------------------------------------

    def get_query_string(self) -> str:
        """Return what follows the question mark in the URL, as it was received."""
        return self.__query_string

    # -----------------------------------------------------------------------

    def get_headers(self) -> RequestHeaders:
        """Return the headers of the request."""
        return self.__headers

    # -----------------------------------------------------------------------

    def discard_body(self) -> None:
        """Receive the body of a POST without keeping it, unless it is already read.

        It is for a request whose answer does not need the events.

        """
        if self.__method != "POST" or self.__data is not None or self.__stream is None:
            return

        self.__data = b""
        remaining = self.__headers.get_content_length()
        while remaining > 0:
            chunk = self.__stream.read(min(remaining, HTTPDRequest.__CHUNK_SIZE))
            if len(chunk) == 0:
                # The client sent less than the announced length.
                break
            remaining -= len(chunk)

    # -----------------------------------------------------------------------

    def get_events(self) -> dict:
        """Return the events sent by the client.

        They are in the body of a POST, and in the query string of any other
        request. The authentication token of a POST is the event "token".

        :raises: RequestBodyError: The body can't be read
        :return: (dict) key=event name, value=event value

        """
        if self.__events is None:
            self.__events = self.__read_events()
        return self.__events

    # -----------------------------------------------------------------------

    def is_data_expected(self) -> bool:
        """Return True if the client expects data, False if it expects an HTML page.

        Only a POST can be answered with data.

        :return: (bool)

        """
        if self.__method != "POST":
            return False
        return self.__headers.get_accept().startswith(HTTPDRequest.__DATA_TYPES)

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __read_events(self) -> dict:
        """Return the events, read with the class of the format of the data.

        :raises: RequestBodyError: The body can't be read
        :return: (dict) key=event name, value=event value

        """
        if self.__method != "POST":
            return FormBody(self.__query_string).get_events()

        events = dict()
        data = self.__read_data()
        length = self.__headers.get_content_length()
        if length > 0 and self.__headers.get_value("Content-Type") is not None:
            content_type = self.__headers.get_content_type()
            if "application/json" in content_type:
                events = JsonBody(data).get_events()
            elif "multipart/form-data; boundary=" in content_type:
                events = MultipartBody(data, content_type).get_events()
            else:
                events = FormBody(data).get_events()

        if self.__headers.get_value("X-Auth-Token") is not None:
            events["token"] = self.__headers.get_token()
        return events

    # -----------------------------------------------------------------------

    def __read_data(self) -> bytes:
        """Return the data of the body. The stream is read only once.

        :return: (bytes) The received data

        """
        if self.__data is None:
            self.__data = b""
            length = self.__headers.get_content_length()
            if self.__stream is not None and length > 0:
                self.__data = self.__stream.read(length)
        return self.__data
