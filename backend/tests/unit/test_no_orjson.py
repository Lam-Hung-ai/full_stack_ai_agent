"""orjson stays out: every release has unfixed memory bugs (stubs/no-orjson)."""

from importlib.metadata import PackageNotFoundError, version

import pytest


def test_the_real_orjson_is_not_installed():
    with pytest.raises(PackageNotFoundError):
        version("orjson")


def test_code_that_needs_orjson_is_told_why_it_is_missing():
    import orjson

    with pytest.raises(AttributeError, match="stubs/no-orjson"):
        orjson.dumps({})
