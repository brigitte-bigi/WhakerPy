"""
:filename: whakerpy.httpd.config_file.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: The JSON configuration file of a web site.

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
import json

# ---------------------------------------------------------------------------


class ConfigFile:
    """The JSON configuration file of a web site.

    All the settings of WhakerPy are in its "WhakerPy" section. The rest of
    the file belongs to the application.

    :example:
    >>> config = ConfigFile("webapp.json")
    >>> section = config.get_section()

    """

    # The key of the settings, introduced in WhakerPy 1.2.
    __SECTION = "WhakerPy"

    def __init__(self, path: str):
        """Create the file with its path. The file is not opened.

        :param path: (str) Path of the JSON file on the disk

        """
        self.__path = path

    # -----------------------------------------------------------------------

    def get_section(self) -> dict:
        """Return the settings of WhakerPy, read in the file.

        :raises: OSError: The file does not exist or can't be read
        :raises: json.JSONDecodeError: The file is not a valid JSON one
        :raises: KeyError: The file has no "WhakerPy" section
        :raises: TypeError: The "WhakerPy" section is not a dictionary
        :return: (dict) Content of the "WhakerPy" section

        """
        content = self.__read()
        if ConfigFile.__SECTION not in content:
            raise KeyError("{!r} is missing the required '{:s}' section.".format(self.__path, ConfigFile.__SECTION))

        section = content[ConfigFile.__SECTION]
        if isinstance(section, dict) is False:
            raise TypeError("JSON key '{:s}' must be a dict.".format(ConfigFile.__SECTION))
        return section

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __read(self) -> dict:
        """Return the whole content of the file."""
        with open(self.__path, "r", encoding="utf-8") as fp:
            try:
                return json.load(fp)
            except json.JSONDecodeError as e:
                raise json.JSONDecodeError("Invalid JSON file: {!s}".format(self.__path), e.doc, e.pos) from e
