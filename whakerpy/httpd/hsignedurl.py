# -*- coding: UTF-8 -*-
"""
:filename: whakerpy.httpd.hsignedurl.py
:author: Brigitte Bigi
:contact: contact@sppas.org
:summary: Sign and verify ephemeral URLs (stateless, no cookie, no storage).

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

import hashlib
import hmac
import time
import os
from urllib.parse import parse_qs

from .config_file import ConfigFile
from .request import RequestPath

# ---------------------------------------------------------------------------


class SignedURL:
    """Sign and verify ephemeral URLs.

    A signed URL is:
        <path>?<ts_key>=<unix_ts>&<sig_key>=<signature>

    The signature is HMAC-SHA256 on:
        path + "\\n" + unix_ts

    No cookie. No server-side storage. Python standard library only.

    The paths to protect and the two lifetimes are the ones of the
    configuration: they are known here, and nowhere else.

    :example:
    >>> signer = SignedURL()
    >>> signer.configure({"signedurl": {"secret": "YOUR_PRIVATE_SECRET", "ttl": 120, "protect": [],
    ...                                 "querykeys": {"ts": "ts", "sig": "sig"}}})
    >>> url = signer.sign('/text_12345.html')
    >>> ok = signer.verify('/text_12345.html', query_string)

    """

    def __init__(self):
        """Create the SignedURL helper.

        """
        self.__secret = None
        self.__ts_key = ""
        self.__sig_key = ""
        self.__ttl = None
        self.__page_ttl = None
        self.__protect = list()

    # -----------------------------------------------------------------------

    def configure(self, config: dict, json_key: str = "signedurl") -> dict:
        """Configure the signed URLs.

        Two lifetimes are given, for one signature: "ttl" is how long a signed
        URL opens a page, and "pagettl" is how long that page, once it is open,
        is answered. The second one is optional: it is "ttl" if it is missing.

        :param config: (dict) Configuration dictionary.
        :param json_key: (str) Key of the signed URLs list in dict.
        :raises: TypeError: invalid argument type.
        :raises: ValueError: dict content is invalid, or json_key is not a str.
        :return: (dict) Loaded settings: {"ttl": int, "pagettl": int, "protect": list}.

        """
        # "signedurl" section must be a dict: it contains secret/ttl/pagettl/protect/querykeys.
        _cfg = config.get(json_key, None)

        # If missing: SignedURL disabled => reset and return empty config.
        if _cfg is None:
            self.__secret = None
            self.__ts_key = ""
            self.__sig_key = ""
            self.__ttl = None
            self.__page_ttl = None
            self.__protect = list()
            return {"ttl": None, "pagettl": None, "protect": []}

        if isinstance(_cfg, dict) is False:
            raise TypeError(f"JSON key '{json_key}' must be a dict.")

        # Extract data
        # ------------
        # Required values.
        _secret = _cfg.get("secret", "")
        self.check_non_empty_string(_secret)
        _ttl_seconds = _cfg.get("ttl")
        self.check_ttl_seconds(_ttl_seconds)
        # Optional value: a page which is open lives as long as its URL.
        _page_ttl_seconds = _cfg.get("pagettl", _ttl_seconds)
        self.check_ttl_seconds(_page_ttl_seconds)
        if _page_ttl_seconds < _ttl_seconds:
            raise ValueError("signedurl.pagettl must not be less than signedurl.ttl.")
        _protect = _cfg.get("protect")
        if isinstance(_protect, (list, tuple)) is False:
            raise ValueError("signedurl.protect must be a list.")

        # Required: the query parameter names for ts/sig must be given.
        _query_keys = _cfg.get("querykeys", {})
        if isinstance(_query_keys, dict) is False:
            raise ValueError("signedurl.querykeys must be a dict.")
        ts_key = _query_keys.get("ts", "")
        self.check_non_empty_string(ts_key)
        sig_key = _query_keys.get("sig", "")
        self.check_non_empty_string(sig_key)

        # Apply config to this instance (stateless: only updates local fields).
        self.__secret = _secret.encode("utf-8")
        self.__ts_key = ts_key
        self.__sig_key = sig_key
        self.__ttl = _ttl_seconds
        self.__page_ttl = _page_ttl_seconds
        self.__protect = list(_protect)

        # Return non-secret settings for the caller (guard/application).
        return {"ttl": _ttl_seconds, "pagettl": _page_ttl_seconds, "protect": _protect}

    # -----------------------------------------------------------------------

    def load(self, filepath: str, json_key: str = "signedurl") -> dict:
        """Load signed URL configuration entries from a file.

        Entries are loaded from the given json_key. Expected JSON structure:
            {
                "WhakerPy": {
                    "signedurl": {
                        "secret": "...",
                        "ttl": 3600,
                        "pagettl": 86400,
                        "protect": [...],
                        "querykeys": {"ts": "ts", "sig": "sig"}
                    }
                }
            }

        :param filepath: (str) Path of the file.
        :param json_key: (str) Key of the signed URLs dict in JSON files.
        :raises: TypeError: invalid argument type.
        :raises: IOError: file does not exist.
        :raises: ValueError: JSON content is invalid, or json_key is not a str.
        :raises: KeyError: the JSON file has no 'WhakerPy' section.
        :return: (dict) Loaded settings: {"ttl": int, "pagettl": int, "protect": list}.

        """
        self.check_non_empty_string(filepath)
        self.check_non_empty_string(json_key)
        if os.path.exists(filepath) is False:
            raise IOError(f"SignedURL configuration file {filepath} does not exist.")

        return self.configure(ConfigFile(filepath).get_section(), json_key)

    # -----------------------------------------------------------------------

    def is_enabled(self) -> bool:
        """Return True if there are paths to be protected by a signed URL."""
        return len(self.__protect) > 0

    # -----------------------------------------------------------------------

    def get_query_keys(self) -> tuple[str, str]:
        """Return the names of the two parameters of a signed URL.

        :return: (tuple[str, str]) Names of the timestamp and of the signature,
                 empty strings if this instance is not configured

        """
        return self.__ts_key, self.__sig_key

    # -----------------------------------------------------------------------

    def match_protect(self, path: str) -> bool:
        """Return True if the given path must be protected by a signed URL.

        Protection rules are defined in the configuration as a list of dict:
            {"prefix": "...", "suffix": "..."}

        :param path: (str) URL path (with or without leading slash).
        :raises: TypeError: invalid argument type.
        :return: (bool) False if this instance is not configured

        """
        if type(path) is not str:
            raise TypeError("SignedURL path must be a string.")

        normalized_path = self.__normalize_path(path)

        for rule in self.__protect:
            if isinstance(rule, dict) is False:
                continue

            prefix = rule.get("prefix", "")
            suffix = rule.get("suffix", "")

            if type(prefix) is not str or type(suffix) is not str:
                continue

            if normalized_path.startswith(prefix) and normalized_path.endswith(suffix):
                return True

        return False

    # -----------------------------------------------------------------------

    def sign(self, path: str) -> str:
        """Return a signed URL for the given path. The timestamp is "now".

        :param path: (str) URL path (example: 'text_123.html').
        :raises: TypeError: invalid argument type.
        :raises: ValueError: invalid argument value.
        :return: (str) Signed URL (path + query).

        """
        if self.__secret is None:
            raise ValueError("SignedURL is not configured (secret is missing).")

        self.check_non_empty_string(path)

        normalized_path = self.__normalize_path(path)
        now_ts = int(time.time())
        signature = self.__hmac_signature(normalized_path, now_ts)

        # The lifetime is not embedded: it is checked by the verification.
        return "{:s}?{:s}={:d}&{:s}={:s}".format(
            normalized_path, self.__ts_key, now_ts, self.__sig_key, signature
        )

    # -----------------------------------------------------------------------

    def verify(self, path: str, query_string: str) -> bool:
        """Verify the signature of a request which opens a page.

        The signature is accepted during the "ttl" of the configuration.

        :param path: (str) URL path without query (example: '/text_123.html').
        :param query_string: (str) Raw query string (example: 'ts=...&sig=...').
        :raises: TypeError: invalid argument type.
        :raises: ValueError: this instance is not configured.
        :return: (bool) True if valid, False otherwise.

        """
        return self.__verify(path, query_string, self.__ttl)

    # -----------------------------------------------------------------------

    def verify_open_page(self, path: str, query_string: str) -> bool:
        """Verify the signature of a request sent by a page which is already open.

        The signature is accepted during the "pagettl" of the configuration.

        :param path: (str) URL path without query (example: '/text_123.html').
        :param query_string: (str) Raw query string (example: 'ts=...&sig=...').
        :raises: TypeError: invalid argument type.
        :raises: ValueError: this instance is not configured.
        :return: (bool) True if valid, False otherwise.

        """
        return self.__verify(path, query_string, self.__page_ttl)

    # -----------------------------------------------------------------------
    # Private
    # -----------------------------------------------------------------------

    def __verify(self, path: str, query_string: str, ttl_seconds: int) -> bool:
        """Verify that (path, query_string) contains a valid signature.

        :param path: (str) URL path without query.
        :param query_string: (str) Raw query string.
        :param ttl_seconds: (int) Accepted lifetime in seconds.
        :return: (bool) True if valid, False otherwise.

        """
        if self.__secret is None:
            raise ValueError("SignedURL is not configured (secret is missing).")

        if type(path) is not str:
            raise TypeError("SignedURL path must be a string.")
        if type(query_string) is not str:
            raise TypeError("SignedURL query_string must be a string.")

        normalized_path = self.__normalize_path(path)

        ts_value, sig_value = self.__extract_ts_sig(query_string)
        if ts_value is None or sig_value is None:
            return False

        now_ts = int(time.time())
        if ts_value > now_ts:
            return False
        if (now_ts - ts_value) > ttl_seconds:
            return False

        expected_sig = self.__hmac_signature(normalized_path, ts_value)
        return hmac.compare_digest(expected_sig, sig_value)

    # -----------------------------------------------------------------------

    def __normalize_path(self, path: str) -> str:
        """Return the canonical form of the given URL path.

        The query string is removed, then the path is normalized by
        RequestPath. A protected path is therefore recognized
        however it was written, and a signature is always computed on one
        single form.

        :param path: (str) URL path, as the request wrote it.
        :return: (str) Canonical path, with a leading slash.

        """
        p = path
        if "?" in p:
            p = p.split("?", 1)[0]

        return RequestPath(p).get_canonical()

    # -----------------------------------------------------------------------

    def __hmac_signature(self, path: str, unix_ts: int) -> str:
        payload = "{:s}\n{:d}".format(path, unix_ts).encode("utf-8")
        digest = hmac.new(self.__secret, payload, hashlib.sha256).hexdigest()
        return digest

    # -----------------------------------------------------------------------

    def __extract_ts_sig(self, query_string: str) -> tuple[int | None, str | None]:
        if len(query_string) == 0:
            return None, None

        qs = parse_qs(query_string, keep_blank_values=True)

        if self.__ts_key not in qs:
            return None, None
        if self.__sig_key not in qs:
            return None, None

        ts_list = qs.get(self.__ts_key, [])
        sig_list = qs.get(self.__sig_key, [])

        if len(ts_list) != 1 or len(sig_list) != 1:
            return None, None

        ts_raw = ts_list[0]
        sig_raw = sig_list[0]

        try:
            ts_value = int(ts_raw)
        except ValueError:
            return None, None

        if type(sig_raw) is not str:
            return None, None
        if len(sig_raw) == 0:
            return None, None

        return ts_value, sig_raw

    # -----------------------------------------------------------------------

    @staticmethod
    def check_ttl_seconds(value: int):
        if type(value) is not int:
            raise TypeError("SignedURL ttl_seconds must be an int.")
        if value <= 0:
            raise ValueError("SignedURL ttl_seconds must be > 0.")

    # -----------------------------------------------------------------------

    @staticmethod
    def check_non_empty_string(value: str):
        if type(value) is not str:
            raise TypeError(f"Given '{value}' must be a string.")
        if len(value) == 0:
            raise ValueError(f"Given '{value}' must be non-empty.")

