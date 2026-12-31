"""
:filename: tests.webapp.derived_applications.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Applications with their own constructor, in their own file.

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

from whakerpy.webapp import WebSiteApplication
from whakerpy.webapp import WSGIApplication

# ---------------------------------------------------------------------------


class DerivedWSGIApplication(WSGIApplication):
    """A WSGI application whose constructor is in this file."""

    def __init__(self, default_path: str):
        """Create the application for the given folder.

        :param default_path: (str) The root of the web site

        """
        super(DerivedWSGIApplication, self).__init__(default_path=default_path)

# ---------------------------------------------------------------------------


class DerivedWebSiteApplication(WebSiteApplication):
    """A local application whose constructor is in this file."""

    def __init__(self, server_cls):
        """Create the application with the given server.

        :param server_cls: (class) The class of the server

        """
        super(DerivedWebSiteApplication, self).__init__(server_cls)
