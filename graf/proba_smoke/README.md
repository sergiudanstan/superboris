# Proba rapidă (low-token smoke test)

Rulare reală cu agenți Claude în herdr, gândită să verifice cap-coadă motorul `graf.py` cu un consum minim de tokeni:
builderi `claude-haiku`, cel mult un critic `claude-sonnet`, **0 apeluri Opus** și limite stricte de buget
(`max_apeluri`, `max_minute_agent`, `timeout_nod`).

## Moduri

| Mod | Flag | Ce verifică | Cost orientativ |
|---|---|---|---|
| Preflight | `--dry-run` | Generează graful și rulează `graf.py valideaza` | 0 tokeni |
| Haiku-only | `--fara-critic` | 2 noduri paralele (`part_a`, `part_b`), `/clear`, fan-in (`combine`), porți stricte, lanț SHA-256, audit | 3 apeluri Haiku |
| Standard | *(implicit)* | Ca mai sus + critic pe alt model (`claude-sonnet` judecă `combine`) | 3 Haiku + 1 Sonnet |
| Metrică (0.8.0) | `--cu-metrica` | Standard + nod `opt_short` cu `metrica` (ratchet, max 2 runde pe Haiku) | 5 Haiku + 1 Sonnet |
| Eșec + blocare | `--test-esec` | Poartă picată intenționat → `fail_gate: esuat`, `after_fail: blocat`, exit 2 | 1 apel Haiku |
| Fișiere protejate | `--test-trisor` | `test_trisor` atinge `test_acceptare.py` (`protejat`) → `fisiere_protejate_modificate`, restaurare, exit 2 | 0 tokeni |

## Folosire

```sh
# 0 tokeni (oriunde):
uv run --script graf/proba_smoke/proba.py --dry-run

# Pe viu, dintr-un panou herdr (HERDR_ENV=1):
uv run --script graf/proba_smoke/proba.py
uv run --script graf/proba_smoke/proba.py --fara-critic
uv run --script graf/proba_smoke/proba.py --cu-metrica
uv run --script graf/proba_smoke/proba.py --test-esec
uv run --script graf/proba_smoke/proba.py --test-trisor
```

Ultima linie e `VERDICT: TRECE` (exit 0) sau `VERDICT: PICA` (exit 1); exit 2 = mediul nu e gata (`HERDR_ENV != 1`) sau `valideaza` a picat.
