"""
:filename: whakerpy.httpd.request.request_body.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Base class of the data received with a request.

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


class RequestBody:
    """Base class of the data received with a request.

    There is a derived class for each format of data. Each one reads the
    events of its own format.

    """

    def __init__(self, data: bytes | str):
        """Create the body with the received data.

        :param data: (bytes|str) The data, as they were received
        :raises: TypeError: The data are neither bytes nor a string

        """
        if isinstance(data, (bytes, bytearray, str)) is False:
            raise TypeError("The data of a request must be bytes or a string.")
        self._data = data

    # -----------------------------------------------------------------------

    def get_events(self) -> dict:
        """To be overridden. Return the events of the received data.

        :raises: RequestBodyError: The data can't be read
        :return: (dict) key=event name, value=event value

        """
        raise NotImplementedError

    # -----------------------------------------------------------------------

    def _get_text(self) -> str | bytes:
        """Return the data as a string, or unchanged if they are not in UTF-8."""
        if isinstance(self._data, str) is True:
            return self._data
        try:
            return self._data.decode("utf-8")
        except UnicodeError:
            return self._data
