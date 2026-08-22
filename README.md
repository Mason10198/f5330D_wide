# CS-F5330D Forced Narrow CPS Patch

This project patches a user-supplied copy of Icom CS-F5330D Revision 1.50 so
its native protected **Forced Narrow** property can be edited in Maker Reserved
mode.

The patch does not contain or download Icom software, firmware, codeplugs, or
radio calibration data. It verifies the user's installed CPS, copies the whole
CPS folder to a separate writable location, patches only that copy, and verifies
the finished executable.

## Why patch CPS?

Some U.S.-market IC-F5330D and IC-F6330D radios keep a protected Forced Narrow
value enabled. While it is enabled, the radio forces analog channels to narrow
bandwidth regardless of their individual channel settings. Changing the normal
**Forced Narrow** row does not persist, and the documented **Forced Narrow
Change** option does not override the protected value.

Different radio revisions can expose different clone-memory layouts. Using the
native CPS property leaves model-specific data handling, checksums, complete
writes, and readback to Icom's software instead of duplicating those undocumented
details in a separate programming utility.

## Supported CPS

The patcher accepts only this exact executable:

| Property | Required value |
|---|---|
| CPS revision | 1.50 |
| Executable version | 1.5.0.35 |
| Filename | `EX4173A.exe` |
| Original SHA-256 | `3F89CC6B042E1908B94F7146AF8235F8B5D585C028B5AEB6056BF79E353B08B2` |

The verified patched SHA-256 is:

```text
8FF562856D6B26254D1A9205A5DAB0576C7F914B3972505E6808D9809518E245
```

Any other executable is rejected without modification.

## Create the patched CPS

1. Install CS-F5330D Revision 1.50 normally.
2. Download and extract this repository to a writable folder.
3. Double-click `PATCH-CPS.cmd`.
4. If the default installation is not found, enter the folder containing your
   original `EX4173A.exe`.
5. When complete, open the generated `CS-F5330D-Forced-Narrow` folder and run
   `START-FORCED-NARROW-RESERVE.cmd`.

`PATCH-CPS.cmd` is the only file the user needs to run. The `_internal` folder
contains its PowerShell engine and does not need to be opened or modified.

The default installation checked by the patcher is:

```text
C:\Program Files (x86)\Icom\CS-F5330D
```

The original installation is never modified. To remove the patched copy, close
CPS and delete the generated `CS-F5330D-Forced-Narrow` folder.

## Change Forced Narrow

Maker Reserved files contain radio-specific programming and calibration data.
Never write a blank file or a file read from another radio.

1. Connect the target radio using stable power and Ethernet.
2. Start `START-FORCED-NARROW-RESERVE.cmd`.
3. Read the radio and immediately save an untouched Maker Reserved `.icf`
   backup. Store another copy somewhere safe.
4. Save a separate working copy.
5. Open **Maker Reserved** and set **Set Mode Access** to `OFF`.
6. In the patched CPS only, that row is a proxy for the protected native
   **Forced Narrow** property. It no longer changes the real Set Mode Access
   setting.
7. Open **Common > Common > Others** and set the ordinary **Forced Narrow** row
   to `OFF`.
8. Set each desired analog channel's **Bandwidth** to `Wide`.
9. Recheck the proxy row, ordinary Forced Narrow row, frequencies, and channel
   bandwidths, then write the working file to the radio.
10. Do not interrupt power or communications. After the write completes,
    power-cycle the radio.
11. Read the radio again with the patched CPS and verify that both Forced Narrow
    values remain `OFF`.

To restore the original protected setting, open the untouched Maker Reserved
backup in the patched CPS, write it to the same radio, power-cycle, and read it
back for verification.

## How the patch works

CS-F5330D already contains the hidden native `ForcedNarrow` property. The patch
changes two .NET UI method tokens so the existing **Set Mode Access** row calls
`get_ForcedNarrow()` and `set_ForcedNarrow(Boolean)` instead. Four executable
bytes change; no firmware or radio programming data is embedded or modified by
the patcher itself.

The strict original and patched hashes protect against applying fixed offsets
to a different CPS build. The generated CPS folder is created transactionally:
an incomplete or incorrectly hashed build is not published as usable output.

Changing an executable necessarily invalidates its original Authenticode
signature. Windows or security software may therefore warn about the patched
copy. The patcher's final SHA-256 check verifies the exact expected four-byte
result, but it does not recreate Icom's signature.

## Safety and legal notice

This is an independent experimental project. It is not affiliated with,
authorized by, supported by, or endorsed by Icom Inc.

Changing this setting does not authorize transmission or make a radio legal for
a particular service. Follow all laws, licence conditions, equipment rules,
channel plans, emission limits, and bandwidth restrictions that apply to you.
Transmit only when properly authorized.

Wide and narrow FM normally have the same carrier power. Verify deviation or
occupied bandwidth with suitable test equipment, a dummy load, and a properly
rated attenuator or coupler. Never connect a transmitter directly to an SDR or
receiver input.

Modified programming software and Maker Reserved writes carry risk. Keep an
untouched backup from the exact radio, use stable power and communications, and
accept responsibility for the results.
