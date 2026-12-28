"""Human-readable labels for IDM internal message codes."""

from __future__ import annotations

from idm_heatpump import get_error_code_info


def warm_error_code_database() -> None:
    """Load the vendor error-code database so no later call does file I/O.

    The API reads ``error_codes.json`` lazily on the first lookup and caches
    the result. That first lookup otherwise happens inside an entity's
    ``extra_state_attributes`` — on the event loop, which Home Assistant
    reports as a blocking call. Running this once in an executor during
    setup keeps the only file read off the loop.
    """
    get_error_code_info(0)


_INTERNAL_MESSAGE_TEXTS: dict[int, str] = {
    0: "Keine Meldung",
    20: "Waermepumpenvorlauf Maximaltemperatur",
    21: "Waermepumpenvorlauf Minimaltemperatur",
    22: "Niederdruckstoerung",
    23: "Niederdruckstoerung",
    24: "Hochdruckstoerung",
    25: "Hochdruckstoerung",
    26: "Stroemungsueberwachung",
    27: "Stroemungsueberwachung",
    28: "Anlaufstrombegrenzer",
    29: "Anlaufstrombegrenzer",
    30: "Motorschutz Waermequellenpumpe",
    31: "Motorschutz Waermequellenpumpe",
    32: "Maximale Abtauzeit ueberschritten",
    33: "Minimale Kondensatortemperatur unterschritten",
    34: "Ventilatorfehler",
    35: "Minimale Waermepumpen- oder Waermespeichertemperatur",
    36: "E-Heizstab Ueberhitzung",
    37: "Stoerung Ladepumpe",
    38: "Ventilatorfehler",
    42: "Stoerung Heissgas",
    43: "Stoerung Heissgas",
    44: "Stoerung Durchflussueberwachung Heizungsseite",
    46: "Stoerung Heissgas",
    47: "Stoerung Heissgas",
    48: "Stroemungsueberwachung",
    49: "Stroemungsueberwachung",
    50: "Taupunktwaechter angesprochen",
    51: "Taupunktwaechter angesprochen",
    54: "Durchflussueberwachung heizungsseitig fehlerhaft",
    55: "Durchflussueberwachung heizungsseitig fehlerhaft",
    56: "Minimale Kondensatortemperatur unterschritten",
    57: "Minimale Waermepumpen- oder Waermespeichertemperatur",
    58: "Hochdruckstoerung im Warmwasserbetrieb mit AQA",
    59: "Hochdruckstoerung im Warmwasserbetrieb mit AQA",
    60: "Waermequellentemperaturfehler",
    61: "Waermequellentemperaturfehler",
    62: "Wicklungsschutz",
    63: "Wicklungsschutz",
    67: "Waermequellentemperaturfehler",
    69: "Waermequellenrueckspeisetemperatur zu hoch",
    74: "Anlaufstrombegrenzer",
    75: "Anlaufstrombegrenzer",
    95: "Einsatzgrenzenstoerung",
    96: "Einsatzgrenzenstoerung",
    203: "Solar-Log Update erforderlich",
    221: "Niederdruckstoerung",
    231: "Niederdruckstoerung",
    232: "Maximale Abtauzeit ueberschritten",
    233: "Minimale Kondensatortemperatur unterschritten",
    234: "Ventilatorfehler",
    235: "Minimale Waermepumpen- oder Waermespeichertemperatur",
    236: "Sicherheitsabtauintervall zu kurz",
    237: "Stoerung Ladepumpe",
    238: "Ventilatorfehler",
    239: "Batteriefehler",
    240: "Stoerung Spannungsversorgung",
    241: "Hochdruckstoerung",
    242: "Stoerung Heissgas",
    243: "Stoerung Heissgas",
    244: "Stoerung Durchflussueberwachung Heizungsseite",
    246: "Stoerung Heissgas",
    247: "Stoerung Heissgas",
    251: "Hochdruckstoerung",
    256: "Minimale Kondensatortemperatur unterschritten",
    257: "Minimale Waermepumpen- oder Waermespeichertemperatur",
    262: "Wicklungsschutz",
    263: "Wicklungsschutz",
    265: "Estrich heizen abgebrochen / Solltemperatur nicht erreicht",
    270: "Waermepumpe verriegelt",
    271: "Bivalenz manuell aktiviert",
    272: "Waermepumpe verriegelt - Bivalenz im Notbetrieb aktiv",
    280: "Kollektor Maximaltemperatur",
    281: "Hygienik Maximaltemperatur",
    282: "Waermespeicher Maximaltemperatur",
    283: "Waermequellen Maximaltemperatur",
    284: "Solarmodul nicht vorhanden",
    285: "Minimale Ladetemperatur unterschritten",
    286: "ISC-Modul nicht gefunden",
    287: "Stoerung Kaeltespeicherpumpe",
    288: "Stoerung Rueckkuehlpumpe",
    289: "Stoerung Rueckkuehlfuehler",
    290: "Stoerung Rueckkuehlfuehler",
    291: "Maximale Rueckkuehltemperatur unterschritten",
    293: "Minimale Waermequellenaustrittstemperatur iDM Systemkuehlung",
    295: "Einsatzgrenzenstoerung",
    296: "Einsatzgrenzenstoerung",
    301: "Boostfunktion - Temperatur nicht erreicht",
    302: "Legionellenfunktion - Temperatur nicht erreicht",
    400: "Kommunikation Kaskade",
}

_INTERNAL_MESSAGE_RANGES: tuple[tuple[range, str], ...] = (
    (range(100, 200), "Fuehlerstoerung"),
    (range(305, 315), "Stoerung bei gemeinsamer Waermequelle"),
    (range(516, 533), "Kommunikations- oder Inverterstoerung"),
)


def _message_code(code: float | str | None) -> int | None:
    if code is None or isinstance(code, bool):
        return None
    try:
        return int(code)
    except (TypeError, ValueError, OverflowError):
        return None


def internal_message_text(code: float | str | None) -> str | None:
    """Return a readable label for an IDM internal message code."""
    message_code = _message_code(code)
    if message_code is None:
        return None
    if message_code in _INTERNAL_MESSAGE_TEXTS:
        return _INTERNAL_MESSAGE_TEXTS[message_code]
    # The packaged vendor database is exhaustive where the hand-collected
    # table is not: an exact code always beats the generic range labels.
    info = get_error_code_info(message_code)
    if info is not None and info.display_text:
        return info.display_text
    for code_range, text in _INTERNAL_MESSAGE_RANGES:
        if message_code in code_range:
            return text
    return "Unbekannte Meldung - siehe Navigator-Handbuch"


def error_number_text(code: float | str | None) -> str | None:
    """Return the vendor database label for the Navigator 1.x error number."""
    message_code = _message_code(code)
    if message_code is None:
        return None
    info = get_error_code_info(message_code)
    if info is None or not info.display_text:
        return None
    return info.display_text


def format_error_number(code: float | str | None) -> str | None:
    """Return a stable state string for the Navigator 1.x error-number entity."""
    message_code = _message_code(code)
    text = error_number_text(code)
    if message_code is None or text is None:
        return None
    return f"{message_code:03d} - {text}"


def error_code_attributes(code: float | str | None) -> dict[str, str | bool] | None:
    """Warning flag and vendor remediation texts for a message or error code."""
    message_code = _message_code(code)
    if message_code is None:
        return None
    info = get_error_code_info(message_code)
    if info is None:
        return None
    attributes: dict[str, str | bool] = {"warning": info.is_warning}
    if info.user_description:
        attributes["user_description"] = info.user_description
    if info.service_description:
        attributes["service_description"] = info.service_description
    return attributes


def format_internal_message(code: float | str | None) -> str | None:
    """Return a stable state string for the internal message entity."""
    text = internal_message_text(code)
    if text is None:
        return None
    message_code = _message_code(code)
    if message_code is None:  # pragma: no cover - internal_message_text already answered for this code
        return None
    return f"{message_code:03d} - {text}"
