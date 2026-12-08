"""
:filename: whakerpy.httpd.hblacklist.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Managers of the lists of user agents and URL paths to be rejected.

..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2025 Brigitte Bigi, CNRS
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
import os
import json
import logging

# ---------------------------------------------------------------------------


class Blacklist:
    """Manager of a list of entries to be rejected.

    A blacklist is a set of entries, each one a plain string, configured
    from a dictionary or loaded from a file. This class is the base of the
    blacklists of the package: what an entry is tested against, and with
    which rule, is the matter of each subclass.

    BlackListAgent tests an entry against a User-Agent header.
    BlackListPath tests an entry against a URL path.

    """

    def __init__(self) -> None:
        """Create an empty blacklist."""
        self._blacklist = set()

    # -----------------------------------------------------------------------

    def configure(self, config: dict, json_key: str = "blacklist") -> int:
        """Configure the blacklist.

        :param config: (dict) Configuration dictionary.
        :param json_key: (str) Key of the blacklist list in JSON files.
        :return: (int) Number of blacklisted URLs.

        """
        items = config.get(json_key, [])
        if isinstance(items, list) is False:
            raise TypeError(f"JSON key '{json_key}' must be a list.")

        out: set[str] = set()
        for it in items:
            if isinstance(it, str) is True and len(it) > 0:
                out.add(it)
                logging.info("Blacklisted entry '" + it + "'")

        self._blacklist = out
        return len(out)

    # -----------------------------------------------------------------------

    def match(self, value: str) -> bool:
        """Return True if a blacklist entry is found inside the given string.

        This method is intended for headers like User-Agent.
        Each blacklist entry is a plain string token.
        Matching rule: substring search.

        :param value: (str) A string to test (example: a User-Agent header).
        :return: (bool) True if blacklisted, False otherwise.

        """
        if type(value) is not str:
            raise TypeError("Value must be a string.")

        for entry in self._blacklist:
            if entry in value:
                return True

        return False

    # -----------------------------------------------------------------------

    def load(self, filepath: str, json_key: str = "blacklist") -> int:
        """Load blacklist entries from a file.

        If filepath ends with '.json', entries are loaded from the given json_key.
        Otherwise, entries are loaded from a text file (one entry per line).

        :param filepath: (str) Path of the file.
        :param json_key: (str) Key of the blacklist list in JSON files.
        :raises: TypeError: filepath is not a string.
        :raises: IOError: file does not exist.
        :raises: ValueError: JSON content is invalid.
        :raises: KeyError: the JSON file has no 'WhakerPy' section.
        :raises: TypeError: the 'WhakerPy' section is not a dict, or json_key is not a list.
        :return: (int) Number of loaded entries.

        """
        if type(filepath) is not str:
            raise TypeError("Blacklist filepath must be a string.")
        if os.path.exists(filepath) is False:
            raise IOError(f"Blacklist file {filepath} does not exist.")

        if filepath.lower().endswith(".json"):
            return self.__load_json(filepath, json_key)

        return self.__load_text(filepath)

    # -----------------------------------------------------------------------
    # Overloads
    # -----------------------------------------------------------------------

    def __contains__(self, item):
        """Return True if the given URL path exists in the blacklist."""
        return item in self._blacklist

    def __str__(self):
        return str(self._blacklist)

    def __repr__(self):
        return self.__class__.__name__ + ": " + str(self._blacklist)

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __load_text(self, filepath: str) -> int:
        items: set[str] = set()
        with open(filepath, "r", encoding="utf-8") as fp:
            for line in fp:
                s = line.strip()
                if len(s) == 0 or s.startswith("#"):
                    continue
                items.add(s)
        self._blacklist = items
        return len(items)

    # -----------------------------------------------------------------------

    def __load_json(self, filepath: str, json_key: str) -> int:
        with open(filepath, "r", encoding="utf-8") as fp:
            try:
                _full_data = json.load(fp)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON file: {filepath}") from e

        # Search for the WhakerPy section in the JSON config file.
        if "WhakerPy" not in _full_data:
            # Introduced in WhakerPy 1.2
            raise KeyError(
                f"{filepath!r} is missing the required 'WhakerPy' section."
            )
        _section = _full_data["WhakerPy"]
        if isinstance(_section, dict) is False:
            raise TypeError("JSON key 'WhakerPy' must be a dict.")

        return self.configure(_section, json_key)

# ---------------------------------------------------------------------------


class BlackListAgent(Blacklist):
    """Manager of a list of user agents to be rejected.

    An entry is a plain string token, for example 'SemrushBot'. The rule is
    the one of the base class, a substring search, because the name of an
    agent is written inside a longer header value.

    """

# ---------------------------------------------------------------------------


class BlackListPath(Blacklist):
    """Manager of a list of URL paths to be rejected.

    An entry is a folder name, a file name or an extension, written the way
    it appears in the path, for example:
        - /wp-login.php
        - /.git/
        - .php

    An entry can also be the start of a name, ended by '*' like in the
    rules of robots.txt (RFC 9309), for example:
        - /wp-*

    A match can be:
        - exact match
        - parent-path match
        - extension match
        - name-prefix match, for an entry ended by '*'

    Example:
        If '/admin' is in the blacklist, then '/admin', '/admin/' and
        '/admin/page.html' are considered blacklisted, but '/administration.html'
        is not. If '.php' is in the blacklist, then '/index.php' and
        '/wp/admin.php' are too. If '/wp-*' is in the blacklist, then
        '/wp-admin' and '/wp-login.php' are too.

    """

    def match(self, value: str) -> bool:
        """Override. Return True if an entry starts or ends the given path.

        The middle of a path is never tested: an entry rejects the path it
        names, and nothing else. An entry ended by '*' rejects every path that
        starts with what precedes the '*'.

        :param value: (str) A URL path to test, without its query string.
        :return: (bool) True if blacklisted, False otherwise.

        """
        if type(value) is not str:
            raise TypeError("Value must be a string.")

        for entry in self._blacklist:
            if entry.endswith("*") is True:
                # The start of a name: every path starting with it is matched.
                if value.startswith(entry[:-1]) is True:
                    return True
            else:
                # Only the whole path or a whole folder name is matched by the start.
                if value.startswith(entry) is True:
                    if len(value) == len(entry):
                        return True
                    if entry.endswith("/") is True or value[len(entry)] == "/":
                        return True
                if value.endswith(entry) is True:
                    return True

        return False
