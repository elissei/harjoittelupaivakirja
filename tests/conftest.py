"""Synteettiset git-repot testeille.

Git eristetään oikeasta konfiguraatiosta: globaali ja järjestelmän asetukset
korvataan tyhjällä, joten testit eivät koskaan lue koneen omaa sähköpostia.
"""

from __future__ import annotations

import subprocess
from datetime import timedelta, timezone
from pathlib import Path

import pytest

OMA = "opiskelija@example.com"
MUU = "kollega@example.com"
TZ = timezone(timedelta(hours=2))  # EET, marraskuu


@pytest.fixture(autouse=True)
def eristetty_git(tmp_path_factory, monkeypatch):
    koti = tmp_path_factory.mktemp("koti")
    globaali = koti / "gitconfig"
    globaali.write_text("[init]\n\tdefaultBranch = main\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(globaali))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("HOME", str(koti))
    monkeypatch.setenv("USERPROFILE", str(koti))
    for nimi in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME",
                 "GIT_COMMITTER_EMAIL", "GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE",
                 "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(nimi, raising=False)
    return koti


def git(repo: Path, *args: str, env: dict | None = None) -> str:
    import os
    kaikki = dict(os.environ, **(env or {}))
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          encoding="utf-8", env=kaikki).stdout


class Repo:
    def __init__(self, polku: Path, email: str | None = OMA):
        self.polku = polku
        polku.mkdir(parents=True)
        git(polku, "init", "-q")
        if email:
            git(polku, "config", "user.email", email)
            git(polku, "config", "user.name", "Opiskelija")
        self._n = 0

    def commit(self, aika: str, viesti: str, email: str | None = None) -> None:
        """aika ISO-muodossa, esim. '2026-11-24T09:15:00+02:00'."""
        self._n += 1
        (self.polku / f"tiedosto{self._n}.txt").write_text(viesti, encoding="utf-8")
        git(self.polku, "add", "-A")
        env = {"GIT_AUTHOR_DATE": aika, "GIT_COMMITTER_DATE": aika}
        if email:
            env.update(GIT_AUTHOR_EMAIL=email, GIT_AUTHOR_NAME="Kollega")
        git(self.polku, "commit", "-q", "-m", viesti, env=env)


@pytest.fixture
def projektit(tmp_path) -> Path:
    """Kansio, jossa on kaksi repoa, yksi tavallinen kansio ja yksi tiedosto."""
    juuri = tmp_path / "Projects"
    web = Repo(juuri / "verkkosivu")
    web.commit("2026-11-24T09:00:00+02:00", "Lisää etusivun pohja")
    web.commit("2026-11-24T10:30:00+02:00", "Korjaa navigaatio mobiilissa\n\n"
               "Valikko ei auennut kapealla näytöllä.\n# ei otsikko\n<script>")
    web.commit("2026-11-24T11:00:00+02:00", "Kollegan muutos", email=MUU)
    web.commit("2026-11-24T14:00:00+02:00", "Päivitä riippuvuudet")
    web.commit("2026-11-17T12:00:00+02:00", "Edellisen viikon työ")
    web.commit("2026-12-01T08:00:00+02:00", "Seuraavan viikon työ")

    tyokalu = Repo(juuri / "csv-tyokalu")
    tyokalu.commit("2026-11-26T13:00:00+02:00", "Lue CSV ääkkösineen → UTF-8")
    tyokalu.commit("2026-11-26T13:45:00+02:00", "Lisää testit")

    (juuri / "muistiinpanot").mkdir()
    (juuri / "arkisto.tar.gz").write_bytes(b"\x00")
    return juuri
