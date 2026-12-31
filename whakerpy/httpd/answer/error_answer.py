"""
:filename: whakerpy.httpd.answer.error_answer.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: An error page sent to a client.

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
import html

from ..hstatus import HTTPDStatus
from ..treeerror import HTMLTreeError
from .cache_control import CacheControl
from .httpd_answer import HTTPDAnswer

# ---------------------------------------------------------------------------


class ErrorAnswer(HTTPDAnswer):
    """An HTML page with the status of an error and its reason."""

    def __init__(self, status: int, message: str, name: str = None, cache: CacheControl = None):
        """Create the error page.

        The name is given by the client, like the one of a missing page. It
        is escaped, like the message, so that it is displayed as a text and
        never interpreted as HTML.

        :param status: (int) Status of the error
        :param message: (str) Reason of the error, not escaped
        :param name: (str|None) Name of the requested page or file, not escaped
        :param cache: (CacheControl|None) Who can keep the answer, or None if it is not said to the client
        :raises: HTTPDValueError: The status is unknown

        """
        status = HTTPDStatus(status)
        # The message is never the value of an attribute: its quotes are kept.
        text = html.escape(message, quote=False)
        if name is not None:
            text = "{:s}: {:s}".format(text, html.escape(name))
        page = HTMLTreeError(status, text)
        super(ErrorAnswer, self).__init__(status, page.serialize().encode("utf-8"), "text/html", cache)
