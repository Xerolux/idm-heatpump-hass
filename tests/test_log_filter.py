"""Tests for the idm-heatpump-api logging noise filter.

The pymodbus filter went away with the dependency: idm-heatpump-api 2.0.0 no
longer imports pymodbus, so there is no ``pymodbus.logging`` logger to quieten.
"""

from __future__ import annotations

import logging
import traceback

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.idm_heatpump.log_filter import (
    INTEGRATION_LOGGER_NAME,
    LIBRARY_LOGGER_NAME,
    _LibraryIllegalAddressFilter,
    _WebPinRedactionFilter,
    install_library_log_filter,
)


def _make_record(
    message: str,
    level: int = logging.ERROR,
    name: str = LIBRARY_LOGGER_NAME,
    exc_info: tuple[type[BaseException], BaseException, object] | None = None,
) -> logging.LogRecord:
    return logging.LogRecord(
        name=name,
        level=level,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=exc_info,
    )


class TestInstallPymodbusLogFilter:
    def setup_method(self) -> None:
        # Reset the global installed flag and clear filters before each test
        # so we don't see state leaked from async_setup() calls in other tests.
        import custom_components.idm_heatpump.log_filter as mod

        mod._INSTALLED = False
        for logger_name in (LIBRARY_LOGGER_NAME,):
            logging.getLogger(logger_name).filters.clear()

    def teardown_method(self) -> None:
        # Reset the global installed flag and remove any filters we added
        # so each test starts from a clean state.
        import custom_components.idm_heatpump.log_filter as mod

        mod._INSTALLED = False
        for logger_name in (LIBRARY_LOGGER_NAME,):
            logging.getLogger(logger_name).filters.clear()

    def test_installs_filter_on_library_logger(self) -> None:
        logger = logging.getLogger(LIBRARY_LOGGER_NAME)
        assert not any(isinstance(f, _LibraryIllegalAddressFilter) for f in logger.filters)
        install_library_log_filter()
        assert any(isinstance(f, _LibraryIllegalAddressFilter) for f in logger.filters)

    def test_is_idempotent(self) -> None:
        install_library_log_filter()
        install_library_log_filter()
        install_library_log_filter()
        library_logger = logging.getLogger(LIBRARY_LOGGER_NAME)
        assert len([f for f in library_logger.filters if isinstance(f, _LibraryIllegalAddressFilter)]) == 1


class TestLibraryIllegalAddressFilter:
    @pytest.mark.parametrize(
        "message",
        [
            # idm-heatpump-api _retry_command WARNING on retry exhaustion
            "Modbus read at address 1000 failed after 3 attempts: Modbus Error: ...",
            "Modbus write at address 1200 failed after 1 attempts: ...",
        ],
    )
    def test_drops_repeated_register_failure_warnings(self, message: str) -> None:
        filt = _LibraryIllegalAddressFilter()
        record = _make_record(message, level=logging.WARNING, name=LIBRARY_LOGGER_NAME)
        assert filt.filter(record) is False

    @pytest.mark.parametrize(
        "message",
        [
            # The one line per register that says the library stopped reading
            # it. Dropping it hid why entities stayed unavailable after a
            # proxy outage (Xerolux/modbridge#278).
            "Register cascade_temp (address 1200) has failed 3 times. Marking as permanently failed.",
            # Genuine connection-loss warning must still surface
            "Connection lost while reading group at address 1000",
            "Connection lost during individual read of outdoor_temp (address 1000)",
            # Decoding failures are actionable
            "Decoding failed for register outdoor_temp (address 1000): bad value",
            # Incomplete data warnings
            "Incomplete data for register outdoor_temp (address 1000)",
            "Some unrelated library warning",
        ],
    )
    def test_passes_through_other_warnings(self, message: str) -> None:
        filt = _LibraryIllegalAddressFilter()
        record = _make_record(message, level=logging.WARNING, name=LIBRARY_LOGGER_NAME)
        assert filt.filter(record) is True

    @pytest.mark.parametrize("level", [logging.DEBUG, logging.INFO])
    def test_passes_through_below_warning(self, level: int) -> None:
        # DEBUG/INFO records (e.g. isolation notices) must flow through so they
        # remain visible when a user enables debug logging.
        filt = _LibraryIllegalAddressFilter()
        record = _make_record(
            "Register cascade_temp failed after 1 attempts",
            level=level,
            name=LIBRARY_LOGGER_NAME,
        )
        assert filt.filter(record) is True


#: An intentional fake from the sensitive-data allowlist, never a real PIN.
_PIN = "135791"
#: What aiohttp prints when a controller rejects the WebSocket upgrade: the
#: request URL carries the web PIN as ``auth_code``.
_HANDSHAKE_MESSAGE = f"403, message='Invalid response status', url='ws://192.0.2.1:61220/?auth_code={_PIN}'"


def _chained_web_error() -> HomeAssistantError:
    """A web error raised from an aiohttp handshake error, as the library does."""
    try:
        try:
            raise OSError(_HANDSHAKE_MESSAGE)
        except OSError as cause:
            raise HomeAssistantError("web_history_no_session") from cause
    except HomeAssistantError as err:
        return err


class TestWebPinRedactionFilter:
    """The web PIN travels in the WebSocket URL; it must never reach the log."""

    def test_replaces_the_auth_code_in_a_message(self) -> None:
        record = _make_record(_HANDSHAKE_MESSAGE, level=logging.DEBUG, name="custom_components.idm_heatpump.web_data")
        assert _WebPinRedactionFilter().filter(record) is True
        rendered = record.getMessage()
        assert _PIN not in rendered
        assert "auth_code=**REDACTED**" in rendered
        # Host and port stay: they are what an owner needs to find the wrong port.
        assert "192.0.2.1:61220" in rendered

    @pytest.mark.parametrize(
        "message",
        [
            "url='ws://192.0.2.1:61220/?auth_code=135791'",
            "auth_code=9876543",
            "auth_code=%31%32%33'",
            "auth_code=abc-def&other=1",
            "url=http://192.0.2.1/?auth_code=135791&x=1",
        ],
    )
    def test_masks_every_url_encoded_shape(self, message: str) -> None:
        record = _make_record(message, level=logging.DEBUG)
        _WebPinRedactionFilter().filter(record)
        rendered = record.getMessage()
        assert "**REDACTED**" in rendered
        assert "135791" not in rendered
        assert "9876543" not in rendered
        assert "%31%32" not in rendered
        assert "abc-def" not in rendered
        # A following parameter survives the redaction.
        assert ("&other=1" in rendered) or ("other=1" not in message)

    def test_redacts_inside_a_logged_exception_chain(self) -> None:
        error = _chained_web_error()
        record = _make_record("Technical Navigator web error", level=logging.DEBUG, exc_info=(type(error), error, None))
        _WebPinRedactionFilter().filter(record)
        rendered = "".join(traceback.format_exception(*record.exc_info))
        assert _PIN not in rendered
        assert "**REDACTED**" in rendered
        # The chain itself is intact: the cause still names the handshake failure.
        assert isinstance(error.__cause__, OSError)
        assert "Invalid response status" in str(error.__cause__)

    def test_leaves_unrelated_records_untouched(self) -> None:
        record = _make_record("Register outdoor_temp has failed 3 times.", level=logging.WARNING)
        untouched = _make_record("Register outdoor_temp has failed 3 times.", level=logging.WARNING)
        _WebPinRedactionFilter().filter(record)
        assert record.getMessage() == untouched.getMessage()
        assert record.exc_info is None

    def test_is_installed_on_the_integration_and_the_library_loggers(self) -> None:
        import custom_components.idm_heatpump.log_filter as mod

        mod._INSTALLED = False
        for name in mod._REDACTED_LOGGER_NAMES:
            logging.getLogger(name).filters.clear()
        install_library_log_filter()
        assert set(mod._REDACTED_LOGGER_NAMES) == {INTEGRATION_LOGGER_NAME, "idm_heatpump.web"}
        for name in mod._REDACTED_LOGGER_NAMES:
            assert any(isinstance(f, _WebPinRedactionFilter) for f in logging.getLogger(name).filters), name
        # Idempotent: a reload must not stack filters.
        install_library_log_filter()
        for name in mod._REDACTED_LOGGER_NAMES:
            assert len([f for f in logging.getLogger(name).filters if isinstance(f, _WebPinRedactionFilter)]) == 1


@pytest.mark.asyncio
async def test_a_rejected_handshake_never_reaches_the_log(caplog: pytest.LogCaptureFixture) -> None:
    """End to end through a real aiohttp error: a local server rejects the upgrade.

    This is the case an owner debugs — wrong web PIN or a plain HTTP port —
    and the aiohttp message names the request URL with the PIN in it.
    """
    aiohttp = pytest.importorskip("aiohttp")
    from aiohttp import web

    async def reject(request: web.Request) -> web.Response:
        return web.Response(status=403, text="denied")

    app = web.Application()
    app.router.add_route("GET", "/", reject)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
    captured: list[str] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            captured.append(self.format(record))

    handler = _Capture()
    library_logger = logging.getLogger("idm_heatpump.web")
    library_logger.addHandler(handler)
    library_logger.setLevel(logging.DEBUG)
    redaction = _WebPinRedactionFilter()
    library_logger.addFilter(redaction)
    try:
        session = aiohttp.ClientSession()
        try:
            await session.ws_connect(
                f"ws://127.0.0.1:{port}/?auth_code={_PIN}",
                timeout=aiohttp.ClientWSTimeout(ws_close=1),
            )
            raise AssertionError("the local server must reject the handshake")
        except aiohttp.WSServerHandshakeError as err:
            # The library raises its own error from this one.
            try:
                raise HomeAssistantError("web_history_no_session") from err
            except HomeAssistantError as translated:
                library_logger.debug("Technical Navigator web error", exc_info=translated)
        finally:
            await session.close()
    finally:
        library_logger.removeHandler(handler)
        library_logger.removeFilter(redaction)
        await runner.cleanup()

    joined = "\n".join(captured)
    assert "Invalid response status" in joined, "the handshake failure itself must stay visible"
    assert "WSServerHandshakeError" in joined
    assert f"127.0.0.1:{port}" in joined, "host and port stay for the owner"
    assert _PIN not in joined
    assert f"auth_code={_PIN}" not in joined


def test_pin_filter_handles_mapping_and_objects():
    from yarl import URL

    for msg, args in [
        ("url=%(url)s n=%(n)d", ({"url": "Auth_Code=secret", "n": 2},)),
        ("error=%s", (ValueError("AUTH_CODE=secret"),)),
        ("url=%s", (URL("https://example.invalid/?AUTH_code=secret"),)),
    ]:
        record = logging.LogRecord("test", logging.DEBUG, "", 1, msg, args, None)
        assert _WebPinRedactionFilter().filter(record)
        assert "secret" not in record.getMessage()
        assert "**REDACTED**" in record.getMessage()


class _SealedArgsError(Exception):
    """An exception whose ``args`` refuse reassignment, like aiohttp's internals."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.detail = message

    def __setattr__(self, name: str, value: object) -> None:
        if name == "args":
            raise AttributeError("args are read-only")
        super().__setattr__(name, value)


class _SubstitutableRequestInfo:
    """Namedtuple-shaped stand-in: ``_replace`` builds a changed copy."""

    def __init__(self, real_url: str) -> None:
        self.real_url = real_url

    def _replace(self, **changes: object) -> _SubstitutableRequestInfo:
        return type(self)(**changes)  # type: ignore[arg-type]


class _SealedRequestInfoError(Exception):
    """An error exposing ``request_info`` as a read-only attribute."""

    def __init__(self, request_info: _SubstitutableRequestInfo) -> None:
        super().__init__("handshake failed")
        self._request_info = request_info

    @property
    def request_info(self) -> _SubstitutableRequestInfo:
        return self._request_info


class TestRedactionGuards:
    """The filter runs inside logging calls, so every rewrite guard must keep
    it from raising while the record itself still gets masked."""

    def test_an_exception_that_refuses_arg_rewriting_does_not_break_the_filter(self) -> None:
        error = _SealedArgsError(_HANDSHAKE_MESSAGE)
        record = _make_record("Technical Navigator web error", level=logging.DEBUG, exc_info=(type(error), error, None))

        assert _WebPinRedactionFilter().filter(record) is True

        # The sealed exception keeps its own args — the in-place rewrite failed.
        assert error.args == (_HANDSHAKE_MESSAGE,)
        # But the rendered traceback text is masked anyway.
        assert record.exc_text is not None
        assert _PIN not in record.exc_text
        assert "auth_code=**REDACTED**" in record.exc_text

    def test_a_request_info_that_refuses_replacement_is_reported_at_debug_level(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        request_info = _SubstitutableRequestInfo(f"url='ws://192.0.2.1:61220/?auth_code={_PIN}'")
        error = _SealedRequestInfoError(request_info)
        record = _make_record("Technical Navigator web error", level=logging.DEBUG, exc_info=(type(error), error, None))

        with caplog.at_level(logging.DEBUG, logger="custom_components.idm_heatpump.log_filter"):
            assert _WebPinRedactionFilter().filter(record) is True

        # The original URL survives on the exception; only the swap was refused.
        assert error.request_info.real_url == request_info.real_url
        assert any("Could not redact the request URL" in message for message in caplog.messages)

    def test_a_record_that_fails_to_render_is_replaced_with_a_redacted_placeholder(self) -> None:
        record = logging.LogRecord(
            LIBRARY_LOGGER_NAME,
            logging.DEBUG,
            __file__,
            1,
            "%(auth_code)s needs a mapping",
            ("positional",),
            None,
        )

        assert _WebPinRedactionFilter().filter(record) is True

        assert record.getMessage() == "**REDACTED**"
        assert record.args == ()
