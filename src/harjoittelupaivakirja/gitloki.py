"""Git-repojen etsintä ja omien committien luku.

Git ajetaan aliprosessina. Tuloste pyydetään aina UTF-8:na, jotta ä ja ö
säilyvät myös Windowsissa (cp1252-konsoli).
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from pathlib import Path

KENTTA = "\x1f"
TIETUE = "\x1e"
MUOTO = f"--format=%H{KENTTA}%aI{KENTTA}%ae{KENTTA}%B{TIETUE}"
# Git-trailerit kertovat tekijyydestä, eivät tehdystä työstä, joten ne jätetään raportista pois.
TRAILER = re.compile(
    r"^\s*(Co-Authored-By|Signed-off-by|Reviewed-by|Acked-by|Tested-by|Helped-by"
    r"|Reported-by|Suggested-by|Change-Id):\s",
    re.IGNORECASE,
)


class GitVirhe(Exception):
    pass


@dataclass(frozen=True)
class Commit:
    repo: str
    tiiviste: str
    aika: datetime
    email: str
    viesti: str

    @property
    def otsikko(self) -> str:
        return self.viesti.split("\n", 1)[0].strip()

    @property
    def runko(self) -> str:
        """Viestin runko ilman git-trailereita (Co-Authored-By, Signed-off-by ...)."""
        osat = self.viesti.split("\n", 1)
        if len(osat) < 2:
            return ""
        rivit = [r for r in osat[1].splitlines() if not TRAILER.match(r)]
        return "\n".join(rivit).strip()


def _git(repo: Path, *argumentit: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", "-C", str(repo), "-c", "i18n.logOutputEncoding=utf-8", *argumentit],
            capture_output=True, encoding="utf-8", errors="replace", check=False,
        )
    except FileNotFoundError:
        raise GitVirhe("git-komentoa ei löydy. Asenna Git ja varmista, että se on PATHissa.") from None


def on_repo(polku: Path) -> bool:
    return polku.is_dir() and (polku / ".git").exists()


def etsi_repot(polut: list[Path]) -> list[Path]:
    """Polku voi olla repo tai kansio, jonka suorat alikansiot ovat repoja.

    Muut tiedostot ja kansiot (arkistot, muistiinpanot) ohitetaan hiljaa.
    Varsinaiset repot (`.git` on kansio) tulevat ennen `git worktree add`
    -kansioita (`.git` on tiedosto), jotta yhteiset commitit näytetään
    pääkansion nimellä.
    """
    loydetyt: dict[Path, None] = {}
    for polku in polut:
        polku = polku.expanduser()
        if on_repo(polku):
            loydetyt[polku.resolve()] = None
        elif polku.is_dir():
            for ali in sorted(polku.iterdir()):
                if on_repo(ali):
                    loydetyt[ali.resolve()] = None
    return sorted(loydetyt, key=lambda r: not (r / ".git").is_dir())


def repon_email(repo: Path) -> str | None:
    """`git config user.email` repon näkökulmasta (paikallinen ohittaa globaalin)."""
    tulos = _git(repo, "config", "user.email")
    arvo = tulos.stdout.strip()
    return arvo or None


def lue_commitit(repo: Path, alku: date, loppu: date, emailit: set[str],
                 aikavyohyke: tzinfo | None = None) -> list[Commit]:
    """Kaikkien haarojen omat commitit (ei merge-committeja) väliltä alku..loppu.

    Päivä ratkaistaan tekijän aikaleimasta (author date), joka säilyy rebasessa.
    Sähköposti verrataan tarkasti, kirjainkoosta välittämättä.
    """
    emailit = {e.lower() for e in emailit}
    # Ei --since-rajausta: git lopettaa historian läpikäynnin ensimmäiseen liian
    # vanhaan committiin, jolloin rebasetut tai epäjärjestyksessä olevat commitit
    # jäisivät pois. Henkilökohtaisissa repoissa koko lokin luku on nopeaa.
    tulos = _git(repo, "log", "--all", "--no-merges", MUOTO)
    if tulos.returncode != 0:
        return []  # esim. tyhjä repo ilman committeja
    nahdyt: set[str] = set()
    commitit: list[Commit] = []
    for tietue in tulos.stdout.split(TIETUE):
        tietue = tietue.strip("\n")
        if not tietue:
            continue
        try:
            tiiviste, aika_s, email, viesti = tietue.split(KENTTA, 3)
        except ValueError:
            continue
        if tiiviste in nahdyt or email.lower() not in emailit:
            continue
        aika = datetime.fromisoformat(aika_s).astimezone(aikavyohyke)
        if not alku <= aika.date() <= loppu:
            continue
        nahdyt.add(tiiviste)
        commitit.append(Commit(repo.name, tiiviste, aika, email, viesti.strip()))
    return commitit
