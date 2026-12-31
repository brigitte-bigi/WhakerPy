"""
:filename: whakerpy.httpd.answer.cache_control.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Who is allowed to keep an answer.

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

# ---------------------------------------------------------------------------


class CacheControl:
    """The right to keep an answer, instead of requesting it again.

    Two programs can keep an answer: the browser, and a shared cache which is
    between the server and the browsers, like Varnish. None of them has the
    right to keep it until this right is given, with or without a duration.

    :example:
    >>> cache = CacheControl()
    >>> cache.allow_browser()
    >>> cache.get_headers()
    [('Cache-Control', 'private')]
    >>> cache.allow_browser(60)
    >>> cache.get_headers()
    [('Cache-Control', 'private,max-age=60')]

    """

    def __init__(self):
        """Create the control of an answer that nobody has the right to keep."""
        self.__browser_allowed = False
        self.__browser_duration = None
        self.__shared_allowed = False
        self.__shared_duration = None

    # -----------------------------------------------------------------------

    def allow_browser(self, duration: int | None = None) -> None:
        """Give the browser the right to keep the answer.

        :param duration: (int|None) Number of seconds, or None if it is not said to the client
        :raises: TypeError: The duration is not an integer

        """
        self.__check_duration(duration)
        self.__browser_allowed = True
        self.__browser_duration = duration

    # -----------------------------------------------------------------------

    def allow_shared(self, duration: int | None = None) -> None:
        """Give a shared cache the right to keep the answer.

        If the browser does not have this right, the duration is required:
        without it, the headers do not allow the shared cache to keep the
        answer.

        :param duration: (int|None) Number of seconds, or None if it is not said to the client
        :raises: TypeError: The duration is not an integer

        """
        self.__check_duration(duration)
        self.__shared_allowed = True
        self.__shared_duration = duration

    # -----------------------------------------------------------------------

    def get_headers(self) -> list:
        """Return the HTTP headers that tell the given rights.

        There is no header if both the browser and a shared cache have the
        right to keep the answer, without any duration.

        :return: (list) Tuples with the name and the value of each header

        """
        durations = self.__get_durations()

        if self.__browser_allowed is True and self.__shared_allowed is True:
            if len(durations) == 0:
                return list()
            return [("Cache-Control", ",".join(["public"] + durations))]

        if self.__browser_allowed is True:
            return [("Cache-Control", ",".join(["private"] + durations))]

        if len(durations) > 0:
            return [("Cache-Control", ",".join(["must-revalidate", "max-age=0"] + durations))]

        directives = "no-cache,no-store,must-revalidate"
        if self.__shared_allowed is False:
            directives += ",max-age=0"
        return [("Cache-Control", directives), ("Pragma", "no-cache"), ("Expires", "0")]

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __get_durations(self) -> list:
        """Return the directives of the durations which are given."""
        directives = list()
        if self.__browser_duration is not None:
            directives.append("max-age={:d}".format(self.__browser_duration))
        if self.__shared_duration is not None:
            directives.append("s-maxage={:d}".format(self.__shared_duration))
        return directives

    # -----------------------------------------------------------------------

    @staticmethod
    def __check_duration(duration: int | None) -> None:
        """Raise an exception if the duration is neither an integer nor None.

        :param duration: (int|None) Number of seconds
        :raises: TypeError: The duration is not an integer

        """
        if duration is not None and isinstance(duration, int) is False:
            raise TypeError("The duration of a cache must be an integer. Got {!r} instead.".format(duration))
