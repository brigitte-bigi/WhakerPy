"""
:filename: whakerpy.httpd.request.json_body.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Data received in the JSON format.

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

import json

from .request_body import RequestBody
from .request_body_error import RequestBodyError

# ---------------------------------------------------------------------------


class JsonBody(RequestBody):
    """The data received in the JSON format, like the ones of request.js."""

    def get_events(self) -> dict:
        """Override. Return the members of the JSON object.

        :raises: RequestBodyError: The data are not a JSON object
        :return: (dict) key=event name, value=event value

        """
        try:
            events = json.loads(self._get_text())
        except ValueError as e:
            raise RequestBodyError(str(e)) from e

        if isinstance(events, dict) is False:
            raise RequestBodyError("the JSON data are not an object.")
        return events
