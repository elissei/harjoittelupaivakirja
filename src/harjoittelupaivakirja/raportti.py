"""Raportin rakenne ja Markdown-muotoilu."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from .aika import VIIKONPAIVAT, Tyojakso, klo, muotoile_kesto, pvm, tyojaksot
from .gitloki import Commit


@dataclass
class Paiva:
    paiva: date
    jaksot: list[Tyojakso]
    repot: dict[str, list[Commit]]  # repo -> commitit aikajärjestyksessä

    @property
    def arvio(self) -> timedelta:
        return sum((j.kesto for j in self.jaksot), timedelta())

    @property
    def otsikko(self) -> str:
        return f"{VIIKONPAIVAT[self.paiva.weekday()].capitalize()} {pvm(self.paiva)}"


@dataclass
class Raportti:
    alku: date
    loppu: date
    paivat: list[Paiva]
    tauko: timedelta
    aloitus: timedelta
    tiivistelma: str | None = None

    @property
    def committeja(self) -> int:
        return sum(len(c) for p in self.paivat for c in p.repot.values())

    @property
    def arvio(self) -> timedelta:
        return sum((p.arvio for p in self.paivat), timedelta())

    @property
    def otsikko(self) -> str:
        alku, loppu = self.alku, self.loppu
        if alku.year == loppu.year:
            vali = f"{alku.day}.{alku.month}.–{pvm(loppu)}"
        else:
            vali = f"{pvm(alku)}–{pvm(loppu)}"
        vk_alku, vk_loppu = alku.isocalendar().week, loppu.isocalendar().week
        if alku.weekday() == 0 and loppu - alku == timedelta(days=6):
            vali += f" (vko {vk_alku})"
        elif vk_alku != vk_loppu and (loppu - alku).days < 40:
            vali += f" (vko {vk_alku}–{vk_loppu})"
        return f"Harjoittelupäiväkirja {vali}"

    def repoyhteenveto(self) -> list[tuple[str, int, int, timedelta]]:
        """(repo, commitit, päivät, osuus arviosta). Päivän arvio jaetaan
        repoille committien määrän suhteessa."""
        commitit: dict[str, int] = defaultdict(int)
        paivat: dict[str, int] = defaultdict(int)
        osuus: dict[str, timedelta] = defaultdict(timedelta)
        for p in self.paivat:
            yhteensa = sum(len(c) for c in p.repot.values())
            for repo, lista in p.repot.items():
                commitit[repo] += len(lista)
                paivat[repo] += 1
                osuus[repo] += p.arvio * len(lista) / yhteensa
        return sorted(((r, commitit[r], paivat[r], osuus[r]) for r in commitit),
                      key=lambda rivi: (-rivi[3], rivi[0]))


def rakenna(commitit: list[Commit], alku: date, loppu: date,
            tauko: timedelta = timedelta(hours=2),
            aloitus: timedelta = timedelta(minutes=30)) -> Raportti:
    paivittain: dict[date, list[Commit]] = defaultdict(list)
    for c in commitit:
        paivittain[c.aika.date()].append(c)
    paivat = []
    for paiva in sorted(paivittain):
        lista = sorted(paivittain[paiva], key=lambda c: c.aika)
        repot: dict[str, list[Commit]] = {}
        for c in lista:
            repot.setdefault(c.repo, []).append(c)
        paivat.append(Paiva(paiva, tyojaksot(lista, tauko, aloitus), repot))
    return Raportti(alku, loppu, paivat, tauko, aloitus)


def _turvallinen(rivi: str) -> str:
    """Estää commit-viestiä rikkomasta Markdownia (otsikot, HTML)."""
    rivi = rivi.replace("<", "&lt;")
    if rivi.lstrip().startswith("#"):
        sisennys = len(rivi) - len(rivi.lstrip())
        rivi = rivi[:sisennys] + "\\" + rivi[sisennys:]
    return rivi


def markdown(r: Raportti) -> str:
    ulos: list[str] = [f"# {r.otsikko}", ""]
    if not r.paivat:
        ulos += ["Valitulla aikavälillä ei ole omia committeja.", ""]
        return "\n".join(ulos)

    ulos += [
        "## Yhteenveto", "",
        "| | |", "|---|---|",
        f"| Työpäiviä | {len(r.paivat)} |",
        f"| Committeja | {r.committeja} |",
        f"| Repoja | {len({repo for p in r.paivat for repo in p.repot})} |",
        f"| Arvioitu työaika | {muotoile_kesto(r.arvio)} |",
        "",
        "| Repo | Committeja | Päiviä | Arvioitu aika |", "|---|---:|---:|---:|",
    ]
    for repo, maara, paivia, osuus in r.repoyhteenveto():
        ulos.append(f"| {repo} | {maara} | {paivia} | {muotoile_kesto(osuus)} |")
    ulos.append("")

    if r.tiivistelma:
        ulos += ["## Tiivistelmä", "", r.tiivistelma.strip(), "",
                 "*Tiivistelmän kirjoitti Claude raportin pohjalta. Tarkista se ennen käyttöä.*", ""]

    for p in r.paivat:
        ulos += [f"## {p.otsikko} – arviolta {muotoile_kesto(p.arvio)}", ""]
        jaksot = ", ".join(f"{klo(j.alku)}–{klo(j.loppu)}" if j.alku != j.loppu else klo(j.alku)
                           for j in p.jaksot)
        ulos += [f"Commit-ajat: {jaksot}", ""]
        for repo, lista in p.repot.items():
            ulos += [f"### {repo}", ""]
            for c in lista:
                ulos.append(f"- **{klo(c.aika)}** {_turvallinen(c.otsikko)} (`{c.tiiviste[:7]}`)")
                if c.runko:
                    ulos.append("")
                    ulos += [("  " + _turvallinen(rivi)) if rivi.strip() else ""
                             for rivi in c.runko.splitlines()]
                    ulos.append("")
            ulos.append("")

    tauko = muotoile_kesto(r.tauko)
    aloitus = muotoile_kesto(r.aloitus)
    ulos += [
        "---", "",
        f"*Työaika on arvio commit-ajoista: saman päivän commitit kuuluvat samaan jaksoon, "
        f"jos niiden väli on enintään {tauko}, ja jokaisen jakson alkuun lisätään {aloitus}. "
        f"Työ, josta ei tehty committia (palaverit, lukeminen), ei näy luvussa.*",
        "",
    ]
    return "\n".join(ulos)
