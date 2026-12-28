"""Tests for IdmModbusClient."""

import struct
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from idm_heatpump import (
    DataType,
    IdmConnectionError,
    IdmDeviceError,
    IdmModbusClient,
    IdmModbusError,
    IdmTransportError,
    RegisterDef,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _stub_transport():
    """Return a stand-in transport.

    Since idm-heatpump-api 2.0.0 the built-in Modbus TCP transport lives behind
    the optional ``[pymodbus]`` extra, which this integration does not install:
    it injects its own tmodbus-backed transport. A client built without one
    therefore raises ImportError, so these tests pass a stub.
    """
    from idm_heatpump.transport import IdmModbusTransport

    transport = AsyncMock(spec=IdmModbusTransport)
    transport.connected = True
    transport.read_input_registers.return_value = []
    transport.read_holding_registers.return_value = []
    transport.write_registers.return_value = None
    return transport


def _client(*args, **kwargs):
    """Build an IdmModbusClient with an injected transport by default."""
    kwargs.setdefault("transport", _stub_transport())
    return IdmModbusClient(*args, **kwargs)


@pytest.fixture(autouse=True)
def _instant_retry_backoff(monkeypatch):
    """Run the API's retry loop without its real waits.

    Its backoff is seconds long by design; these tests only care about how many
    attempts happen and what comes back, and one of them spent three seconds
    asleep — most of this module's runtime.
    """
    import idm_heatpump.client as client_module

    monkeypatch.setattr(client_module, "RETRY_BACKOFF_BASE", 0.0, raising=False)


@pytest.fixture
def client_and_tcp(mock_modbus_client):
    return mock_modbus_client


def _make_reg(address, datatype, name="reg", writable=False, multiplier=1.0, min_val=None, max_val=None):
    return RegisterDef(
        address=address,
        datatype=datatype,
        name=name,
        writable=writable,
        multiplier=multiplier,
        min_val=min_val,
        max_val=max_val,
    )


def _mock_read_result(registers):
    """Return raw register words (API 1.0 transport contract).

    Transports return ``list[int]`` directly, not pymodbus response objects,
    so the helper just returns the list the test wants the transport to yield.
    """
    return list(registers)


# ---------------------------------------------------------------------------
# RegisterDef
# ---------------------------------------------------------------------------


class TestRegisterDef:
    def test_float_size(self):
        reg = _make_reg(1000, DataType.FLOAT, "f")
        assert reg.size == 2

    def test_non_float_size(self):
        for dt in [DataType.UCHAR, DataType.INT8, DataType.INT16, DataType.UINT16, DataType.BOOL]:
            reg = _make_reg(1000, dt)
            assert reg.size == 1


# ---------------------------------------------------------------------------
# decode_value
# ---------------------------------------------------------------------------


class TestDecodeValue:
    def setup_method(self):
        self.client = _client("127.0.0.1")

    def test_float(self):
        raw = struct.pack("<f", 25.5)
        low, high = struct.unpack("<HH", raw)
        reg = _make_reg(0, DataType.FLOAT)
        assert self.client.decode_value([low, high], reg) == 25.5

    def test_float_nan_returns_none(self):
        raw = struct.pack("<f", float("nan"))
        low, high = struct.unpack("<HH", raw)
        reg = _make_reg(0, DataType.FLOAT)
        assert self.client.decode_value([low, high], reg) is None

    def test_float_with_multiplier(self):
        raw = struct.pack("<f", 10.0)
        low, high = struct.unpack("<HH", raw)
        reg = _make_reg(0, DataType.FLOAT, multiplier=2.0)
        assert self.client.decode_value([low, high], reg) == 20.0

    def test_uchar(self):
        reg = _make_reg(0, DataType.UCHAR)
        assert self.client.decode_value([42], reg) == 42

    def test_uchar_high_byte_masked(self):
        reg = _make_reg(0, DataType.UCHAR)
        assert self.client.decode_value([0x01FF], reg) == 255

    def test_int8_positive(self):
        reg = _make_reg(0, DataType.INT8)
        assert self.client.decode_value([50], reg) == 50

    def test_int8_negative(self):
        reg = _make_reg(0, DataType.INT8)
        assert self.client.decode_value([0xFF], reg) == -1

    def test_int16_positive(self):
        reg = _make_reg(0, DataType.INT16)
        assert self.client.decode_value([1000], reg) == 1000

    def test_int16_negative(self):
        reg = _make_reg(0, DataType.INT16)
        assert self.client.decode_value([0xFFFF], reg) == -1

    def test_uint16(self):
        reg = _make_reg(0, DataType.UINT16)
        assert self.client.decode_value([65000], reg) == 65000

    def test_bool_true(self):
        reg = _make_reg(0, DataType.BOOL)
        assert self.client.decode_value([1], reg) is True

    def test_bool_false(self):
        reg = _make_reg(0, DataType.BOOL)
        assert self.client.decode_value([0], reg) is False

    def test_bool_odd_value(self):
        reg = _make_reg(0, DataType.BOOL)
        assert self.client.decode_value([3], reg) is True

    def test_float_not_enough_registers(self):
        reg = _make_reg(0, DataType.FLOAT)
        with pytest.raises(ValueError):
            self.client.decode_value([1], reg)


# ---------------------------------------------------------------------------
# encode_value
# ---------------------------------------------------------------------------


class TestEncodeValue:
    def setup_method(self):
        self.client = _client("127.0.0.1")

    def test_float_roundtrip(self):
        reg = _make_reg(0, DataType.FLOAT, writable=True)
        encoded = self.client.encode_value(25.5, reg)
        assert len(encoded) == 2
        decoded = self.client.decode_value(encoded, reg)
        assert decoded == 25.5

    def test_uchar(self):
        reg = _make_reg(0, DataType.UCHAR, writable=True)
        assert self.client.encode_value(5, reg) == [5]

    def test_uchar_max_value(self):
        reg = _make_reg(0, DataType.UCHAR, writable=True)
        assert self.client.encode_value(255, reg) == [255]

    def test_int8_negative(self):
        reg = _make_reg(0, DataType.INT8, writable=True)
        assert self.client.encode_value(-1, reg) == [255]

    def test_int16_negative(self):
        reg = _make_reg(0, DataType.INT16, writable=True)
        assert self.client.encode_value(-1, reg) == [65535]

    def test_uint16(self):
        reg = _make_reg(0, DataType.UINT16, writable=True)
        assert self.client.encode_value(1000, reg) == [1000]

    def test_bool_true(self):
        reg = _make_reg(0, DataType.BOOL, writable=True)
        assert self.client.encode_value(True, reg) == [1]

    def test_bool_false(self):
        reg = _make_reg(0, DataType.BOOL, writable=True)
        assert self.client.encode_value(False, reg) == [0]


# ---------------------------------------------------------------------------
# read_register
# ---------------------------------------------------------------------------


class TestReadRegister:
    async def test_read_float(self, client_and_tcp):
        client, tcp = client_and_tcp
        raw = struct.pack("<f", 25.5)
        low, high = struct.unpack("<HH", raw)
        tcp.read_input_registers.return_value = _mock_read_result([low, high])

        reg = _make_reg(1000, DataType.FLOAT)
        val = await client.read_register(reg)
        assert val == 25.5
        tcp.read_input_registers.assert_called_once()

    async def test_read_uchar(self, client_and_tcp):
        client, tcp = client_and_tcp
        tcp.read_input_registers.return_value = _mock_read_result([7])
        reg = _make_reg(1000, DataType.UCHAR)
        assert await client.read_register(reg) == 7

    async def test_heat_sink_flow_rate_is_word_swapped_float32(self, client_and_tcp):
        """Discussion #516: 1072 serves a word-swapped FLOAT32, not UCHAR.

        Raw words [0x999A, 0x4207] are 33.9 L/min; UCHAR decoding used to
        read one byte of the low word (0x9A = 154). The register must come
        from the real map so this doubles as a pin-level contract test.
        """
        from idm_heatpump.registers import get_register

        client, tcp = client_and_tcp
        tcp.read_input_registers.return_value = _mock_read_result([0x999A, 0x4207])
        reg = get_register("heat_sink_flow_rate")
        assert reg.address == 1072
        assert reg.datatype == DataType.FLOAT
        assert await client.read_register(reg) == 33.9

    async def test_smart_grid_status_no_value_sentinel_passes_the_validated_read(self, client_and_tcp, caplog):
        """Issue #894: a Navigator 10 answers 255 on register 90 for as long as the
        utility lock program is enabled. The real map declares 255 as the UCHAR
        "no value" sentinel, so the validated poll hands it to the unused-register
        rule instead of dropping it with a warning on every read. A value that is
        neither a state nor the sentinel is still rejected."""
        import logging

        from idm_heatpump.registers import get_register

        client, tcp = client_and_tcp
        reg = get_register("smart_grid_status")
        assert reg.address == 90

        with caplog.at_level(logging.WARNING, logger="idm_heatpump.client"):
            tcp.read_input_registers.return_value = _mock_read_result([255])
            assert await client.read_batch([reg]) == {"smart_grid_status": 255}
        assert client.get_register_outcomes()["smart_grid_status"]["status"] == "ok"
        assert not [record for record in caplog.records if "smart_grid_status" in record.getMessage()]

        tcp.read_input_registers.return_value = _mock_read_result([3])
        assert await client.read_batch([reg]) == {}
        assert client.get_register_outcomes()["smart_grid_status"]["status"] == "suspect"

    async def test_read_reconnects_when_disconnected(self, client_and_tcp):
        client, tcp = client_and_tcp
        tcp.connected = False
        tcp.read_input_registers.return_value = _mock_read_result([42])
        reg = _make_reg(1000, DataType.UCHAR)
        with patch.object(client, "connect", new=AsyncMock()):
            tcp.connected = True
            client._client = tcp
            await client.read_register(reg)
            # connect called because connected was False at start
            # (connect mock resets state so we just check it didn't raise)

    async def test_read_raises_on_modbus_error(self, client_and_tcp):
        client, tcp = client_and_tcp
        # API 1.0 transport contract: device errors surface as exceptions.
        tcp.read_input_registers.side_effect = IdmDeviceError("device error")
        reg = _make_reg(1000, DataType.UCHAR)
        with pytest.raises(IdmModbusError):
            await client.read_register(reg)


# ---------------------------------------------------------------------------
# write_register
# ---------------------------------------------------------------------------


class TestWriteRegister:
    async def test_write_float(self, client_and_tcp):
        client, tcp = client_and_tcp
        # API 1.0 transport contract: successful writes return None (no
        # response object); the default fixture already sets this.

        reg = _make_reg(1000, DataType.FLOAT, writable=True)
        await client.write_register(reg, 25.5)
        tcp.write_registers.assert_called_once()

    async def test_write_readonly_raises(self, client_and_tcp):
        client, _ = client_and_tcp
        reg = _make_reg(1000, DataType.UCHAR, writable=False)
        with pytest.raises(ValueError, match="read-only"):
            await client.write_register(reg, 5)

    async def test_write_below_min_raises(self, client_and_tcp):
        client, _ = client_and_tcp
        reg = _make_reg(1000, DataType.UINT16, writable=True, min_val=10.0)
        with pytest.raises(ValueError, match="minimum"):
            await client.write_register(reg, 5)

    async def test_write_above_max_raises(self, client_and_tcp):
        client, _ = client_and_tcp
        reg = _make_reg(1000, DataType.UINT16, writable=True, max_val=100.0)
        with pytest.raises(ValueError, match="maximum"):
            await client.write_register(reg, 200)

    async def test_write_modbus_error_raises(self, client_and_tcp):
        client, tcp = client_and_tcp
        # API 1.0 transport contract: device write errors raise.
        tcp.write_registers.side_effect = IdmDeviceError("write error")
        reg = _make_reg(1000, DataType.UCHAR, writable=True)
        with pytest.raises(IdmModbusError):
            await client.write_register(reg, 1)


# ---------------------------------------------------------------------------
# read_batch
# ---------------------------------------------------------------------------


class TestReadBatch:
    async def test_empty_batch(self, client_and_tcp):
        client, _ = client_and_tcp
        result = await client.read_batch([])
        assert result == {}

    async def test_batch_contiguous_registers(self, client_and_tcp):
        client, tcp = client_and_tcp
        raw = struct.pack("<f", 20.0)
        low, high = struct.unpack("<HH", raw)
        tcp.read_input_registers.return_value = _mock_read_result([low, high, 5])

        regs = [
            _make_reg(1000, DataType.FLOAT, "temp"),
            _make_reg(1002, DataType.UCHAR, "mode"),
        ]
        result = await client.read_batch(regs)
        assert "temp" in result
        assert "mode" in result
        assert result["temp"] == 20.0
        assert result["mode"] == 5

    async def test_batch_non_contiguous_registers(self, client_and_tcp):
        client, tcp = client_and_tcp
        tcp.read_input_registers.return_value = _mock_read_result([10])

        regs = [
            _make_reg(1000, DataType.UCHAR, "a"),
            _make_reg(2000, DataType.UCHAR, "b"),
        ]
        result = await client.read_batch(regs)
        assert "a" in result
        assert "b" in result

    async def test_batch_partial_failure_continues(self, client_and_tcp):
        client, tcp = client_and_tcp
        client._max_retries = 1
        ok_result = _mock_read_result([42])
        tcp.read_input_registers.side_effect = [
            IdmDeviceError("err"),
            IdmDeviceError("err"),
            ok_result,
        ]

        regs = [
            _make_reg(1000, DataType.UCHAR, "fail"),
            _make_reg(2000, DataType.UCHAR, "ok"),
        ]
        result = await client.read_batch(regs)
        assert result.get("ok") == 42


# ---------------------------------------------------------------------------
# connect / disconnect
# ---------------------------------------------------------------------------


class TestConnectDisconnect:
    async def test_connect(self):
        """The built-in transport wires connect() through to its Modbus client.

        Constructed without ``transport=`` on purpose: this is the one place
        that still exercises the library's built-in path, which resolves its
        client class lazily since API 2.0.0.
        """
        with patch("idm_heatpump.transport._require_pymodbus") as require_pymodbus:
            mock_tcp = AsyncMock()
            mock_tcp.connected = True
            mock_tcp.connect.return_value = True
            require_pymodbus.return_value = MagicMock(return_value=mock_tcp)

            client = IdmModbusClient("192.168.1.1", 502, 1)
            await client.connect()
            mock_tcp.connect.assert_called_once()

    async def test_connect_skips_if_already_connected(self):
        # API 1.0: inject a transport that reports connected; connect() must
        # be a no-op because _connect_internal sees connected=True.
        from idm_heatpump.transport import IdmModbusTransport

        transport = AsyncMock(spec=IdmModbusTransport)
        transport.connected = True

        client = _client("192.168.1.1", transport=transport)
        await client.connect()
        transport.connect.assert_not_called()

    async def test_disconnect(self, client_and_tcp):
        client, tcp = client_and_tcp
        await client.disconnect()
        tcp.close.assert_called_once()
        # API 1.0: disconnect closes the transport; configure the mock so
        # is_connected reflects the closed state.
        tcp.connected = False
        assert client.is_connected is False

    async def test_get_client_raises_when_not_connected(self):
        transport = _stub_transport()
        transport.connected = False
        client = _client("192.168.1.1", transport=transport)
        with pytest.raises(IdmConnectionError):
            client._require_client()


# ---------------------------------------------------------------------------
# host / port properties
# ---------------------------------------------------------------------------


class TestClientProperties:
    def test_host_property(self):
        client = _client("10.0.0.1")
        assert client.host == "10.0.0.1"

    def test_port_property(self):
        client = _client("10.0.0.1", port=1234)
        assert client.port == 1234

    def test_default_port(self):
        client = _client("10.0.0.1")
        assert client.port == 502


# ---------------------------------------------------------------------------
# BITFLAG decode / encode
# ---------------------------------------------------------------------------


class TestBitflagCodec:
    def setup_method(self):
        self.client = _client("127.0.0.1")

    def test_decode_bitflag_returns_raw_int(self):
        reg = _make_reg(0, DataType.BITFLAG)
        assert self.client.decode_value([0b00000101], reg) == 5

    def test_decode_bitflag_masks_high_byte(self):
        reg = _make_reg(0, DataType.BITFLAG)
        # value 0x01FF -> masked to 0xFF = 255
        assert self.client.decode_value([0x01FF], reg) == 0xFF

    def test_encode_bitflag(self):
        reg = _make_reg(0, DataType.BITFLAG, writable=True)
        assert self.client.encode_value(0b00000101, reg) == [5]

    def test_encode_bitflag_masks_high_byte(self):
        reg = _make_reg(0, DataType.BITFLAG, writable=True)
        assert self.client.encode_value(0x1FF, reg) == [0xFF]


# ---------------------------------------------------------------------------
# Batch grouping (30-register limit)
# ---------------------------------------------------------------------------


class TestReadBatchGrouping:
    async def test_registers_within_30_limit_form_one_group(self, client_and_tcp):
        """30 contiguous UCHAR registers => single read_input_registers call."""
        client, tcp = client_and_tcp
        tcp.read_input_registers.return_value = _mock_read_result([i for i in range(30)])
        regs = [_make_reg(1000 + i, DataType.UCHAR, f"r{i}") for i in range(30)]
        result = await client.read_batch(regs)
        assert tcp.read_input_registers.call_count == 1
        assert len(result) == 30

    async def test_registers_exceeding_40_limit_form_two_groups(self, client_and_tcp):
        """41 contiguous UCHAR registers => two read_input_registers calls."""
        client, tcp = client_and_tcp

        def _read_result(*args, **kwargs):
            count = kwargs.get("count", args[1] if len(args) > 1 else 0)
            return _mock_read_result([0] * count)

        tcp.read_input_registers.side_effect = _read_result
        regs = [_make_reg(1000 + i, DataType.UCHAR, f"r{i}") for i in range(41)]
        await client.read_batch(regs)
        # First group: 40, second group: 1 → two calls
        assert tcp.read_input_registers.call_count == 2

    async def test_float_pair_counts_as_two_in_group_size(self, client_and_tcp):
        """A FLOAT register takes 2 addresses; 15 FLOATs = 30 slots => one group."""
        client, tcp = client_and_tcp
        raw = struct.pack("<f", 1.0)
        low, high = struct.unpack("<HH", raw)
        tcp.read_input_registers.return_value = _mock_read_result([low, high] * 15)
        regs = [_make_reg(1000 + i * 2, DataType.FLOAT, f"f{i}") for i in range(15)]
        await client.read_batch(regs)
        assert tcp.read_input_registers.call_count == 1

    async def test_twenty_one_float_registers_are_split_into_two_groups(self, client_and_tcp):
        """21 FLOATs consume 42 words and must be split into 2 groups."""
        client, tcp = client_and_tcp
        raw = struct.pack("<f", 1.0)
        low, high = struct.unpack("<HH", raw)

        def _read_result(*args, **kwargs):
            count = kwargs.get("count", args[1] if len(args) > 1 else 0)
            return _mock_read_result(([low, high] * 21)[:count])

        tcp.read_input_registers.side_effect = _read_result
        regs = [_make_reg(1000 + i * 2, DataType.FLOAT, f"f{i}") for i in range(21)]
        await client.read_batch(regs)
        assert tcp.read_input_registers.call_count == 2

    async def test_gap_in_addresses_creates_new_group(self, client_and_tcp):
        """Non-contiguous registers with gap > 10 each form their own group."""
        client, tcp = client_and_tcp
        tcp.read_input_registers.return_value = _mock_read_result([7])
        regs = [
            _make_reg(1000, DataType.UCHAR, "a"),
            _make_reg(1020, DataType.UCHAR, "b"),  # gap at 1001-1019
        ]
        await client.read_batch(regs)
        assert tcp.read_input_registers.call_count == 2


# ---------------------------------------------------------------------------
# _read_group permanent failure tracking
# ---------------------------------------------------------------------------


class TestReadGroupFailureTracking:
    async def test_first_failure_increments_count(self, client_and_tcp):
        client, tcp = client_and_tcp
        client._max_retries = 1
        tcp.read_input_registers.side_effect = IdmDeviceError("err")
        regs = [_make_reg(1000, DataType.UCHAR, "x")]
        result = await client._read_group(regs)
        assert result == {}
        assert client._register_failures.get("x") == 1

    async def test_second_failure_increments_to_two(self, client_and_tcp):
        client, tcp = client_and_tcp
        client._max_retries = 1
        tcp.read_input_registers.side_effect = IdmDeviceError("err")
        regs = [_make_reg(1000, DataType.UCHAR, "x")]
        await client._read_group(regs)
        await client._read_group(regs)
        assert client._register_failures.get("x") == 2
        assert "x" not in client._permanently_failed_registers

    async def test_third_failure_marks_permanent(self):
        """After 3 failures, register is marked permanently failed."""
        client = _client("127.0.0.1")
        client._max_retries = 1
        mock_tcp = AsyncMock()
        mock_tcp.connected = True
        mock_tcp.read_input_registers.side_effect = IdmDeviceError("err")
        client._client = mock_tcp
        regs = [_make_reg(1000, DataType.UCHAR, "x")]
        for _ in range(3):
            await client._read_group(regs)
        assert "x" in client._permanently_failed_registers

    async def test_permanently_failed_register_skipped(self, client_and_tcp):
        """A permanently-failed register is skipped by read_batch."""
        client, tcp = client_and_tcp
        client._permanently_failed_registers.add("x")
        regs = [_make_reg(1000, DataType.UCHAR, "x")]
        result = await client.read_batch(regs)
        assert result == {}
        tcp.read_input_registers.assert_not_called()

    async def test_reset_failed_registers(self, client_and_tcp):
        """reset_failed_registers clears all failure tracking."""
        client, _tcp = client_and_tcp
        client._register_failures["x"] = 2
        client._permanently_failed_registers.add("x")
        client.reset_failed_registers()
        assert not client._register_failures
        assert not client._permanently_failed_registers

    async def test_transport_error_never_retires_a_register(self, client_and_tcp):
        """A gateway exception fails the poll without counting against any register.

        The integration reports Modbus gateway exceptions 0x0A/0x0B - a proxy
        that cannot reach its target, or whose circuit breaker is open - as
        transport errors. As device errors the API fanned every failed group
        out into per-register reads and retired the registers of the first poll
        group after three polls, so their entities stayed unavailable for the
        rest of the session (Xerolux/modbridge#278).
        """
        client, tcp = client_and_tcp
        client._max_retries = 1
        tcp.read_input_registers.side_effect = IdmTransportError(
            "Modbus read at address 74 failed: Modbus Exception 0x0b (exception_code=11)"
        )
        regs = [_make_reg(74, DataType.FLOAT, "pv_surplus"), _make_reg(76, DataType.FLOAT, "electric_heater_power")]

        for _ in range(5):
            with pytest.raises(IdmTransportError):
                await client.read_batch(regs)

        assert not client._register_failures
        assert client.get_diagnostics().permanently_failed_registers == ()

        # Once the proxy answers again the same registers are read as before.
        tcp.read_input_registers.side_effect = None
        tcp.read_input_registers.return_value = _mock_read_result([0x3FC0, 0x0000, 0x0000, 0x0000])
        assert set(await client.read_batch(regs)) == {"pv_surplus", "electric_heater_power"}

    async def test_device_busy_answer_never_retires_a_register(self, client_and_tcp):
        """Acknowledge and Server Device Busy are answers for the endpoint, not for a register.

        The integration keeps codes 5/6 as device errors so that the API retries
        them in place. Since idm-heatpump-api 2.26.0 the API raises them after
        those retries instead of reading every register of the group on its own
        and counting each failure, which retired the registers after three
        polls (Xerolux/modbridge#278).
        """
        client, tcp = client_and_tcp
        client._max_retries = 1
        tcp.read_input_registers.side_effect = IdmDeviceError(
            "Modbus read at address 74 failed: busy (exception_code=6)", exception_code=6
        )
        regs = [_make_reg(74, DataType.FLOAT, "pv_surplus"), _make_reg(76, DataType.FLOAT, "electric_heater_power")]

        for _ in range(5):
            with pytest.raises(IdmDeviceError) as exc_info:
                await client.read_batch(regs)
            assert exc_info.value.exception_code == 6

        # One group request per poll: no per-register fallback.
        assert tcp.read_input_registers.call_count == 5
        assert not client._register_failures
        assert client.get_diagnostics().permanently_failed_registers == ()

    async def test_incomplete_data_skips_register(self, client_and_tcp):
        """When batch returns fewer registers than needed, register is skipped."""
        client, tcp = client_and_tcp
        tcp.read_input_registers.return_value = _mock_read_result([0])
        regs = [_make_reg(1000, DataType.FLOAT, "temp")]
        result = await client._read_group(regs)
        assert "temp" not in result
