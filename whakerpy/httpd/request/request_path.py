"""
:filename: whakerpy.httpd.request.request_path.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Path of a request.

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
import os
import posixpath
from urllib.parse import unquote

# ---------------------------------------------------------------------------


class RequestPath:
    """The path of a requested URL, decoded and without its query string.

    It is the path of a URL, not the one of a file on the disk.

    :example:
    >>> path = RequestPath.from_url("/my%20folder/?lang=fr", "home.html")
    >>> path.get_path()
    '/my folder/home.html'
    >>> path.get_page_name()
    'home.html'
    >>> path.get_canonical()
    '/my folder'

    """

    def __init__(self, path: str, default_page: str = "index.html"):
        """Create a path from an already decoded one.

        :param path: (str) Decoded path, without its query string
        :param default_page: (str) Name of the page when the path is the one of a folder
        :raises: TypeError: A parameter is not a string

        """
        if isinstance(path, str) is False:
            raise TypeError("The path must be a string.")
        if isinstance(default_page, str) is False:
            raise TypeError("The default page must be a string.")

        self.__path = path
        self.__default_page = default_page

    # -----------------------------------------------------------------------

    @staticmethod
    def from_url(url: str, default_page: str = "index.html") -> RequestPath:
        """Create a path from the URL of a request.

        :param url: (str) Encoded URL, without its host name
        :param default_page: (str) Name of the page when the path is the one of a folder
        :raises: TypeError: A parameter is not a string
        :return: (RequestPath) The path of the URL

        """
        if isinstance(url, str) is False:
            raise TypeError("The URL must be a string.")

        # The query string is removed before decoding: a question mark of a
        # file name is sent as "%3F".
        return RequestPath(unquote(url.split("?", 1)[0]), default_page)

    # -----------------------------------------------------------------------

    def get_path(self) -> str:
        """Return the path, with the default page if it is the one of a folder.

        :return: (str) Decoded path

        """
        if len(self.__path) == 0:
            return "/" + self.__default_page
        if self.__path.endswith("/") is True:
            return self.__path + self.__default_page
        return self.__path

    # -----------------------------------------------------------------------

    def get_page_name(self) -> str:
        """Return the name of the requested page.

        It is the default page if the path does not end with a file name
        and its extension.

        :return: (str) Name of the page

        """
        name = os.path.basename(self.__path)
        if len(os.path.splitext(name)[1]) == 0:
            return self.__default_page
        return name

    # -----------------------------------------------------------------------

    def is_page(self) -> bool:
        """Return True if the path can be the one of a dynamic page.

        A page is in the root of the web site, never in one of its folders:
        "/index.html" can be a page, but "/folder/index.html" can't.

        :return: (bool)

        """
        return self.get_path() == "/" + self.get_page_name()

    # -----------------------------------------------------------------------

    def get_canonical(self) -> str:
        """Return the only form of the path to be compared or signed.

        The same path can be written in several ways: without the leading
        slash, with repeated slashes, or with a dot segment. All of them have
        the same canonical form. The default page is not added.

        :return: (str) Path with a leading slash

        """
        path = "/" + self.__path
        while "//" in path:
            path = path.replace("//", "/")

        return posixpath.normpath(path)
