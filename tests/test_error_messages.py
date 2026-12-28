"""Tests for actionable error classification and messages."""

from __future__ import annotations

import socket

import pytest
from idm_heatpump import IdmConnectionError, IdmDeviceError, IdmModbusError, IdmTransportError

from custom_components.idm_heatpump import error_messages
from custom_components.idm_heatpump.error_messages import (
    MODBUS_EXCEPTION_NAMES,
    classify_communication_error,
    classify_web_error,
    classify_write_error,
    friendly_web_error,
    friendly_write_error,
    modbus_exception_code,
    scoped_issue_id,
    web_error_chain_names,
    write_error_detail,
    write_error_placeholders,
)


@pytest.mark.parametrize(
    ("error", "issue_id"),
    [
        (socket.gaierror("getaddrinfo failed"), "host_not_found"),
        (IdmConnectionError("WinError 10061 actively refused"), "modbus_connection_refused"),
        (IdmConnectionError("WinError 10060 timeout"), "modbus_timeout"),
        (IdmDeviceError("no response from slave 1"), "wrong_slave_id"),
        (IdmDeviceError("unsupported function"), "incompatible_firmware"),
    ],
)
def test_classifies_common_communication_variants(error: Exception, issue_id: str) -> None:
    assert classify_communication_error(error) == issue_id


@pytest.mark.parametrize(
    ("error", "issue_id"),
    [
        (socket.gaierror("name resolution failed"), "web_host_not_found"),
        (ConnectionRefusedError("connection refused"), "web_connection_refused"),
        (TimeoutError("request timed out"), "web_timeout"),
        (ValueError("invalid JSON response"), "web_invalid_response"),
        (RuntimeError("unexpected web failure"), "web_supplement_failed"),
    ],
)
def test_classifies_web_errors(error: Exception, issue_id: str) -> None:
    assert classify_web_error(error) == issue_id
    assert "Navigator" in friendly_web_error(issue_id, "192.0.2.103")


@pytest.mark.parametrize(
    ("error", "translation_key"),
    [
        (IdmConnectionError("connection lost"), "write_connection_failed"),
        (ValueError("value out of range"), "write_out_of_range"),
        (PermissionError("register is read only"), "write_read_only"),
        (IdmDeviceError("Illegal Data Address exception_code=2"), "write_not_supported"),
        (ValueError("cannot encode invalid value"), "write_invalid_value"),
        (RuntimeError("unknown failure"), "write_failed"),
        (
            RuntimeError("Writing pv_surplus is still paused: 3.2 s of the 5 s write cooldown remain"),
            "write_cooldown_active",
        ),
        (
            ValueError("EEPROM-sensitive register 'hc_c_room_setpoint_heat_normal' was written too recently"),
            "write_eeprom_blocked",
        ),
        (
            ValueError("Register 'hc_c_room_setpoint_heat_normal' is not available for detected model Navigator 10"),
            "write_not_supported",
        ),
        # Local refusals idm-heatpump-api 2.17.0 added. Both are guards in
        # front of the wire; reported as write_failed they read as a
        # controller that "rejected the value".
        (
            ValueError("EEPROM-sensitive register 'hc_a_heating_curve' already has a write in progress"),
            "write_eeprom_blocked",
        ),
        (
            ValueError(
                "Register 'hc_a_ext_room_temp' differs from the detected model's definition: "
                "Navigator 10 has FLOAT at holding address 1364, got UCHAR at holding address 1364"
            ),
            "write_not_supported",
        ),
        (
            IdmModbusError("Modbus write at address 1405 failed: refused (exception_code=4)"),
            "write_rejected_by_device",
        ),
        (
            IdmModbusError("Modbus write at address 1405 failed: busy (exception_code=6)"),
            "write_rejected_by_device",
        ),
        # A gateway exception means no device was reached. Reported as a
        # controller rejection it raised the "register write rejected" repair
        # and its GLT-permission advice for a write nobody refused, while a
        # proxy's circuit breaker answered every request with 0x0B
        # (Xerolux/modbridge#278).
        (
            IdmDeviceError(
                "Modbus write at address 76 failed: write_registers(76, [0, 0]): "
                "Modbus Exception 0x0b for function code 0x10 (exception_code=11)",
                exception_code=11,
            ),
            "write_connection_failed",
        ),
        (IdmModbusError("Modbus write at address 76 failed: no path (exception_code=10)"), "write_connection_failed"),
        (
            IdmTransportError("Modbus write at address 76 failed: target silent (exception_code=11)"),
            "write_connection_failed",
        ),
        (
            IdmDeviceError("Modbus write at address 1405 failed: unsupported function (exception_code=1)"),
            "write_rejected_by_device",
        ),
    ],
)
def test_classifies_write_errors(error: Exception, translation_key: str) -> None:
    assert classify_write_error(error) == translation_key
    assert friendly_write_error(translation_key, "test_register")


@pytest.mark.parametrize(
    ("error", "issue_id"),
    [
        (
            IdmTransportError("Modbus read at address 74 failed: Modbus Exception 0x0b (exception_code=11)"),
            "modbus_timeout",
        ),
        (
            IdmDeviceError("Modbus read at address 74 failed: no path (exception_code=10)", exception_code=10),
            "modbus_timeout",
        ),
    ],
)
def test_gateway_exceptions_are_connection_failures_for_reads(error: Exception, issue_id: str) -> None:
    """A gateway that reached no device is an outage, not an unsupported register."""
    from custom_components.idm_heatpump.error_messages import friendly_communication_error

    assert classify_communication_error(error) == issue_id
    text = friendly_communication_error(issue_id, "192.0.2.20", 502, error)
    assert "192.0.2.20:502" in text
    assert "gateway or proxy" in text
    assert MODBUS_EXCEPTION_NAMES[modbus_exception_code(error)] in text
    assert "The controller was not reached" in text


class _TranslatedCooldownError(Exception):
    """Stand-in for HomeAssistantError(translation_key=...)."""

    translation_key = "write_cooldown_active"


def test_write_cooldown_error_is_recognized_by_translation_key() -> None:
    assert classify_write_error(_TranslatedCooldownError("write_cooldown_active")) == "write_cooldown_active"
    assert "cooldown" in friendly_write_error("write_cooldown_active", "pv_surplus")


class TestWriteErrorDetail:
    """A write failure has to carry its reason all the way into the message.

    Before #237 the technical reason lived only behind ``logger: debug``, so a
    bug report filed at default log level said nothing beyond "write failed".
    """

    def test_reads_back_the_modbus_exception_code(self) -> None:
        error = IdmDeviceError("Modbus write at address 1405 failed: refused (exception_code=4)")
        assert modbus_exception_code(error) == 4
        detail = write_error_detail(error)
        assert "Modbus exception code 4" in detail
        assert "Server Device Failure" in detail

    def test_plain_errors_have_no_code(self) -> None:
        assert modbus_exception_code(ValueError("nope")) is None
        assert write_error_detail(ValueError("nope")) == "ValueError: nope"

    def test_detail_is_bounded(self) -> None:
        detail = write_error_detail(ValueError("x" * 500))
        assert len(detail) <= 200

    def test_placeholders_carry_the_detail(self) -> None:
        placeholders = write_error_placeholders("hc_c_room_setpoint_heat_normal", ValueError("nope"))
        assert placeholders["register"] == "hc_c_room_setpoint_heat_normal"
        assert placeholders["detail"] == "ValueError: nope"

    def test_placeholders_stay_valid_without_an_error(self) -> None:
        placeholders = write_error_placeholders("hc_c_room_setpoint_heat_normal")
        assert set(placeholders) == {"register", "detail"}


def test_scoped_issue_id_embeds_entry_id() -> None:
    assert scoped_issue_id("entry-1", "web_pin_missing") == "web_pin_missing_entry-1"


def test_scoped_issue_id_differs_across_entries() -> None:
    """Two heat pumps hitting the same condition must not collide in the issue registry."""
    first = scoped_issue_id("entry-1", "web_pin_missing")
    second = scoped_issue_id("entry-2", "web_pin_missing")
    assert first != second


def test_scoped_issue_id_falls_back_without_entry_id() -> None:
    assert scoped_issue_id(None, "web_pin_missing") == "web_pin_missing"


def test_unknown_connection_failure_gets_the_generic_connect_explanation() -> None:
    """An error without any recognized marker falls through to the generic text."""
    err = Exception("mystery transport failure")
    issue_id = error_messages.classify_communication_error(err)
    text = error_messages.friendly_communication_error(issue_id, "192.0.2.9", 502, err)
    assert "could not connect" in text
    assert "192.0.2.9:502" in text


def test_exception_code_attribute_is_read_directly() -> None:
    err = Exception("write refused")
    err.exception_code = 3
    assert error_messages.modbus_exception_code(err) == 3


def test_write_protection_refusal_is_classified_by_translation_key() -> None:
    """The protection names itself instead of falling through to a generic failure.

    Without this case the background write log blamed the source sensor or the
    integration configuration for a write the protection had refused on purpose.
    """
    from homeassistant.exceptions import HomeAssistantError

    err = HomeAssistantError(translation_domain="idm_heatpump", translation_key="write_protection_active")
    assert error_messages.classify_write_error(err) == "write_protection_active"
    assert "write protection" in error_messages.friendly_write_error("write_protection_active", "hc_a_room_temp")


class TestWebErrorChainNames:
    """Web error paths log only class names, never exception messages.

    The web clients connect with the authentication code in the request URL,
    so a rejected handshake arrives as a web error raised from an HTTP error
    whose message prints that URL. Rendering the chain must stay confined to
    class names or a log line would carry the web PIN.
    """

    def test_explicit_cause_chain_renders_class_names_only(self) -> None:
        try:
            try:
                raise OSError("403, message='Invalid response status', url='ws://192.0.2.1:61220/?auth_code=135791'")
            except OSError as cause:
                raise RuntimeError("web_history_no_session") from cause
        except RuntimeError as err:
            names = web_error_chain_names(err)

        assert names == "RuntimeError -> OSError"
        # No message text travels with the names — the URL (and its PIN) stays out.
        assert "auth_code" not in names
        assert "403" not in names

    def test_implicit_context_chain_is_followed_too(self) -> None:
        try:
            try:
                raise OSError("handshake failed")
            except OSError:
                raise RuntimeError("web_history_no_session")  # implicit chaining on purpose
        except RuntimeError as err:
            assert web_error_chain_names(err) == "RuntimeError -> OSError"

    def test_a_single_error_names_only_itself(self) -> None:
        assert web_error_chain_names(ValueError("boom")) == "ValueError"
