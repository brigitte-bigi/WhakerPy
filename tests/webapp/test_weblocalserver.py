"""
:filename: tests.webapp.test_weblocalserver.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Tests for the WebSiteApplication in package webapp.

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

import unittest

from whakerpy.httpd import HTTPDHandler
from whakerpy.webapp.weblocalserver import WebSiteApplication

from tests.webapp.derived_applications import DerivedWebSiteApplication

# ---------------------------------------------------------------------------


class _FakeServer(object):
    """A server storing the calls of the application, without any socket."""

    instances = list()

    def __init__(self, server_address, handler_cls):
        self.server_address = server_address
        self.handler_cls = handler_cls
        self.config = dict()
        self.served = False
        self.stopped = False
        _FakeServer.instances.append(self)

    def configure(self, **kwargs):
        self.config = kwargs

    def serve_forever(self):
        self.served = True

    def shutdown(self):
        self.stopped = True

# ---------------------------------------------------------------------------


class _InterruptedServer(_FakeServer):
    """A server whose main loop is stopped with CTRL+C."""

    def serve_forever(self):
        self.served = True
        raise KeyboardInterrupt

# ---------------------------------------------------------------------------


class TestWebSiteApplication(unittest.TestCase):

    def setUp(self):
        _FakeServer.instances.clear()

    # -----------------------------------------------------------------------

    def test_init(self):
        WebSiteApplication(_FakeServer, app="Sample", blacklist=["SomeBot"])
        server = _FakeServer.instances[0]
        location, port = server.server_address
        self.assertEqual("localhost", location)
        self.assertEqual(0, port % 101)
        self.assertTrue(8080 <= port <= 9898)
        self.assertIs(HTTPDHandler, server.handler_cls)
        self.assertEqual({"app": "Sample", "blacklist": ["SomeBot"], "entry_file": __file__}, server.config)

    # -----------------------------------------------------------------------

    def test_entry_file_of_a_derived_class_is_the_file_that_creates_it(self):
        DerivedWebSiteApplication(_FakeServer)
        self.assertEqual({"entry_file": __file__}, _FakeServer.instances[0].config)

    # -----------------------------------------------------------------------

    def test_client_url(self):
        app = WebSiteApplication(_FakeServer)
        location, port = _FakeServer.instances[0].server_address
        self.assertEqual("http://localhost:{:d}/".format(port), app.client_url())

    # -----------------------------------------------------------------------

    def test_run(self):
        app = WebSiteApplication(_FakeServer)
        self.assertEqual(0, app.run())
        server = _FakeServer.instances[0]
        self.assertTrue(server.served)
        self.assertFalse(server.stopped)

    # -----------------------------------------------------------------------

    def test_run_interrupted(self):
        app = WebSiteApplication(_InterruptedServer)
        self.assertEqual(0, app.run())
        server = _FakeServer.instances[0]
        self.assertTrue(server.served)
        self.assertTrue(server.stopped)
