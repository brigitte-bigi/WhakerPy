"""
:filename: whakerpy.httpd.answer.file_answer.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: A static file sent to a client.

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

from .cache_control import CacheControl
from .error_answer import ErrorAnswer
from .httpd_answer import HTTPDAnswer
from .static_file import StaticFile

# ---------------------------------------------------------------------------


class FileAnswer(HTTPDAnswer):
    """The content of a static file, or an error page if it can't be sent.

    The status is:

    - 200: the content of the file is sent
    - 403: the file is a folder, or its permissions do not allow reading it
    - 404: the file does not exist
    - 500: the file can't be read

    """

    def __init__(self, static_file: StaticFile, cache: CacheControl = None):
        """Create the answer with the content of the file.

        :param static_file: (StaticFile) The file to be sent
        :param cache: (CacheControl|None) Who can keep the answer, or None if it is not said to the client

        """
        status = 200
        message = ""
        length = None
        content = b""

        if static_file.exists() is False:
            status, message = 404, "File not found"
        elif static_file.is_folder() is True:
            status, message = 403, "Folder access is not granted"
        elif static_file.is_readable() is False:
            status, message = 403, "Attempted access to non-allowed file"
        else:
            try:
                length = static_file.get_size()
                content = static_file.get_content()
            except OSError as e:
                # Only the reason is given: the message of the exception has
                # the path of the file on the disk of the server.
                status, message = 500, str(e.strerror)
            except Exception as e:
                status, message = 500, str(e)

        if status == 200:
            super(FileAnswer, self).__init__(status, content, static_file.get_mime_type(), cache, length)
        else:
            logging.error("{:s}: {:s}".format(message, static_file.get_path()))
            error = ErrorAnswer(status, message, os.path.basename(static_file.get_path()))
            super(FileAnswer, self).__init__(status, error.get_content(), error.get_mime_type(), cache)
