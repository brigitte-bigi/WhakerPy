"""
:filename: whakerpy.httpd.httpd_responder.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Choose the answer to a request, whatever the server.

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
import logging
import os

from .answer import CacheControl
from .answer import ErrorAnswer
from .answer import FileAnswer
from .answer import HeadAnswer
from .answer import HTTPDAnswer
from .answer import StaticFile
from .request import HTTPDRequest
from .request import RequestBodyError

# ---------------------------------------------------------------------------


class HTTPDResponder:
    """Base class of what answers the requests of a web site.

    The answer is chosen here, so that it is the same for all the servers.
    It is the first one of this list:

    1. the refusal of the request by the policy
    2. the refusal of the requested file by the policy
    3. the static file, if it exists
    4. the dynamic page
    5. an error page, if there is neither such a file nor such a page

    What depends on the server is to be overridden: the root of the web
    site, its policy and its pages.

    """

    def _get_answer(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Return the answer to a GET, a HEAD or a POST request.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer) A refusal, a static file, a dynamic page or an error page

        """
        answer = self.__choose_answer(request)
        if request.get_method() == "HEAD":
            return HeadAnswer(answer)
        return answer

    # -----------------------------------------------------------------------
    # To be overridden
    # -----------------------------------------------------------------------

    def _get_root(self) -> str:
        """Return the path of the root of the web site.

        :return: (str) An empty string is the current folder

        """
        return ""

    # -----------------------------------------------------------------------

    def _check_request(self, request: HTTPDRequest) -> HTTPDAnswer | None:
        """Return the refusal of a request by the policy. All are accepted by default.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer|None) The answer to a refused request, or None if it is accepted

        """
        return None

    # -----------------------------------------------------------------------

    def _check_file(self, filepath: str) -> HTTPDAnswer | None:
        """Return the refusal of a file by the policy. All can be served by default.

        :param filepath: (str) Path of the requested file, even if it does not exist
        :return: (HTTPDAnswer|None) The answer to a refused file, or None if it can be served

        """
        return None

    # -----------------------------------------------------------------------

    def _bakery(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Return the answer of the requested dynamic page.

        :param request: (HTTPDRequest) The request to be answered
        :raises: RequestBodyError: The body of the request can't be read
        :return: (HTTPDAnswer) The page or its data, or an error page if there is no such page

        """
        raise NotImplementedError

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __choose_answer(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Return the answer to a request, with its content.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer)

        """
        name = request.get_path().get_path()[1:]
        filepath = self.__get_filepath(name)

        refusal = self._check_request(request)
        if refusal is None:
            refusal = self._check_file(filepath)
        if refusal is not None:
            return refusal

        if os.path.exists(filepath) is True:
            return self.__get_static_content(request, filepath)

        # The file is not in the root of the web site: it is searched in the
        # current folder, and the policy is asked again for this other path.
        if os.path.isfile(name) is True:
            refusal = self._check_file(name)
            if refusal is not None:
                return refusal
            return self.__get_static_content(request, name)

        return self.__get_dynamic_content(request)

    # -----------------------------------------------------------------------

    def __get_filepath(self, name: str) -> str:
        """Return the path of a file of the web site.

        :param name: (str) Path of the file, relative to the root of the web site
        :return: (str) Path of the file on the disk

        """
        filepath = os.path.join(self._get_root(), name)
        # Normalize paths with multiple slashes
        return filepath.replace("//", "/")

    # -----------------------------------------------------------------------

    @staticmethod
    def __get_static_content(request: HTTPDRequest, filepath: str) -> HTTPDAnswer:
        """Return the answer of a static file, which can be kept in the caches.

        :param request: (HTTPDRequest) The request to be answered
        :param filepath: (str) Path of the static file
        :return: (HTTPDAnswer) The content of the file, or an error page

        """
        cache = CacheControl()
        cache.allow_browser()
        cache.allow_shared()
        return FileAnswer(StaticFile(filepath), cache)

    # -----------------------------------------------------------------------

    def __get_dynamic_content(self, request: HTTPDRequest) -> HTTPDAnswer:
        """Return the answer of a dynamic page.

        It is never kept in a cache, unless the answer says who can keep it.

        :param request: (HTTPDRequest) The request to be answered
        :return: (HTTPDAnswer) The page or its data, or an error page

        """
        page_name = request.get_path().get_page_name()
        cache = CacheControl()

        if request.get_path().is_page() is False:
            return ErrorAnswer(404, "Page not found", page_name, cache)

        try:
            answer = self._bakery(request)
        except RequestBodyError:
            return ErrorAnswer(400, "The body of the POST request can't be read.", cache=cache)

        # A GET is a navigation, not a form submission: query parameters
        # the recipe does not handle (status 205) must not prevent the
        # page from being served. The baked content is complete: serve
        # it with a 200. A HEAD is answered like a GET.
        if request.get_method() != "POST" and answer.get_status().code == 205:
            logging.warning("Ignored unknown GET events {} for page {}"
                            "".format(request.get_events(), page_name))
            answer.set_status(200)

        if answer.get_cache() is None:
            answer.set_cache(cache)
        return answer
