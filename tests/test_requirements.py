"""The packages ``requirements.txt`` installs can be imported for real.

Every other test replaces ``scholarly`` with a stub (see ``conftest.py``), so
none of them notices when the installed package can no longer be imported.
That happened when ``bibtexparser`` 2 was released: ``scholarly`` asks for
``bibtexparser`` without a version, pip installs the newest, and ``scholarly``
then fails on ``bibtexparser.bibdatabase``, which only the 1.x line has.
"""

import subprocess
import sys
from importlib import metadata

import pytest


def test_the_installed_scholarly_package_imports():
    """Import the real ``scholarly`` in a fresh interpreter, as ``main.py`` does."""

    # Without the package there is nothing to check (a machine that only runs
    # the stubbed tests); the stub in ``sys.modules`` says nothing about that,
    # so the installed distributions are asked instead.
    try:
        metadata.version("scholarly")
    except metadata.PackageNotFoundError:
        pytest.skip("scholarly is not installed here")
    # A new interpreter has no stub: this is the import the bot makes at start.
    result = subprocess.run(
        [sys.executable, "-c", "from scholarly import scholarly"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr[-500:]
