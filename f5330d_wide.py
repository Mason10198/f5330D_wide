#!/usr/bin/env python3
"""Toggle the Forced Narrow lock on an Icom IC-F5330D or IC-F6330D.

Before using this utility, start CS-F5330D with ``/reserve``, read the radio,
and save a fresh Maker Reserved ``.icf`` backup. The default radio connection
is 192.168.0.1:53000; use ``--host`` and ``--port`` to override it.

On validated layouts, the utility verifies the backup against the radio, writes
the complete clone image with only the requested flag changed, and performs a
full readback check. Other layouts remain available in read-only diagnostic
mode. Run with ``--help`` for command-line options.
"""

import argparse
import base64
import hashlib
import os
import platform
import re
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


# Terminal presentation
# ---------------------

COLOR_ENABLED = False
STYLE_RESET = "0"
STYLE_BOLD = "1"
STYLE_REVERSE = "7"
COLOR_RED = "31"
COLOR_GREEN = "32"
COLOR_YELLOW = "33"
COLOR_CYAN = "36"

DEFAULT_CPS_PATH = Path(
    r"C:\Program Files (x86)\Icom\CS-F5330D\EX4173A.exe"
)


def configure_terminal_styles():
    """Enable ANSI styling only when the active terminal can display it."""
    global COLOR_ENABLED
    COLOR_ENABLED = False
    if os.environ.get("NO_COLOR") is not None or not sys.stdout.isatty():
        return

    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # Standard output handle.
            mode = ctypes.c_ulong()
            if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                return
            if not kernel32.SetConsoleMode(handle, mode.value | 0x0004):
                return
        except (AttributeError, OSError):
            return

    COLOR_ENABLED = True


def styled(text, *codes):
    """Apply terminal styles while preserving clean redirected output."""
    if not COLOR_ENABLED or not codes:
        return text
    return "\033[%sm%s\033[%sm" % (";".join(codes), text, STYLE_RESET)


def styled_prompt(text):
    """Apply the single visual style used for every operator prompt."""
    return styled(text, STYLE_BOLD, COLOR_YELLOW)


def show_status(host, port):
    """Print the target once without clearing earlier diagnostic output."""
    status = "f5330d_wide | %s:%d" % (host, port)
    print(styled(status, STYLE_BOLD, STYLE_REVERSE, COLOR_CYAN))
    print()


# Connection defaults
DEFAULT_HOST = "192.168.0.1"
DEFAULT_PORT = 53000
DEFAULT_TIMEOUT = 5.0
DEFAULT_RECONNECT_WAIT = 60.0


# Wire framing
# ------------

REQUEST_PREFIX = bytes.fromhex("fefeeeef")
RESPONSE_PREFIX = bytes.fromhex("fefeefee")
TERMINATOR = 0xFD
ACK = 0xFB
NAK = 0xFA

COMMAND_IDENTIFY_REQUEST = 0xE0
COMMAND_IDENTIFY_RESPONSE = 0xE1
COMMAND_READ_REQUEST = 0xE2
COMMAND_WRITE_REQUEST = 0xE3
COMMAND_CLONE_BLOCK = 0xE4
COMMAND_CLONE_END = 0xE5
COMMAND_COMMIT_RESPONSE = 0xE6


# Supported radio and clone layout
# --------------------------------

MODEL_CODE = bytes.fromhex("4171")
MINIMUM_IDENTITY_DATA_LENGTH = 113
OBSERVED_VARIANT_PROFILES = {
    "32B": "IC-F6330D USA (two tested radios)",
    "411": "IC-F6330D USA, Main Unit Rev 1.2 (one reported radio)",
}

# The protected Forced Narrow field is not at the same logical location on all
# radios that share this clone protocol. Only mappings proven by a real toggle
# and an independent CPS read belong here. Variant 411 accepts and retains the
# 32B candidate bit, but CPS continues to report Forced Narrow ON.
VALIDATED_FLAG_VARIANTS = frozenset(("32B",))
INVALIDATED_FLAG_NOTES = {
    "411": "0x0000018B changes and persists, but CPS still reports ON",
}

FLAG_BLOCK_ADDRESS = 0x00000180
FLAG_OFFSET = 0x0B
# On validated variant 32B, Forced Narrow occupies bit 0; other radio options
# share this byte. This address is only a diagnostic candidate on other layouts.
FLAG_MASK = 0x01
BLOCK_SIZE = 0x80
LAST_CLONE_BLOCK = 0x00025880

READ_END_PREFIX = b"Icom Inc."
MAKER_WRITE_TOKEN = b"Icom Inc.B2"

WRITE_ADDRESSES = tuple(range(0x00000000, LAST_CLONE_BLOCK + BLOCK_SIZE, BLOCK_SIZE))
WRITE_ADDRESS_SET = frozenset(WRITE_ADDRESSES)


# Maker Reserved ICF encoding
# ---------------------------

ICF_RECORD_SIZE = 0x10
ICF_XOR_KEY = bytes.fromhex("140A767131404A73734335291E6E1D20")
RADIO_READ_NORMALIZED_ADDRESSES = frozenset((0x00000300,))
CPS_LIVE_WRITE_ADDRESSES = frozenset((0x00000400,))
# These bytes changed between otherwise matching Maker Reserved reads of
# variant 32B and 411 radios. They are ignored only during backup comparison;
# the full write image still uses the radio's current live block and checksum.
VOLATILE_READ_BYTES = frozenset(
    (0x0000A6D9, 0x0000A6EA, 0x0000A703, 0x0000A72B)
)
ICF_RECORD_PATTERN = re.compile(r"([0-9A-Fa-f]{8})([0-9A-Fa-f]{2})([0-9A-Fa-f]+)")
REQUIRED_ICF_HEADERS = {"MapRev": "3", "ENC": "1", "AdrBit": "32"}

# Address-dependent checksum seeds recovered from CPS writes. They are needed
# only for blocks absent from the radio's sparse read map. Readable blocks use
# the target radio's current data and checksum. This intentionally preserves
# live volatile state instead of replaying stale values from the backup.
# Base85 keeps the per-address table compact and single-file.
WRITE_CHECKSUM_SEEDS = base64.b85decode(
    '3Y47_r~sKA%0k7<O3F#eNXWAn&ZI{LlnjFliV}$lkN}4deg=gNgam^Ff(m*0hzNHFe*S&^eDs3@asqkzc=&hke*SI!bo6ucYVvvU'
    'aQJWUZti96bnI*MV)AL}VCZk>X6{|>WZYxpYT{w(Sm0;ZUfyNhT-'
    ';mRV$xCJV9;OJR@PP3Ox#<`TGCO`P|!!$R>oD$Ow3EeO43QmP{>EeM!rSOM8r$GO2R?8K*&G8Mz%%0G`u^*I=VrzIKVHrHoi5rG_'
    '*6jDyliTD7Y`LF0L)5G_)hLDyk`|D4;K|9<C*&B%~XoDxx8&AfO+g7M>-Y9HbMY8k!NAAea}Q4xSZ_6qFm25}FB-'
    '7>Ey#7LE;#42%<l0+JDd5Qqnd28R8O415cN0)hd7_=pF027dj0{B-'
    '++`g#F*_;~kk_I~ws{ObFA`eymf_;~ks_ICAk^mOxc@^bNU@Nn;M?r!aE>}>0yni`oIm>8FzmKK#2loXR)wj!Y+pdg>;-'
    'd^4R;#?D{+6a4-LJ((b$gH7_)Kt?`(o)e;&`{4$&Q8ru%uLHm%1X&e$VkUW#zw_O#6-'
    'hG!a~78z(Bu0zCOJ@yga)*x;nWzxHz{rwl=jjv^29bvNEwTu=rVDWO|8Hm?FU|;($*>h`v?H_`-'
    'di*7i+<`aE@8xxb`Dx7G46!RMrYX$#oKEho+j-'
    '($Q8<7>nS*E7&G$wMfLF|kP0iwlYhb%(BC7w7N*eY41Pd9_?f`R^LywP8?tEh(C`4SB363yJ;=oqyO^YaJqT5ebx};m^V-'
    '!{M^{d8cp`^P%(ttu;paU&X$pZz1pqU)4xzJ)Hso4Z(~$d%0%L`L8%=v6E!}yPNc?rRVSzpQTdP9|zn>Pmv%nc`G__^I<+bY4seM'
    'C&xy{38_r93w^LQ;nCFaufKlYZ7n?fTkER2dD&<vH-|R1HMN}nGqW<XF{c(3*KL&cWwSccr(-~Jr`xQE-'
    'Q#4mE7h7FwU@lw!<7`46_XN@5s?y-504U(6O#^*6ORm#4~-'
    '0t4T%bl35N=b2ZsoV1BD2L0fhvD0fPd5|AYQ~|9|{^{eAd){dx9!`FHks_jB}k^KtZa@p1BU?QimK>u>IC>uv04>22s{>1pO>=V#'
    '(%=VRbx<6+=p;a%Qh-CN#X+gsdR*IC?H)mhk9)mPS1(^t|^(^Jq;(NWA!(M`%u%}dHm%SXse$3@6U#YM(O!9&JEzeB=6zd^t}y+J'
    '_4L&HMC!DZwC<2mAHjn62&C*hE$+h;@`vGeX;0YB(?IWw{{u`#ePuP?4Htu3r9t1GH1sVS%^rzfT+r6r^!qa&gsp&_6ko*tbYoE)'
    '1Qni`oIm>8EAmKK#2loXQ_k`j>-kPwd#jt-'
    '3tj0}qliVBGdhzN%Vh6aTNgam^Ff&zg7fB=90e*S&^eEfU+dir_!c=&hscJ_7kbo6uca`JKUaPV*MZtiXEZ0u|6YU*j}Xy|9>X69'
    'w(WaMMxV&Y-pVBlZhJSM3_-Wny_u*5@iME)mx$e@)gj811sAdn|DB9JF%kQjk`&Nxx4RJ^-ykdQ~mMtT'
)
if len(WRITE_CHECKSUM_SEEDS) != len(WRITE_ADDRESSES):
    raise RuntimeError("internal checksum table is corrupt")


# Validated data model
# --------------------


class RadioError(RuntimeError):
    """A protocol, validation, or verification failure."""


@dataclass(frozen=True)
class Identity:
    """Radio identity fields used for compatibility and readback checks."""

    model_code: bytes
    product_code: str
    esn: str
    variant: str
    data_length: int


@dataclass(frozen=True)
class CloneBlock:
    """One addressed 128-byte clone block and its wire checksum."""

    address: int
    data: bytes
    checksum: int


@dataclass(frozen=True)
class Snapshot:
    """Validated identity and sparse clone map from one complete radio read."""

    identity: Identity
    blocks: dict
    read_completion_token: bytes


@dataclass(frozen=True)
class BackupValidation:
    """Non-fatal exceptions observed while binding an ICF to a live radio."""

    compared_blocks: int
    skipped_blocks: tuple
    volatile_differences: tuple
    forced_narrow_difference: bool


# Wire protocol
# -------------


def escape_body(data):
    """Escape protocol-control bytes inside a frame body."""
    result = bytearray()
    for value in data:
        if 0xFA <= value <= 0xFF:
            result.extend((0xFF, value - 0xF0))
        else:
            result.append(value)
    return bytes(result)


def unescape_body(data):
    """Reverse Icom byte escaping, rejecting malformed escape sequences."""
    result = bytearray()
    index = 0
    while index < len(data):
        value = data[index]
        if value == 0xFF:
            if index + 1 >= len(data) or not 0x0A <= data[index + 1] <= 0x0F:
                raise RadioError("invalid byte escape in protocol frame")
            result.append(data[index + 1] + 0xF0)
            index += 2
        else:
            result.append(value)
            index += 1
    return bytes(result)


def make_frame(prefix, command, payload=b""):
    body = bytes((command,)) + payload
    return prefix + escape_body(body) + bytes((TERMINATOR,))


def decode_frame(frame, expected_prefix=None):
    if len(frame) < 6 or frame[-1] != TERMINATOR:
        raise RadioError("truncated protocol frame")
    prefix = frame[:4]
    if prefix not in (REQUEST_PREFIX, RESPONSE_PREFIX):
        raise RadioError("unexpected protocol prefix: %s" % prefix.hex())
    if expected_prefix is not None and prefix != expected_prefix:
        raise RadioError("protocol frame arrived in the wrong direction")
    body = unescape_body(frame[4:-1])
    if not body:
        raise RadioError("empty protocol frame")
    return body[0], body[1:]


class FrameStream:
    """Incrementally separates raw ACK/NAK bytes and escaped protocol frames."""

    def __init__(self, connection):
        self.connection = connection
        self.buffer = bytearray()

    def receive(self):
        """Return one ACK, NAK, or complete frame from an arbitrary TCP stream."""
        while True:
            if self.buffer:
                first = self.buffer[0]
                if first in (ACK, NAK):
                    del self.buffer[0]
                    return bytes((first,))
                if first != 0xFE:
                    raise RadioError("unexpected byte from radio: 0x%02X" % first)
                if len(self.buffer) >= 2 and self.buffer[1] != 0xFE:
                    raise RadioError("invalid frame preamble")
                end = self.buffer.find(bytes((TERMINATOR,)), 2)
                if end >= 0:
                    frame = bytes(self.buffer[: end + 1])
                    del self.buffer[: end + 1]
                    return frame

            chunk = self.connection.recv(65536)
            if not chunk:
                raise RadioError("radio closed the connection unexpectedly")
            self.buffer.extend(chunk)


def expect_ack(stream, operation):
    response = stream.receive()
    if response == bytes((NAK,)):
        raise RadioError("radio rejected %s (FA/NAK)" % operation)
    if response != bytes((ACK,)):
        raise RadioError("expected acknowledgement after %s" % operation)


def connect(host, port, timeout):
    connection = socket.create_connection((host, port), timeout=timeout)
    connection.settimeout(timeout)
    return connection


def connect_with_retry(host, port, timeout, retry_seconds):
    """Wait for a rebooting radio, but fail immediately during normal reads."""
    deadline = time.monotonic() + retry_seconds
    last_error = None
    while True:
        try:
            return connect(host, port, timeout)
        except OSError as error:
            last_error = error
            if time.monotonic() >= deadline:
                raise RadioError("cannot connect to %s:%d: %s" % (host, port, last_error))
            time.sleep(0.5)


def verify_radio_when_ready(host, port, timeout, deadline, before, target):
    """Retry complete reads until the restarted radio verifies successfully."""
    last_error = None
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        attempt_timeout = max(0.1, min(timeout, remaining))
        try:
            after = read_snapshot(host, port, attempt_timeout)
            compare_verification(before, after, target)
            return after
        except (OSError, RadioError) as error:
            last_error = error
            if time.monotonic() < deadline:
                time.sleep(0.5)
    raise RadioError(
        "radio did not become ready and verify within %.0f seconds after writing: %s"
        % (DEFAULT_RECONNECT_WAIT, last_error or "no response")
    )


def wait_for_radio_ready(host, port, timeout, deadline, expected_identity):
    """Wait until the radio answers a valid identity request after a clone read."""
    last_error = None
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        attempt_timeout = max(0.1, min(timeout, remaining))
        try:
            identity = identify_radio(host, port, attempt_timeout)
        except (OSError, RadioError) as error:
            last_error = error
            if time.monotonic() < deadline:
                time.sleep(0.5)
            continue
        if identity.model_code != expected_identity.model_code:
            raise RadioError("a different radio model answered after restart")
        if identity.esn != expected_identity.esn:
            raise RadioError("a different radio ESN answered after restart")
        return identity
    raise RadioError(
        "radio did not become ready within %.0f seconds: %s"
        % (DEFAULT_RECONNECT_WAIT, last_error or "no response")
    )


def fixed_ascii(data, start, end):
    try:
        return data[start:end].split(b"\x00", 1)[0].decode("ascii")
    except UnicodeDecodeError:
        return ""


def parse_identity(frame):
    """Parse the stable identity fields used to bind a backup to a radio."""
    command, data = decode_frame(frame, RESPONSE_PREFIX)
    if command != COMMAND_IDENTIFY_RESPONSE:
        raise RadioError("expected E1 identity response, received 0x%02X" % command)
    if len(data) < MINIMUM_IDENTITY_DATA_LENGTH:
        raise RadioError(
            "identity response is too short: expected at least %d data bytes, received %d"
            % (MINIMUM_IDENTITY_DATA_LENGTH, len(data))
        )
    identity = Identity(
        model_code=data[0:2],
        product_code=fixed_ascii(data, 19, 23),
        esn=fixed_ascii(data, 41, 53),
        variant=fixed_ascii(data, 110, 113),
        data_length=len(data),
    )
    validate_identity(identity)
    return identity


def validate_identity(identity):
    """Accept this CPS family by its protocol model code and a valid ESN.

    The four-character product-signature field is intentionally informational:
    captures show ``5A68``, while otherwise valid family radios may leave it
    blank. It is not a reliable compatibility discriminator.
    """
    if identity.model_code != MODEL_CODE:
        raise RadioError(
            "unsupported radio model code %s (expected %s)"
            % (identity.model_code.hex().upper(), MODEL_CODE.hex().upper())
        )
    if re.fullmatch(r"[0-9A-Z]{12}", identity.esn or "") is None:
        raise RadioError("radio returned an invalid or missing 12-character ESN")


def identify_radio(host, port, timeout, retry_seconds=0.0):
    with connect_with_retry(host, port, timeout, retry_seconds) as connection:
        stream = FrameStream(connection)
        connection.sendall(
            make_frame(REQUEST_PREFIX, COMMAND_IDENTIFY_REQUEST, b"\x00\x00\x00\x00")
        )
        response = stream.receive()
        if len(response) == 1:
            raise RadioError("radio returned an acknowledgement instead of identity data")
        return parse_identity(response)


def parse_clone_block(frame):
    command, payload = decode_frame(frame, RESPONSE_PREFIX)
    if command != COMMAND_CLONE_BLOCK:
        raise RadioError("expected E4 clone block, received 0x%02X" % command)
    if len(payload) < 6:
        raise RadioError("truncated E4 clone block")
    address = int.from_bytes(payload[0:4], "big")
    length = payload[4]
    expected = 4 + 1 + length + 1
    if len(payload) != expected:
        raise RadioError(
            "malformed E4 block at 0x%08X: length byte is %d, frame contains %d"
            % (address, length, len(payload) - 6)
        )
    return CloneBlock(address, payload[5 : 5 + length], payload[-1])


def make_clone_block_frame(block):
    """Serialize one write block, including address, length, and checksum."""
    if block.address < 0 or block.address > 0xFFFFFFFF:
        raise RadioError("clone address is outside the 32-bit address space")
    if len(block.data) > 0xFF:
        raise RadioError("clone block is too large")
    payload = (
        block.address.to_bytes(4, "big")
        + bytes((len(block.data),))
        + block.data
        + bytes((block.checksum,))
    )
    return make_frame(REQUEST_PREFIX, COMMAND_CLONE_BLOCK, payload)


def read_clone(host, port, timeout):
    """Read and validate the radio's complete sparse clone map."""
    blocks = {}
    previous_address = -1
    with connect(host, port, timeout) as connection:
        stream = FrameStream(connection)
        try:
            connection.sendall(
                make_frame(
                    REQUEST_PREFIX,
                    COMMAND_READ_REQUEST,
                    MODEL_CODE + b"\x00\x00",
                )
            )
            expect_ack(stream, "clone-read request")
        except (OSError, RadioError) as error:
            raise RadioError("clone read could not start: %s" % error) from error

        while True:
            try:
                response = stream.receive()
            except OSError as error:
                last = "none" if previous_address < 0 else "0x%08X" % previous_address
                raise RadioError(
                    "clone read stopped after %d block(s); last address %s: %s"
                    % (len(blocks), last, error)
                ) from error
            if len(response) == 1:
                raise RadioError("unexpected acknowledgement during clone read")
            command, payload = decode_frame(response, RESPONSE_PREFIX)
            if command == COMMAND_CLONE_BLOCK:
                block = parse_clone_block(response)
                if block.address <= previous_address:
                    raise RadioError("clone blocks are duplicated or out of order")
                if block.address % BLOCK_SIZE != 0 or len(block.data) != BLOCK_SIZE:
                    raise RadioError("unexpected clone block geometry at 0x%08X" % block.address)
                blocks[block.address] = block
                previous_address = block.address
            elif command == COMMAND_CLONE_END:
                if not payload.startswith(READ_END_PREFIX):
                    raise RadioError("unexpected clone-read completion token: %r" % payload)
                validate_clone_map(blocks)
                return blocks, payload
            else:
                raise RadioError("unexpected command 0x%02X during clone read" % command)


def validate_clone_map(blocks):
    """Validate a model-specific sparse read map against the full write image."""
    actual = tuple(sorted(blocks))
    if not actual:
        raise RadioError("radio returned an empty clone map")

    unsupported = sorted(set(actual) - WRITE_ADDRESS_SET)
    if unsupported:
        raise RadioError(
            "radio returned clone data outside the supported write image "
            "(first address 0x%08X)" % unsupported[0]
        )
    if actual[0] != 0 or actual[-1] != LAST_CLONE_BLOCK:
        raise RadioError(
            "radio returned an incomplete clone-map boundary "
            "(0x%08X-0x%08X)" % (actual[0], actual[-1])
        )
    if FLAG_BLOCK_ADDRESS not in blocks:
        raise RadioError("radio did not return the Forced Narrow clone block")


def read_snapshot(host, port, timeout, retry_seconds=0.0):
    """Read radio identity and clone data using the CPS two-connection flow."""
    identity = identify_radio(host, port, timeout, retry_seconds)
    blocks, completion_token = read_clone(host, port, timeout)
    return Snapshot(identity, blocks, completion_token)


def require_validated_flag_mapping(identity):
    """Refuse to interpret or write a field not proven for this radio layout."""
    if identity.variant in VALIDATED_FLAG_VARIANTS:
        return
    detail = INVALIDATED_FLAG_NOTES.get(
        identity.variant,
        "no independent CPS-visible toggle has established its location",
    )
    raise RadioError(
        "Forced Narrow mapping is not validated for protocol variant %s (%s); "
        "write refused"
        % (identity.variant or "<blank>", detail)
    )


def flag_state(snapshot):
    require_validated_flag_mapping(snapshot.identity)
    block = snapshot.blocks[FLAG_BLOCK_ADDRESS]
    value = block.data[FLAG_OFFSET]
    return "on" if value & FLAG_MASK else "off"


def modified_flag_block(block, target):
    if block.address != FLAG_BLOCK_ADDRESS or len(block.data) != BLOCK_SIZE:
        raise RadioError("wrong block supplied for Forced Narrow modification")
    old_value = block.data[FLAG_OFFSET]
    if target not in ("off", "on"):
        raise RadioError("invalid Forced Narrow target state")
    new_value = (
        old_value | FLAG_MASK if target == "on" else old_value & ~FLAG_MASK
    )
    changed = bytearray(block.data)
    changed[FLAG_OFFSET] = new_value
    checksum = (block.checksum - (new_value - old_value)) & 0xFF
    return CloneBlock(block.address, bytes(changed), checksum)


def checksum_for_write_block(address, data):
    """Calculate the address-dependent checksum used by CPS write blocks."""
    if (
        address < 0
        or address > LAST_CLONE_BLOCK
        or address % BLOCK_SIZE
        or len(data) != BLOCK_SIZE
    ):
        raise RadioError("cannot calculate checksum for unexpected write block")
    seed = WRITE_CHECKSUM_SEEDS[address // BLOCK_SIZE]
    return (seed - sum(data)) & 0xFF


def load_maker_reserved_icf(path):
    """Decode and validate a complete CS-F5330D Maker Reserved ICF image."""
    path = Path(path).expanduser().resolve()
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeError) as error:
        raise RadioError("cannot read Maker Reserved ICF %s: %s" % (path, error))
    if not lines or lines[0].strip().upper() != "41710000":
        raise RadioError("ICF model header is not 41710000")

    headers = {}
    records = {}
    for line_number, line in enumerate(lines[1:], 2):
        if line.startswith("#"):
            key, separator, value = line[1:].partition("=")
            if separator:
                headers[key] = value
            continue
        match = ICF_RECORD_PATTERN.fullmatch(line.strip())
        if match is None:
            if line.strip():
                raise RadioError("malformed ICF record on line %d" % line_number)
            continue
        address = int(match.group(1), 16)
        length = int(match.group(2), 16)
        data = bytes.fromhex(match.group(3))
        if length != ICF_RECORD_SIZE or len(data) != length:
            raise RadioError("unexpected ICF record length on line %d" % line_number)
        if address in records:
            raise RadioError("duplicate ICF address 0x%08X" % address)
        records[address] = data

    for key, expected in REQUIRED_ICF_HEADERS.items():
        if headers.get(key) != expected:
            raise RadioError("ICF %s must be %s" % (key, expected))
    expected_records = tuple(range(0, LAST_CLONE_BLOCK + BLOCK_SIZE, ICF_RECORD_SIZE))
    if tuple(sorted(records)) != expected_records:
        raise RadioError("ICF does not contain the complete Maker Reserved address map")

    blocks = {}
    for address in WRITE_ADDRESSES:
        encoded = b"".join(
            records[address + offset] for offset in range(0, BLOCK_SIZE, ICF_RECORD_SIZE)
        )
        # ICF records are encoded in independent 16-byte units. The same key
        # repeats for each unit, which also means it repeats across the block.
        data = bytes(
            value ^ ICF_XOR_KEY[index % len(ICF_XOR_KEY)]
            for index, value in enumerate(encoded)
        )
        blocks[address] = CloneBlock(
            address, data, checksum_for_write_block(address, data)
        )
    return path, blocks


def validate_icf_against_radio(icf_blocks, snapshot):
    """Bind the backup to the live radio before allowing a complete write."""
    skipped_blocks = []
    volatile_differences = []
    forced_narrow_difference = False
    mismatched_blocks = set()
    mismatched_bytes = []

    for address, radio_block in sorted(snapshot.blocks.items()):
        if (
            address in RADIO_READ_NORMALIZED_ADDRESSES
            or address in CPS_LIVE_WRITE_ADDRESSES
        ):
            skipped_blocks.append(address)
            continue

        backup_block = icf_blocks.get(address)
        if backup_block is None:
            mismatched_blocks.add(address)
            continue

        for offset, (backup_value, radio_value) in enumerate(
            zip(backup_block.data, radio_block.data)
        ):
            if backup_value == radio_value:
                continue
            byte_address = address + offset
            if byte_address in VOLATILE_READ_BYTES:
                volatile_differences.append(byte_address)
                continue
            if byte_address == FLAG_BLOCK_ADDRESS + FLAG_OFFSET:
                if backup_value & ~FLAG_MASK == radio_value & ~FLAG_MASK:
                    forced_narrow_difference = True
                    continue
            mismatched_blocks.add(address)
            mismatched_bytes.append((byte_address, backup_value, radio_value))

    if mismatched_blocks:
        first_block = min(mismatched_blocks)
        detail = ""
        if mismatched_bytes:
            byte_address, backup_value, radio_value = mismatched_bytes[0]
            detail = (
                "; first byte 0x%08X is ICF 0x%02X, radio 0x%02X"
                % (byte_address, backup_value, radio_value)
            )
        raise RadioError(
            "Maker Reserved ICF does not match the radio in %d readable block(s), "
            "first at 0x%08X%s; save a fresh backup and try again"
            % (len(mismatched_blocks), first_block, detail)
        )

    return BackupValidation(
        compared_blocks=len(snapshot.blocks) - len(skipped_blocks),
        skipped_blocks=tuple(skipped_blocks),
        volatile_differences=tuple(volatile_differences),
        forced_narrow_difference=forced_narrow_difference,
    )


def full_write_image(icf_blocks, snapshot, target):
    """Merge the ICF with target-radio readback exactly as observed from CPS."""
    require_validated_flag_mapping(snapshot.identity)
    blocks = dict(icf_blocks)
    for address, radio_block in snapshot.blocks.items():
        if address not in RADIO_READ_NORMALIZED_ADDRESSES:
            blocks[address] = radio_block
    blocks[FLAG_BLOCK_ADDRESS] = modified_flag_block(blocks[FLAG_BLOCK_ADDRESS], target)
    if tuple(sorted(blocks)) != WRITE_ADDRESSES:
        raise RadioError("complete write image has an unexpected address map")
    return blocks


def write_full_clone(host, port, timeout, blocks, progress=None):
    """Write the complete 1,202-block Maker Reserved image and commit it."""
    with connect(host, port, timeout) as connection:
        stream = FrameStream(connection)
        try:
            connection.sendall(
                make_frame(
                    REQUEST_PREFIX,
                    COMMAND_WRITE_REQUEST,
                    MODEL_CODE + b"\x00\x00",
                )
            )
            expect_ack(stream, "clone-write request")
        except (OSError, RadioError) as error:
            raise RadioError("clone write could not start: %s" % error) from error

        total = len(WRITE_ADDRESSES)
        for completed, address in enumerate(WRITE_ADDRESSES, 1):
            block = blocks[address]
            try:
                connection.sendall(make_clone_block_frame(block))
                expect_ack(stream, "block 0x%08X" % block.address)
            except (OSError, RadioError) as error:
                raise RadioError(
                    "clone write failed at block 0x%08X (%d/%d, %d%%): %s"
                    % (
                        block.address,
                        completed,
                        total,
                        completed * 100 // total,
                        error,
                    )
                ) from error
            if progress is not None:
                progress(completed, total)

        try:
            connection.sendall(
                make_frame(REQUEST_PREFIX, COMMAND_CLONE_END, MAKER_WRITE_TOKEN)
            )
            response = stream.receive()
        except (OSError, RadioError) as error:
            raise RadioError(
                "clone commit failed after all %d blocks: %s" % (total, error)
            ) from error
        if len(response) == 1:
            raise RadioError("unexpected acknowledgement after clone commit")
        command, payload = decode_frame(response, RESPONSE_PREFIX)
        if command != COMMAND_COMMIT_RESPONSE or payload != b"\x00":
            raise RadioError(
                "radio rejected clone commit (command 0x%02X, status %s)"
                % (command, payload.hex())
            )


def compare_verification(before, after, target):
    """Require the post-write readback to differ only at Forced Narrow."""
    if before.identity.model_code != after.identity.model_code:
        raise RadioError("model identity changed after write")
    if before.identity.esn != after.identity.esn:
        raise RadioError("ESN changed after write")
    if tuple(sorted(before.blocks)) != tuple(sorted(after.blocks)):
        raise RadioError("clone address map changed after write")

    expected_block = modified_flag_block(before.blocks[FLAG_BLOCK_ADDRESS], target)
    differences = []
    for address in sorted(before.blocks):
        expected = expected_block if address == FLAG_BLOCK_ADDRESS else before.blocks[address]
        actual = after.blocks[address]
        if expected != actual:
            differences.append(address)
    if differences:
        raise RadioError(
            "post-write verification found unexpected data in %d block(s), first at 0x%08X"
            % (len(differences), differences[0])
        )
    if flag_state(after) != target:
        raise RadioError("Forced Narrow readback does not match requested state")


# Operator interface
# ------------------


def parse_port(value):
    try:
        port = int(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("port must be a number")
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def ask_yes_no(prompt, default=False):
    try:
        answer = input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    if not answer:
        return default
    return answer in ("y", "yes")


class WriteProgress:
    """Render compact in-place write progress on an interactive terminal."""

    def __init__(self):
        self.interactive = sys.stdout.isatty()

    def start(self):
        if self.interactive:
            print()
            self.update(0, len(WRITE_ADDRESSES))
        else:
            print(styled("\nWriting...", STYLE_BOLD, COLOR_YELLOW))

    def update(self, completed, total):
        if not self.interactive:
            return
        width = 28
        filled = width * completed // total
        bar = "#" * filled + "-" * (width - filled)
        percent = completed * 100 // total
        message = "\rWriting  [%s] %3d%%" % (bar, percent)
        print(styled(message, STYLE_BOLD, COLOR_YELLOW), end="", flush=True)

    def finish(self):
        if self.interactive:
            print()


def offer_to_open_cps():
    """Offer to start CPS in Maker Reserve mode."""
    if not DEFAULT_CPS_PATH.is_file():
        return None

    print(styled("\nCS-F5330D was found at the default location.", COLOR_GREEN))
    if not ask_yes_no(
        styled_prompt("Open it in Maker Reserve mode now? [Y/n]: "),
        default=True,
    ):
        return "declined"

    try:
        subprocess.Popen(
            [str(DEFAULT_CPS_PATH), "/reserve"],
            cwd=str(DEFAULT_CPS_PATH.parent),
        )
    except OSError as error:
        return "Could not open CS-F5330D: %s" % error
    return "opened"


def print_backup_instructions():
    """Display the recovery-backup requirement and its four operator steps."""
    print(styled("!!!!!!!!!!!!!! WARNING !!!!!!!!!!!!!!", STYLE_BOLD, COLOR_RED))
    print(styled("\nTHIS UTILITY DOES NOT BACK UP ANY DATA", STYLE_BOLD, COLOR_RED))
    print(styled(
        "\nCREATE A BACKUP BEFORE ATTEMPTING TO WRITE ANY DATA",
        STYLE_BOLD,
        COLOR_YELLOW,
    ))
    print("\n  1. Start CS-F5330D with the /reserve flag. (EX4173A.exe /reserve)")
    print("  2. Read the radio.")
    print("  3. Save the .icf file.")
    print("  4. Close CS-F5330D before returning here.")


def confirm_maker_reserved_backup():
    """Require the operator to acknowledge the CPS recovery prerequisite."""
    print_backup_instructions()
    cps_result = offer_to_open_cps()
    if cps_result is not None:
        if cps_result == "opened":
            print(styled(
                "\nCS-F5330D opened. Read and save the radio, then close CS-F5330D.",
                COLOR_CYAN,
            ))
        elif cps_result != "declined":
            print(styled("\n" + cps_result, COLOR_RED))
    return ask_yes_no(
        styled_prompt(
            "\nHave you saved the Maker Reserved .icf backup and closed CS-F5330D? [y/N]: ",
        )
    )


def browse_for_icf():
    """Open the platform file picker when Tk is available."""
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        return None

    root = None
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askopenfilename(
            parent=root,
            title="Select Maker Reserved ICF backup",
            filetypes=(("Icom codeplug", "*.icf"), ("All files", "*.*")),
        )
        return selected or None
    except tk.TclError:
        return None
    finally:
        if root is not None:
            root.destroy()


def clean_dropped_path(path):
    """Remove quotes commonly added when a file is dropped into a terminal."""
    return path.strip().strip('"').strip("'")


def choose_icf_path(cli_path=None):
    if cli_path:
        return clean_dropped_path(cli_path)
    try:
        path = input(
            styled_prompt(
                "\nMaker Reserved .icf file (drop/paste, or Enter to browse): ",
            )
        )
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    path = clean_dropped_path(path)
    return path or browse_for_icf()


def build_parser():
    parser = argparse.ArgumentParser(
        prog="f5330d_wide",
        description="Read and change the IC-F5330D/F6330D Forced Narrow lock.",
        epilog=(
            "Examples:\n"
            "  %(prog)s\n"
            "  %(prog)s --diagnose\n"
            "  %(prog)s BACKUP.icf\n"
            "  %(prog)s --icf BACKUP.icf\n"
            "  %(prog)s --host radio.local --port 53000 --icf BACKUP.icf"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "icf_file",
        nargs="?",
        metavar="ICF",
        help="Maker Reserved ICF path, including a file dropped onto the script",
    )
    parser.add_argument(
        "--host",
        metavar="ADDRESS",
        default=DEFAULT_HOST,
        help="radio IP address or hostname (default: %(default)s)",
    )
    parser.add_argument(
        "--port",
        type=parse_port,
        default=DEFAULT_PORT,
        help="radio TCP port (default: %(default)s)",
    )
    parser.add_argument(
        "--icf",
        metavar="FILE",
        help="fresh Maker Reserved ICF backup; prompted before writing if omitted",
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="read and report radio details without loading an ICF or writing",
    )
    return parser


def styled_flag_state(state):
    """Color a Forced Narrow state consistently throughout the interface."""
    color = COLOR_RED if state == "on" else COLOR_GREEN
    return styled(state.upper(), STYLE_BOLD, color)


def display_runtime():
    """Print portable environment details useful in copied bug reports."""
    script_path = Path(__file__).resolve()
    try:
        script_hash = hashlib.sha256(script_path.read_bytes()).hexdigest()
    except OSError:
        script_hash = "<unavailable>"
    print("Runtime")
    print("  Started:        %s" % datetime.now().astimezone().isoformat(timespec="seconds"))
    print("  Script:         %s" % script_path)
    print("  Script SHA-256: %s" % script_hash)
    print("  Python:         %s" % platform.python_version())
    print("  Platform:       %s" % platform.platform())


def display_identity(identity, leading_blank=True):
    """Print every interpreted identity field without dumping the raw frame."""
    heading = ("\n" if leading_blank else "") + "Radio identity"
    print(styled(heading, STYLE_BOLD, COLOR_CYAN))
    print("  Family:         IC-F5330D/F6330D")
    print("  Exact model:    Not identified by the current protocol mapping")
    print("  Market:         Not identified (USA/EXP)")
    print("  Model code:     %s" % identity.model_code.hex().upper())
    print("  Product sig.:   %s" % (identity.product_code or "<blank>"))
    print("  ESN:            %s" % identity.esn)
    print("  Variant:        %s" % (identity.variant or "<blank>"))
    print("  Observed as:    %s" % OBSERVED_VARIANT_PROFILES.get(
        identity.variant,
        "No reported hardware mapping",
    ))
    print("  Identity data:  %d bytes" % identity.data_length)


def contiguous_address_ranges(addresses):
    """Group sorted clone addresses into ranges of adjacent 128-byte blocks."""
    addresses = tuple(sorted(addresses))
    if not addresses:
        return ()
    ranges = []
    start = previous = addresses[0]
    for address in addresses[1:]:
        if address != previous + BLOCK_SIZE:
            ranges.append((start, previous))
            start = address
        previous = address
    ranges.append((start, previous))
    return tuple(ranges)


def display_clone_summary(snapshot, heading="Clone read complete"):
    """Print clone geometry and flag details needed for compatibility reports."""
    flag_block = snapshot.blocks[FLAG_BLOCK_ADDRESS]
    mapping_validated = snapshot.identity.variant in VALIDATED_FLAG_VARIANTS
    readable = len(snapshot.blocks)
    print(styled("\n" + heading, STYLE_BOLD, COLOR_CYAN))
    print("  Completion:     %r" % snapshot.read_completion_token)
    print("  Completion hex: %s" % snapshot.read_completion_token.hex().upper())
    print("  Read blocks:    %d of %d" % (readable, len(WRITE_ADDRESSES)))
    print("  ICF-only:       %d blocks" % (len(WRITE_ADDRESSES) - readable))
    print("  Address span:   0x%08X-0x%08X" % (
        min(snapshot.blocks),
        max(snapshot.blocks),
    ))
    print("  Readable ranges:")
    for start, end in contiguous_address_ranges(snapshot.blocks):
        count = (end - start) // BLOCK_SIZE + 1
        print("    0x%08X-0x%08X  (%d blocks)" % (start, end, count))
    label = "Flag address" if mapping_validated else "Candidate addr."
    print("  %-15s 0x%08X (block 0x%08X + 0x%02X)" % (
        label + ":",
        FLAG_BLOCK_ADDRESS + FLAG_OFFSET,
        FLAG_BLOCK_ADDRESS,
        FLAG_OFFSET,
    ))
    label = "Flag byte" if mapping_validated else "Candidate byte"
    print("  %-15s 0x%02X (bit 0 = %d)" % (
        label + ":",
        flag_block.data[FLAG_OFFSET],
        1 if flag_block.data[FLAG_OFFSET] & FLAG_MASK else 0,
    ))
    print("  Block checksum: 0x%02X" % flag_block.checksum)
    label = styled("  Forced Narrow:", STYLE_BOLD, COLOR_CYAN)
    if mapping_validated:
        state = flag_state(snapshot)
        print("%s  %s" % (label, styled_flag_state(state)))
        return state
    print("%s  %s" % (label, styled("UNKNOWN", STYLE_BOLD, COLOR_YELLOW)))
    note = INVALIDATED_FLAG_NOTES.get(
        snapshot.identity.variant,
        "no validated field mapping for this protocol variant",
    )
    print("  Mapping status: NOT VALIDATED (%s)" % note)
    return None


def display_backup_summary(path, blocks):
    """Print the validated ICF geometry without exposing programming contents."""
    print(styled("\nMaker Reserved backup", STYLE_BOLD, COLOR_CYAN))
    print("  Path:           %s" % path)
    print("  ICF blocks:     %d" % len(blocks))
    print("  Address span:   0x%08X-0x%08X" % (min(blocks), max(blocks)))


def display_backup_validation(validation):
    """Explain every allowed backup-comparison exception."""
    print(styled("\nBackup comparison", STYLE_BOLD, COLOR_CYAN))
    print("  Compared blocks: %d" % validation.compared_blocks)
    if validation.skipped_blocks:
        print("  Special blocks:")
        for address in validation.skipped_blocks:
            if address in RADIO_READ_NORMALIZED_ADDRESSES:
                reason = "radio read is normalized; ICF value retained"
            else:
                reason = "radio supplies live value and checksum"
            print("    0x%08X  %s" % (address, reason))
    else:
        print("  Special blocks: none")
    if validation.volatile_differences:
        addresses = ", ".join(
            "0x%08X" % address for address in validation.volatile_differences
        )
        print("  Volatile bytes: %d (%s)" % (
            len(validation.volatile_differences),
            addresses,
        ))
    else:
        print("  Volatile bytes: none changed")
    print("  Flag difference: %s" % (
        "allowed (bit 0 only)" if validation.forced_narrow_difference else "none",
    ))


def display_write_plan(before, write_blocks, target):
    """Print the exact scope and protocol constants before operator approval."""
    current_block = before.blocks[FLAG_BLOCK_ADDRESS]
    target_block = write_blocks[FLAG_BLOCK_ADDRESS]
    print(styled("\nWrite plan", STYLE_BOLD, COLOR_CYAN))
    print("  Write blocks:   %d" % len(write_blocks))
    print("  Address span:   0x%08X-0x%08X" % (
        min(write_blocks),
        max(write_blocks),
    ))
    print("  Completion:     %r" % MAKER_WRITE_TOKEN)
    print("  Completion hex: %s" % MAKER_WRITE_TOKEN.hex().upper())
    print("  Flag byte:      0x%02X -> 0x%02X" % (
        current_block.data[FLAG_OFFSET],
        target_block.data[FLAG_OFFSET],
    ))
    print("  Block checksum: 0x%02X -> 0x%02X" % (
        current_block.checksum,
        target_block.checksum,
    ))
    print("  Forced Narrow:  %s -> %s" % (
        styled_flag_state(flag_state(before)),
        styled_flag_state(target),
    ))


def read_radio_with_diagnostics(host, port):
    """Perform the CPS two-connection read while printing useful milestones."""
    print(styled("\nReading radio @ %s:%d..." % (host, port), COLOR_CYAN))
    try:
        identity = identify_radio(host, port, DEFAULT_TIMEOUT)
        display_identity(identity)
        print(styled("\nReading complete clone map...", COLOR_CYAN))
        blocks, completion_token = read_clone(host, port, DEFAULT_TIMEOUT)
    except OSError as error:
        raise RadioError(
            "could not connect to radio at %s:%d. Check the address, Ethernet "
            "connection, radio power, and that CS-F5330D is closed. Details: %s"
            % (host, port, error)
        ) from error
    snapshot = Snapshot(identity, blocks, completion_token)
    display_clone_summary(snapshot)
    return snapshot


def wait_after_read(host, port, identity):
    """Report and wait for the restart caused by a complete clone read."""
    print(styled("\nWaiting for radio after clone read...", COLOR_CYAN))
    wait_for_radio_ready(
        host,
        port,
        DEFAULT_TIMEOUT,
        time.monotonic() + DEFAULT_RECONNECT_WAIT,
        identity,
    )
    print(styled("Radio is available.", COLOR_GREEN))


def run(host, port, icf_path=None, diagnose=False):
    """Execute the guarded backup, read, write, and verification workflow."""
    show_status(host, port)
    print(styled(
        "--- IC-F5330D / IC-F6330D Wideband Unlock ---\n",
        STYLE_BOLD,
        COLOR_CYAN,
    ))
    display_runtime()

    if diagnose:
        print(styled(
            "\nDiagnostic mode is read-only. No ICF will be loaded and no data will be written.",
            STYLE_BOLD,
            COLOR_YELLOW,
        ))
        snapshot = read_radio_with_diagnostics(host, port)
        wait_after_read(host, port, snapshot.identity)
        print(styled(
            "\nDiagnostic read completed. No data was written.",
            STYLE_BOLD,
            COLOR_GREEN,
        ))
        return 0

    if not confirm_maker_reserved_backup():
        print("\nNo change made.")
        return 0

    if not icf_path:
        print(styled("\nSelect the Maker Reserved backup file.", STYLE_BOLD, COLOR_CYAN))
    icf_path = choose_icf_path(icf_path)
    if not icf_path:
        print("\nNo change made.")
        return 0

    print(styled("\nValidating Maker Reserved backup file...", COLOR_CYAN))
    backup_path, icf_blocks = load_maker_reserved_icf(icf_path)
    display_backup_summary(backup_path, icf_blocks)

    before = read_radio_with_diagnostics(host, port)
    if before.identity.variant not in VALIDATED_FLAG_VARIANTS:
        wait_after_read(host, port, before.identity)
        require_validated_flag_mapping(before.identity)
    current = flag_state(before)
    print(styled("\nValidating backup against the radio...", COLOR_CYAN))
    validation = validate_icf_against_radio(icf_blocks, before)
    display_backup_validation(validation)
    print(styled("\nBackup matches the radio: %s" % backup_path, COLOR_GREEN))
    wait_after_read(host, port, before.identity)

    target = "off" if current == "on" else "on"
    write_blocks = full_write_image(icf_blocks, before, target)
    display_write_plan(before, write_blocks, target)
    if not ask_yes_no(
        styled_prompt(
            "\nTurn Forced Narrow %s? [y/N]: " % target.upper(),
        )
    ):
        print("\nNo change made.")
        return 0

    progress = WriteProgress()
    progress.start()
    try:
        write_full_clone(host, port, DEFAULT_TIMEOUT, write_blocks, progress.update)
    finally:
        progress.finish()
    print(styled("\nWaiting for radio...", COLOR_CYAN))
    restart_deadline = time.monotonic() + DEFAULT_RECONNECT_WAIT
    after = verify_radio_when_ready(
        host, port, DEFAULT_TIMEOUT, restart_deadline, before, target
    )
    wait_for_radio_ready(
        host,
        port,
        DEFAULT_TIMEOUT,
        time.monotonic() + DEFAULT_RECONNECT_WAIT,
        after.identity,
    )

    display_identity(after.identity)
    display_clone_summary(after, heading="Verification read complete")
    print(styled(
        "\nSuccess: Forced Narrow is %s. Verification passed." % target.upper(),
        STYLE_BOLD,
        COLOR_GREEN,
    ))
    return 0


def main(argv=None):
    configure_terminal_styles()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.icf and args.icf_file:
        parser.error("provide the ICF either positionally or with --icf, not both")
    if args.diagnose and (args.icf or args.icf_file):
        parser.error("--diagnose cannot be combined with an ICF file")
    return run(
        args.host,
        args.port,
        args.icf or args.icf_file,
        diagnose=args.diagnose,
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RadioError, OSError, ValueError, KeyError) as error:
        print(styled("\nERROR: %s" % error, STYLE_BOLD, COLOR_RED), file=sys.stderr)
        print(
            "Copy the complete output from this run when reporting the problem.",
            file=sys.stderr,
        )
        sys.exit(1)
