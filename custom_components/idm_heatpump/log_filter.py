"""Logging filter for repeated register-failure warnings.

``idm-heatpump-api`` logs a WARNING "Modbus read at address X failed after N
attempts: ..." whenever a request exhausts its retries. For a connection that
is down that happens for the first request of every poll, and the coordinator
announces the outage itself with one line per outage, so the repeated
warnings carry no additional information. They are suppressed entirely.

The library's other register-failure warning - "Register X has failed N
times. Marking as permanently failed." - is deliberately left alone. It is
written once per register and session, and it is the only trace at default
log level of the library no longer reading a register: its entities are
unavailable from then on until the integration is reloaded. Suppressing it
hid exactly that condition while a proxy's circuit breaker answered every
request with an exception (Xerolux/modbridge#278).

All other logging from the library (genuine ERRORs, DEBUG frame dumps, decoding
warnings) is left untouched, and DEBUG-level detail remains available when the
user explicitly enables debug logging.

The pymodbus filter that used to live here went away with the dependency:
``idm-heatpump-api`` 2.0.0 no longer imports pymodbus, so there is no
``pymodbus.logging`` logger to quieten.
"""

from __future__ import annotations

import logging

_LOGGER = logging.getLogger(__name__)

LIBRARY_LOGGER_NAME = "idm_heatpump.client"

# idm-heatpump-api retry-exhaustion warnings ("Modbus read at address X failed
# after N attempts"), emitted from IdmModbusClient._retry_command. While a
# connection is down they repeat for every poll. Suppressed outright: the
# coordinator's outage line and repair issue already report the condition.
_RETRY_EXHAUSTION_MARKERS: tuple[str, ...] = ("failed after",)


class _LibraryIllegalAddressFilter(logging.Filter):
    """Drop idm-heatpump-api retry-exhaustion warnings that repeat while a connection is down.

    Matches the WARNING records the library emits when a request exhausts its
    retries ("Modbus read at address X failed after N attempts"). The warning
    that a register was marked permanently failed passes: it fires once per
    register and tells the user why an entity stays unavailable.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno < logging.WARNING:
            return True
        message = record.getMessage()
        for marker in _RETRY_EXHAUSTION_MARKERS:
            if marker in message:
                return False
        return True


_INSTALLED = False


def install_library_log_filter() -> None:
    """Install the log filter once on the ``idm-heatpump-api`` logger.

    Safe to call multiple times: the filter is added only once even if the
    integration is reloaded. This keeps the global logger clean across HA
    restarts without stacking duplicate filters.

    Suppresses the retry-exhaustion WARNINGs that repeat with every poll of a
    down connection so they do not flood the log.
    """
    global _INSTALLED
    if _INSTALLED:
        return
    logging.getLogger(LIBRARY_LOGGER_NAME).addFilter(_LibraryIllegalAddressFilter())
    _INSTALLED = True
    _LOGGER.debug(
        "Installed the idm-heatpump-api noise filter (suppressing repeated retry-exhaustion WARNINGs)",
    )
