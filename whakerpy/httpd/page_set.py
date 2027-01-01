"""
:filename: whakerpy.httpd.page_set.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: The dynamic pages of an application.

.. _This file is part of WhakerPy: https://whakerpy.sourceforge.io
..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2027 Brigitte Bigi, CNRS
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
from collections.abc import MutableMapping

from .answer import ErrorAnswer
from .answer import HTTPDAnswer
from .answer import PageAnswer
from .hresponse import BaseResponseRecipe
from .request import HTTPDRequest

# ---------------------------------------------------------------------------


class PageSet(MutableMapping):
    """The dynamic pages of an application, each one with its name.

    It is used like a dictionary: key=page name, value=page.

    :example:
    >>> pages = PageSet()
    >>> pages["index.html"] = BaseResponseRecipe("index.html")
    >>> "index.html" in pages
    True

    """

    def __init__(self):
        """Create a set without any page."""
        self.__pages = dict()

    # -----------------------------------------------------------------------

    def add(self, name: str, page: BaseResponseRecipe) -> bool:
        """Add a page, unless its name is already the one of another page.

        :param name: (str) Name of the page
        :param page: (BaseResponseRecipe) The page
        :return: (bool) False if the name is already used or if the page is not a BaseResponseRecipe

        """
        if name in self.__pages or isinstance(page, BaseResponseRecipe) is False:
            return False
        self.__pages[name] = page
        return True

    # -----------------------------------------------------------------------

    def remove(self, name: str) -> None:
        """Remove a page. Nothing is done if there is no page with this name.

        :param name: (str) Name of the page

        """
        self.__pages.pop(name, None)

    # -----------------------------------------------------------------------

    def bake(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Return the answer of the requested page.

        :param request: (HTTPDRequest) The request to be answered
        :raises: RequestBodyError: The body of the request can't be read
        :return: (HTTPDAnswer) A PageAnswer, or an ErrorAnswer if there is no page with the requested name

        """
        name = request.get_path().get_page_name()
        page = self.__pages.get(name)
        if page is None:
            return ErrorAnswer(404, "Page not found", name)
        return PageAnswer(page, request)

    # -----------------------------------------------------------------------
    # Overloads
    # -----------------------------------------------------------------------

    def __getitem__(self, name: str) -> BaseResponseRecipe:
        """Return the page with the given name.

        :param name: (str) Name of the page
        :raises: KeyError: There is no page with this name
        :return: (BaseResponseRecipe) The page

        """
        return self.__pages[name]

    def __setitem__(self, name: str, page: BaseResponseRecipe) -> None:
        """Set the page with the given name.

        The page which already has this name is replaced. Nothing is checked,
        unlike with add().

        :param name: (str) Name of the page
        :param page: (BaseResponseRecipe) The page

        """
        self.__pages[name] = page

    def __delitem__(self, name: str) -> None:
        """Remove the page with the given name.

        :param name: (str) Name of the page
        :raises: KeyError: There is no page with this name

        """
        del self.__pages[name]

    def __iter__(self):
        """Return an iterator over the names of the pages."""
        return iter(self.__pages)

    def __len__(self) -> int:
        """Return the number of pages."""
        return len(self.__pages)
