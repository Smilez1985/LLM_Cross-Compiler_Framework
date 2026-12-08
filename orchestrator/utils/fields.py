#!/usr/bin/env python3
"""
One field of data the framework reads from a file or an answer it does not control (a build record, a table a person
may have edited, a provider's JSON), with the type the reader needs: a field that is missing or has another type reads
as empty, never as a crash further on.

    list_field(record, "artifacts")  -> the list, or []
    dict_field(record, "summary")    -> the dict, or {}

The field is read once (a `get` twice would read a value that may have changed in between) and the result has the
type the type checker can follow.

No imports from the framework: every layer may use it.
"""

from typing import Any, Dict, List, Mapping


def list_field(data: Mapping[Any, Any], key: Any) -> List[Any]:
    """data[key] when it is a list, else a new empty list."""
    value = data.get(key)
    return value if isinstance(value, list) else []


def dict_field(data: Mapping[Any, Any], key: Any) -> Dict[Any, Any]:
    """data[key] when it is a dict, else a new empty dict."""
    value = data.get(key)
    return value if isinstance(value, dict) else {}
