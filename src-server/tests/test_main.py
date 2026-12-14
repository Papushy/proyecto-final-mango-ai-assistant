from pathlib import Path

from fastapi import FastAPI

import main
from app.application import app as composed_app


def test_main_reexports_app():
    source = Path(main.__file__).read_text(encoding="utf-8")
    code_lines = [
        line
        for line in source.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    assert code_lines == ["from app.application import app"]
    assert main.app is composed_app
    assert isinstance(main.app, FastAPI)
