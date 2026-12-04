from __future__ import annotations

import types
from datetime import date, datetime, timedelta

import pytest

from harjoittelupaivakirja import aika, cli, gitloki, raportti, tiivistys
from conftest import MUU, OMA, TZ, Repo, git

TANAAN = date(2026, 12, 3)  # torstai; edellinen viikko on 23.–29.11.2026


def aja(argv, capsys):
    paluu = cli.main(argv, tanaan=TANAAN, aikavyohyke=TZ)
    tulos = capsys.readouterr()
    return paluu, tulos.out, tulos.err


# --- aikavälit -------------------------------------------------------------

@pytest.mark.parametrize("nimi, odotettu", [
    ("edellinen-viikko", (date(2026, 11, 23), date(2026, 11, 29))),
    ("viikko", (date(2026, 11, 30), TANAAN)),
    ("kuukausi", (date(2026, 12, 1), TANAAN)),
    ("edellinen-kuukausi", (date(2026, 11, 1), date(2026, 11, 30))),
])
def test_jaksot(nimi, odotettu):
    assert aika.jakso(nimi, TANAAN) == odotettu


def test_edellinen_viikko_maanantaina():
    assert aika.jakso("edellinen-viikko", date(2026, 11, 30)) == (date(2026, 11, 23),
                                                                  date(2026, 11, 29))


# --- työaika-arvio ---------------------------------------------------------

def _c(klo: str) -> gitloki.Commit:
    return gitloki.Commit("r", "0" * 40, datetime.fromisoformat(f"2026-11-24T{klo}+02:00"), OMA, "x")


def test_tyojaksot_yhdistyvat_ja_katkeavat():
    jaksot = aika.tyojaksot([_c("09:00"), _c("10:30"), _c("14:00")],
                            tauko=timedelta(hours=2), aloitus=timedelta(minutes=30))
    assert [aika.klo(j.alku) for j in jaksot] == ["9.00", "14.00"]
    assert [j.kesto for j in jaksot] == [timedelta(hours=2), timedelta(minutes=30)]


def test_yksi_commit_saa_aloituslisan():
    (jakso,) = aika.tyojaksot([_c("09:00")], timedelta(hours=2), timedelta(minutes=45))
    assert jakso.kesto == timedelta(minutes=45)


@pytest.mark.parametrize("minuutit, teksti", [(30, "30 min"), (120, "2 h"), (135, "2 h 15 min")])
def test_muotoile_kesto(minuutit, teksti):
    assert aika.muotoile_kesto(timedelta(minutes=minuutit)) == teksti


# --- git -------------------------------------------------------------------

def test_etsi_repot_ohittaa_muut(projektit):
    nimet = sorted(r.name for r in gitloki.etsi_repot([projektit]))
    assert nimet == ["csv-tyokalu", "verkkosivu"]


def test_vain_omat_commitit_ja_aikavali(projektit):
    commitit = gitloki.lue_commitit(projektit / "verkkosivu", date(2026, 11, 23),
                                    date(2026, 11, 29), {OMA.upper()}, TZ)
    otsikot = [c.otsikko for c in sorted(commitit, key=lambda c: c.aika)]
    assert otsikot == ["Lisää etusivun pohja", "Korjaa navigaatio mobiilissa",
                       "Päivitä riippuvuudet"]


def test_muut_haarat_mukana_ilman_tuplia(tmp_path):
    repo = Repo(tmp_path / "haarat")
    repo.commit("2026-11-24T09:00:00+02:00", "Pohja")
    from conftest import git
    git(repo.polku, "checkout", "-q", "-b", "kokeilu")
    repo.commit("2026-11-24T10:00:00+02:00", "Kokeiluhaaran työ")
    git(repo.polku, "checkout", "-q", "main")
    commitit = gitloki.lue_commitit(repo.polku, date(2026, 11, 23), date(2026, 11, 29), {OMA}, TZ)
    assert sorted(c.otsikko for c in commitit) == ["Kokeiluhaaran työ", "Pohja"]


def test_tyhja_repo(tmp_path):
    repo = Repo(tmp_path / "tyhja")
    assert gitloki.lue_commitit(repo.polku, date(2026, 11, 1), date(2026, 11, 30), {OMA}) == []


# --- raportti ja komentorivi -----------------------------------------------

def test_oletusraportti_edellinen_viikko(projektit, capsys):
    paluu, md, err = aja([str(projektit)], capsys)
    assert paluu == 0, err
    assert md.startswith("# Harjoittelupäiväkirja 23.11.–29.11.2026 (vko 48)")
    assert "| Committeja | 5 |" in md
    assert "## Ti 24.11.2026 – arviolta 2 h 30 min" in md  # 9.00–10.30 +30 ja 14.00 +30
    assert "## To 26.11.2026 – arviolta 1 h 15 min" in md
    assert "Commit-ajat: 9.00–10.30, 14.00" in md
    assert "Lue CSV ääkkösineen → UTF-8" in md
    assert "Kollegan muutos" not in md
    assert "Edellisen viikon työ" not in md and "Seuraavan viikon työ" not in md
    assert "| Arvioitu työaika | 3 h 45 min |" in md


def test_viestin_runko_mukana_turvallisesti(projektit, capsys):
    _, md, _ = aja([str(projektit)], capsys)
    assert "  Valikko ei auennut kapealla näytöllä." in md
    assert "  \\# ei otsikko" in md
    assert "&lt;script>" in md and "<script>" not in md


def test_sahkoposti_ei_nay_raportissa(projektit, capsys):
    _, md, _ = aja([str(projektit)], capsys)
    assert "@" not in md


def test_email_valinta_ohittaa_configin(projektit, capsys):
    _, md, _ = aja([str(projektit), "--email", MUU], capsys)
    assert "Kollegan muutos" in md and "Lisää etusivun pohja" not in md


def test_ohita_repo(projektit, capsys):
    _, md, _ = aja([str(projektit), "--ohita", "csv-tyokalu"], capsys)
    assert "csv-tyokalu" not in md


def test_oma_aikavali_ja_tiedosto(projektit, tmp_path, capsys):
    ulos = tmp_path / "raportit" / "kk.md"
    paluu, out, err = aja([str(projektit), "--alku", "2026-11-01", "--loppu", "2026-11-30",
                           "-o", str(ulos)], capsys)
    assert paluu == 0 and out == ""
    md = ulos.read_text(encoding="utf-8")
    assert "Edellisen viikon työ" in md and "Seuraavan viikon työ" not in md


def test_ei_committeja(projektit, capsys):
    paluu, md, _ = aja([str(projektit), "--alku", "2025-01-01", "--loppu", "2025-01-31"], capsys)
    assert paluu == 0
    assert "ei ole omia committeja" in md


def test_ei_repoja(tmp_path, capsys):
    paluu, _, err = aja([str(tmp_path)], capsys)
    assert paluu == 2 and "git-repoja" in err


def test_email_puuttuu(tmp_path, capsys):
    repo = Repo(tmp_path / "anonyymi", email=None)
    paluu, _, err = aja([str(repo.polku)], capsys)
    assert paluu == 2 and "user.email" in err


# --- tiivistelmä -----------------------------------------------------------

def test_ilman_tiivistysta_ei_kutsuta_apia(projektit, capsys, monkeypatch):
    def ei_saa(*_a, **_k):
        raise AssertionError("API:a ei saa kutsua")
    monkeypatch.setattr(tiivistys, "_luo_asiakas", ei_saa)
    paluu, md, _ = aja([str(projektit)], capsys)
    assert paluu == 0 and "## Tiivistelmä" not in md


def test_tiivista_ilman_kirjastoa_tai_avainta(projektit, capsys, monkeypatch):
    def puuttuu():
        raise tiivistys.TiivistysVirhe("API-avain puuttuu: aseta ANTHROPIC_API_KEY.")
    monkeypatch.setattr(tiivistys, "_luo_asiakas", puuttuu)
    paluu, md, err = aja([str(projektit), "--tiivista"], capsys)
    assert paluu == 1
    assert "Tiivistelmää ei tehty: API-avain puuttuu" in err
    assert "Traceback" not in err
    assert "| Committeja | 5 |" in md  # raportti tehtiin silti


def test_tiivista_ilman_anthropic_kirjastoa(projektit, capsys, monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "anthropic", None)  # import epäonnistuu
    paluu, md, err = aja([str(projektit), "--tiivista"], capsys)
    assert paluu == 1
    assert "anthropic-kirjaston" in err and "Traceback" not in err
    assert "| Committeja | 5 |" in md


class _ValeAsiakas:
    def __init__(self):
        self.pyynnot = []
        self.beta = types.SimpleNamespace(messages=self)

    def create(self, **kwargs):
        self.pyynnot.append(kwargs)
        return types.SimpleNamespace(
            stop_reason="end_turn",
            content=[types.SimpleNamespace(type="thinking", thinking=""),
                     types.SimpleNamespace(type="text", text="Viikolla rakensin verkkosivua.")])


def test_tiivista_vale_apilla(projektit, capsys, monkeypatch):
    vale = _ValeAsiakas()
    monkeypatch.setattr(tiivistys, "_luo_asiakas", lambda: (types.SimpleNamespace(), vale))
    paluu, md, _ = aja([str(projektit), "--tiivista"], capsys)
    assert paluu == 0
    assert "## Tiivistelmä\n\nViikolla rakensin verkkosivua." in md
    (pyynto,) = vale.pyynnot
    assert pyynto["model"] == tiivistys.OLETUSMALLI
    assert "Korjaa navigaatio mobiilissa" in pyynto["messages"][0]["content"]


# --- PDF -------------------------------------------------------------------

@pytest.mark.parametrize("hae_fontti", [True, False])
def test_pdf(projektit, tmp_path, hae_fontti):
    pytest.importorskip("fpdf")
    from harjoittelupaivakirja import pdf
    commitit = []
    for repo in gitloki.etsi_repot([projektit]):
        commitit += gitloki.lue_commitit(repo, date(2026, 11, 23), date(2026, 11, 29), {OMA}, TZ)
    r = raportti.rakenna(commitit, date(2026, 11, 23), date(2026, 11, 29))
    r.tiivistelma = "Тест – ei latin-1: → ✓"
    kohde = tmp_path / "raportti.pdf"
    pdf.kirjoita_pdf(r, kohde, hae_fontti=hae_fontti)
    assert kohde.read_bytes().startswith(b"%PDF")


def test_pdf_ilman_kirjastoa(projektit, tmp_path, capsys, monkeypatch):
    import builtins
    alkuperainen = builtins.__import__

    def esta(nimi, *a, **k):
        if nimi == "fpdf":
            raise ImportError(nimi)
        return alkuperainen(nimi, *a, **k)
    monkeypatch.setattr(builtins, "__import__", esta)
    paluu, _, err = aja([str(projektit), "--pdf", str(tmp_path / "x.pdf")], capsys)
    assert paluu == 1 and "fpdf2" in err


# --- worktree, kloonit ja trailerit ----------------------------------------

def _commit_kansioon(kansio, aika_iso: str, viesti: str) -> None:
    (kansio / f"{abs(hash(viesti))}.txt").write_text(viesti, encoding="utf-8")
    git(kansio, "add", "-A")
    git(kansio, "commit", "-q", "-m", viesti,
        env={"GIT_AUTHOR_DATE": aika_iso, "GIT_COMMITTER_DATE": aika_iso})


def test_worktree_ja_klooni_lasketaan_kerran(tmp_path, capsys):
    juuri = tmp_path / "Projects"
    # Pääkansion nimi on aakkosissa viimeisenä: yhteiset commitit näytetään silti sen nimellä.
    paa = Repo(juuri / "zz-paa")
    paa.commit("2026-11-24T09:00:00+02:00", "Yhteinen työ")
    worktree = juuri / "aa-worktree"
    git(paa.polku, "worktree", "add", "-q", str(worktree))
    _commit_kansioon(worktree, "2026-11-24T10:00:00+02:00", "Vain worktreen haarassa")
    klooni = juuri / "zzz-klooni"  # kloonien kesken ensimmäinen aakkosissa voittaa
    git(juuri, "clone", "-q", str(paa.polku), str(klooni))
    git(klooni, "config", "user.email", OMA)

    paluu, out, err = aja([str(juuri), "--alku", "2026-11-23", "--loppu", "2026-11-29"], capsys)
    assert paluu == 0
    assert "| Committeja | 2 |" in out
    assert out.count("Yhteinen työ") == 1
    assert out.count("Vain worktreen haarassa") == 1
    osio = out.split("### zz-paa", 1)[1]
    assert "Yhteinen työ" in osio and "Vain worktreen haarassa" in osio
    assert "aa-worktree" not in out and "zzz-klooni" not in out
    assert "näytetään vain kerran" in err


def test_trailerit_jatetaan_pois(tmp_path, capsys):
    repo = Repo(tmp_path / "Projects" / "sovellus")
    repo.commit("2026-11-24T09:00:00+02:00",
                "Lisää haku\n\nHaku toimii myös ääkkösillä.\n\n"
                "Co-Authored-By: Avustaja <avustaja@example.com>\nSigned-off-by: Opiskelija <x@example.com>")
    repo.commit("2026-11-24T09:30:00+02:00",
                "Pieni korjaus\n\nCo-authored-by: Avustaja <avustaja@example.com>")
    _, out, _ = aja([str(tmp_path / "Projects"), "--alku", "2026-11-24", "--loppu", "2026-11-24"], capsys)
    assert "Haku toimii myös ääkkösillä." in out
    assert "Co-Authored-By" not in out and "co-authored-by" not in out.lower()
    assert "Signed-off-by" not in out and "example.com" not in out


def test_runko_ilman_trailereita():
    c = gitloki.Commit("r", "0" * 40, datetime(2026, 11, 24, tzinfo=TZ), OMA,
                       "Otsikko\n\nRunko\n\nCo-Authored-By: A <a@example.com>")
    assert c.runko == "Runko"
    pelkka = gitloki.Commit("r", "0" * 40, datetime(2026, 11, 24, tzinfo=TZ), OMA,
                            "Otsikko\n\nCo-Authored-By: A <a@example.com>")
    assert pelkka.runko == ""


def test_versio(capsys):
    from harjoittelupaivakirja import __version__
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert capsys.readouterr().out.strip() == f"paivakirja {__version__}"
