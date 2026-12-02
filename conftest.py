"""Izolarea mediului pentru toată suita (graf/tests și tests).

Agenții porniți de graf.py moștenesc `INVATARE_OPRIT=1` (graf.pregatire_panou). Rulată de un astfel de agent, suita
ar vedea variabila în fiecare test: `promoveaza` și COS refuză, iar garda dispecerului se oprește. Aici variabila se
scoate din mediul fiecărui test; testele care verifică comportamentul sub ea o pun explicit (monkeypatch.setenv).
"""
import pytest


@pytest.fixture(autouse=True)
def _fara_invatare_oprit(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
