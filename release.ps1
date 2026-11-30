<#
.SYNOPSIS
    Tum degisiklikleri commit eder, gonderir ve yeni surum etiketi (tag) olusturup gonderir.

.DESCRIPTION
    1. GitHub'daki en son release'e (yoksa en yuksek v* etiketine) bakar.
    2. Bir ustu surumu hesaplar (varsayilan: patch, ornek v1.0.0 -> v1.0.1).
    3. src/surum.py icindeki SURUM degerini gunceller.
    4. git add -A + commit, ardindan push.
    5. Etiketi olusturur ve gonderir -> GitHub Actions (build.yml) derleyip release yayinlar.

.EXAMPLE
    .\release.ps1 -Mesaj "Wi-Fi puanlama ve guncelleme sistemi"
.EXAMPLE
    .\release.ps1 -Artis minor -Evet
.EXAMPLE
    .\release.ps1 -Surum 2.0.0

    Calistirma izni gerekirse:
    powershell -ExecutionPolicy Bypass -File .\release.ps1
#>
[CmdletBinding()]
param(
    [string]$Mesaj,                                   # commit mesaji (bos: "Surum vX.Y.Z")
    [ValidateSet('patch', 'minor', 'major')]
    [string]$Artis = 'patch',                         # hangi basamak artsin
    [string]$Surum,                                   # elle surum ver, ornek: 1.4.0
    [switch]$Evet                                     # onay sormadan devam et
)

$ErrorActionPreference = 'Stop'
$Repo = 'YakupAkn/pinger'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

# ---------------------------------------------------------------- yardimcilar
function Invoke-Git {
    # Basarisiz olursa durdurur. Ciktiyi dondurur.
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "git $($args -join ' ') basarisiz oldu (kod $LASTEXITCODE)" }
}

function Git-Sessiz {
    # Hata vermeden calistirir: @{ Kod; Cikti }
    $eski = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $cikti = & git @args 2>$null
        return @{ Kod = $LASTEXITCODE; Cikti = $cikti }
    }
    finally { $ErrorActionPreference = $eski }
}

function Surum-Coz([string]$metin) {
    # 'v1.2.3' -> [version]1.2.3 ; cozulemezse $null
    if ($metin -match '^[vV]?(\d+)\.(\d+)\.(\d+)') {
        return [version]("{0}.{1}.{2}" -f $Matches[1], $Matches[2], $Matches[3])
    }
    return $null
}

function Son-Release-Etiketi {
    # Once gh (giris yapilmissa hiz siniri yok), sonra acik API. Release yoksa $null.
    if (Get-Command gh -ErrorAction SilentlyContinue) {
        $eski = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            $t = & gh release view --repo $Repo --json tagName -q .tagName 2>$null
            if ($LASTEXITCODE -eq 0 -and $t) { return "$t".Trim() }
        }
        finally { $ErrorActionPreference = $eski }
    }
    try {
        $r = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/releases/latest" `
            -Headers @{ 'User-Agent' = 'pinger-release-betigi' } -TimeoutSec 20
        return $r.tag_name
    }
    catch {
        return $null    # 404 = henuz release yok (ya da ag / hiz siniri)
    }
}

# ---------------------------------------------------------------- on kontroller
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git bulunamadi. https://git-scm.com adresinden kurun." }

Set-Location -LiteralPath $PSScriptRoot
$kok = (Invoke-Git rev-parse --show-toplevel)
if (-not $kok) { throw "Bu klasor bir git deposu degil." }
Set-Location -LiteralPath $kok

$dal = (Invoke-Git rev-parse --abbrev-ref HEAD).Trim()
if ($dal -eq 'HEAD') { throw "Detached HEAD durumundasiniz; once bir dala gecin (git switch main)." }
$uzak = Git-Sessiz remote get-url origin
if ($uzak.Kod -ne 0) { throw "'origin' uzak deposu tanimli degil." }

Write-Host "Depo : $kok"
Write-Host "Dal  : $dal"
Write-Host "Uzak : $($uzak.Cikti)"

Write-Host "Etiketler ve release bilgisi aliniyor..."
$f = Git-Sessiz fetch origin --tags --quiet
if ($f.Kod -ne 0) { Write-Warning "git fetch basarisiz (cevrimdisi olabilir); yerel etiketlerle devam ediliyor." }

# ---------------------------------------------------------------- surum hesapla
$adaylar = @()
$releaseEtiketi = Son-Release-Etiketi
if ($releaseEtiketi) {
    $v = Surum-Coz $releaseEtiketi
    if ($v) { $adaylar += $v }
    Write-Host "Son release : $releaseEtiketi"
}
else {
    Write-Host "Son release : (bulunamadi)"
}
$etiketler = (Invoke-Git tag --list 'v*') | Where-Object { $_ }
foreach ($e in $etiketler) {
    $v = Surum-Coz $e
    if ($v) { $adaylar += $v }
}
$enYuksek = $adaylar | Sort-Object | Select-Object -Last 1

if ($Surum) {
    $yeni = Surum-Coz $Surum
    if (-not $yeni) { throw "Gecersiz surum: '$Surum' (ornek: 1.4.0)" }
}
elseif (-not $enYuksek) {
    $yeni = [version]'1.0.0'
}
else {
    switch ($Artis) {
        'major' { $yeni = [version]("{0}.0.0" -f ($enYuksek.Major + 1)) }
        'minor' { $yeni = [version]("{0}.{1}.0" -f $enYuksek.Major, ($enYuksek.Minor + 1)) }
        default { $yeni = [version]("{0}.{1}.{2}" -f $enYuksek.Major, $enYuksek.Minor, ($enYuksek.Build + 1)) }
    }
}
$yeniSurum = "{0}.{1}.{2}" -f $yeni.Major, $yeni.Minor, $yeni.Build
$etiket = "v$yeniSurum"

if ($enYuksek -and $yeni -le $enYuksek) {
    throw "Yeni surum ($etiket) mevcut en yuksek surumden (v$($enYuksek.Major).$($enYuksek.Minor).$($enYuksek.Build)) buyuk olmali."
}
if ((Git-Sessiz rev-parse -q --verify "refs/tags/$etiket").Kod -eq 0) { throw "'$etiket' etiketi zaten var." }

if (-not $Mesaj) { $Mesaj = "Surum $etiket" }
$degisen = @(Invoke-Git status --porcelain)

Write-Host ""
Write-Host "---------------- PLAN ----------------"
Write-Host "Yeni surum / etiket : $etiket"
Write-Host "Commit mesaji       : $Mesaj"
Write-Host "Degisen dosya sayisi: $($degisen.Count)"
if ($degisen.Count -gt 0) { $degisen | Select-Object -First 15 | ForEach-Object { Write-Host "   $_" } }
if ($degisen.Count -gt 15) { Write-Host "   ... ve $($degisen.Count - 15) dosya daha" }
Write-Host "Yapilacaklar        : commit -> push ($dal) -> tag $etiket -> push tag"
Write-Host "--------------------------------------"

if (-not $Evet) {
    $cevap = Read-Host "Devam edilsin mi? (e/H)"
    if ($cevap -notmatch '^(e|evet|y|yes)$') { Write-Host "Iptal edildi."; return }
}

# ---------------------------------------------------------------- surum.py
$surumDosyasi = Join-Path $kok 'src\surum.py'
if (Test-Path -LiteralPath $surumDosyasi) {
    $icerik = [System.IO.File]::ReadAllText($surumDosyasi)
    $yenisi = [regex]::Replace($icerik, '(?m)^SURUM\s*=\s*".*"', "SURUM = `"$yeniSurum`"")
    if ($yenisi -ne $icerik) {
        [System.IO.File]::WriteAllText($surumDosyasi, $yenisi, (New-Object System.Text.UTF8Encoding($false)))
        Write-Host "src\surum.py -> SURUM = $yeniSurum"
    }
}

# ---------------------------------------------------------------- commit + push
Invoke-Git add -A
if ((Invoke-Git status --porcelain)) {
    Invoke-Git commit -m $Mesaj
}
else {
    Write-Host "Commit edilecek degisiklik yok, mevcut commit gonderilecek."
}

$ust = Git-Sessiz rev-parse --abbrev-ref --symbolic-full-name '@{u}'
if ($ust.Kod -eq 0) { Invoke-Git push } else { Invoke-Git push -u origin $dal }

# ---------------------------------------------------------------- tag
Invoke-Git tag -a $etiket -m "Pinger $etiket"
Invoke-Git push origin $etiket

Write-Host ""
Write-Host "Tamam: $etiket gonderildi." -ForegroundColor Green
Write-Host "Derleme  : https://github.com/$Repo/actions"
Write-Host "Release  : https://github.com/$Repo/releases/tag/$etiket"
