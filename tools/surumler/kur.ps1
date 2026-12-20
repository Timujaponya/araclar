param([string]$Depo = (git -C $PSScriptRoot worktree list --porcelain | Select-Object -First 1).Substring(9))
$ErrorActionPreference = 'Stop'
$prod = Join-Path $env:LOCALAPPDATA 'araclar'
$test = Join-Path $env:LOCALAPPDATA 'araclar-test'
$python = Join-Path $prod 'venv\Scripts\pythonw.exe'
if (!(Test-Path $python) -or !(Test-Path "$prod\araclar.py")) { throw 'Önce main üzerinden kur.py yukle çalıştır.' }
New-Item -ItemType Directory -Force $test | Out-Null
Copy-Item -LiteralPath "$PSScriptRoot\secici.py" -Destination $test
$kabuk = New-Object -ComObject WScript.Shell
foreach ($alan in 'Desktop','Programs') {
    foreach ($tip in 'Prod','Test') {
        $dosya = Join-Path ([Environment]::GetFolderPath($alan)) "Araçlar $tip.lnk"
        $k = $kabuk.CreateShortcut($dosya)
        $k.TargetPath = $python
        $k.WorkingDirectory = $env:USERPROFILE
        if ($tip -eq 'Prod') {
            $k.Arguments = '"{0}\araclar.py" sohbet' -f $prod
            $k.Description = 'Araçlar · main kurulumu'
        } else {
            $k.Arguments = '-I "{0}\secici.py" "{1}"' -f $test,$Depo
            $k.Description = 'Araçlar · test dalı seç'
        }
        $k.Save()
        Write-Output "$dosya $($kabuk.CreateShortcut($dosya).Arguments)"
    }
}
