from importlib import import_module

import pytest


@pytest.mark.parametrize("package", ["ingest", "facts", "engine", "mcp_server", "evals"])
def test_package_imports(package):
    assert import_module(package).__name__ == package
