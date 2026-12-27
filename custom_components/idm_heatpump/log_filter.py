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
import re

_LOGGER = logging.getLogger(__name__)

LIBRARY_LOGGER_NAME = "idm_heatpump.client"
INTEGRATION_LOGGER_NAME = "custom_components.idm_heatpump"

# Loggers whose records may carry the controller's WebSocket URL: the
# integration's own tree and the library's web client. The retry-exhaustion
# filter stays on ``idm_heatpump.client`` alone.
_REDACTED_LOGGER_NAMES: tuple[str, ...] = (INTEGRATION_LOGGER_NAME, "idm_heatpump.web")

# The library opens the controller's WebSocket as
# ``ws://<host>:<port>/?auth_code=<PIN>``. aiohttp prints that URL in every
# handshake error ("403, message='...', url='ws://…/?auth_code=…'"), and a
# rejected PIN is exactly the case an owner debugs. The query value runs to
# the next ``&``, a quote, a closing bracket or the end of the string; the
# PIN arrives percent-encoded, so the character class is deliberately wide.
_AUTH_CODE_PATTERN = re.compile(r"(auth_code=)[^&\s'\"\]\)>]+", re.IGNORECASE)
_REDACTED = r"\1**REDACTED**"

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


class _WebPinRedactionFilter(logging.Filter):
    """Replace the web PIN with ``**REDACTED**`` wherever a record carries it.

    ``exc_info`` logging re-raises nothing: the traceback text is rendered
    from the exception objects, so the objects themselves are rewritten — the
    message of every exception in the chain (``__cause__`` and ``__context__``)
    and, for an aiohttp response error, the request URL it reports. The
    record's own message is rewritten last. Nothing is dropped: an owner who
    enables debug logging still sees where the handshake failed, the host and
    the port.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        exc_info = record.exc_info
        # ``exc_info`` is a (type, value, traceback) tuple, or ``False``/``None``.
        if isinstance(exc_info, tuple) and len(exc_info) == 3 and isinstance(exc_info[1], BaseException):
            for err in _exception_chain(exc_info[1]):
                _redact_exception(err)
            # Some exceptions expose read-only args or render additional fields.
            if not record.exc_text:
                record.exc_text = logging.Formatter().formatException(exc_info)
        _redact_record_message(record)
        return True


def _exception_chain(err: BaseException | None) -> list[BaseException]:
    """Return an exception and everything it was raised from or during, without cycles."""
    chain: list[BaseException] = []
    seen: set[int] = set()
    link = err
    while link is not None and id(link) not in seen and len(chain) < 32:
        chain.append(link)
        seen.add(id(link))
        link = link.__cause__ or link.__context__
    return chain


def _redact_exception(err: BaseException) -> None:
    """Rewrite the messages and reported URL of one exception in place.

    A filter runs inside the logging call of the code it observes, so it must
    never raise. aiohttp's ``ClientResponseError.__str__`` does not read
    ``args``: it prints ``request_info.real_url``, and ``RequestInfo`` is a
    tuple. So the redaction replaces the exception's ``request_info``
    attribute with a redacted copy instead of editing the tuple; ``args`` is
    rewritten when its first element is text. The guards are a narrow
    ``(AttributeError, TypeError, ValueError)`` on purpose: an object that
    refuses the assignment keeps its message, and the record's own text is
    still rewritten.
    """
    args = getattr(err, "args", ())
    if args and isinstance(args[0], str) and _AUTH_CODE_PATTERN.search(args[0]):
        try:
            err.args = (_AUTH_CODE_PATTERN.sub(_REDACTED, args[0]), *args[1:])
        except (AttributeError, TypeError, ValueError):
            pass
    request_info = getattr(err, "request_info", None)
    real_url = getattr(request_info, "real_url", None)
    replace = getattr(request_info, "_replace", None)
    if real_url is None or not callable(replace) or not _AUTH_CODE_PATTERN.search(str(real_url)):
        return
    try:
        redacted_url = type(real_url)(_AUTH_CODE_PATTERN.sub(_REDACTED, str(real_url)))
        err.request_info = replace(real_url=redacted_url)  # type: ignore[attr-defined]
    except (AttributeError, TypeError, ValueError):
        _LOGGER.debug("Could not redact the request URL of a %s", type(err).__name__)


def _redact_record_message(record: logging.LogRecord) -> None:
    """Mask after interpolation to support mappings, URLs and exceptions."""
    try:
        message = record.getMessage()
    except Exception:  # noqa: BLE001 - custom formatters must not defeat the filter
        record.msg, record.args = "**REDACTED**", ()
    else:
        if _AUTH_CODE_PATTERN.search(message):
            record.msg, record.args = _AUTH_CODE_PATTERN.sub(_REDACTED, message), ()
    if record.exc_text:
        record.exc_text = _AUTH_CODE_PATTERN.sub(_REDACTED, record.exc_text)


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
    for logger_name in _REDACTED_LOGGER_NAMES:
        logging.getLogger(logger_name).addFilter(_WebPinRedactionFilter())
    _INSTALLED = True
    _LOGGER.debug(
        "Installed the idm-heatpump-api noise filter (suppressing repeated retry-exhaustion WARNINGs)",
    )
