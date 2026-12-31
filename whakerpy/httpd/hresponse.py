"""
:filename: whakerpy.httpd.hresponse.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Base class to create an HTML response.

.. _This file was initially part of SPPAS: https://sppas.org/
.. _This file is now part of WhakerPy: https://whakerpy.sourceforge.io
..
    -------------------------------------------------------------------------

    Copyright (C) 2023-2024 Brigitte Bigi, CNRS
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
import copy
import os
import json
import threading
import weakref

from whakerpy.htmlmaker import HTMLComment
from whakerpy.htmlmaker import HTMLNode
from whakerpy.htmlmaker import HTMLTree

from .hstatus import HTTPDStatus

# ---------------------------------------------------------------------------


class BaseResponseRecipe:
    """Base class to create an HTML response content.

    A server can answer several requests at the same time with the same recipe:

    - the events of the requests are processed at the same time: none of them
      waits for another one, even if an event is long to be processed;
    - each request has its own status and its own data;
    - the tree is changed then serialized by one request at a time, thanks to
      a lock. The recipes created with the same tree share the same lock.

    """
    _name = ""

    # The lock of each tree. A tree is forgotten when no recipe uses it.
    __locks = weakref.WeakKeyDictionary()
    # Two recipes can be created at the same time.
    __locks_access = threading.Lock()
    # The status and the data of each request being answered.
    # key=(thread identifier, recipe identifier), value=dict
    __requests = dict()

    def __init__(self, name="Undefined", tree=None, **kwargs):
        """Create a new ResponseRecipe instance with a default response.

        :param name: (str) Filename of the body main content or name of the page.
        :param tree: (HTMLTree|None)

        Optional arguments:
            - title: (str) The title of the page
            - description: (str) The description of the page (160 characters max)

        """
        # Define members with default values
        self._name = name
        if name is not None:
            self._page_name = os.path.basename(name)
        else:
            self._name = "undefined"
            self._page_name = ""

        self._status = HTTPDStatus()
        # Data to communicate with client (javascript side)
        self._data = dict()

        # Optional members
        self._title = ""
        self._description = ""
        if "title" in kwargs:
            self._title = kwargs["title"]
        if "description" in kwargs:
            self._description = kwargs["description"]

        # Define workers: the HTML bakery
        if tree is not None and isinstance(tree, HTMLTree):
            self._htree = tree
        else:
            self._htree = HTMLTree(self._name.replace(" ", "_"))

        # The lock is the one of the given tree, even if the tree is replaced.
        self.__lock = BaseResponseRecipe.__get_tree_lock(self._htree)

        # Fill-in the tree with nodes. Another recipe can be using this tree.
        with self.__lock:
            self.create()

    # ---------------------------------------------------------------------------
    # PUBLIC STATIC METHODS
    # ---------------------------------------------------------------------------

    @classmethod
    def page(cls):
        """Return the current HTML body->main filename or an empty string."""
        return cls._name

    # -----------------------------------------------------------------------
    # Getters
    # -----------------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._name

    @property
    def status(self) -> HTTPDStatus:
        return self._status

    # -----------------------------------------------------------------------

    def get_lock(self) -> threading.RLock:
        """Return the lock to be held while the tree is changed or serialized.

        It is held by bake() when it creates the content of the page. It is
        not held when the events are processed.

        :return: (threading.RLock) The lock shared by the recipes of the same tree

        """
        return self.__lock

    # -----------------------------------------------------------------------

    def begin_request(self) -> None:
        """Give its own status and its own data to the request to be answered.

        They are the ones of the recipe at this time. The request is the one
        of the current thread, until end_request() is called.

        """
        request = self.__copy_answer()
        request["before"] = self.__copy_answer()
        self.__requests[self.__request_key()] = request

    # -----------------------------------------------------------------------

    def end_request(self) -> None:
        """Give back to the recipe the status and the data of the request.

        If the request did not change them, the ones of the recipe are kept:
        another request can have changed them.

        """
        request = self.__requests.pop(self.__request_key())
        before = request["before"]
        if request["status"] != before["status"]:
            self.__status = request["status"]
        if request["data"] != before["data"]:
            self.__data = request["data"]

    # -----------------------------------------------------------------------

    def get_data(self) -> str | bytes:
        """Gets the current data to send to the client following this request.

        :return: (str) The data in the string format or json depending on the type.

        """
        if isinstance(self._data, dict):
            return json.dumps(self._data)

        elif isinstance(self._data, bytes) or isinstance(self._data, bytearray) or isinstance(self._data, str):
            return self._data

        else:
            raise ValueError(f"Unexpected data type to response to the client : {type(self._data)}")

    # -----------------------------------------------------------------------

    def is_json_data(self) -> bool:
        """Return True if the current data are sent in the JSON format.

        The data are sent in JSON if they are a dictionary. The format of a
        string or of bytes is unknown.

        :return: (bool)

        """
        return isinstance(self._data, dict)

    # -----------------------------------------------------------------------

    def reset_data(self) -> None:
        """Clear json data of the response.
        This function has to be called after each response send to the client to avoid overflow problems.

        """
        self._data = dict()

    # -----------------------------------------------------------------------

    def get_pagename(self) -> str:
        """Return the name of the HTML page as seen in the URL."""
        return self._page_name

    # -----------------------------------------------------------------------

    def set_pagename(self, page_name: str):
        """Set the name of this page as seen in the url.

        :param page_name: (str) Name of the HTML page.

        """
        if type(page_name) is not str:
            raise TypeError("Page name must be a string.")
        self._page_name = page_name

    # -----------------------------------------------------------------------
    # Convenient methods to add HTML nodes in the body part of the tree
    # -----------------------------------------------------------------------

    def comment(self, content: str) -> HTMLComment:
        """Add a comment to the body->main.

        :param content: (str) The comment content
        :return: (HTMLComment) the created node

        """
        return self._htree.comment(content)

    # -----------------------------------------------------------------------

    def element(self, tag: str = "div", ident=None, class_name=None) -> HTMLNode:
        """Add an element node to the body->main.

        :param tag: (str) HTML element name
        :param ident: (str) Identifier of the element
        :param class_name: (str) Value of the class attribute
        :return: (HTMLNode) The created node

        """
        return self._htree.element(tag, ident, class_name)

    # -----------------------------------------------------------------------
    # Workers
    # -----------------------------------------------------------------------

    def create(self) -> None:
        """Create the fixed page content in HTML. Intended to be overridden.

        This method is intended to be used to create the parts of the tree
        that won't be invalidated when baking.

        """
        pass

    # -----------------------------------------------------------------------

    def bake(self, events: dict, headers: dict = None) -> str:
        """Return the HTML response after processing the events.

        Processing the events may change the response status. This method is
        invoked by the HTTPD server to construct the response. Given events
        are the information the handler received (commonly with POST).

        :param events: (dict) The requested events to be processed
        :param headers: (dict) The headers of the http request received

        """
        # Process the given events with the application
        dirty = self._process_events(events, headers=headers)

        with self.__lock:
            # Re-create the page content only if something changed during
            # processing the events.
            if dirty is True:
                self._invalidate()
                self._bake()

            # Turn the page content into an HTML string.
            return self._htree.serialize()

    # -----------------------------------------------------------------------
    # Private: methods to be overridden by children to customize the recipe.
    # -----------------------------------------------------------------------

    def _process_events(self, events: dict, **kwargs) -> bool:
        """Process the given events.

        The given event name must match a function of the event's manager.
        Processing an event may change the content of the tree. In that case,
        the `dirty` method must be turned into True: it will invalidate the
        deprecated content (_invalidate) and re-generate a new one (_bake).

        The events hold what the client sent, unchanged. A value has to be
        escaped with html.escape() before it is written into the tree.

        :param events (dict): key=event_name, value=event_value
        :return: (bool)

        """
        self._status.code = 200
        return False

    # -----------------------------------------------------------------------

    def _invalidate(self):
        """Remove children nodes of the tree. Intended to be overridden.

        Remove the dynamic content of the tree, which will be re-introduced
        when baking.

        If the tree has no dynamic content, this method is un-used.

        """
        pass

    # -----------------------------------------------------------------------

    def _bake(self) -> None:
        """Fill in the HTML page generator. Intended to be overridden.

        If the tree has no dynamic content, this method is un-used.

        This method is baking the "dynamic" content of the page, i.e. it
        should not change the content created by the method create().

        """
        pass

    # -----------------------------------------------------------------------

    @classmethod
    def __get_tree_lock(cls, tree: HTMLTree) -> threading.RLock:
        """Return the lock of the given tree. It is created at the first call.

        :param tree: (HTMLTree) The tree of a recipe
        :return: (threading.RLock) The lock of this tree

        """
        with cls.__locks_access:
            if tree not in cls.__locks:
                cls.__locks[tree] = threading.RLock()
            return cls.__locks[tree]

    # -----------------------------------------------------------------------
    # The status and the data: the ones of the request which is answered by
    # the current thread, or the ones of the recipe if there is no request.
    # -----------------------------------------------------------------------

    def __request_key(self) -> tuple:
        """Return the key of the request answered by the current thread."""
        return threading.get_ident(), id(self)

    # -----------------------------------------------------------------------

    def __copy_answer(self) -> dict:
        """Return a copy of the status and of the data of the recipe."""
        data = self.__data
        if isinstance(data, (dict, bytearray)) is True:
            data = copy.copy(data)
        return {"status": copy.copy(self.__status), "data": data}

    # -----------------------------------------------------------------------

    def __get_status(self):
        """Return the status of the current request, or of the recipe."""
        request = self.__requests.get(self.__request_key(), None)
        if request is None:
            return self.__status
        return request["status"]

    # -----------------------------------------------------------------------

    def __set_status(self, status) -> None:
        """Set the status of the recipe, and of the current request if any.

        :param status: (HTTPDStatus|int) The status of the response

        """
        self.__status = status
        request = self.__requests.get(self.__request_key(), None)
        if request is not None:
            request["status"] = status

    # -----------------------------------------------------------------------

    def __get_data(self):
        """Return the data of the current request, or of the recipe."""
        request = self.__requests.get(self.__request_key(), None)
        if request is None:
            return self.__data
        return request["data"]

    # -----------------------------------------------------------------------

    def __set_data(self, data) -> None:
        """Set the data of the recipe, and of the current request if any.

        The data of the recipe are changed too, so that a long event can give
        its progress to the next requests.

        :param data: (dict|str|bytes|bytearray) The data to communicate with the client

        """
        self.__data = data
        request = self.__requests.get(self.__request_key(), None)
        if request is not None:
            request["data"] = data

    # -----------------------------------------------------------------------

    _status = property(__get_status, __set_status)
    _data = property(__get_data, __set_data)
