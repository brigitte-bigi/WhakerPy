"""
:filename: whakerpy.httpd.answer.httpd_answer.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: An answer sent to a client.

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

from ..hstatus import HTTPDStatus
from .cache_control import CacheControl

# ---------------------------------------------------------------------------


class HTTPDAnswer:
    """What is sent to a client: a status, a content and its headers.

    :example:
    >>> answer = HTTPDAnswer(403)
    >>> answer.get_content()
    b''
    >>> answer.get_headers()
    []

    """

    def __init__(self, status: HTTPDStatus | int, content=b"", mime_type: str = None,
                 cache: CacheControl = None, length: int = None):
        """Create an answer.

        :param status: (HTTPDStatus|int) Status of the answer
        :param content: (bytes|iterator) The content, or an iterator on its chunks of bytes
        :param mime_type: (str|None) Type of the content, or None if the content is empty
        :param cache: (CacheControl|None) Who can keep the answer, or None if it is not said to the client
        :param length: (int|None) Number of bytes of an iterator. It is ignored for any other content.
        :raises: TypeError: The status is neither an HTTPDStatus nor an int
        :raises: HTTPDValueError: The status is unknown

        """
        self.__status = None
        self.set_status(status)
        self.__content = content
        self.__mime_type = mime_type
        self.__cache = cache
        self.__length = length

    # -----------------------------------------------------------------------

    def get_status(self) -> HTTPDStatus:
        """Return the status of the answer."""
        return self.__status

    # -----------------------------------------------------------------------

    def set_status(self, status: HTTPDStatus | int) -> None:
        """Change the status of the answer.

        :param status: (HTTPDStatus|int) The new status
        :raises: TypeError: The status is neither an HTTPDStatus nor an int
        :raises: HTTPDValueError: The status is unknown

        """
        if isinstance(status, int) is True:
            status = HTTPDStatus(status)
        if hasattr(status, "code") is False:
            raise TypeError("The status has to be an instance of HTTPDStatus or int. "
                            "Got {!r} instead.".format(status))
        self.__status = status

    # -----------------------------------------------------------------------

    def get_content(self):
        """Return the content: bytes, or an iterator on chunks of bytes."""
        return self.__content

    # -----------------------------------------------------------------------

    def set_content(self, content: bytes) -> None:
        """Change the content of the answer. Its type is not changed.

        :param content: (bytes) The new content

        """
        self.__content = content

    # -----------------------------------------------------------------------

    def get_cache(self) -> CacheControl | None:
        """Return who can keep the answer, or None if it is not said to the client."""
        return self.__cache

    # -----------------------------------------------------------------------

    def set_cache(self, cache: CacheControl) -> None:
        """Change the right to keep the answer.

        :param cache: (CacheControl) Who can keep the answer

        """
        self.__cache = cache

    # -----------------------------------------------------------------------

    def get_mime_type(self) -> str | None:
        """Return the type of the content, or None if the content is empty."""
        return self.__mime_type

    # -----------------------------------------------------------------------

    def get_length(self) -> int | None:
        """Return the number of bytes of the content, or None if it is unknown.

        An iterator is never read to get its length.

        :return: (int|None)

        """
        if self.__is_iterator() is True:
            return self.__length
        return len(self.__content)

    # -----------------------------------------------------------------------

    def get_headers(self) -> list:
        """Return the HTTP headers of the answer.

        The length is given for an iterator only: the server knows the one
        of any other content.

        :return: (list) Tuples with the name and the value of each header

        """
        headers = list()
        if self.__mime_type is not None:
            headers.append(("Content-Type", self.__mime_type))
        if self.__cache is not None:
            headers.extend(self.__cache.get_headers())
        if self.__is_iterator() is True and self.__length is not None:
            headers.append(("Content-Length", str(self.__length)))
        return headers

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __is_iterator(self) -> bool:
        """Return True if the content is an iterator on chunks of bytes."""
        return isinstance(self.__content, (bytes, bytearray)) is False
