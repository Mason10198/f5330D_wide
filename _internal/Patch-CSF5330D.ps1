[CmdletBinding()]
param(
    [string]$SourceFolder,
    [string]$OutputFolder,
    [switch]$NoLaunch
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$ExecutableName = 'EX4173A.exe'
$LanguageFileName = 'EX4173AL_ENG.OVL'
$ExpectedOriginalHash = '3F89CC6B042E1908B94F7146AF8235F8B5D585C028B5AEB6056BF79E353B08B2'
$ExpectedPatchedHash = '82CFEA2FF94C6801DC05FB5F64AC5BDBEAE823BA829B026B54D551B228D3B8DA'
$ExpectedOriginalLanguageHash = '224FEF351BAA157FB7973F374B3D3CF98ADD7F5A33D49F6B96960186F7F35697'
$ExpectedPatchedLanguageHash = 'C01A18516E98668A75186C9187375DCB3D39FA715CA846EF254FF446AA69FE36'
# Recognize both previously published Set Mode Access builds only so they can
# be replaced safely. They are never accepted as the current output.
$PreviousSetModePatchedHash = '8FF562856D6B26254D1A9205A5DAB0576C7F914B3972505E6808D9809518E245'
$PreviousSetModeLanguageHash = '0D3ABBE1AA74E7F8BD7AC0ACC7A21ADDFE725E6E427FF3C97A893991B597E8C2'
$DefaultInstallFolder = 'C:\Program Files (x86)\Icom\CS-F5330D'
$PackageRoot = Split-Path -Path $PSScriptRoot -Parent

if ([string]::IsNullOrWhiteSpace($OutputFolder)) {
    $OutputFolder = Join-Path $PackageRoot 'CS-F5330D-Forced-Narrow'
}

function Get-Sha256([string]$Path) {
    $Stream = [IO.File]::OpenRead($Path)
    $Sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $Digest = $Sha256.ComputeHash($Stream)
        return [BitConverter]::ToString($Digest).Replace('-', '')
    }
    finally {
        $Sha256.Dispose()
        $Stream.Dispose()
    }
}

function Resolve-CpsFolder([string]$Candidate) {
    if ([string]::IsNullOrWhiteSpace($Candidate)) {
        return $null
    }

    $Path = $Candidate.Trim().Trim('"')
    if (Test-Path -LiteralPath $Path -PathType Leaf) {
        if ([IO.Path]::GetFileName($Path) -ine $ExecutableName) {
            return $null
        }
        $Path = Split-Path -LiteralPath $Path -Parent
    }

    if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
        return $null
    }

    return [IO.Path]::GetFullPath($Path).TrimEnd('\')
}

function Test-CpsFolder([string]$Candidate, [switch]$Quiet) {
    $Folder = Resolve-CpsFolder $Candidate
    if (-not $Folder) {
        if (-not $Quiet) {
            Write-Warning 'That path is not a CS-F5330D folder or EX4173A.exe.'
        }
        return $null
    }

    $Executable = Join-Path $Folder $ExecutableName
    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
        if (-not $Quiet) {
            Write-Warning "The folder does not contain $ExecutableName."
        }
        return $null
    }

    $Hash = (Get-Sha256 $Executable).ToUpperInvariant()
    if ($Hash -ne $ExpectedOriginalHash) {
        if (-not $Quiet) {
            Write-Warning "Unsupported executable SHA-256: $Hash"
            Write-Warning "Required Revision 1.50 SHA-256: $ExpectedOriginalHash"
        }
        return $null
    }

    $LanguageFile = Join-Path $Folder $LanguageFileName
    if (-not (Test-Path -LiteralPath $LanguageFile -PathType Leaf)) {
        if (-not $Quiet) {
            Write-Warning "The folder does not contain $LanguageFileName."
        }
        return $null
    }

    $LanguageHash = (Get-Sha256 $LanguageFile).ToUpperInvariant()
    if ($LanguageHash -ne $ExpectedOriginalLanguageHash) {
        if (-not $Quiet) {
            Write-Warning "Unsupported English label file SHA-256: $LanguageHash"
            Write-Warning "Required Revision 1.50 label SHA-256: $ExpectedOriginalLanguageHash"
        }
        return $null
    }

    return $Folder
}

function Write-ReserveLauncher([string]$Folder) {
    $Launcher = Join-Path $Folder 'START-FORCED-NARROW-RESERVE.cmd'
    $Content = "@echo off`r`nstart `"CS-F5330D Forced Narrow`" /D `"%~dp0`" `"%~dp0EX4173A.exe`" /reserve`r`n"
    [IO.File]::WriteAllText($Launcher, $Content, [Text.Encoding]::ASCII)
}

function Start-MakerReservedCps([string]$Folder) {
    Start-Process `
        -FilePath (Join-Path $Folder $ExecutableName) `
        -ArgumentList '/reserve' `
        -WorkingDirectory $Folder
}

function Get-PatchedOutputKind([string]$Folder) {
    $Executable = Join-Path $Folder $ExecutableName
    $LanguageFile = Join-Path $Folder $LanguageFileName
    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf) -or
        -not (Test-Path -LiteralPath $LanguageFile -PathType Leaf)) {
        return 'Unknown'
    }

    $ExecutableHash = (Get-Sha256 $Executable).ToUpperInvariant()
    $LanguageHash = (Get-Sha256 $LanguageFile).ToUpperInvariant()
    if ($ExecutableHash -eq $ExpectedPatchedHash -and $LanguageHash -eq $ExpectedPatchedLanguageHash) {
        return 'Current'
    }
    if ($ExecutableHash -eq $PreviousSetModePatchedHash) {
        if ($LanguageHash -eq $PreviousSetModeLanguageHash) {
            return 'PreviousSetModeRelabeled'
        }
        if ($LanguageHash -eq $ExpectedOriginalLanguageHash) {
            return 'PreviousSetModeProxy'
        }
    }
    return 'Unknown'
}

function Test-PatchedOutput([string]$Folder) {
    return (Get-PatchedOutputKind $Folder) -eq 'Current'
}

function Replace-AsciiTextOnce([string]$Path, [string]$Before, [string]$After) {
    $Bytes = [IO.File]::ReadAllBytes($Path)
    $BeforeBytes = [Text.Encoding]::ASCII.GetBytes($Before)
    $AfterBytes = [Text.Encoding]::ASCII.GetBytes($After)
    $MatchOffset = -1

    for ($Offset = 0; $Offset -le $Bytes.Length - $BeforeBytes.Length; $Offset++) {
        $Matches = $true
        for ($Index = 0; $Index -lt $BeforeBytes.Length; $Index++) {
            if ($Bytes[$Offset + $Index] -ne $BeforeBytes[$Index]) {
                $Matches = $false
                break
            }
        }
        if ($Matches) {
            if ($MatchOffset -ge 0) {
                throw "The expected label occurs more than once in $Path."
            }
            $MatchOffset = $Offset
        }
    }

    if ($MatchOffset -lt 0) {
        throw "The expected label was not found in $Path."
    }

    $NewBytes = New-Object byte[] ($Bytes.Length - $BeforeBytes.Length + $AfterBytes.Length)
    [Array]::Copy($Bytes, 0, $NewBytes, 0, $MatchOffset)
    [Array]::Copy($AfterBytes, 0, $NewBytes, $MatchOffset, $AfterBytes.Length)
    $RemainingSource = $MatchOffset + $BeforeBytes.Length
    $RemainingDestination = $MatchOffset + $AfterBytes.Length
    $RemainingLength = $Bytes.Length - $RemainingSource
    [Array]::Copy($Bytes, $RemainingSource, $NewBytes, $RemainingDestination, $RemainingLength)
    [IO.File]::WriteAllBytes($Path, $NewBytes)
}

function Get-UnexpectedOutputFiles([string]$Source, [string]$Output) {
    $Allowed = @{}
    $SourcePrefix = $Source.TrimEnd('\') + '\'
    foreach ($File in Get-ChildItem -LiteralPath $Source -File -Recurse -Force) {
        $RelativePath = $File.FullName.Substring($SourcePrefix.Length)
        $Allowed[$RelativePath] = $true
    }
    $Allowed['START-FORCED-NARROW-RESERVE.cmd'] = $true

    $Unexpected = @()
    $OutputPrefix = $Output.TrimEnd('\') + '\'
    foreach ($File in Get-ChildItem -LiteralPath $Output -File -Recurse -Force) {
        $RelativePath = $File.FullName.Substring($OutputPrefix.Length)
        if (-not $Allowed.ContainsKey($RelativePath)) {
            $Unexpected += $RelativePath
        }
    }
    return @($Unexpected)
}

Write-Host 'CS-F5330D Forced Narrow CPS Patcher' -ForegroundColor Cyan
Write-Host 'Creates a separate patched copy; the original installation is not modified.'
Write-Host ''

$ResolvedOutput = [IO.Path]::GetFullPath($OutputFolder).TrimEnd('\')
$ExistingOutputKind = $null
if (Test-Path -LiteralPath $ResolvedOutput -PathType Container) {
    $ExistingOutputKind = Get-PatchedOutputKind $ResolvedOutput
}

if ($ExistingOutputKind -eq 'Current' -and -not $NoLaunch) {
    Write-Host 'A verified patched CPS already exists:' -ForegroundColor Green
    Write-Host "  $ResolvedOutput"
    Write-Host ''

    while ($true) {
        $Choice = ([string](Read-Host 'Press Enter to launch it, or type R to re-patch a fresh copy')).Trim()
        if ([string]::IsNullOrWhiteSpace($Choice) -or $Choice -ieq 'L') {
            Start-MakerReservedCps $ResolvedOutput
            return
        }
        if ($Choice -ieq 'R') {
            Write-Host ''
            Write-Host 'Creating a fresh patched copy...' -ForegroundColor Cyan
            Write-Host ''
            break
        }
        Write-Host 'Enter R to re-patch, or press Enter to launch the existing copy.' -ForegroundColor Yellow
    }
}

$ResolvedSource = $null
if ($SourceFolder) {
    $ResolvedSource = Test-CpsFolder $SourceFolder
    if (-not $ResolvedSource) {
        throw 'The supplied source is not the supported CS-F5330D Revision 1.50 build.'
    }
}
else {
    $Candidates = @(
        $DefaultInstallFolder,
        (Join-Path $PackageRoot 'CS-F5330D')
    )
    if ($env:ProgramFiles) {
        $Candidates += (Join-Path $env:ProgramFiles 'Icom\CS-F5330D')
    }

    foreach ($Candidate in $Candidates) {
        $ResolvedSource = Test-CpsFolder $Candidate -Quiet
        if ($ResolvedSource) {
            break
        }
    }

    if (-not $ResolvedSource) {
        Write-Host 'CS-F5330D Revision 1.50 was not found in its default location:' -ForegroundColor Yellow
        Write-Host "  $DefaultInstallFolder"
        Write-Host ''
        Write-Host 'Enter the installed CS-F5330D folder or the full path to EX4173A.exe.'
        Write-Host 'Tip: you can drag the folder or EX4173A.exe into this window.'
        Write-Host ''
    }

    while (-not $ResolvedSource) {
        $Entered = Read-Host 'CS-F5330D location'
        $ResolvedSource = Test-CpsFolder $Entered
    }
}

Write-Host "Using original CPS: $ResolvedSource"
Write-Host ''

if ($ResolvedOutput -ieq $ResolvedSource) {
    throw 'The output folder cannot be the original CPS folder.'
}
if ($ResolvedOutput.StartsWith($ResolvedSource + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The output folder cannot be placed inside the original CPS folder.'
}

$ReplaceExisting = $false
if (Test-Path -LiteralPath $ResolvedOutput) {
    $ExistingOutputKind = Get-PatchedOutputKind $ResolvedOutput
    if ($ExistingOutputKind -eq 'Unknown') {
        throw "The output folder already exists but is not the verified patched build:`n$ResolvedOutput"
    }

    $UnexpectedFiles = @(Get-UnexpectedOutputFiles $ResolvedSource $ResolvedOutput)
    if ($UnexpectedFiles.Count -gt 0) {
        $FileList = ($UnexpectedFiles | ForEach-Object { "  $_" }) -join "`n"
        throw "The existing patched folder contains files that would be deleted:`n$FileList`nMove those files somewhere safe, then run the patcher again."
    }

    $ReplaceExisting = $true
    if ($ExistingOutputKind -in @('PreviousSetModeProxy', 'PreviousSetModeRelabeled')) {
        Write-Host 'The verified older Set Mode Access proxy build will be upgraded.' -ForegroundColor Yellow
    }
    else {
        Write-Host 'A verified patched CPS already exists and will be replaced with a fresh copy.' -ForegroundColor Yellow
    }
    Write-Host $ResolvedOutput
}

$OutputParent = Split-Path -Path $ResolvedOutput -Parent
if (-not (Test-Path -LiteralPath $OutputParent -PathType Container)) {
    New-Item -ItemType Directory -Path $OutputParent -Force | Out-Null
}

$TemporaryOutput = Join-Path $OutputParent ('.csf5330d-patch-' + [Guid]::NewGuid().ToString('N'))
$PreviousOutput = $null

try {
    New-Item -ItemType Directory -Path $TemporaryOutput | Out-Null
    Copy-Item -Path (Join-Path $ResolvedSource '*') -Destination $TemporaryOutput -Recurse -Force

    $PatchedExecutable = Join-Path $TemporaryOutput $ExecutableName
    if (-not (Test-Path -LiteralPath $PatchedExecutable -PathType Leaf)) {
        throw 'The CPS executable was not copied to the temporary output folder.'
    }

    $Item = Get-Item -LiteralPath $PatchedExecutable
    if ($Item.IsReadOnly) {
        $Item.IsReadOnly = $false
    }

    $Bytes = [IO.File]::ReadAllBytes($PatchedExecutable)
    # Redirect the Maker Reserved Show Setting delegates to Icom's native
    # MakerReservedSetting.ForcedNarrow getter and setter.
    $Patches = @(
        @{
            Offset = 0x00097F6C
            Before = [byte[]](0xB7, 0x20, 0x00, 0x06)
            After  = [byte[]](0xB5, 0x20, 0x00, 0x06)
        },
        @{
            Offset = 0x00097F7D
            Before = [byte[]](0xB8, 0x20, 0x00, 0x06)
            After  = [byte[]](0xB6, 0x20, 0x00, 0x06)
        }
    )

    foreach ($Patch in $Patches) {
        for ($Index = 0; $Index -lt $Patch.Before.Length; $Index++) {
            $Offset = $Patch.Offset + $Index
            $Actual = $Bytes[$Offset]
            $Expected = $Patch.Before[$Index]
            if ($Actual -ne $Expected) {
                throw ('Patch precondition failed at offset 0x{0:X8}: expected 0x{1:X2}, found 0x{2:X2}.' -f $Offset, $Expected, $Actual)
            }
        }

        for ($Index = 0; $Index -lt $Patch.After.Length; $Index++) {
            $Bytes[$Patch.Offset + $Index] = $Patch.After[$Index]
        }
    }

    [IO.File]::WriteAllBytes($PatchedExecutable, $Bytes)
    $PatchedHash = (Get-Sha256 $PatchedExecutable).ToUpperInvariant()
    if ($PatchedHash -ne $ExpectedPatchedHash) {
        throw "Patched executable failed final SHA-256 verification: $PatchedHash"
    }

    $PatchedLanguageFile = Join-Path $TemporaryOutput $LanguageFileName
    if (-not (Test-Path -LiteralPath $PatchedLanguageFile -PathType Leaf)) {
        throw 'The CPS English label file was not copied to the temporary output folder.'
    }
    $LanguageItem = Get-Item -LiteralPath $PatchedLanguageFile
    if ($LanguageItem.IsReadOnly) {
        $LanguageItem.IsReadOnly = $false
    }
    $OriginalLanguageHash = (Get-Sha256 $PatchedLanguageFile).ToUpperInvariant()
    if ($OriginalLanguageHash -ne $ExpectedOriginalLanguageHash) {
        throw "English label file failed pre-patch SHA-256 verification: $OriginalLanguageHash"
    }

    Replace-AsciiTextOnce `
        $PatchedLanguageFile `
        "LG_SHOW_SETTING`tShow Setting" `
        "LG_SHOW_SETTING`tForced Narrow"

    $PatchedLanguageHash = (Get-Sha256 $PatchedLanguageFile).ToUpperInvariant()
    if ($PatchedLanguageHash -ne $ExpectedPatchedLanguageHash) {
        throw "Patched English label file failed final SHA-256 verification: $PatchedLanguageHash"
    }

    Write-ReserveLauncher $TemporaryOutput

    if (-not (Test-PatchedOutput $TemporaryOutput)) {
        throw 'The completed temporary output failed combined verification.'
    }

    if ($ReplaceExisting) {
        if ((Get-PatchedOutputKind $ResolvedOutput) -ne $ExistingOutputKind) {
            throw 'The existing patched CPS changed while the replacement was being built.'
        }
        $UnexpectedFiles = @(Get-UnexpectedOutputFiles $ResolvedSource $ResolvedOutput)
        if ($UnexpectedFiles.Count -gt 0) {
            throw 'New files appeared in the existing patched folder; replacement was cancelled.'
        }

        $PreviousOutput = Join-Path $OutputParent ('.csf5330d-old-' + [Guid]::NewGuid().ToString('N'))
        Move-Item -LiteralPath $ResolvedOutput -Destination $PreviousOutput
        try {
            Move-Item -LiteralPath $TemporaryOutput -Destination $ResolvedOutput
        }
        catch {
            if (-not (Test-Path -LiteralPath $ResolvedOutput)) {
                Move-Item -LiteralPath $PreviousOutput -Destination $ResolvedOutput
                $PreviousOutput = $null
            }
            throw
        }
        Remove-Item -LiteralPath $PreviousOutput -Recurse -Force
        $PreviousOutput = $null
    }
    else {
        Move-Item -LiteralPath $TemporaryOutput -Destination $ResolvedOutput
    }

    Write-Host ''
    Write-Host 'SUCCESS: Patched CPS created and verified.' -ForegroundColor Green
    Write-Host "Original left untouched: $ResolvedSource"
    Write-Host "Patched CPS folder:     $ResolvedOutput"
    Write-Host "Patched executable SHA-256: $PatchedHash"
    Write-Host "Patched label SHA-256:      $PatchedLanguageHash"

    if (-not $NoLaunch) {
        Write-Host ''
        [void](Read-Host 'Press Enter to open the patched CPS in Maker Reserved mode')
        try {
            Start-MakerReservedCps $ResolvedOutput
        }
        catch {
            Write-Warning 'The patched CPS could not be opened automatically.'
            Write-Host 'Open START-FORCED-NARROW-RESERVE.cmd in the patched folder instead.' -ForegroundColor Yellow
        }
    }
}
catch {
    if (Test-Path -LiteralPath $TemporaryOutput) {
        Remove-Item -LiteralPath $TemporaryOutput -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($PreviousOutput -and (Test-Path -LiteralPath $PreviousOutput) -and -not (Test-Path -LiteralPath $ResolvedOutput)) {
        Move-Item -LiteralPath $PreviousOutput -Destination $ResolvedOutput -ErrorAction SilentlyContinue
    }
    throw
}
