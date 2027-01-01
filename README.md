# Dart Krasnal

Aplikacja do darta (mecze X01, treningi, statystyki, ranking ELO) działająca
pod https://dart.krasnal.cc.

- [PLAN.md](PLAN.md) — plan aplikacji
- [TODO.md](TODO.md) — karty zadań
- [CLAUDE.md](CLAUDE.md) — zasady pracy

## Uruchomienie lokalne

Python ≥ 3.12:

```bash
python3 -m venv .venv
.venv/bin/pip install -e . pytest httpx
.venv/bin/pytest -q
DART_DEBUG=1 .venv/bin/uvicorn app.main:app --reload --port 8323
```

→ http://localhost:8323
