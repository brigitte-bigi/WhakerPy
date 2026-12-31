"""
:filename: whakerpy.httpd.answer.head_answer.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: The answer to a HEAD request.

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

from .httpd_answer import HTTPDAnswer

# ---------------------------------------------------------------------------


class HeadAnswer(HTTPDAnswer):
    """The status and the headers of another answer, without its content.

    :example:
    >>> answer = HeadAnswer(HTTPDAnswer(200, b"abc", "text/plain"))
    >>> answer.get_content()
    b''
    >>> answer.get_headers()
    [('Content-Type', 'text/plain'), ('Content-Length', '3')]

    """

    def __init__(self, answer: HTTPDAnswer):
        """Create the answer to a HEAD request.

        :param answer: (HTTPDAnswer) The answer to a GET request of the same path

        """
        super(HeadAnswer, self).__init__(answer.get_status(), b"", answer.get_mime_type(), answer.get_cache())
        self.__answer = answer

    # -----------------------------------------------------------------------

    def get_length(self) -> int | None:
        """Return the number of bytes of the content which is not sent, or None if it is unknown."""
        return self.__answer.get_length()

    # -----------------------------------------------------------------------

    def get_headers(self) -> list:
        """Return the HTTP headers of the other answer, with the length of its content.

        :return: (list) Tuples with the name and the value of each header

        """
        headers = self.__answer.get_headers()
        if "Content-Length" not in dict(headers) and self.get_length() is not None:
            headers.append(("Content-Length", str(self.get_length())))
        return headers
