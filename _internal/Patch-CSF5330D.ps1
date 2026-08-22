[CmdletBinding()]
param(
    [string]$SourceFolder,
    [string]$OutputFolder
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$ExecutableName = 'EX4173A.exe'
$ExpectedOriginalHash = '3F89CC6B042E1908B94F7146AF8235F8B5D585C028B5AEB6056BF79E353B08B2'
$ExpectedPatchedHash = '8FF562856D6B26254D1A9205A5DAB0576C7F914B3972505E6808D9809518E245'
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

    return $Folder
}

function Write-ReserveLauncher([string]$Folder) {
    $Launcher = Join-Path $Folder 'START-FORCED-NARROW-RESERVE.cmd'
    $Content = "@echo off`r`nstart `"CS-F5330D Forced Narrow`" /D `"%~dp0`" `"%~dp0EX4173A.exe`" /reserve`r`n"
    [IO.File]::WriteAllText($Launcher, $Content, [Text.Encoding]::ASCII)
}

function Test-PatchedOutput([string]$Folder) {
    $Executable = Join-Path $Folder $ExecutableName
    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
        return $false
    }
    return (Get-Sha256 $Executable).ToUpperInvariant() -eq $ExpectedPatchedHash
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

$ResolvedSource = $null
if ($SourceFolder) {
    $ResolvedSource = Test-CpsFolder $SourceFolder
    if (-not $ResolvedSource) {
        throw 'The supplied source is not the supported CS-F5330D Revision 1.50 build.'
    }
}
else {
    $Candidates = @(
        (Join-Path $PackageRoot 'CS-F5330D'),
        $DefaultInstallFolder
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

    while (-not $ResolvedSource) {
        Write-Host 'Enter the folder containing the original EX4173A.exe.' -ForegroundColor Yellow
        $Entered = Read-Host 'CS-F5330D folder'
        $ResolvedSource = Test-CpsFolder $Entered
    }
}

$ResolvedOutput = [IO.Path]::GetFullPath($OutputFolder).TrimEnd('\')
if ($ResolvedOutput -ieq $ResolvedSource) {
    throw 'The output folder cannot be the original CPS folder.'
}
if ($ResolvedOutput.StartsWith($ResolvedSource + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The output folder cannot be placed inside the original CPS folder.'
}

$ReplaceExisting = $false
if (Test-Path -LiteralPath $ResolvedOutput) {
    if (-not (Test-PatchedOutput $ResolvedOutput)) {
        throw "The output folder already exists but is not the verified patched build:`n$ResolvedOutput"
    }

    $UnexpectedFiles = @(Get-UnexpectedOutputFiles $ResolvedSource $ResolvedOutput)
    if ($UnexpectedFiles.Count -gt 0) {
        $FileList = ($UnexpectedFiles | ForEach-Object { "  $_" }) -join "`n"
        throw "The existing patched folder contains files that would be deleted:`n$FileList`nMove those files somewhere safe, then run the patcher again."
    }

    $ReplaceExisting = $true
    Write-Host 'A verified patched CPS already exists and will be replaced with a fresh copy.' -ForegroundColor Yellow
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
    $Patches = @(
        @{
            Offset = 0x00097F4C
            Before = [byte[]](0x0D, 0x22, 0x00, 0x06)
            After  = [byte[]](0xB5, 0x20, 0x00, 0x06)
        },
        @{
            Offset = 0x00097F5D
            Before = [byte[]](0x0E, 0x22, 0x00, 0x06)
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

    Write-ReserveLauncher $TemporaryOutput

    if ($ReplaceExisting) {
        if (-not (Test-PatchedOutput $ResolvedOutput)) {
            throw 'The existing patched executable changed while the replacement was being built.'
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
    Write-Host 'Patched CPS created and verified successfully.' -ForegroundColor Green
    Write-Host "Original left untouched: $ResolvedSource"
    Write-Host "Patched CPS folder:     $ResolvedOutput"
    Write-Host "Patched SHA-256:        $PatchedHash"
    Write-Host ''
    Write-Host 'Run START-FORCED-NARROW-RESERVE.cmd in the patched folder.' -ForegroundColor Cyan
    Write-Host 'Read and save an untouched Maker Reserved backup before writing.' -ForegroundColor Yellow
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
