# CS-F5330D Forced Narrow CPS Patch

This tool creates a patched copy of Icom CS-F5330D Revision 1.50. The patched
CPS exposes the radio's hidden, protected **Forced Narrow** setting through a
visible Maker Reserved row.

It is intended for IC-F5330D and IC-F6330D radios that keep changing **Forced
Narrow** back to `ON`.

> [!CAUTION]
> ## Make a Maker Reserved `.icf` backup first
>
> Your first operation with the radio must be a **read**, followed immediately
> by saving an untouched Maker Reserved `.icf` file.
>
> - Read the exact radio you intend to change.
> - Save the file before changing any setting.
> - Do not use a blank file or a file from another radio.
> - Keep the backup untouched and store a second copy somewhere safe.
> - Do not write anything until this backup exists.
>
> Maker Reserved data includes radio-specific programming and calibration.
> Writing the wrong file can make the radio operate incorrectly.

## What you need

- A Windows computer
- Icom CS-F5330D Revision 1.50 already installed
- The radio connected with stable power and Ethernet
- The computer configured so it can communicate with the radio's IP address

The patcher checks the normal installation folder automatically:

```text
C:\Program Files (x86)\Icom\CS-F5330D
```

## Quick start

### 1. Create the patched CPS

1. Download this repository as a ZIP.
2. Extract the entire ZIP to a normal writable folder, such as the Desktop.
3. Open the extracted folder.
4. Double-click **`PATCH-CPS.cmd`**.
5. Wait for this message:

   ```text
   Patched CPS created and verified successfully.
   ```

6. Press a key to close the patcher.

The patcher creates this new folder beside itself:

```text
CS-F5330D-Forced-Narrow
```

The original Icom installation is not changed.

> [!IMPORTANT]
> `PATCH-CPS.cmd` is the only patching file you need to run. Do not open or
> modify anything in the `_internal` folder.

If the patcher reports an unsupported hash, an unexpected file, or any other
error, stop. Do not attempt to force the patch onto that CPS version.

### 2. Read and back up the radio

Do this before changing any setting:

1. Open the generated `CS-F5330D-Forced-Narrow` folder.
2. Double-click **`START-FORCED-NARROW-RESERVE.cmd`**.
3. Confirm that CS-F5330D opens in **Maker Reserved** mode.
4. Read the radio.
5. As soon as the read finishes, save it as a native `.icf` file with an
   unmistakable name, for example:

   ```text
   ORIGINAL-MAKER-BACKUP-DO-NOT-EDIT.icf
   ```

6. Copy that backup somewhere else for safekeeping.
7. Use **Save As** to create a separate working file. Make changes only to the
   working copy.

If you did not read the radio yourself and save this backup, do not continue.

### 3. Turn Forced Narrow off

You must turn off two related settings:

1. In **Maker Reserved**, find **Set Mode Access** and set it to `OFF`.

   In this patched CPS only, **Set Mode Access is a proxy for the protected
   Forced Narrow setting**. It no longer edits the real Set Mode Access option.

2. Open **Common > Common > Others**.
3. Set the ordinary **Forced Narrow** row to `OFF`.
4. Open the desired analog memory channels and set **Bandwidth** to `Wide` where
   appropriate.
5. Recheck all of the following before writing:

   - Maker Reserved proxy (**Set Mode Access**) is `OFF`
   - Ordinary **Forced Narrow** is `OFF`
   - Frequencies are correct
   - Desired analog channels are set to `Wide`

### 4. Write and verify

1. Keep the radio on stable power and maintain the Ethernet connection.
2. Select **Program > Write to TR**.
3. The Maker Reserved warning is expected. Continue only if the working file was
   read from this exact radio.
4. Do not disconnect power, Ethernet, or the computer during the write.
5. Wait for CPS to finish and for the radio to restart completely.
6. Power-cycle the radio.
7. Read the radio again using the patched Maker Reserved CPS.
8. Confirm that both of these still show `OFF`:

   - Maker Reserved proxy (**Set Mode Access**)
   - **Common > Common > Others > Forced Narrow**

If either setting returns to `ON`, stop testing and do not assume the radio is
operating wideband.

## Restore the original radio data

To undo the protected-setting change:

1. Start the patched CPS with `START-FORCED-NARROW-RESERVE.cmd`.
2. Open the untouched Maker Reserved backup from that exact radio.
3. Write it to the radio.
4. Do not interrupt the write.
5. Power-cycle the radio.
6. Read it back and verify the restored settings.

A normal-mode CPS write may not restore protected Maker Reserved data. Use the
patched CPS in Maker Reserved mode for restoration.

## Common problems

### The patcher says the executable hash is unsupported

The installed CPS is not the exact supported Revision 1.50 build. Nothing was
patched. Do not substitute another executable or remove the hash check.

### The patched output folder already exists

Running `PATCH-CPS.cmd` again verifies the existing patched CPS, builds a fresh
copy, and replaces the old generated folder automatically.

The patcher will not delete unexpected files. If it finds a backup, codeplug, or
anything else that was not part of the generated CPS, it stops and lists those
files. Move them somewhere safe and run the patcher again.

If the existing executable is incomplete or does not have the expected hash,
the patcher also refuses to overwrite it.

### Maker Reserved is not visible

Close CPS and start it with the generated
`START-FORCED-NARROW-RESERVE.cmd`. Starting the normal Icom shortcut does not
enable Maker Reserved mode.

### Windows warns about the patched executable

Changing four bytes invalidates Icom's original digital signature. Windows or
security software may therefore warn about the copied executable. Continue only
if the patcher reported successful verification and the patched SHA-256 matches
the value documented below.

## Why this patch is necessary

Affected radios contain two relevant settings:

1. The ordinary Forced Narrow option shown under **Common > Common > Others**.
2. A protected Maker Reserved Forced Narrow value that normal CPS does not show.

When the protected value is enabled, the radio can restore the ordinary option
to `ON`, regardless of what was selected in normal CPS. Enabling the documented
**Forced Narrow Change** option also does not resolve this behavior on the
tested radios.

CS-F5330D already contains a native `MakerReservedSetting.ForcedNarrow`
property, including its getter, setter, serialization, model-specific handling,
and write behavior. The software simply does not provide a normal visible row
for it.

Using that native property is preferable to independently reproducing Icom's
undocumented clone protocol. Different radio revisions can expose different
memory layouts, while CPS already knows how to prepare and write the appropriate
Maker Reserved image.

## How the patch works

The Maker Reserved UI normally connects its visible **Set Mode Access** row to:

```text
get_SetModeAccess()
set_SetModeAccess(Boolean)
```

The patch redirects that row to the native hidden methods:

```text
get_ForcedNarrow()
set_ForcedNarrow(Boolean)
```

It changes two .NET method tokens—four executable bytes total:

| File offset | Original bytes | Patched bytes |
|---:|---:|---:|
| `0x00097F4C` | `0D 22` | `B5 20` |
| `0x00097F5D` | `0E 22` | `B6 20` |

No radio firmware is modified. The patcher itself does not read, write, or
connect to the radio.

## Supported CPS and verification

The patcher accepts only this exact executable:

| Property | Required value |
|---|---|
| CPS revision | 1.50 |
| Executable version | 1.5.0.35 |
| Filename | `EX4173A.exe` |
| Original SHA-256 | `3F89CC6B042E1908B94F7146AF8235F8B5D585C028B5AEB6056BF79E353B08B2` |

Expected patched SHA-256:

```text
8FF562856D6B26254D1A9205A5DAB0576C7F914B3972505E6808D9809518E245
```

The strict hashes prevent fixed offsets from being applied to a different CPS
build. The patcher:

1. Verifies the original executable.
2. Copies the complete CPS folder to a temporary location.
3. Verifies the original bytes at both patch locations.
4. Changes the four bytes.
5. Verifies the complete patched executable hash.
6. Publishes the output folder only after every check succeeds.

The original installed CPS is never modified. To uninstall the patched copy,
close CPS and delete the generated `CS-F5330D-Forced-Narrow` folder.

## RF verification

Wide and narrow FM normally have the same carrier power. Do not test this change
by comparing RF power or perceived loudness.

Verify deviation or occupied bandwidth using suitable test equipment, a dummy
load, and a properly rated attenuator or coupler. Never connect a transmitter
directly to an SDR or receiver input.

## Safety and legal notice

This is an independent experimental project. It is not affiliated with,
authorized by, supported by, or endorsed by Icom Inc.

Changing this setting does not authorize transmission or make a radio legal for
a particular service. Follow all laws, licence conditions, equipment rules,
channel plans, emission limits, and bandwidth restrictions that apply to you.
Transmit only when properly authorized.

Modified programming software and Maker Reserved writes carry risk. Keep an
untouched backup from the exact radio, use stable power and communications, and
accept responsibility for the results.
