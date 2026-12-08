# whakerpy.webapp module

## List of classes

## Class `WebSiteData`

### Description

*Storage class for a web application configuration extracted from a JSON file.*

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

The 'bake_response' method can return a ResponseReceipe for any page—either semi-dynamic
or fully dynamic. Note that '__contains__' only checks semi-dynamic pages, while 'is_page'
identifies any page that can be baked.


### Constructor

#### __init__

```python
def __init__(self, json_filename: str | None=None):
    """Create a WebSiteData instance.

    :param json_filename: (str) Configuration filename.

    """
    self._main_path = ''
    self._default = ''
    self._description = ''
    self._pages = dict()
    self.signed_url = None
    self.blacklist = None
    self.blacklist_path = None
    self.banlist = None
    self.pagesduration = None
    self.staticspath = None
    if json_filename is not None:
        section = self.__get_json_whakerpy_section(json_filename)
        self._main_path = section['pagespath']
        for raw_name, info in section['pages'].items():
            name = raw_name.lower()
            self._pages[name] = info
            if self._default == '':
                self._default = name
        if 'blacklist' in section:
            self.blacklist = section['blacklist']
        if 'blacklistpath' in section:
            self.blacklist_path = section['blacklistpath']
        if 'banlist' in section:
            self.banlist = section['banlist']
        if 'signedurl' in section:
            self.signed_url = section['signedurl']
        if 'pagesduration' in section:
            self.pagesduration = section['pagesduration']
        if 'staticspath' in section:
            self.staticspath = section['staticspath']
    else:
        logging.debug('WebSiteData with NO given JSON config filename.')
```

*Create a WebSiteData instance.*

##### Parameters

- **json_filename**: (*str*) Configuration filename.



### Public functions

#### description

```python
@staticmethod
def description() -> str:
    """To be overridden. Return a short description of the website."""
    return 'No description provided.'
```

*To be overridden. Return a short description of the website.*

#### icon

```python
@staticmethod
def icon() -> str:
    """To be overridden. Return the path of the favicon of the website."""
    return ''
```

*To be overridden. Return the path of the favicon of the website.*

#### name

```python
@staticmethod
def name() -> str:
    """To be overridden. Return a short name of the application."""
    return 'NoName'
```

*To be overridden. Return a short name of the application.*

#### get_default_page

```python
def get_default_page(self) -> str:
    """Return the name of the default page."""
    return self._default
```

*Return the name of the default page.*

#### is_page

```python
def is_page(self, page_name: str) -> bool:
    """To be overridden. Return true if the given page name can be baked.

        :param page_name: The name of the page to check.
        :return: (bool) True if the given page name can be baked.

        """
    if page_name in self._pages:
        return True
    return False
```

*To be overridden. Return true if the given page name can be baked.*

##### Parameters

- **page_name**: The name of the page to check.


##### Returns

- (*bool*) True if the given page name can be baked.

#### filename

```python
def filename(self, page: str) -> str:
    """Return the filename of a given page.

        :param page: (str) Name of an HTML page
        :return: (str)

        """
    if page in self._pages:
        main_name = self._pages[page]['main']
        return os.path.join(self._main_path, main_name)
    return ''
```

*Return the filename of a given page.*

##### Parameters

- **page**: (*str*) Name of an HTML page


##### Returns

- (*str*)

#### title

```python
def title(self, page: str) -> str:
    """Return the title of a given page.

        :param page: (str) Name of an HTML page
        :return: (str)

        """
    if page in self._pages:
        if 'title' in self._pages[page]:
            return self._pages[page]['title']
    return ''
```

*Return the title of a given page.*

##### Parameters

- **page**: (*str*) Name of an HTML page


##### Returns

- (*str*)

#### short_description

```python
def short_description(self, page: str) -> str:
    """Return the short description of a given page.

        :param page: (str) Name of an HTML page
        :return: (str) Filled or empty description (at most 160 characters)

        """
    if page in self._pages:
        if 'description' in self._pages[page]:
            d = self._pages[page]['description'].strip()
            return d[:160]
    return ''
```

*Return the short description of a given page.*

##### Parameters

- **page**: (*str*) Name of an HTML page


##### Returns

- (*str*) Filled or empty description (at most 160 characters)

#### has_header

```python
def has_header(self, page: str) -> bool:
    """Return True if the given page should have the header.

        :param page: (str) Name of an HTML page
        :return: (bool)

        """
    if page in self._pages:
        if 'header' in self._pages[page].keys():
            return self._pages[page]['header']
    return False
```

*Return True if the given page should have the header.*

##### Parameters

- **page**: (*str*) Name of an HTML page


##### Returns

- (*bool*)

#### has_footer

```python
def has_footer(self, page: str) -> bool:
    """Return True if the given page should have the footer.

        :param page: (str) Name of an HTML page
        :return: (bool)

        """
    if page in self._pages:
        if 'footer' in self._pages[page]:
            return self._pages[page]['footer']
    return False
```

*Return True if the given page should have the footer.*

##### Parameters

- **page**: (*str*) Name of an HTML page


##### Returns

- (*bool*)

#### create_pages

```python
def create_pages(self, web_response=WebSiteResponse, default_path: str='') -> dict:
    """Instantiate all pages response from the json.

        :param web_response: (BaseResponseRecipe) the class to used to create the pages,
                            WebSiteResponse class used by default
        :param default_path: (str) Empty by default, the default path for all pages
        :return: (dict) a dictionary with key = page name and value = the response object

        """
    pages = dict()
    tree = HTMLTree('sample')
    for page_name in self._pages:
        page_path = os.path.join(default_path, self.filename(page_name))
        pages[page_name] = web_response(page_path, tree)
    return pages
```

*Instantiate all pages response from the json.*

##### Parameters

- **web_response**: (BaseResponseRecipe) the class to used to create the pages, WebSiteResponse class used by default
- **default_path**: (*str*) Empty by default, the default path for all pages


##### Returns

- (*dict*) a dictionary with key = page name and value = the response object

#### bake_response

```python
def bake_response(self, page_name: str, default: str='') -> BaseResponseRecipe | None:
    """Return the bakery system to create the page dynamically.

        To be overridden by subclasses.

        :param page_name: (str) Name of an HTML page
        :param default: (str) The default path
        :return: (BaseResponseRecipe)

        """
    raise NotImplementedError
```

*Return the bakery system to create the page dynamically.*

To be overridden by subclasses.

##### Parameters

- **page_name**: (*str*) Name of an HTML page
- **default**: (*str*) The default path


##### Returns

- (BaseResponseRecipe)



### Protected functions

#### __get_json_whakerpy_section

```python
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

        """
    with open(filename, 'r', encoding='utf-8', newline='') as f:
        _full_data = json.load(f)
    if 'WhakerPy' not in _full_data:
        raise ValueError(f"{filename!r} is missing the required 'WhakerPy' section.")
    _section = _full_data['WhakerPy']
    if 'pages' not in _section:
        raise ValueError(f"{filename!r} is missing the required 'pages' section in 'WhakerPy' section")
    if 'pagespath' not in _section:
        raise ValueError(f"{filename!r} is missing the required 'pagespath' section in 'WhakerPy' section")
    return _section
```

*Return the configuration section related to WhakerPy.*

Requires a top-level "WhakerPy" key, introduced in WhakerPy 1.2.
Configuration files predating this key are not supported.

##### Parameters

- **filename**: path to JSON configuration file


##### Returns

- dict with keys "pagespath", "pages", …


##### Raises

- *FileNotFoundError*: if the file cannot be opened
- *OSError*: on other I/O errors reading the file
- *json.JSONDecodeError*: if the file is not valid JSON
- *ValueError*: if the "WhakerPy" section, or its required "pages" or "pagespath" key, is missing



### Overloads

#### __format__

```python
def __format__(self, fmt):
    return str(self).__format__(fmt)
```



#### __iter__

```python
def __iter__(self):
    for a in self._pages:
        yield a
```



#### __len__

```python
def __len__(self):
    return len(self._pages)
```



#### __contains__

```python
def __contains__(self, value):
    """Value is a page name."""
    return value in self._pages
```

*Value is a page name.*



## Class `WebSiteResponse`

### Description

*Create an HTML response content.*

Can be used when all pages of a webapp are sharing the same header, nav
and footer. Then, **only one tree** is created for all pages, and its
body->main is changed depending on the requested page.


### Constructor

#### __init__

```python
def __init__(self, name='index.html', tree=None, **kwargs):
    """Create a HTTPD Response instance with a default response.

    Useful when creating dynamically the HTML Tree for a webapp.
    The "main" part of the body is re-created every time bake() is invoked.
    Here, it's loaded from a static file.

    :param name: (str) Filename of the body main content.

    """
    self._name = name
    super(WebSiteResponse, self).__init__(name, tree)
    self._status = HTTPDStatus()
    self._bake()
```

*Create a HTTPD Response instance with a default response.*

Useful when creating dynamically the HTML Tree for a webapp.
The "main" part of the body is re-created every time bake() is invoked.
Here, it's loaded from a static file.

##### Parameters

- **name**: (*str*) Filename of the body main content.



### Public functions

#### page

```python
def page(self) -> str:
    """Override. Return the current HTML page name.

        :return: (str) Name of the file containing the body->main.

        """
    return self._name
```

*Override. Return the current HTML page name.*

##### Returns

- (*str*) Name of the file containing the body->main.



### Private functions

#### _process_events

```python
def _process_events(self, events, **kwargs) -> bool:
    """Process the given events.

        The given event name must match a function of the event's manager.
        Processing an event may change the content of the tree. In that case,
        the `dirty` method must be turned into True: it will invalidate the
        deprecated content (_invalidate) and re-generate a new one (_bake).

        :param events (dict): key=event_name, value=event_value
        :return: (bool)

        """
    self._status.code = 200
    return True
```

*Process the given events.*

The given event name must match a function of the event's manager.
Processing an event may change the content of the tree. In that case,
the `dirty` method must be turned into True: it will invalidate the
deprecated content (_invalidate) and re-generate a new one (_bake).

##### Parameters

- **events (dict)**: key=event_name, value=event_value


##### Returns

- (*bool*)

#### _invalidate

```python
def _invalidate(self) -> None:
    """Remove all children nodes of the body "main".

        Delete the body main content and nothing else.

        """
    node = self._htree.body_main
    node.clear_children()
```

*Remove all children nodes of the body "main".*

Delete the body main content and nothing else.

#### _bake

```python
def _bake(self) -> None:
    """Create the dynamic page content in HTML.

        Load the body->main content from a file and add it to the tree.

        """
    logging.debug(' -> Set {:s} content to the body->main'.format(self._name))
    with open(self._name, 'r', encoding='utf-8', newline='') as fp:
        lines = fp.readlines()
        if self._htree.get_body_main() is not None:
            self._htree.body_main.set_value(''.join(lines))
```

*Create the dynamic page content in HTML.*

Load the body->main content from a file and add it to the tree.



## Class `WebSiteApplication`

### Description

*Create and run a webapp applications.*

Allows to create a server and a response system in order to use HTTPD
like a communication system between a web-browser and a Python API.

The localhost port is randomly assigned.


### Constructor

#### __init__

```python
def __init__(self, server_cls, **kwargs):
    """HTTPD Server initialization.

    Create the application for a Web Front-End based on HTTPD protocol.

    """
    self.__location = 'localhost'
    httpd_port = random.randrange(80, 99)
    self.__port = httpd_port + httpd_port * 100
    server_address = (self.__location, self.__port)
    frame = inspect.currentframe()
    if frame is not None and frame.f_back is not None:
        kwargs['entry_file'] = frame.f_back.f_code.co_filename
    self.__server = server_cls(server_address, HTTPDHandler)
    self.__server.configure(**kwargs)
```

*HTTPD Server initialization.*

Create the application for a Web Front-End based on HTTPD protocol.



### Public functions

#### client_url

```python
def client_url(self) -> str:
    """Return the client URL of this server."""
    return 'http://{:s}:{:d}/'.format(self.__location, self.__port)
```

*Return the client URL of this server.*

#### run

```python
def run(self) -> int:
    """Run the application with a main loop.

        :return: (int) Exit status (0=normal)

        """
    try:
        self.__server.serve_forever()
    except KeyboardInterrupt:
        self.__server.shutdown()
    return 0
```

*Run the application with a main loop.*

##### Returns

- (*int*) Exit status (0=normal)



## Class `WSGIApplication`

### Description

*Create the default application for an UWSGI server.*

WSGI response is created from given "environ" parameters and communicated
with start_response.

This class checks if the request comes from a blacklisted URL ASAP.

Only the GET, HEAD and POST methods are supported: any other method is
answered with a 501.


### Constructor

#### __init__

```python
def __init__(self, default_path: str='', default_filename: str='index.html', web_page_maker=WebSiteResponse, default_web_json: str=None):
    """Initialize the WSGIApplication instance.

    :param default_path: (str) Default root path for static or dynamic pages
    :param default_filename: (str) Default filename to serve if none is provided
    :param web_page_maker: (callable) A callable used to generate dynamic pages
    :param default_web_json: (str) Path to the JSON file for dynamic page definitions

    """
    self.__entry_file = ''
    frame = inspect.currentframe()
    if frame is not None and frame.f_back is not None:
        self.__entry_file = frame.f_back.f_code.co_filename
    self.__default_path = default_path
    self.__default_file = default_filename
    self.__policy = HTTPDPolicy()
    web_json_path = None
    if default_web_json is not None:
        web_json_path = os.path.join(self.__default_path, default_web_json)
    self.__dynamic_pages = (web_page_maker, web_json_path)
    if hasattr(self.__dynamic_pages[0], 'bake_response'):
        self.__web_site_data = self.__dynamic_pages[0](self.__dynamic_pages[1])
    else:
        self.__web_site_data = WebSiteData(self.__dynamic_pages[1])
    self._pages = dict()
    self.__created_pages_time = dict()
    self.__pages_duration = 0
    if default_web_json is not None:
        self.__policy.configure({'blacklist': self.__web_site_data.blacklist, 'blacklistpath': self.__web_site_data.blacklist_path, 'banlist': self.__web_site_data.banlist, 'signedurl': self.__web_site_data.signed_url, 'config_file': web_json_path, 'entry_file': self.__entry_file, 'static_root': self.__default_path, 'staticspath': self.__web_site_data.staticspath})
        if self.__web_site_data.pagesduration is not None:
            self.__pages_duration = self.__web_site_data.pagesduration
    else:
        self.__policy.configure({'entry_file': self.__entry_file, 'static_root': self.__default_path, 'staticspath': ['.']})
```

*Initialize the WSGIApplication instance.*

##### Parameters

- **default_path**: (*str*) Default root path for static or dynamic pages
- **default_filename**: (*str*) Default filename to serve if none is provided
- **web_page_maker**: (callable) A callable used to generate dynamic pages
- **default_web_json**: (*str*) Path to the JSON file for dynamic page definitions



### Public functions

#### add_page

```python
def add_page(self, page_name: str, response: BaseResponseRecipe) -> bool:
    """Add a page to the list of available pages.

        False is returned if the page already exists or the response has a wrong type.

        :param page_name: (str) the name of the page
        :param response: (BaseResponseRecipe) the response object of the page (has to inherited of BaseResponseRecipe)
        :return: (bool) True if we successfully added the page

        """
    if page_name in self._pages.keys():
        return False
    if isinstance(response, BaseResponseRecipe) is False:
        return False
    self._pages[page_name] = response
    return True
```

*Add a page to the list of available pages.*

False is returned if the page already exists or the response has a wrong type.

##### Parameters

- **page_name**: (*str*) the name of the page
- **response**: (BaseResponseRecipe) the response object of the page (has to inherited of BaseResponseRecipe)


##### Returns

- (*bool*) True if we successfully added the page

#### keep_status_and_headers

```python
def keep_status_and_headers(status, headers):
    response_to_get['status'] = status
    response_to_get['headers'] = headers
```





### Protected functions

#### __answer_head

```python
def __answer_head(self, environ, start_response) -> list:
    """Answer a HEAD request.

        The response has the status and the headers of the response to a GET
        request of the same path, and the length of its content, without the
        content itself.

        :param environ: (dict) WSGI environment dictionary with request data
        :param start_response: (callable) Function to start the HTTP response
        :return: (list) An empty response content

        """
    response_to_get = dict()

    def keep_status_and_headers(status, headers):
        response_to_get['status'] = status
        response_to_get['headers'] = headers
    content = self.__answer(environ, keep_status_and_headers)
    headers = response_to_get['headers']
    if 'Content-Length' not in dict(headers):
        length = 0
        for chunk in content:
            length += len(chunk)
        headers.append(('Content-Length', str(length)))
    start_response(response_to_get['status'], headers)
    return [b'']
```

*Answer a HEAD request.*

The response has the status and the headers of the response to a GET
request of the same path, and the length of its content, without the
content itself.

##### Parameters

- **environ**: (*dict*) WSGI environment dictionary with request data
- **start_response**: (callable) Function to start the HTTP response


##### Returns

- (*list*) An empty response content

#### __answer

```python
def __answer(self, environ, start_response) -> list:
    """Answer a request with the status, the headers and the content of its response.

        :param environ: (dict) WSGI environment dictionary with request data
        :param start_response: (callable) Function to start the HTTP response
        :return: (list|iterator) Response content to send back to the client

        """
    if 'HTTP_ACCEPT' in environ:
        environ['Accept'] = environ['HTTP_ACCEPT']
    handler_utils = HTTPDHandlerUtils(environ, quote(environ['PATH_INFO']), self.__default_file)
    requested_path = handler_utils.get_path()
    filepath = self.__site_path(handler_utils.get_path()[1:])
    page_name = handler_utils.get_page_name()
    content = self.__check_policy_compliance(requested_path, filepath, environ, start_response)
    if content is not None:
        return [content]
    use_cache = True
    static_path = None
    if os.path.exists(filepath) is True:
        static_path = filepath
        content, status, mime_type = self.__static_content(handler_utils, static_path)
    elif os.path.isfile(handler_utils.get_path()[1:]) is True:
        refused = self.__refused_file(handler_utils.get_path()[1:], start_response)
        if refused is not None:
            return [refused]
        static_path = handler_utils.get_path()[1:]
        content, status, mime_type = self.__static_content(handler_utils, static_path)
    else:
        content, status, mime_type = self.__serve_dynamic_content(page_name, filepath, environ, handler_utils)
        use_cache = False
    if isinstance(content, types.GeneratorType):
        headers = HTTPDHandlerUtils.build_default_headers(filepath, browser_cache=use_cache, varnish=use_cache, mime_type=mime_type)
        headers.append(('Content-Length', str(os.path.getsize(static_path))))
        start_response(repr(status), headers)
        return content
    headers = HTTPDHandlerUtils.build_default_headers(filepath, content, browser_cache=use_cache, varnish=use_cache, mime_type=mime_type)
    start_response(repr(status), headers)
    return [content]
```

*Answer a request with the status, the headers and the content of its response.*

##### Parameters

- **environ**: (*dict*) WSGI environment dictionary with request data
- **start_response**: (callable) Function to start the HTTP response


##### Returns

- (*list*|iterator) Response content to send back to the client

#### __static_content

```python
def __static_content(self, handler_utils, filepath: str) -> tuple:
    """Return the content of a static file, its status and the MIME type of an error page.

        :param handler_utils: (HTTPDHandlerUtils) Handler utils
        :param filepath: (str) Path of the static file
        :return: (tuple) (content, status, mime_type) -- mime_type is None for the content of the file

        """
    content, status = handler_utils.static_content(filepath)
    if status.code != 200:
        return (content, status, 'text/html')
    return (content, status, None)
```

*Return the content of a static file, its status and the MIME type of an error page.*

##### Parameters

- **handler_utils**: (HTTPDHandlerUtils) Handler utils
- **filepath**: (*str*) Path of the static file


##### Returns

- (*tuple*) (content, status, mime_type) -- mime_type is None for the content of the file

#### __create_dynamic_page

```python
def __create_dynamic_page(self, page_name: str) -> None:
    """Create page dynamically from the json config file.

        :param page_name: (str) Name of the page to bake

        """
    web_data = self.__dynamic_pages[0]
    if hasattr(web_data, 'bake_response'):
        page = self.__web_site_data.bake_response(page_name, default=self.__default_path)
        if page is not None:
            self._pages[page_name] = page
    elif page_name in self.__web_site_data:
        page_path = os.path.join(self.__default_path, self.__web_site_data.filename(page_name))
        self._pages[page_name] = web_data(page_path)
```

*Create page dynamically from the json config file.*

##### Parameters

- **page_name**: (*str*) Name of the page to bake

#### __forget_unused_pages

```python
def __forget_unused_pages(self) -> None:
    """Remove the pages created on demand and not requested lately.

        Such a page was created by the web page maker, which creates it again
        at the next request for its name. The pages declared in the JSON
        configuration file and the pages added by 'add_page()' are never
        removed: the first ones are pages of the web site, and the maker may
        not be able to create the second ones again.

        """
    if self.__pages_duration == 0:
        return
    oldest = time.time() - self.__pages_duration
    for page_name in list(self.__created_pages_time.keys()):
        if self.__created_pages_time[page_name] < oldest:
            del self.__created_pages_time[page_name]
            if page_name in self._pages:
                del self._pages[page_name]
```

*Remove the pages created on demand and not requested lately.*

Such a page was created by the web page maker, which creates it again
at the next request for its name. The pages declared in the JSON
configuration file and the pages added by 'add_page()' are never
removed: the first ones are pages of the web site, and the maker may
not be able to create the second ones again.

#### __serve_dynamic_content

```python
def __serve_dynamic_content(self, page_name: str, filepath: str, environ, handler_utils) -> tuple:
    """Handle requests for dynamic content or return a 404 if not found.

        :param page_name: (str) Name of the page to bake
        :param filepath: (str) Path to the file to bake
        :param environ: (dict) WSGI environment dictionary with request data
        :param handler_utils: (HTTPDHandlerUtils) Handler utils
        :return: (tuple) Return content, status code and the MIME type of an error
                 page -- the MIME type is None for a baked page

        """
    if self.__dynamic_pages[1] is not None and page_name not in self._pages:
        self.__create_dynamic_page(page_name)
        if self.__pages_duration > 0 and page_name in self._pages and (page_name not in self.__web_site_data):
            self.__created_pages_time[page_name] = time.time()
    elif page_name in self.__created_pages_time:
        self.__created_pages_time[page_name] = time.time()
    self.__forget_unused_pages()
    if page_name not in self._pages or filepath != self.__site_path(page_name):
        status = HTTPDStatus(404)
        content = status.to_html(encode=True, msg_error=f'Page not found: {page_name}')
        mime_type = 'text/html'
    else:
        mime_type = None
        try:
            events, accept = handler_utils.process_post(environ['wsgi.input'])
        except ValueError:
            status = HTTPDStatus(400)
            content = status.to_html(encode=True, msg_error="The body of the POST request can't be read.")
            return (content, status, 'text/html')
        is_get = environ.get('REQUEST_METHOD', 'GET').upper() in ('GET', 'HEAD')
        if is_get is True:
            events = HTTPDHandlerUtils.parse_query_string(environ.get('QUERY_STRING', ''))
        has_to_return_data = HTTPDHandlerUtils.has_to_return_data(accept)
        content, status = HTTPDHandlerUtils.bakery(self._pages, page_name, environ, events, has_to_return_data)
        if is_get is True and status.code == 205:
            logging.warning('Ignored unknown GET events {} for page {}'.format(events, page_name))
            status = HTTPDStatus(200)
        if has_to_return_data is False:
            content = self.__policy.finalize_html(content)
    return (content, status, mime_type)
```

*Handle requests for dynamic content or return a 404 if not found.*

##### Parameters

- **page_name**: (*str*) Name of the page to bake
- **filepath**: (*str*) Path to the file to bake
- **environ**: (*dict*) WSGI environment dictionary with request data
- **handler_utils**: (HTTPDHandlerUtils) Handler utils


##### Returns

- (*tuple*) Return content, status code and the MIME type of an error page -- the MIME type is None for a baked page

#### __site_path

```python
def __site_path(self, name: str) -> str:
    """Return the path of a file of the web site.

        The default path is the root of the web site: an empty default path
        is the current folder, not the root of the disk.

        :param name: (str) Path of the file, relative to the root of the web site
        :return: (str) Path of the file in the default path

        """
    filepath = os.path.join(self.__default_path, name)
    return filepath.replace('//', '/')
```

*Return the path of a file of the web site.*

The default path is the root of the web site: an empty default path
is the current folder, not the root of the disk.

##### Parameters

- **name**: (*str*) Path of the file, relative to the root of the web site


##### Returns

- (*str*) Path of the file in the default path

#### __check_policy_compliance

```python
def __check_policy_compliance(self, requested_path: str, filepath: str, environ: dict, start_response):
    query = environ.get('QUERY_STRING', '')
    address = environ.get('REMOTE_ADDR', '')
    allowed, content, status, mime = self.__policy.check(requested_path, query, environ, address)
    if allowed is False:
        headers = list()
        if mime is not None:
            headers.append(('Content-Type', mime))
        start_response(repr(status), headers)
        return content
    return self.__refused_file(filepath, start_response)
```



#### __refused_file

```python
def __refused_file(self, filepath: str, start_response):
    """Return the response of a refused file, or None if it can be served.

        :param filepath: (str) Path of the file to be served
        :param start_response: (callable) Function to start the HTTP response
        :return: (bytes|None) Response content if the file is refused

        """
    allowed, content, status, mime = self.__policy.check_file(filepath)
    if allowed is False:
        headers = list()
        if mime is not None:
            headers.append(('Content-Type', mime))
        start_response(repr(status), headers)
        return content
    return None
```

*Return the response of a refused file, or None if it can be served.*

##### Parameters

- **filepath**: (*str*) Path of the file to be served
- **start_response**: (callable) Function to start the HTTP response


##### Returns

- (*bytes*|None) Response content if the file is refused



### Overloads

#### __call__

```python
def __call__(self, environ, start_response):
    """Handle WSGI requests.

        Process the incoming "environ" dictionary and respond using the given
        start_response callable.

        :param environ: (dict) WSGI environment dictionary with request data
        :param start_response: (callable) Function to start the HTTP response
        :return: (bytes|iterable) Response content to send back to the client

        """
    method = environ.get('REQUEST_METHOD', 'GET')
    if method not in ('GET', 'HEAD', 'POST'):
        status = HTTPDStatus(501)
        content = status.to_html(encode=True, msg_error='The method of the request is not supported.')
        start_response(repr(status), [('Content-Type', 'text/html')])
        return [content]
    if method == 'HEAD':
        return self.__answer_head(environ, start_response)
    return self.__answer(environ, start_response)
```

*Handle WSGI requests.*

Process the incoming "environ" dictionary and respond using the given
start_response callable.

##### Parameters

- **environ**: (*dict*) WSGI environment dictionary with request data
- **start_response**: (callable) Function to start the HTTP response


##### Returns

- (*bytes*|iterable) Response content to send back to the client

#### __contains__

```python
def __contains__(self, page_name: str) -> bool:
    """Check if a page name exists in the application.

        :param page_name: (str) Name of the page to check
        :return: (bool) True if the page exists, False otherwise

        """
    return page_name in self._pages
```

*Check if a page name exists in the application.*

##### Parameters

- **page_name**: (*str*) Name of the page to check


##### Returns

- (*bool*) True if the page exists, False otherwise





~ Created using [Clamming](https://github.com/brigitte-bigi/ClammingPy) version 3.3 ~
