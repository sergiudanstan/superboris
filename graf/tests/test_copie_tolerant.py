"""Copia pentru mutanți tolerează fișierele șterse de un nod paralel (rularea path planning, 02.12.2026)."""
import shutil

import pytest

import verificare


def _sterge_in_timpul_copiei(victima):
    def ignora(d, nume):
        if d == str(victima.parent) and victima.exists():
            victima.unlink()   # alt nod șterge fișierul după ce copytree a listat directorul
        return []
    return ignora


def test_fisierul_disparut_in_timpul_copiei_nu_strica_copia(tmp_path):
    src = tmp_path / "src"
    (src / "copii").mkdir(parents=True)
    (src / "a.py").write_text("x = 1\n")
    victima = src / "copii" / "m18.py"
    victima.write_text("temporar\n")
    with pytest.raises(shutil.Error):   # comportamentul vechi: copytree pică
        shutil.copytree(src, tmp_path / "vechi", ignore=_sterge_in_timpul_copiei(victima), symlinks=True)
    victima.write_text("temporar\n")
    verificare.copiaza_tolerant(src, tmp_path / "nou", _sterge_in_timpul_copiei(victima))
    assert (tmp_path / "nou" / "a.py").read_text() == "x = 1\n"


def test_eroarea_pe_un_fisier_care_exista_se_propaga(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text("x = 1\n")
    apeluri = []

    def copytree_rau(s, d, **kw):
        apeluri.append(d)
        raise shutil.Error([(str(src / "a.py"), str(d / "a.py"), "Permission denied")])
    monkeypatch.setattr(verificare.shutil, "copytree", copytree_rau)
    with pytest.raises(shutil.Error):
        verificare.copiaza_tolerant(src, tmp_path / "d", lambda d, n: [])
    assert len(apeluri) == 3   # reîncercată de la zero, apoi propagată
