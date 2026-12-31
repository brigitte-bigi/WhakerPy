"""
:filename: whakerpy.webapp.webconfig.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Store config data of a webapp from a JSON file.

.. _This file is part of WhakerPy: https://whakerpy.sourceforge.io
..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2026 Brigitte Bigi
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

from ..htmlmaker import HTMLTree
from ..httpd import BaseResponseRecipe
from ..httpd import ConfigFile

from .webresponse import WebSiteResponse

# ---------------------------------------------------------------------------


class WebSiteData:
    """Storage class for a web application configuration extracted from a JSON file.

    This class supports the creation of semi-dynamic HTML pages. Each page entry in the JSON
    has its own response recipe: with create_pages(), all of them share the same HTMLTree,
    with only the 'body->main' content loaded from a static file.

    For each semi-dynamic page, this class stores:
      - the page name (used in the URL),
      - the page title,
      - the page description,
      - the local filename of the main body content.

    Example entry in the JSON file:
        "index.html": {
            "title": "Home",
            "main": "index.htm",
            "description": "A short description of the page.",
            "header": true,
            "footer": true
        }

    The 'bake_response' method returns the ResponseReceipe of a semi-dynamic page. A subclass
    can override it to return the one of any page—either semi-dynamic or fully dynamic. Note that '__contains__' only checks semi-dynamic pages, while 'is_page'
    identifies any page that can be baked.

    """

    def __init__(self, json_filename: str | None = None):
        """Create a WebSiteData instance.

        :param json_filename: (str) Configuration filename.

        """
        # Path to page files
        self._main_path = ""
        # Filename of the default page
        self._default = ""
        # Short description
        self._description = ""
        # Information of each page: filename, title, body main filename
        self._pages = dict()

        # Stored sections of the configuration -- if any
        self.signed_url = None
        self.blacklist = None
        self.blacklist_path = None
        self.banlist = None
        self.pagesduration = None
        self.staticspath = None

        # Load configuration from a JSON file
        if json_filename is not None:
            section = self.__get_json_whakerpy_section(json_filename)
            self._main_path = section["pagespath"]

            # Get all pages names and infos in a "pages" dictionary
            for raw_name, info in section["pages"].items():
                # Web-page names are always lowered
                name = raw_name.lower()
                # Store mapping: URL page → info dict
                self._pages[name] = info
                # First non-default page
                if self._default == "":
                    self._default = name

            if "blacklist" in section:
                self.blacklist = section["blacklist"]
            if "blacklistpath" in section:
                self.blacklist_path = section["blacklistpath"]
            if "banlist" in section:
                self.banlist = section["banlist"]
            if "signedurl" in section:
                self.signed_url = section["signedurl"]
            if "pagesduration" in section:
                self.pagesduration = section["pagesduration"]
            if "staticspath" in section:
                self.staticspath = section["staticspath"]

        else:
            logging.debug("WebSiteData with NO given JSON config filename.")

    # -----------------------------------------------------------------------

    @staticmethod
    def description() -> str:
        """To be overridden. Return a short description of the website."""
        return "No description provided."

    # ---------------------------------------------------------------------------

    @staticmethod
    def icon() -> str:
        """To be overridden. Return the path of the favicon of the website."""
        return ""

    # -----------------------------------------------------------------------

    @staticmethod
    def name() -> str:
        """To be overridden. Return a short name of the application."""
        return "NoName"

    # -----------------------------------------------------------------------

    def get_default_page(self) -> str:
        """Return the name of the default page."""
        return self._default

    # -----------------------------------------------------------------------

    def is_page(self, page_name: str) -> bool:
        """To be overridden. Return true if the given page name can be baked.

        :param page_name: The name of the page to check.
        :return: (bool) True if the given page name can be baked.

        """
        if page_name in self._pages:
            return True
        return False

    # -----------------------------------------------------------------------

    def filename(self, page: str) -> str:
        """Return the filename of a given page.

        :param page: (str) Name of an HTML page
        :return: (str)

        """
        if page in self._pages:
            main_name = self._pages[page]["main"]
            return os.path.join(self._main_path, main_name)

        return ""

    # -----------------------------------------------------------------------

    def title(self, page: str) -> str:
        """Return the title of a given page.

        :param page: (str) Name of an HTML page
        :return: (str)

        """
        if page in self._pages:
            if "title" in self._pages[page]:
                return self._pages[page]["title"]

        return ""

    # -----------------------------------------------------------------------

    def short_description(self, page: str) -> str:
        """Return the short description of a given page.

        :param page: (str) Name of an HTML page
        :return: (str) Filled or empty description (at most 160 characters)

        """
        if page in self._pages:
            if "description" in self._pages[page]:
                d = self._pages[page]["description"].strip()
                return d[:160]

        return ""

    # -----------------------------------------------------------------------

    def has_header(self, page: str) -> bool:
        """Return True if the given page should have the header.

        :param page: (str) Name of an HTML page
        :return: (bool)

        """
        if page in self._pages:
            if "header" in self._pages[page].keys():
                return self._pages[page]["header"]

        return False

    # -----------------------------------------------------------------------

    def has_footer(self, page: str) -> bool:
        """Return True if the given page should have the footer.

        :param page: (str) Name of an HTML page
        :return: (bool)

        """
        if page in self._pages:
            if "footer" in self._pages[page]:
                return self._pages[page]["footer"]

        return False

    # -----------------------------------------------------------------------

    def create_pages(self, web_response=WebSiteResponse, default_path: str = "") -> dict:
        """Instantiate all pages response from the json.

        :param web_response: (BaseResponseRecipe) the class to used to create the pages,
                            WebSiteResponse class used by default
        :param default_path: (str) Empty by default, the default path for all pages
        :return: (dict) a dictionary with key = page name and value = the response object

        """
        pages = dict()

        tree = HTMLTree("sample")
        for page_name in self._pages:
            page_path = os.path.join(default_path, self.filename(page_name))
            pages[page_name] = web_response(page_path, tree)

        return pages

    # -----------------------------------------------------------------------

    def bake_response(self, page_name: str, default: str = "") -> BaseResponseRecipe | None:
        """Return the bakery system to create the page dynamically.

        The page is a WebSiteResponse if it is declared in the JSON file.
        Can be overridden by subclasses, to create the page with another
        recipe, or to create a page which is not declared.

        :param page_name: (str) Name of an HTML page
        :param default: (str) The default path
        :return: (BaseResponseRecipe|None) None if there is no such page

        """
        if page_name in self._pages:
            return WebSiteResponse(os.path.join(default, self.filename(page_name)))
        return None

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    @staticmethod
    def __get_json_whakerpy_section(filename: str):
        """Return the configuration section related to WhakerPy.

        Requires a top-level "WhakerPy" key, introduced in WhakerPy 1.2.
        Configuration files predating this key are not supported.

        :param filename: path to JSON configuration file
        :return: dict with keys "pagespath", "pages", …
        :raises: FileNotFoundError: if the file cannot be opened
        :raises: OSError: on other I/O errors reading the file
        :raises: json.JSONDecodeError: if the file is not valid JSON
        :raises: ValueError: if the "WhakerPy" section, or its required "pages" or "pagespath" key, is missing
        :raises: TypeError: if the "WhakerPy" section is not a dict

        """
        try:
            _section = ConfigFile(filename).get_section()
        except KeyError as e:
            raise ValueError(e.args[0]) from e

        if "pages" not in _section:
            # Introduced in WhakerPy 2.0
            raise ValueError(
                f"{filename!r} is missing the required 'pages' section in 'WhakerPy' section"
            )
        if "pagespath" not in _section:
            raise ValueError(
                f"{filename!r} is missing the required 'pagespath' section in 'WhakerPy' section"
            )

        return _section

    # -----------------------------------------------------------------------
    # Overloads
    # -----------------------------------------------------------------------

    def __format__(self, fmt):
        return str(self).__format__(fmt)

    def __iter__(self):
        for a in self._pages:
            yield a

    def __len__(self):
        return len(self._pages)

    def __contains__(self, value):
        """Value is a page name."""
        return value in self._pages
