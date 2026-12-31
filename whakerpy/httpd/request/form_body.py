"""
:filename: whakerpy.httpd.request.form_body.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Data received in the format of an url-encoded form.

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

from urllib.parse import parse_qsl

from .request_body import RequestBody

# ---------------------------------------------------------------------------


class FormBody(RequestBody):
    """The data of an url-encoded form, like "name=value&other=value".

    It is the format of the body of a POST, and the one of the query string
    of a GET.

    """

    def get_events(self) -> dict:
        """Override. Return the fields of the form.

        If a name is given several times, its last value is kept. A field
        that can't be read is ignored.

        :return: (dict) key=event name, value=event value

        """
        return dict(parse_qsl(self._get_text(), keep_blank_values=True, strict_parsing=False))
