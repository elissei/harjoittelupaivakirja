"""Luo README:n esimerkkiraportin keksityistä repoista.

    python scripts/esimerkkiraportti.py

Repot luodaan väliaikaiseen kansioon eristetyllä git-konfiguraatiolla, joten
oikeat repot tai sähköpostiosoitteet eivät päädy esimerkkiin. Tulos:
docs/esimerkkiraportti.md.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import date, timedelta, timezone
from pathlib import Path

JUURI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(JUURI / "src"))

from harjoittelupaivakirja import cli  # noqa: E402

EMAIL = "opiskelija@example.com"
TZ = timezone(timedelta(hours=2))

COMMITIT = {
    "varausdemo": [
        ("2026-11-23T08:40", "Lisää varauslomakkeen pohja"),
        ("2026-11-23T10:05", "Tarkista päivämäärä palvelimella\n\n"
                             "Selain hyväksyi menneen päivän. Nyt lomake palauttaa virheen."),
        ("2026-11-23T11:20", "Testit varauslomakkeelle"),
        ("2026-11-25T12:30", "Korjaa aikavyöhyke vahvistusviestissä"),
        ("2026-11-27T09:10", "Päivitä README: asennus ja demo-tunnukset"),
    ],
    "csv-tyokalu": [
        ("2026-11-24T09:00", "Lue CSV ääkkösineen (UTF-8 ja cp1252)"),
        ("2026-11-24T09:50", "Tunnista erotin automaattisesti"),
        ("2026-11-24T13:15", "Lisää --esikatselu-valinta"),
        ("2026-11-24T14:05", "Testit erottimen tunnistukselle"),
        ("2026-11-26T15:00", "Refaktoroi sarakkeiden nimeäminen"),
    ],
    "opinnayte": [
        ("2026-11-26T17:30", "Luku 3: menetelmät, ensimmäinen versio"),
        ("2026-11-26T18:10", "Lähteet: lisää kolme artikkelia"),
    ],
}


def git(repo: Path, *args: str, env: dict) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        juuri = Path(tmp)
        asetukset = juuri / "gitconfig"
        asetukset.write_text("[init]\n\tdefaultBranch = main\n", encoding="utf-8")
        env = dict(os.environ, GIT_CONFIG_GLOBAL=str(asetukset), GIT_CONFIG_NOSYSTEM="1")
        os.environ.update(GIT_CONFIG_GLOBAL=str(asetukset), GIT_CONFIG_NOSYSTEM="1")
        projektit = juuri / "Projects"
        for nimi, lista in COMMITIT.items():
            repo = projektit / nimi
            repo.mkdir(parents=True)
            git(repo, "init", "-q", env=env)
            git(repo, "config", "user.email", EMAIL, env=env)
            git(repo, "config", "user.name", "Opiskelija", env=env)
            for i, (aika, viesti) in enumerate(lista):
                (repo / f"t{i}.txt").write_text(viesti, encoding="utf-8")
                git(repo, "add", "-A", env=env)
                leima = f"{aika}:00+02:00"
                git(repo, "commit", "-q", "-m", viesti,
                    env=dict(env, GIT_AUTHOR_DATE=leima, GIT_COMMITTER_DATE=leima))
        ulos = JUURI / "docs" / "esimerkkiraportti.md"
        cli.main([str(projektit), "-o", str(ulos)], tanaan=date(2026, 12, 3), aikavyohyke=TZ)


if __name__ == "__main__":
    main()
