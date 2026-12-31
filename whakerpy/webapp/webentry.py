"""
:filename: whakerpy.webapp.webentry.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Find the file that creates an application.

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

import inspect

# ---------------------------------------------------------------------------


def get_entry_file(application) -> str:
    """Return the path of the file that creates the given application.

    It has to be called by the constructor of the application. The class of
    the application can be derived, and its constructor can be in another
    file: all the methods of the application are ignored, whatever their
    class, up to the code that creates it.

    :param application: (object) The application which is being created
    :return: (str) Path of the file, or an empty string if it is unknown

    """
    frame = inspect.currentframe()
    if frame is None:
        return ""

    # The first frame is the one of this function.
    frame = frame.f_back
    while frame is not None and __is_method_of(frame, application) is True:
        frame = frame.f_back

    if frame is None:
        return ""
    return frame.f_code.co_filename

# ---------------------------------------------------------------------------


def __is_method_of(frame, application) -> bool:
    """Return True if the given frame is the one of a method of the application.

    :param frame: (frame) A frame of the call stack
    :param application: (object) The application which is being created
    :return: (bool) True if the first argument of the function is the application

    """
    if frame.f_code.co_argcount == 0:
        return False

    first_argument = frame.f_code.co_varnames[0]
    return frame.f_locals.get(first_argument) is application
