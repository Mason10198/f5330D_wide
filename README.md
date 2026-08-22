# f5330d_wide

`f5330d_wide` is a small command-line utility that reads and changes the
protected **Forced Narrow** setting on Icom IC-F5330D and IC-F6330D radios over
Ethernet.

Writing is currently enabled only for the validated protocol variant `32B`.
Other layouts can be inspected with diagnostic mode, but the utility refuses to
write until their Forced Narrow field location is independently verified.

## Why this tool exists

On affected radios, **Forced Narrow** is held on by protected programming data.
When it is on, the radio forces channel bandwidth to Narrow regardless of the
bandwidth selected for an individual memory channel.

The normal controls do not resolve this behavior:

- Setting **Forced Narrow** to `OFF` in CS-F5330D does not persist. The radio
  restores it to `ON` after programming, and a subsequent read shows it on
  again.
- Enabling the documented **Forced Narrow Change** option does not allow the
  setting to be changed.

This utility changes the protected Forced Narrow value through the complete
Maker Reserved programming image instead of relying on the normal CPS control.
It then reads the radio back and verifies that the value remained changed and
that no unexpected readable programming data changed.

> [!NOTE]
> Turning **Forced Narrow** off does not configure channels for wide bandwidth.
> Each applicable channel must still be programmed for the desired bandwidth
> in CPS.

> [!CAUTION]
> This is an independent, experimental project. It is not affiliated with,
> authorized by, supported by, or endorsed by Icom Inc.
>
> Changing this setting does not grant permission to transmit or make a radio
> legal for a particular service. Radio spectrum, channel bandwidth, equipment
> approval, programming, and operator-licensing rules vary by country and
> service. Use only frequencies, bandwidths, power levels, and emission types
> permitted by the laws and licence or authorization that apply to you. Do not
> transmit unless you are legally authorized to do so.
>
> This software writes programming data to radio hardware and may not work with
> every hardware or firmware revision. You accept all risk. Keep a known-good
> backup and stable power and Ethernet throughout every write.

## Requirements

- Python 3.8 or newer
- Icom CS-F5330D programming software
- A stable Ethernet connection to the radio
- A computer that can reach the radio's IP address

The utility has no third-party Python dependencies and runs on Windows, macOS,
and Linux. Creating the required CS-F5330D backup requires Windows.

## Create a backup first

The utility does **not** create a backup. Before using it:

1. Start CS-F5330D in Maker Reserved mode with `EX4173A.exe /reserve`.
2. Read the radio.
3. Save the result as a native `.icf` file.
4. Close CS-F5330D.

The default installation can be started from PowerShell with:

```powershell
& "C:\Program Files (x86)\Icom\CS-F5330D\EX4173A.exe" /reserve
```

When installed at that location, the utility offers to open CPS in Maker
Reserve mode for you.

Keep the `.icf` somewhere safe. It is the recovery copy of the radio's original
programming. Use a freshly read backup from the same radio; the utility rejects
an incomplete or mismatched file.

## Run the utility

The simplest method is interactive:

```console
python f5330d_wide.py
```

Follow the prompts. You can browse for the `.icf`, paste its path, or drag the
file into the terminal.

To collect radio and protocol details without loading an ICF or writing data:

```console
python f5330d_wide.py --diagnose
```

Diagnostic mode performs a complete clone read, which restarts the radio, but
does not write anything. Its continuous output is intended to be copied into a
bug report.

The backup can also be supplied directly:

```console
python f5330d_wide.py BACKUP.icf
```

The default radio address is `192.168.0.1:53000`. To use another address:

```console
python f5330d_wide.py --host 192.168.10.1 --port 53000 BACKUP.icf
```

On systems where Python 3 is named `python3`, substitute `python3` in these
commands. Run `python f5330d_wide.py --help` to see all options. Set the standard
`NO_COLOR` environment variable if plain terminal output is preferred.

## Network setup

The computer must already be able to reach the radio over IP; this utility does
not change network-adapter settings.

For a radio using the default `192.168.0.1` address, a directly connected
computer or one on the same Ethernet switch can use an unused address such as
`192.168.0.99` with subnet mask `255.255.255.0`. Do not assign the radio's own
address to the computer.

## Built-in safeguards

Before writing, the utility verifies the Maker Reserved file, radio model code,
ESN, clone-memory boundaries, and readable programming data. Different radio
variants can expose different sparse sets of readable blocks; the utility uses
the map returned by the connected radio while rejecting blocks outside the
known complete write image. It combines the backup with checksums read from the
target radio, changes only Forced Narrow, and refuses to continue if the backup
does not match.

A small set of radio-generated bytes is known to change between consecutive
reads. The utility ignores only those exact byte addresses during backup
comparison, reports each exception, and preserves the connected radio's current
live block and checksum in the write image. This differs intentionally from CPS,
which was observed replaying the values saved in the ICF during a no-change
write. The utility does not accept arbitrary differences or exempt the
surrounding blocks.

After writing, it waits for the radio to restart, reads it again, and reports
success only when Forced Narrow has the requested value and no unexpected
readable data changed.

Protocol compatibility does not prove that the protected setting has the same
location on every layout. A real variant `411` utility test changed candidate
byte `0x18B` from `0x8F` to `0x8E`; the radio accepted it, retained it, and
passed a complete readback, but CPS still reported Forced Narrow ON. The `32B`
field mapping is therefore invalid for `411`. The utility reports the raw
candidate byte in diagnostic mode but refuses to write unvalidated variants.

The protocol implementation was developed from CS-F5330D packet captures and
tested in both directions on two variant `32B` radios. The read/write transport
also works on the observed `411` radio, but its Forced Narrow field has not yet
been located. Untested hardware and firmware revisions remain experimental.

Observed profiles currently include:

| Reported radio | Protocol variant | Product signature | Read token | Read blocks | OFF byte | Evidence |
|---|---:|---:|---|---:|---:|---|
| IC-F6330D USA, two tested radios | `32B` | `5A68` | `Icom Inc.2B` | 811 | `0x8C` | Utility writes tested |
| IC-F6330D USA, Main Unit Rev 1.2 | `411` | `5A68` | `Icom Inc.11` | 1,041 | Unknown | Protocol validated; `0x18B` mapping disproven |

These are observations, not identifiers guaranteed by Icom. No F5330D or EXP
profile has been captured yet.

If a write is interrupted or the radio does not behave as expected, stop using
the utility and restore the known-good Maker Reserved `.icf` with CS-F5330D.

## Reporting another radio variant

Start with the following information:

- The exact model from the radio label: IC-F5330D or IC-F6330D
- USA or EXP version
- Radio firmware version and CS-F5330D revision
- The complete output from `python f5330d_wide.py --diagnose`
- One Maker Reserved CPS read capture and the `.icf` saved from that same read

To capture the read:

1. Close this utility and start CS-F5330D with `EX4173A.exe /reserve`.
2. Start Wireshark on the radio's Ethernet interface. An optional capture
   filter is `host 192.168.0.1 and tcp port 53000`; substitute the radio's IP if
   needed.
3. In CPS, read the radio once and wait until the operation and radio restart
   are complete.
4. Stop the capture immediately, save it as `.pcapng`, and save the read data as
   a native `.icf` without making edits.

After that evidence has been reviewed, write compatibility can be confirmed
with two additional, separate captures:

1. Load the freshly read Maker Reserved `.icf`, make no changes, capture one CPS
   write, and stop after CPS finishes and the radio restarts.
2. Start a new capture, immediately read the radio back once, and save the
   resulting `.icf` separately.

Use stable power and Ethernet for every write. ICF and capture files can contain
radio programming, identifiers, IP addresses, and other private information;
share them privately and do not commit them to this repository.
