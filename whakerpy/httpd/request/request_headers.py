"""
:filename: whakerpy.httpd.request.request_headers.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Headers of a request.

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
from http.client import HTTPMessage

# ---------------------------------------------------------------------------


class RequestHeaders:
    """The headers of a request, whatever the server which received it.

    A header has the same name for all the servers: "Content-Type" is found
    even if a WSGI server gives it with the name "CONTENT_TYPE", and "Accept"
    with the name "HTTP_ACCEPT".

    """

    def __init__(self, headers: HTTPMessage | dict):
        """Create the headers from the ones given by a server.

        :param headers: (HTTPMessage|dict) Headers of the local server, or environ of a WSGI one
        :raises: TypeError: The headers are neither a dictionary nor an HTTPMessage

        """
        if isinstance(headers, (HTTPMessage, dict)) is False:
            raise TypeError("The headers parameter has to be a dictionary or HTTPMessage class!")
        self.__headers = headers

    # -----------------------------------------------------------------------

    def get_all(self) -> HTTPMessage | dict:
        """Return the headers as the server gave them."""
        return self.__headers

    # -----------------------------------------------------------------------

    def get_value(self, name: str) -> object:
        """Return the value of a header.

        :param name: (str) Name of the header, like "Content-Type"
        :return: (object) Value of the header, or None if the request does not have it

        """
        wsgi_name = name.upper().replace("-", "_")
        for key in (name, wsgi_name, "HTTP_" + wsgi_name):
            value = self.__headers.get(key)
            if value is not None:
                return value
        return None

    # -----------------------------------------------------------------------

    def get_content_type(self) -> str:
        """Return the type of the body, or an empty string if it is unknown."""
        content_type = self.get_value("Content-Type")
        if content_type is None:
            return ""
        return content_type

    # -----------------------------------------------------------------------

    def get_content_length(self) -> int:
        """Return the number of bytes of the body, or 0 if it is unknown or invalid."""
        try:
            length = int(self.get_value("Content-Length"))
        except (TypeError, ValueError):
            return 0
        return max(length, 0)

    # -----------------------------------------------------------------------

    def get_accept(self) -> str:
        """Return the types of answer accepted by the client.

        :return: (str) "text/html" if it is one of them or if the header is missing

        """
        accept = self.get_value("Accept")
        if accept is None or "text/html" in accept:
            return "text/html"
        return accept

    # -----------------------------------------------------------------------

    def get_token(self) -> str:
        """Return the authentication token, or an empty string if there is none."""
        token = self.get_value("X-Auth-Token")
        if token is None:
            return ""
        return token.replace("Bearer ", "")
