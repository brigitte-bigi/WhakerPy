"""
:filename: whakerpy.httpd.answer.page_answer.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: A dynamic page sent to a client.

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
import copy

from .httpd_answer import HTTPDAnswer
from .static_file import StaticFile

# ---------------------------------------------------------------------------


class PageAnswer(HTTPDAnswer):
    """The HTML content of a page, or its data, once the events are processed.

    The same page can answer several requests at the same time: the content
    and the status are always the ones of the given request. The type is the
    one of the name of the page, except for the data in the JSON format.

    """

    def __init__(self, page, request):
        """Create the answer: the page processes the events of the request.

        :param page: (BaseResponseRecipe) The requested page
        :param request: (HTTPDRequest) The request to be answered
        :raises: RequestBodyError: The body of the request can't be read
        :raises: TypeError: The status of the page is neither an HTTPDStatus nor an int

        """
        events = request.get_events()
        mime_type = StaticFile(request.get_path().get_page_name()).get_mime_type()

        page.begin_request()
        try:
            content = page.bake(events, headers=request.get_headers().get_all())
            if request.is_data_expected() is True:
                if page.is_json_data() is True:
                    mime_type = "application/json"
                content = page.get_data()
                page.reset_data()
            # The next request changes the status of the page, not this copy.
            status = copy.copy(page.status)
        finally:
            page.end_request()

        if isinstance(content, str) is True:
            content = content.encode("utf-8")
        super(PageAnswer, self).__init__(status, content, mime_type)
