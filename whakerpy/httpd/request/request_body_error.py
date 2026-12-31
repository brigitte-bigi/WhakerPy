"""
:filename: whakerpy.httpd.request.request_body_error.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Error of a request body that can't be read.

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

# ---------------------------------------------------------------------------


class RequestBodyError(ValueError):
    """The body of a request can't be read as events."""

    def __init__(self, reason: str):
        """Create the exception.

        :param reason: (str) Why the body can't be read

        """
        super(RequestBodyError, self).__init__("The body of the request can't be read: {:s}".format(reason))
