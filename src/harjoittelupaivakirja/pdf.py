"""Valinnainen PDF-vienti (fpdf2: `pip install .[pdf]`).

Fontiksi haetaan koneelta Unicode-TTF (Arial tai DejaVu Sans), jotta myös
viivat, nuolet ja kyrilliset kirjaimet commit-viesteissä tulostuvat. Jos sopivaa
fonttia ei löydy, käytetään PDF:n perusfonttia ja merkit, joita se ei tunne,
korvataan kysymysmerkillä.
"""

from __future__ import annotations

from pathlib import Path

from .aika import klo, muotoile_kesto
from .raportti import Raportti

FONTTIEHDOKKAAT = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]


class PdfVirhe(Exception):
    pass


def etsi_fontti() -> tuple[Path, Path | None] | None:
    for tavallinen, lihava in FONTTIEHDOKKAAT:
        if Path(tavallinen).is_file():
            return Path(tavallinen), (Path(lihava) if Path(lihava).is_file() else None)
    return None


def kirjoita_pdf(r: Raportti, kohde: Path, fontti: Path | None = None,
                 hae_fontti: bool = True) -> None:
    try:
        from fpdf import FPDF
    except ImportError:
        raise PdfVirhe("PDF-vienti tarvitsee fpdf2-kirjaston: pip install -e \".[pdf]\"") from None

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=15)
    pdf.set_margins(18, 18, 18)

    loydetty = (fontti, None) if fontti else (etsi_fontti() if hae_fontti else None)
    if loydetty:
        tavallinen, lihava = loydetty
        pdf.add_font("raportti", "", str(tavallinen))
        pdf.add_font("raportti", "B", str(lihava or tavallinen))
        perhe = "raportti"

        def t(teksti: str) -> str:
            return teksti
    else:
        perhe = "helvetica"

        def t(teksti: str) -> str:
            teksti = teksti.replace("–", "-").replace("—", "-")
            return teksti.encode("latin-1", "replace").decode("latin-1")

    pdf.add_page()

    def rivi(teksti: str, koko: float = 10, tyyli: str = "", sisennys: float = 0,
             vali: float = 1.5) -> None:
        pdf.set_font(perhe, tyyli, koko)
        pdf.set_x(pdf.l_margin + sisennys)
        pdf.multi_cell(pdf.epw - sisennys, koko * 0.5, t(teksti), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(vali)

    rivi(r.otsikko, 16, "B", vali=4)
    if not r.paivat:
        rivi("Valitulla aikavälillä ei ole omia committeja.")
    else:
        rivi(f"Työpäiviä {len(r.paivat)} · committeja {r.committeja} · "
             f"arvioitu työaika {muotoile_kesto(r.arvio)}", 11)
        for repo, maara, paivia, osuus in r.repoyhteenveto():
            rivi(f"{repo}: {maara} committia, {paivia} pv, noin {muotoile_kesto(osuus)}",
                 sisennys=4, vali=0.5)
        pdf.ln(3)
        if r.tiivistelma:
            rivi("Tiivistelmä", 13, "B")
            rivi(r.tiivistelma.strip(), vali=1)
            rivi("Tiivistelmän kirjoitti Claude raportin pohjalta. Tarkista se ennen käyttöä.", 8)
            pdf.ln(2)
        for p in r.paivat:
            rivi(f"{p.otsikko} – arviolta {muotoile_kesto(p.arvio)}", 13, "B", vali=1)
            for repo, lista in p.repot.items():
                rivi(repo, 11, "B", sisennys=2, vali=0.5)
                for c in lista:
                    rivi(f"{klo(c.aika)}  {c.otsikko}  ({c.tiiviste[:7]})", sisennys=4, vali=0.5)
                    if c.runko:
                        rivi(c.runko, 9, sisennys=10, vali=0.8)
            pdf.ln(2)
        rivi(f"Työaika on arvio commit-ajoista (tauko enintään {muotoile_kesto(r.tauko)}, "
             f"jakson alkuun lisätään {muotoile_kesto(r.aloitus)}).", 8)

    kohde.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(kohde))
