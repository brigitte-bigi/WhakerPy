"""
:filename: whakerpy.httpd.request.multipart_part.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: A field or a file of a multipart form.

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
import re

from .request_body_error import RequestBodyError

# ---------------------------------------------------------------------------


class MultipartPart:
    """A part of a multipart form: either one of its fields or a sent file.

    A part without a name nor a filename is neither a field nor a file.

    """

    def __init__(self, data: bytes):
        """Create the part with the data between two boundaries.

        :param data: (bytes) The end of the boundary line, the headers, an empty line and the content
        :raises: RequestBodyError: The headers can't be read, or the beginning of the file can't be found

        """
        # The boundary line and the headers end with the same line break.
        line_end = b"\n"
        if data[:data.find(b"\n") + 1].endswith(b"\r\n") is True:
            line_end = b"\r\n"

        # The headers end with the first empty line.
        headers, empty_line, content = data.partition(line_end + line_end)

        # The line break before the next boundary does not belong to the content.
        if content.endswith(line_end) is True:
            content = content[:-len(line_end)]
        self.__content = content

        try:
            self.__headers = headers.decode("utf-8")
        except UnicodeError as e:
            raise RequestBodyError("the headers of a part are not in UTF-8.") from e

        self.__name = self.__find(r'[;\s]name="([^"]*)"')
        self.__filename = self.__find(r'[;\s]filename="([^"]*)"')
        self.__mime_type = self.__find(r"^Content-Type:[ \t]*([^\r\n]*)")
        # Without the empty line, the content of the file is mixed with the headers.
        if self.is_file() is True and len(empty_line) == 0:
            raise RequestBodyError("the beginning of the sent file can't be found.")

    # -----------------------------------------------------------------------

    def is_file(self) -> bool:
        """Return True if the part is a file: it has a filename."""
        return self.__filename is not None

    # -----------------------------------------------------------------------

    def is_field(self) -> bool:
        """Return True if the part is a field: it has a name and no filename."""
        return self.__name is not None and self.__filename is None

    # -----------------------------------------------------------------------

    def get_name(self) -> str:
        """Return the name of the field, or an empty string if it is unknown."""
        if self.__name is None:
            return ""
        return self.__name

    # -----------------------------------------------------------------------

    def get_filename(self) -> str:
        """Return the name of the file, or an empty string if the part is a field."""
        if self.__filename is None:
            return ""
        return self.__filename

    # -----------------------------------------------------------------------

    def get_mime_type(self) -> str:
        """Return the type of the content, or an empty string if it is unknown."""
        if self.__mime_type is None:
            return ""
        return self.__mime_type

    # -----------------------------------------------------------------------

    def get_content(self) -> bytes:
        """Return the value of the field or the content of the file, as it was received."""
        return self.__content

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __find(self, pattern: str) -> str | None:
        """Return the value found in the headers, or None.

        :param pattern: (str) Regular expression with the value as its only group
        :return: (str|None)

        """
        found = re.search(pattern, self.__headers, flags=re.IGNORECASE | re.MULTILINE)
        if found is None:
            return None
        return found.group(1)
