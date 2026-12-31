"""
:filename: whakerpy.httpd.request.multipart_body.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Data received in the format of a multipart form.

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

from .multipart_part import MultipartPart
from .request_body import RequestBody
from .request_body_error import RequestBodyError

# ---------------------------------------------------------------------------


class MultipartBody(RequestBody):
    """The data of a multipart form: its fields, and a sent file."""

    def __init__(self, data: bytes, content_type: str):
        """Create the body with the received data.

        :param data: (bytes) The data, as they were received
        :param content_type: (str) Value of the Content-Type header, with the boundary of the parts
        :raises: TypeError: The data are not bytes
        :raises: RequestBodyError: The boundary is missing, or a part can't be read

        """
        super(MultipartBody, self).__init__(data)
        if isinstance(data, str) is True:
            raise TypeError("The data of a multipart form must be bytes.")

        if "boundary=" not in content_type:
            raise RequestBodyError("the boundary of the form is unknown.")
        boundary = "--" + content_type.split("boundary=", 1)[1]
        parts = self._data.split(boundary.encode("utf-8"))

        # The last boundary is the closing one: it is followed by two dashes.
        if len(parts) < 3 or parts[-1].startswith(b"--") is False:
            raise RequestBodyError("a boundary of the form is missing.")
        self.__parts = [MultipartPart(part) for part in parts[1:-1]]

    # -----------------------------------------------------------------------

    def get_events(self) -> dict:
        """Override. Return the fields of the form, and its file in "upload_file".

        The event "upload_file" is a dictionary with the "filename", the
        "mime_type" and the "file_content". This content is a string if it is
        in UTF-8. If several files are sent, the first one is kept. If a name
        is given to several fields, the last value is kept. A part without a
        name is ignored if a file is sent.

        :raises: RequestBodyError: A field is not in UTF-8, the type of the file is missing, or a part
                 has no name and no file is sent
        :return: (dict) key=event name, value=event value

        """
        events = dict()
        files = [part for part in self.__parts if part.is_file() is True]
        for part in self.__parts:
            if part.is_field() is True:
                try:
                    events[part.get_name()] = part.get_content().decode("utf-8")
                except UnicodeError as e:
                    raise RequestBodyError("a field of the form is not in UTF-8.") from e
            elif len(files) == 0:
                raise RequestBodyError("a part of the form has no name.")

        if len(files) > 0:
            events["upload_file"] = self.__get_file_event(files[0])
        return events

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    @staticmethod
    def __get_file_event(part: MultipartPart) -> dict:
        """Return the value of the event of a sent file.

        :param part: (MultipartPart) A part which is a file
        :raises: RequestBodyError: The type of the file is missing
        :return: (dict) The "filename", the "mime_type" and the "file_content"

        """
        if len(part.get_mime_type()) == 0:
            raise RequestBodyError("the type of the sent file is missing.")

        content = part.get_content()
        try:
            content = content.decode("utf-8")
        except UnicodeError:
            # The file is a binary one: its content is given as it was received.
            pass
        return {"filename": part.get_filename(), "mime_type": part.get_mime_type(), "file_content": content}
