# DONE — zrobione karty

Najnowsze na górze. Wpis: data, karta i tytuł, do 5 punktów, wersja.
Szczegóły zostają w commicie.

## 2027-01-01 — T02 — wdrożenie na wspólną VM (0.1.1)

- `deploy/`: `dart.service`, `deploy.sh`, `setup-vm.sh`, `fetch-metadata-env.sh`, `load-oauth-secret.sh`, `README.md` (kroki właściciela).
- `caddy-add-site.sh`: dopisuje blok do wspólnego Caddyfile z walidacją i kopią `.bak-dart`, nie ruszając innych witryn.
- `setup-vm.sh` bezpieczny na wspólnej VM: własny katalog Pythona, własne pliki journald i sudoers (`visudo -cf`).
- `.github/workflows/deploy.yml`: testy → SSH → `deploy.sh`.
- 15 testów akceptacyjnych (`tests/test_deploy_files.py`).

## 2027-01-01 — T01 — szkielet i strona „wkrótce" (0.1.0)

- Aplikacja FastAPI (`app/main.py`, `config.py`, `deps.py`, router `home`), bez `/docs`.
- Strona `/` w kolorach tarczy: logo, nazwa, pasek double, stopka z wersją; bez JS i zasobów zewnętrznych.
- `VERSION`, `VERSIONING.md`, `README.md`, `.gitignore`, `.env.example`.
- 10 testów akceptacyjnych (`tests/test_soon.py`) zielonych.
