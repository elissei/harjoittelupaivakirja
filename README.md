# harjoittelupaivakirja

[![Testit](https://github.com/elissei/harjoittelupaivakirja/actions/workflows/testit.yml/badge.svg)](https://github.com/elissei/harjoittelupaivakirja/actions/workflows/testit.yml)

Komentorivityökalu, joka kirjoittaa harjoittelupäiväkirjan omista git-commiteista. Se käy läpi projektikansion
repot, kerää valitulta aikaväliltä vain sinun committisi ja tekee niistä Markdown-raportin: päivät, repot, tehdyt
asiat ja arvioidun työajan. Raportin voi viedä myös PDF:ksi. Valinnaisesti Claude kirjoittaa raportista lyhyen
kappaleen, joka sopii harjoitteluraporttiin tai opinnäytteeseen.

- Python 3.11+, ei pakollisia riippuvuuksia. Tarvitset vain gitin.
- Toimii kokonaan ilman API-avainta. Tiivistelmä (`--tiivista`) ja PDF (`--pdf`) ovat valinnaisia lisäosia.
- Tekijä tunnistetaan kunkin repon `git config user.email` -arvosta. Mitään osoitetta ei ole kovakoodattu.

## Asennus

Pelkkä käyttö (vaatii gitin ja Python 3.11+):

```powershell
pip install git+https://github.com/elissei/harjoittelupaivakirja@v0.1.0
```

PDF-viennin kanssa:

```powershell
pip install "harjoittelupaivakirja[pdf] @ git+https://github.com/elissei/harjoittelupaivakirja@v0.1.0"
```

Komento kannattaa asentaa venviin tai `pipx`:llä
(`pipx install git+https://github.com/elissei/harjoittelupaivakirja@v0.1.0`). Asennuksen jälkeen
`paivakirja --version` kertoo version.

### Kehitys (Windows, PowerShell)

```powershell
git clone https://github.com/elissei/harjoittelupaivakirja
cd harjoittelupaivakirja
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Lisäosat:

- `pip install -e ".[pdf]"`: PDF-vienti ([fpdf2](https://github.com/py-pdf/fpdf2), LGPL-3.0).
- `pip install -e ".[tiivista]"`: tiivistelmä Claude API:lla (`anthropic`-kirjasto).

## Käyttö

```powershell
# Edellinen viikko (ma–su) kaikista ~/Projects-kansion repoista ruudulle
paivakirja

# Tiedostoon ja PDF:ksi
paivakirja -o raportit/vko48.md --pdf raportit/vko48.pdf

# Kuluva viikko tai kuukausi, tai oma aikaväli
paivakirja --jakso viikko
paivakirja --jakso edellinen-kuukausi
paivakirja --alku 2026-11-01 --loppu 2026-11-30

# Vain tietyt repot tai kansiot, yksi repo pois
paivakirja C:\koodi\projekti-a C:\koodi\muut --ohita vanha-kokeilu
```

Polku voi olla repo tai kansio, jonka suorat alikansiot ovat repoja. Kansiot ja tiedostot, jotka eivät ole repoja,
ohitetaan.

| Valinta | Selitys |
|---|---|
| `--jakso` | `edellinen-viikko` (oletus), `viikko`, `edellinen-kuukausi`, `kuukausi` |
| `--alku`, `--loppu` | oma aikaväli `VVVV-KK-PP`, molemmat päivät mukaan lukien |
| `--email` | tekijän sähköposti, jos se poikkeaa `user.email`-arvosta (esim. vanha osoite). Voi toistaa. |
| `--ohita REPO` | ohita repo kansion nimen perusteella. Voi toistaa. |
| `-o`, `--ulos` | Markdown-tiedosto. Ilman tätä raportti tulostetaan ruudulle. |
| `--pdf` | kirjoita myös PDF |
| `--tauko MIN` | commit-väli, jonka jälkeen alkaa uusi työjakso (oletus 120) |
| `--aloitus MIN` | jokaisen työjakson alkuun lisättävä aika (oletus 30) |
| `--tiivista` | lisää Clauden kirjoittama tiivistelmä |
| `--malli` | Claude-malli tiivistelmälle (oletus `claude-opus-5-5`) |

Paluukoodi on 0, kun kaikki onnistui, 1, kun raportti tehtiin mutta tiivistelmä tai PDF epäonnistui, ja 2 virheessä.

## Mitä kerätään

- Commitit kaikista paikallisista ja etähaaroista (`git log --all`), joten myös keskeneräisten haarojen työ näkyy.
  Sama commit lasketaan vain kerran, myös silloin, kun sama repo on kansiossa useamman kerran
  (`git worktree add` -kansio tai klooni). Silloin commit näytetään varsinaisen repon nimellä, ja
  ohjelma kertoo, montako kaksoiskappaletta jätettiin pois.
- Merge-commitit jätetään pois.
- Päivä ratkaistaan tekijän aikaleimasta (author date) koneen aikavyöhykkeellä. Se säilyy rebasessa.
- Sähköposti verrataan tarkasti, kirjainkoosta välittämättä. Jokaisen repon osoite luetaan erikseen, joten repokohtainen
  `user.email` toimii.
- Raporttiin tulee commit-viesti kokonaisuudessaan: otsikkorivi ja runko. Git-trailerit, kuten
  `Co-Authored-By` ja `Signed-off-by`, jätetään pois, koska ne eivät kerro tehdystä työstä.

## Työajan arvio

Arvio lasketaan päivä kerrallaan kaikkien repojen commiteista yhdessä:

1. Commitit järjestetään ajan mukaan.
2. Jos kahden peräkkäisen commitin väli on enintään 2 h (`--tauko`), ne kuuluvat samaan työjaksoon.
3. Jakson kesto on ensimmäisestä viimeiseen commitiin, ja siihen lisätään 30 min (`--aloitus`), koska ennen
   ensimmäistä committia on yleensä jo tehty työtä.

Esimerkki: commitit klo 9.00, 10.30 ja 14.00 antavat jaksot 9.00–10.30 (1 h 30 min + 30 min) ja 14.00 (30 min),
eli yhteensä 2 h 30 min. Repokohtainen aika jaetaan päivän arviosta committien määrän suhteessa.

Luku on arvio. Palaverit, lukeminen ja muu työ, josta ei synny committia, eivät näy siinä. Kerro raportissa, että
työaika on arvioitu.

## Esimerkkiraportti

Alla on raportti keksityistä repoista ([koko raportti](docs/esimerkkiraportti.md)). Sen voi luoda uudelleen
komennolla `python scripts/esimerkkiraportti.py`. Skripti tekee repot väliaikaiseen kansioon eikä lue koneen omia
repoja.

```markdown
# Harjoittelupäiväkirja 23.11.–29.11.2026 (vko 48)

## Yhteenveto

| | |
|---|---|
| Työpäiviä | 5 |
| Committeja | 12 |
| Repoja | 3 |
| Arvioitu työaika | 8 h 30 min |

| Repo | Committeja | Päiviä | Arvioitu aika |
|---|---:|---:|---:|
| varausdemo | 5 | 3 | 4 h 10 min |
| csv-tyokalu | 5 | 2 | 3 h 13 min |
| opinnayte | 2 | 1 | 1 h 7 min |

## Ma 23.11.2026 – arviolta 3 h 10 min

Commit-ajat: 8.40–11.20

### varausdemo

- **8.40** Lisää varauslomakkeen pohja (`a600b6e`)
- **10.05** Tarkista päivämäärä palvelimella (`0ac614c`)

  Selain hyväksyi menneen päivän. Nyt lomake palauttaa virheen.

- **11.20** Testit varauslomakkeelle (`b93152f`)

## Ti 24.11.2026 – arviolta 2 h 40 min

Commit-ajat: 9.00–9.50, 13.15–14.05

### csv-tyokalu

- **9.00** Lue CSV ääkkösineen (UTF-8 ja cp1252) (`a88b7bd`)
- **9.50** Tunnista erotin automaattisesti (`56c2589`)
- **13.15** Lisää --esikatselu-valinta (`e750631`)
- **14.05** Testit erottimen tunnistukselle (`8e0be5d`)

...
```

## Tiivistelmä Claudella (valinnainen)

```powershell
pip install -e ".[tiivista]"
paivakirja --tiivista -o raportit/vko48.md
```

Raportin alkuun lisätään 1–2 kappaleen kuvaus viikon työstä minä-muodossa ja menneessä aikamuodossa. Ohje kieltää
keksimästä tuloksia ja mainitsemasta henkilöiden, asiakkaiden tai yritysten nimiä. Tarkista teksti silti aina ennen
käyttöä.

API-avain luetaan ympäristömuuttujasta `ANTHROPIC_API_KEY`. Älä kirjoita sitä repoon. Jos avain puuttuu tai kutsu
epäonnistuu, raportti tehdään silti ilman tiivistelmää ja paluukoodi on 1.

> **Huom.** `--tiivista` lähettää koko raportin commit-viesteineen Anthropicille. Jos jokin repo sisältää
> asiakastietoja tai muuta luottamuksellista commit-viesteissä, jätä se pois valinnalla `--ohita` tai jätä
> tiivistelmä tekemättä.

## Yksityisyys

- Raportit sisältävät commit-viestejä myös yksityisistä repoista. `.gitignore` estää tallentamasta `raportit/`-kansiota,
  `paivakirja-*.md`-tiedostoja ja PDF:iä tähän repoon.
- Sähköpostiosoite ei näy raportissa, sitä käytetään vain suodatukseen.
- Testit ja esimerkki käyttävät keksittyjä repoja ja `example.com`-osoitteita. Git eristetään testeissä koneen omista
  asetuksista (`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_NOSYSTEM`), joten testit eivät lue oikeaa `user.email`-arvoa.

## Testit

```powershell
pytest
```

Testit luovat synteettiset git-repot pytest-fixtureissa (`tests/conftest.py`). Niissä tarkistetaan muun muassa
tekijäsuodatus, aikavälit, haarat, työaika-arvio, Markdownin turvallisuus, PDF (jos `fpdf2` on asennettu) ja
tiivistelmä valeasiakkaalla. Oikeaa API-kutsua ei tehdä.

## Lisenssi

MIT
