"""Valinnainen tiivistelmä Claude API:lla (`pip install .[tiivista]`).

Lähettää raportin (commit-viestit mukaan lukien) Anthropicille. Avain luetaan
ympäristöstä (ANTHROPIC_API_KEY); sitä ei tulosteta eikä tallenneta.
"""

from __future__ import annotations

OLETUSMALLI = "claude-opus-5-5"

JARJESTELMA = (
    "Kirjoitat ICT-insinööriopiskelijan harjoittelun viikkoraportista lyhyen kuvauksen, "
    "joka sopii opinnäytetyöhön tai harjoitteluraporttiin. Kirjoita suomeksi, asiatyylillä, "
    "minä-muodossa ja menneessä aikamuodossa. 1–2 kappaletta, ei otsikoita eikä luetteloita. "
    "Kerro, mitä tehtiin ja mihin työ painottui. Käytä vain raportissa olevia tietoja: "
    "älä keksi tuloksia, syitä tai työtunteja. Työaika on arvio, joten mainitse se "
    "korkeintaan likimääräisenä. Älä mainitse henkilöiden, asiakkaiden tai yritysten nimiä, "
    "sähköpostiosoitteita tai commit-tunnisteita."
)


class TiivistysVirhe(Exception):
    pass


def _luo_asiakas():
    try:
        import anthropic
    except ImportError:
        raise TiivistysVirhe(
            "--tiivista tarvitsee anthropic-kirjaston: pip install -e \".[tiivista]\"") from None
    try:
        return anthropic, anthropic.Anthropic()
    except anthropic.AnthropicError:
        raise TiivistysVirhe("API-avain puuttuu: aseta ANTHROPIC_API_KEY.") from None


def tiivista(raportti_md: str, malli: str = OLETUSMALLI) -> str:
    anthropic, asiakas = _luo_asiakas()
    try:
        vastaus = asiakas.beta.messages.create(
            model=malli,
            max_tokens=16000,
            system=JARJESTELMA,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": raportti_md}],
        )
    except anthropic.AuthenticationError:
        raise TiivistysVirhe("API-avain puuttuu tai on virheellinen (ANTHROPIC_API_KEY).") from None
    except anthropic.RateLimitError:
        raise TiivistysVirhe("Claude API:n käyttöraja tuli vastaan. Yritä hetken päästä.") from None
    except anthropic.APIStatusError as e:
        raise TiivistysVirhe(f"Claude API vastasi virheellä {e.status_code}.") from None
    except anthropic.APIConnectionError:
        raise TiivistysVirhe("Yhteys Claude API:in epäonnistui.") from None
    except anthropic.AnthropicError as e:
        raise TiivistysVirhe(f"Claude API -virhe: {e}") from None
    except TypeError as e:
        # SDK ei löytänyt mitään tunnistetta (ei avainta eikä kirjautumista).
        if "auth" in str(e).lower() or "api_key" in str(e).lower():
            raise TiivistysVirhe("API-avain puuttuu: aseta ANTHROPIC_API_KEY.") from None
        raise
    if vastaus.stop_reason == "refusal":
        raise TiivistysVirhe("Claude kieltäytyi kirjoittamasta tiivistelmää.")
    teksti = "".join(b.text for b in vastaus.content if getattr(b, "type", None) == "text").strip()
    if not teksti:
        raise TiivistysVirhe("Claude palautti tyhjän vastauksen.")
    return teksti
