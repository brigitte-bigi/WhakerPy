"""
:filename: whakerpy.httpd.answer.static_file.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: A file of the disk.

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
import mimetypes
import os

from ..permissions import FileAccessChecker
from ..permissions import UnixPermissions

# The stdlib "mimetypes" default type for ".js" changed across Python
# versions (RFC 9239 moved it from "application/javascript" to
# "text/javascript"). It is assigned here, so that get_mime_type() is
# identical on every supported Python version.
mimetypes.add_type("text/javascript", ".js")

# ---------------------------------------------------------------------------


class StaticFile:
    """A file of the disk, to be read as it is.

    Nothing is known here about HTTP.

    """

    # A file is read by chunks if it has at least this number of bytes: 100 MiB.
    __LARGE_SIZE = 100 * 1024 * 1024
    __CHUNK_SIZE = 8192

    def __init__(self, path: str):
        """Create the file with its path. The file is not opened.

        :param path: (str) Path of the file on the disk
        :raises: TypeError: The path is not a string

        """
        if isinstance(path, str) is False:
            raise TypeError("The path of a file must be a string.")
        self.__path = path

    # -----------------------------------------------------------------------

    def get_path(self) -> str:
        """Return the path of the file on the disk."""
        return self.__path

    # -----------------------------------------------------------------------

    def exists(self) -> bool:
        """Return True if there is something on the disk with this path."""
        return os.path.exists(self.__path)

    # -----------------------------------------------------------------------

    def is_folder(self) -> bool:
        """Return True if the path exists and is not the one of a file."""
        return self.exists() is True and os.path.isfile(self.__path) is False

    # -----------------------------------------------------------------------

    def is_readable(self) -> bool:
        """Return True if the group and the others are allowed to read the file.

        These permissions are the ones of Unix: any file is readable on
        another system.

        :return: (bool)

        """
        permissions = UnixPermissions()
        try:
            checker = FileAccessChecker(self.__path)
        except EnvironmentError:
            return True
        return checker.read_allowed(who="{:s}&{:s}".format(permissions.group, permissions.others))

    # -----------------------------------------------------------------------

    def get_mime_type(self) -> str:
        """Return the type of the file, from its extension, or "unknown"."""
        mime_type = mimetypes.guess_type(self.__path)[0]
        if mime_type is None:
            return "unknown"
        return mime_type

    # -----------------------------------------------------------------------

    def get_size(self) -> int:
        """Return the number of bytes of the file.

        :raises: OSError: The file does not exist

        """
        return os.path.getsize(self.__path)

    # -----------------------------------------------------------------------

    def get_content(self):
        """Return the content of the file, or an iterator on it if it is large.

        :raises: OSError: The file can't be read
        :return: (bytes|iterator) All the bytes, or chunks of bytes

        """
        if self.get_size() >= StaticFile.__LARGE_SIZE:
            return self.__read_chunks()

        with open(self.__path, "rb") as fp:
            return fp.read()

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __read_chunks(self):
        """Yield the content of the file, chunk by chunk."""
        with open(self.__path, "rb") as fp:
            chunk = fp.read(StaticFile.__CHUNK_SIZE)
            while len(chunk) > 0:
                yield chunk
                chunk = fp.read(StaticFile.__CHUNK_SIZE)
