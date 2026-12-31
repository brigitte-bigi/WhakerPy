"""
:filename: whakerpy.httpd.request.__init__.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: The classes of a request received by a server.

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

from .request_body_error import RequestBodyError
from .request_path import RequestPath
from .request_headers import RequestHeaders
from .request_body import RequestBody
from .json_body import JsonBody
from .form_body import FormBody
from .multipart_part import MultipartPart
from .multipart_body import MultipartBody
from .httpd_request import HTTPDRequest

__all__ = (
    "RequestBodyError",
    "RequestPath",
    "RequestHeaders",
    "RequestBody",
    "JsonBody",
    "FormBody",
    "MultipartPart",
    "MultipartBody",
    "HTTPDRequest"
)
