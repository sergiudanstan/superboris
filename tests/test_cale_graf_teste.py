"""Testele gărzii care rulează comenzi pe `graf.py` trebuie să țintească runner-ul din repo, nu un worktree șters:
o cale moartă le sare în tăcere (skipif) sau le face să treacă pe un fișier inexistent."""
import importlib.util
from pathlib import Path

import pytest

TESTE = Path(__file__).resolve().parent


def _modul(nume):
    spec = importlib.util.spec_from_file_location(f"_cale_{nume}", TESTE / f"{nume}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("nume,atribut", [("test_garda_scripturi", "GRAF"),
                                           ("test_garda_acceptare3_scripturi", "GRAF_REPO")])
def test_calea_graf_exista(nume, atribut):
    assert Path(getattr(_modul(nume), atribut)).is_file()
