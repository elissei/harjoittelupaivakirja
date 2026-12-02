"""Aikavälit ja työajan arvio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .gitloki import Commit

JAKSOT = ("edellinen-viikko", "viikko", "edellinen-kuukausi", "kuukausi")
VIIKONPAIVAT = ("ma", "ti", "ke", "to", "pe", "la", "su")


def jakso(nimi: str, tanaan: date) -> tuple[date, date]:
    """Palauttaa (alku, loppu), molemmat mukaan lukien."""
    maanantai = tanaan - timedelta(days=tanaan.weekday())
    if nimi == "edellinen-viikko":
        alku = maanantai - timedelta(days=7)
        return alku, alku + timedelta(days=6)
    if nimi == "viikko":
        return maanantai, tanaan
    if nimi == "kuukausi":
        return tanaan.replace(day=1), tanaan
    if nimi == "edellinen-kuukausi":
        loppu = tanaan.replace(day=1) - timedelta(days=1)
        return loppu.replace(day=1), loppu
    raise ValueError(f"tuntematon jakso: {nimi}")


@dataclass(frozen=True)
class Tyojakso:
    alku: datetime
    loppu: datetime
    kesto: timedelta  # sisältää aloituslisän


def tyojaksot(commitit: list[Commit], tauko: timedelta, aloitus: timedelta) -> list[Tyojakso]:
    """Yhden päivän commitit jaksoiksi.

    Jos kahden peräkkäisen commitin väli on enintään `tauko`, ne kuuluvat samaan
    jaksoon. Jokaisen jakson alkuun lisätään `aloitus`, koska ennen ensimmäistä
    committia on yleensä tehty jo työtä.
    """
    ajat = sorted(c.aika for c in commitit)
    if not ajat:
        return []
    jaksot: list[Tyojakso] = []
    alku = edellinen = ajat[0]
    for aika in ajat[1:]:
        if aika - edellinen > tauko:
            jaksot.append(Tyojakso(alku, edellinen, edellinen - alku + aloitus))
            alku = aika
        edellinen = aika
    jaksot.append(Tyojakso(alku, edellinen, edellinen - alku + aloitus))
    return jaksot


def muotoile_kesto(kesto: timedelta) -> str:
    minuutit = round(kesto.total_seconds() / 60)
    tunnit, minuutit = divmod(minuutit, 60)
    if tunnit and minuutit:
        return f"{tunnit} h {minuutit} min"
    if tunnit:
        return f"{tunnit} h"
    return f"{minuutit} min"


def pvm(paiva: date) -> str:
    return f"{paiva.day}.{paiva.month}.{paiva.year}"


def klo(aika: datetime) -> str:
    return f"{aika.hour}.{aika.minute:02d}"
