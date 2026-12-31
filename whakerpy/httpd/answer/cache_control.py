"""
:filename: whakerpy.httpd.answer.cache_control.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Who is allowed to keep an answer.

.. _This file is part of WhakerPy: https://whakerpy.sourceforge.io
..
    -------------------------------------------------------------------------

    Copyright (C) 2026 Brigitte Bigi, CNRS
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

# ---------------------------------------------------------------------------


class CacheControl:
    """Who is allowed to keep an answer: the browser, a shared cache, or none.

    A shared cache is between the server and the browsers, like Varnish.

    :example:
    >>> CacheControl(CacheControl.BROWSER).get_headers()
    [('Cache-Control', 'private')]

    """

    # Nobody keeps the answer.
    NONE = "none"
    # The browser does not keep the answer, but a shared cache can.
    SHARED = "shared"
    # The browser can keep the answer, but a shared cache can't.
    BROWSER = "browser"
    # Everybody can keep the answer.
    ALL = "all"

    __NOT_KEPT = "no-cache,no-store,must-revalidate"

    __HEADERS = {
        NONE: (("Cache-Control", __NOT_KEPT + ",max-age=0"), ("Pragma", "no-cache"), ("Expires", "0")),
        SHARED: (("Cache-Control", __NOT_KEPT), ("Pragma", "no-cache"), ("Expires", "0")),
        BROWSER: (("Cache-Control", "private"),),
        ALL: ()
    }

    def __init__(self, keeper: str):
        """Create the control of the cache.

        :param keeper: (str) One of NONE, SHARED, BROWSER and ALL
        :raises: ValueError: The keeper is unknown

        """
        if keeper not in CacheControl.__HEADERS:
            raise ValueError("Unknown keeper of an answer: {!r}".format(keeper))
        self.__keeper = keeper

    # -----------------------------------------------------------------------

    def get_headers(self) -> list:
        """Return the HTTP headers.

        :return: (list) Tuples with the name and the value of each header

        """
        return list(CacheControl.__HEADERS[self.__keeper])
