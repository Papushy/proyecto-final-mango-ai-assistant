"""Comprueba que git ignora la base de datos."""

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def test_git_ignora_la_base_de_datos():
    if shutil.which("git") is None:
        pytest.skip("git no está disponible")
    resultado = subprocess.run(
        ["git", "check-ignore", "-q", "server/data/mango.db"],
        cwd=RAIZ,
        capture_output=True,
    )
    assert resultado.returncode == 0
