import pytest
from streamlit.testing.v1 import AppTest
from vues.pages import PAGES


@pytest.mark.parametrize("nom", [f.__name__ for f, _ in PAGES])
def test_page(nom):
    at = AppTest.from_string(f"from vues.pages import {nom}\n{nom}()", default_timeout=60).run()
    assert not at.exception, at.exception
