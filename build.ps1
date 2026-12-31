# Windows x64. Run from an STA PowerShell session.
[CmdletBinding()]
param(
    [switch]$Test,
    [string]$Wheelhouse
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$framework = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319"
$compiler = Join-Path $framework 'csc.exe'
if (!(Test-Path -LiteralPath $compiler)) { throw 'Requires Windows x64 with .NET Framework 4.8.' }
if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') {
    throw 'Use an STA PowerShell session (pwsh -STA -File .\build.ps1).'
}
if ($Wheelhouse) { $Wheelhouse = (Resolve-Path -LiteralPath $Wheelhouse).Path }

function Get-VerifiedArchive([string]$Url, [string]$Path, [string]$Expected) {
    if (!(Test-Path -LiteralPath $Path)) {
        Write-Host "Downloading $Url"
        Invoke-WebRequest -Uri $Url -OutFile $Path -UseBasicParsing
    }
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Expected) {
        throw "Checksum mismatch. Check the download and clear the damaged cache file: $Path"
    }
}

Push-Location -LiteralPath $PSScriptRoot
try {
    $cache = Join-Path $PSScriptRoot '.cache'
    $engine = Join-Path $PSScriptRoot 'app\engine'
    $python = Join-Path $engine 'python.exe'
    $archive = Join-Path $cache 'python-3.13.17-embed-amd64.zip'
    $pip = 'pip-26.3-py3-none-any.whl'
    New-Item -ItemType Directory -Force -Path $engine,$cache | Out-Null

    Get-VerifiedArchive 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip' $archive '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
    Get-VerifiedArchive "https://files.pythonhosted.org/packages/07/25/ee8c38ae72d66b844ce8eb9711ba905dba21ca1a8a0c960057c41cd23337/$pip" (Join-Path $cache $pip) 'f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13'

    # Keep all runtime and tool paths local. Never change PATH or system Python.
    Expand-Archive -LiteralPath $archive -DestinationPath $engine -Force
    $pth = Join-Path $engine 'python313._pth'
    $spec = if ($Test) { 'requirements-test.txt' } else { 'requirements.txt' }
    $lib = if ($Test) { 'lib-test' } else { 'lib' }
    $packages = Join-Path $engine $lib
    $files = @('python313.zip', '.', $lib)
    $source = @('--index-url','https://pypi.org/simple')
    if ($Wheelhouse) { $source = @('--no-index','--find-links',$Wheelhouse) }
    try {
        Set-Content -LiteralPath $pth -Encoding ASCII -Value ($files + @("..\..\.cache\$pip", 'import site'))
        & $python -I -B -m pip --isolated --disable-pip-version-check install --only-binary=:all: --require-hashes --no-compile --upgrade --target $packages @source -r $spec
        if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
        & $python -I -B -m pip --isolated --disable-pip-version-check check
        if ($LASTEXITCODE) { throw 'Dependency check failed.' }
    } finally {
        Set-Content -LiteralPath $pth -Encoding ASCII -Value ($files + @('import site'))
    }
    Copy-Item -Path '.\engine\*.py','.\engine\formats.json' -Destination $engine -Force
    Copy-Item -LiteralPath '.\LICENSE' -Destination '.\app\LICENSE' -Force
    Copy-Item -Path '.\licenses\*.txt' -Destination $engine -Force
    & $python -I -B -c "from markitdown import MarkItDown; from importlib.metadata import version; import convert, undoc, dbfread, python_calamine, striprtf.striprtf; print('MarkItDown', version('markitdown'), 'undoc', undoc.version(), len(convert.FORMATS), 'extensions')"
    if ($LASTEXITCODE) { throw 'Conversion engine import failed.' }

    & .\icon.ps1
    $refs = @('WindowsBase','PresentationCore','PresentationFramework') | ForEach-Object { "/r:$framework\WPF\$_.dll" }
    $opts = @('/nologo','/codepage:65001','/optimize+','/platform:x64','/r:System.Xaml.dll','/r:System.Web.Extensions.dll')
    $src = @(Get-ChildItem -Path '.\src\*.cs' | Select-Object -ExpandProperty FullName)
    $res = @(Get-ChildItem -Path '.\src\*.xaml' | ForEach-Object { "/resource:$($_.FullName),$($_.Name)" })
    $res += '/resource:engine\formats.json,formats.json'
    & $compiler @opts @refs @res /target:winexe /out:app\Doc2MD.exe /main:Desktop /win32icon:src\Mark.ico /win32manifest:src\app.manifest @src
    if ($LASTEXITCODE) { throw 'Desktop build failed.' }
    Write-Host "Built $PSScriptRoot\app\Doc2MD.exe"

    if ($Test) {
        & $python -I -B -X utf8 tests\fixtures.py
        if ($LASTEXITCODE) { throw 'Could not create example files.' }
        & $python -I -B -X utf8 tests\test_conversion.py
        if ($LASTEXITCODE) { throw 'Conversion checks failed.' }
        & $compiler @opts @refs @res /define:CHECK /target:exe /out:app\DesktopTests.exe /main:DesktopTests @src tests\DesktopTests.cs
        if ($LASTEXITCODE) { throw 'Test build failed.' }
        & .\app\DesktopTests.exe .\tests
        if ($LASTEXITCODE) { throw 'Desktop checks failed.' }
    }
} finally {
    Pop-Location
}
