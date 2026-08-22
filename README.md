# CS-F5330D Forced Narrow CPS Patch

This tool creates a patched copy of Icom CS-F5330D Revision 1.50. The patched
CPS exposes the radio's hidden, protected **Forced Narrow** setting through a
clearly labelled field under **Maker Reserved > Bandwidth**.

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

If you do not have a copy of CS-F5330D V1.50, you can search the web for it
like this: [Google search for **\"Icom CS-F5330D V1.50\"**](https://www.google.com/search?q=%22Icom+CS-F5330D+V1.50%22).

The patcher checks the normal installation folder automatically:

```text
C:\Program Files (x86)\Icom\CS-F5330D
```

If CS-F5330D is installed somewhere else, the patcher asks for its location.
You can enter the CS-F5330D folder, paste the full path to `EX4173A.exe`, or
drag either one into the patcher window.

## Quick start

### 1. Create the patched CPS

1. Download this repository as a ZIP.
2. Extract the entire ZIP to a normal writable folder, such as the Desktop.
3. Open the extracted folder.
4. Double-click **`PATCH-CPS.cmd`**.
5. The patcher automatically looks for CS-F5330D in its default installation
   folder. If it cannot find the supported CPS there, enter the folder that
   contains `EX4173A.exe` when prompted.
6. If a verified patched copy already exists, the patcher gives you two choices:

   - Press **Enter** to open the existing patched CPS immediately.
   - Type **`R`** and press **Enter** to replace it with a freshly patched copy.

7. On the first run, or after choosing `R`, wait for this message:

   ```text
   SUCCESS: Patched CPS created and verified.
   ```

8. Press **Enter** when prompted to open the patched CPS in **Maker Reserved**
   mode.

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

The patched CPS opens automatically after Step 1. Do this before changing any
setting:

1. Confirm that **Maker Reserved** appears at the bottom of the left pane. If it
   is missing, close CPS and use
   `CS-F5330D-Forced-Narrow\START-FORCED-NARROW-RESERVE.cmd`.
2. Read the radio. Do not begin with a blank file and do not open a codeplug
   from another radio.
3. As soon as the read finishes, save it as a native `.icf` file with an
   unmistakable name, for example:

   ```text
   ORIGINAL-MAKER-BACKUP-DO-NOT-EDIT.icf
   ```

4. Copy that backup somewhere else for safekeeping.
5. Use **Save As** to create a separate working file. Make changes only to the
   working copy.

If you did not read the radio yourself and save this backup, do not continue.

### 3. Turn Forced Narrow off

You must turn off two related settings:

1. Select **Maker Reserved** in the left pane and scroll to the **Bandwidth**
   section at the bottom. Set **Forced Narrow** to `OFF`.

   The patched row appears below **Set Mode Access**, which remains a separate,
   unchanged setting:

   ![Protected Forced Narrow row highlighted under Maker Reserved Bandwidth](_internal/images/1.png)

2. Expand **Common** in the left pane, select its **Common** page, and scroll to
   **Others**. Set this ordinary **Forced Narrow** row to `OFF` as well:

   ![Ordinary Forced Narrow row highlighted under Common, Common, Others](_internal/images/2.png)

3. Open the desired analog memory channels and set **Bandwidth** to `Wide` where
   appropriate.
4. Recheck all of the following before writing:

   - **Maker Reserved > Bandwidth > Forced Narrow** is `OFF`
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

   - **Maker Reserved > Bandwidth > Forced Narrow**
   - **Common > Common > Others > Forced Narrow**

If either setting returns to `ON`, stop testing and do not assume the radio is
operating wideband.

> [!NOTE]
> ## This should normally be a one-time change
>
> After the protected setting is written successfully, you should not need to
> run the patched CPS again unless something later overwrites or resets the
> radio's Maker Reserved data.
>
> Possible examples include restoring a Maker Reserved file, service-level
> programming, or another operation that rewrites that memory area. A firmware
> update might also affect it, but that has **not been verified**. There is no
> evidence here that a normal firmware update definitely resets the setting.
>
> If the radio begins forcing narrowband again, read it with the patched CPS and
> check both Forced Narrow fields before writing anything.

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

### The patcher says a file hash is unsupported

The installed CPS is not the exact supported Revision 1.50 build. Nothing was
patched. Do not substitute another file or remove the hash check.

### The patched output folder already exists

Running `PATCH-CPS.cmd` again verifies the existing patched CPS and asks what to
do. Press **Enter** to launch the existing copy, or type **`R`** and press
**Enter** to build a fresh copy and replace it safely.

If it finds an earlier verified build that used **Set Mode Access** for the
protected setting, it does not offer to launch that obsolete build. It safely
replaces it with the current patch, which leaves **Set Mode Access** untouched.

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

Changing two bytes invalidates Icom's original digital signature. Windows or
security software may therefore warn about the copied executable. Continue only
if the patcher reported successful verification and both patched SHA-256 values
match those documented below.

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
and write behavior. The software simply does not expose it as a clearly labelled
field.

Using that native property is preferable to independently reproducing Icom's
undocumented clone protocol. Different radio revisions can expose different
memory layouts, while CPS already knows how to prepare and write the appropriate
Maker Reserved image.

## What happens to Show Setting

Revision 1.50 does not contain an unused Boolean row that can safely be turned
into a new control. The patch therefore repurposes **Maker Reserved > Bandwidth
> Show Setting**, as that is the least disruptive existing field.

In the patched CPS, that row is labelled **Forced Narrow** and edits the
protected Forced Narrow value. The original Show Setting value remains in the
radio data, but it cannot be changed through the patched copy. Use the untouched
original CPS if you specifically need to edit Show Setting.

Except for the repurposed Show Setting row, **Set Mode Access and all other
visible fields retain their original behavior.**

## How the patch works

The Maker Reserved **Show Setting** row normally calls:

```text
get_ShowSetting()
set_ShowSetting(Boolean)
```

The patch redirects it to:

```text
get_ForcedNarrow()
set_ForcedNarrow(Boolean)
```

It changes two .NET method-token operands—two executable bytes total:

| File offset | Original bytes | Patched bytes |
|---:|---:|---:|
| `0x00097F6C` | `B7 20` | `B5 20` |
| `0x00097F7D` | `B8 20` | `B6 20` |

The patch also changes the copied English UI overlay's label for that row from
**Show Setting** to **Forced Narrow**. This makes the control accurately
describe the value it reads and writes. The original installed CPS remains
untouched.

No radio firmware is modified. The patcher itself does not read, write, or
connect to the radio.

## Supported CPS and verification

The patcher accepts only these exact Revision 1.50 files:

| Property | Required value |
|---|---|
| CPS revision | 1.50 |
| Executable version | 1.5.0.35 |
| Original executable SHA-256 | `3F89CC6B042E1908B94F7146AF8235F8B5D585C028B5AEB6056BF79E353B08B2` |
| Original English overlay SHA-256 | `224FEF351BAA157FB7973F374B3D3CF98ADD7F5A33D49F6B96960186F7F35697` |

Expected patched SHA-256 values:

```text
EX4173A.exe:       82CFEA2FF94C6801DC05FB5F64AC5BDBEAE823BA829B026B54D551B228D3B8DA
EX4173AL_ENG.OVL:  C01A18516E98668A75186C9187375DCB3D39FA715CA846EF254FF446AA69FE36
```

The strict hashes prevent fixed offsets from being applied to a different CPS
build. The patcher:

1. Verifies the original executable and English UI overlay.
2. Copies the complete CPS folder to a temporary location.
3. Verifies the original bytes at both patch locations.
4. Changes the two bytes.
5. Replaces exactly one expected English label.
6. Verifies both complete patched-file hashes.
7. Publishes the output folder only after every check succeeds.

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
