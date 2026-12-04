"""Komentorivi: `paivakirja [polut ...] [valinnat]`."""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

from . import __version__, aika, gitloki, raportti

PALUU_OK = 0
PALUU_OSITTAIN = 1  # raportti kirjoitettiin, mutta tiivistelmä tai PDF epäonnistui
PALUU_VIRHE = 2


def _pvm(arvo: str) -> date:
    try:
        return date.fromisoformat(arvo)
    except ValueError:
        raise argparse.ArgumentTypeError(f"päivämäärä muodossa VVVV-KK-PP, ei '{arvo}'") from None


def jasennin() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="paivakirja",
        description="Harjoittelupäiväkirja omista git-commiteista (Markdown, valinnaisesti PDF).",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("polut", nargs="*", type=Path,
                   help="repoja tai kansioita, joiden alikansiot ovat repoja "
                        "(oletus: ~/Projects)")
    p.add_argument("-j", "--jakso", choices=aika.JAKSOT, default="edellinen-viikko",
                   help="aikaväli (oletus: edellinen-viikko, ma–su)")
    p.add_argument("--alku", type=_pvm, help="oma alkupäivä VVVV-KK-PP (ohittaa --jakson)")
    p.add_argument("--loppu", type=_pvm, help="oma loppupäivä VVVV-KK-PP (oletus: tänään)")
    p.add_argument("--email", action="append", default=[],
                   help="tekijän sähköposti (voi toistaa). Oletus: kunkin repon "
                        "`git config user.email`")
    p.add_argument("--ohita", action="append", default=[], metavar="REPO",
                   help="ohita repo nimen perusteella (voi toistaa)")
    p.add_argument("-o", "--ulos", type=Path, help="Markdown-tiedosto (oletus: tulostus ruudulle)")
    p.add_argument("--pdf", type=Path, help="kirjoita myös PDF (vaatii .[pdf])")
    p.add_argument("--pdf-fontti", type=Path, help="TTF-fontti PDF:ää varten")
    p.add_argument("--tauko", type=int, default=120, metavar="MIN",
                   help="commit-väli, jonka jälkeen alkaa uusi työjakso (oletus 120 min)")
    p.add_argument("--aloitus", type=int, default=30, metavar="MIN",
                   help="jokaisen työjakson alkuun lisättävä aika (oletus 30 min)")
    p.add_argument("--tiivista", action="store_true",
                   help="lisää Clauden kirjoittama tiivistelmä (lähettää raportin Anthropicille)")
    p.add_argument("--malli", default=None, help="Claude-malli tiivistelmälle")
    return p


def aikavali(args: argparse.Namespace, tanaan: date) -> tuple[date, date]:
    if args.alku:
        return args.alku, args.loppu or tanaan
    alku, loppu = aika.jakso(args.jakso, tanaan)
    return alku, (args.loppu or loppu)


def main(argv: list[str] | None = None, tanaan: date | None = None, aikavyohyke=None) -> int:
    args = jasennin().parse_args(argv)
    tanaan = tanaan or date.today()
    alku, loppu = aikavali(args, tanaan)
    if loppu < alku:
        print("Virhe: loppupäivä on ennen alkupäivää.", file=sys.stderr)
        return PALUU_VIRHE

    polut = args.polut or [Path.home() / "Projects"]
    repot = [r for r in gitloki.etsi_repot(polut) if r.name not in set(args.ohita)]
    if not repot:
        print("Virhe: annetuista poluista ei löytynyt git-repoja.", file=sys.stderr)
        return PALUU_VIRHE

    commitit: list[gitloki.Commit] = []
    ilman_emailia: list[str] = []
    # Worktree-kansiot ja saman repon kloonit näkevät samat commitit.
    # Jokainen commit näytetään vain kerran, ensimmäisen repon nimellä.
    nahdyt: set[str] = set()
    kaksoiskappaleet: dict[str, int] = {}
    try:
        for repo in repot:
            emailit = set(args.email)
            if not emailit:
                oma = gitloki.repon_email(repo)
                if not oma:
                    ilman_emailia.append(repo.name)
                    continue
                emailit = {oma}
            for c in gitloki.lue_commitit(repo, alku, loppu, emailit, aikavyohyke):
                if c.tiiviste in nahdyt:
                    kaksoiskappaleet[repo.name] = kaksoiskappaleet.get(repo.name, 0) + 1
                    continue
                nahdyt.add(c.tiiviste)
                commitit.append(c)
    except gitloki.GitVirhe as e:
        print(f"Virhe: {e}", file=sys.stderr)
        return PALUU_VIRHE
    if ilman_emailia and len(ilman_emailia) == len(repot):
        print("Virhe: git config user.email puuttuu. Aseta se tai anna --email.", file=sys.stderr)
        return PALUU_VIRHE
    for nimi in ilman_emailia:
        print(f"Huom: ohitettiin {nimi} (user.email puuttuu).", file=sys.stderr)
    for nimi, maara in kaksoiskappaleet.items():
        print(f"Huom: {nimi}: {maara} committia oli jo toisessa repossa (worktree tai klooni), "
              f"ne näytetään vain kerran.", file=sys.stderr)

    r = raportti.rakenna(commitit, alku, loppu, timedelta(minutes=args.tauko),
                         timedelta(minutes=args.aloitus))
    paluu = PALUU_OK

    if args.tiivista and r.paivat:
        from . import tiivistys
        try:
            r.tiivistelma = tiivistys.tiivista(raportti.markdown(r),
                                               args.malli or tiivistys.OLETUSMALLI)
        except tiivistys.TiivistysVirhe as e:
            print(f"Tiivistelmää ei tehty: {e}", file=sys.stderr)
            paluu = PALUU_OSITTAIN

    teksti = raportti.markdown(r)
    if args.ulos:
        args.ulos.parent.mkdir(parents=True, exist_ok=True)
        args.ulos.write_text(teksti, encoding="utf-8")
        print(f"Raportti: {args.ulos}", file=sys.stderr)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(teksti)

    if args.pdf:
        from . import pdf
        try:
            pdf.kirjoita_pdf(r, args.pdf, fontti=args.pdf_fontti)
            print(f"PDF: {args.pdf}", file=sys.stderr)
        except pdf.PdfVirhe as e:
            print(f"PDF:ää ei tehty: {e}", file=sys.stderr)
            paluu = PALUU_OSITTAIN
    return paluu


if __name__ == "__main__":
    raise SystemExit(main())
