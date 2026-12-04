# araclar

Windows (PowerShell, cmd, Git Bash) ve WSL'de aynı şekilde çalışan geliştirici araçları:

- **pano**: kayıtlı git projelerini, dallarını, worktree'lerini, commit edilmemiş değişikliklerini ve devir kartlarını gösteren terminal panosu. Yalnızca okur; commit, dal, birleştirme, stash, çakışma çözümü ve push için seçili worktree'de **lazygit**'i açar.
- Adım adım günlük kullanım: [REHBER.md](REHBER.md).
- **devir**: aynı depoda çalışan asistanlar (Claude Code, Codex, ...) arasında iş devri kaydı. Ayrıntı: [devir/README.md](devir/README.md).

## Kurulum

Gerekenler: Python 3.10+, git, (pano için) lazygit.

Windows'ta (PowerShell):

```powershell
python kur.py yukle
```

WSL'de:

```bash
python3 kur.py yukle
```

Kurulum planını gösterip onay ister (`--evet` sormadan kurar, `--path-ekleme` PATH'e dokunmaz). Yaptığı:

| | Windows | WSL / Linux |
|---|---|---|
| araçlar + venv (Textual) | `%LOCALAPPDATA%\araclar\` | `~/.local/share/araclar/` |
| komutlar | `%LOCALAPPDATA%\araclar\bin\` → `devir.cmd`, `pano.cmd` (PowerShell, cmd), `devir`, `pano` (Git Bash); kullanıcı PATH'ine eklenir | `~/.local/bin/devir`, `~/.local/bin/pano`; PATH'te değilse `~/.bashrc` sonuna bir satır |
| proje listesi | `%USERPROFILE%\.config\pano\projeler.json` | Windows'takiyle aynı dosya (`PANO_AYAR`, başlatıcıya yazılır) |

Windows ve WSL ayrı kurulur (her biri kendi Python'u ve venv'iyle) ama aynı proje listesini görür. Yollar ortak biçimde (`C:/...`) saklanır, WSL'de `/mnt/c/...` olarak açılır. Windows git'in açtığı worktree'ler (`.git` dosyasında `gitdir: C:/...`) WSL'den de okunur.

Güncellemek: depoda aynı komutu yeniden çalıştır. Durum: `python kur.py durum`. Kaldırmak: `python kur.py kaldir` (proje listesi ve projelerdeki `.git/devir/` kayıtları kalır).

Kurulumdan sonra yeni bir terminal aç.

### lazygit

`kur.py` lazygit'i kurmaz, yalnızca bulunup bulunmadığını söyler.

- Windows: `winget install --id JesseDuffield.lazygit -e`
- WSL (Ubuntu 24.04; sudo istemeden `~/.local/bin`'e, sağlama toplamı doğrulanarak):

```bash
V=$(curl -s https://api.github.com/repos/jesseduffield/lazygit/releases/latest | grep -Po '"tag_name": *"v\K[^"]*')
cd "$(mktemp -d)"
curl -sSLO "https://github.com/jesseduffield/lazygit/releases/download/v$V/lazygit_${V}_linux_x86_64.tar.gz"
curl -sSLO "https://github.com/jesseduffield/lazygit/releases/download/v$V/checksums.txt"
grep " lazygit_${V}_linux_x86_64.tar.gz\$" checksums.txt | sha256sum -c -
tar xf "lazygit_${V}_linux_x86_64.tar.gz" lazygit && install -D -t ~/.local/bin lazygit
```

(Ubuntu 25.10 ve sonrası: `sudo apt install lazygit`.)

## Kullanım

```
pano                      arayüz
pano ekle [YOL] [--ad AD] projeyi listeye ekle (worktree verilirse ana depo eklenir; varsayılan: bulunulan klasör)
pano cikar AD|YOL         listeden çıkar (dosyalara dokunmaz)
pano liste                kayıtlı projeler
pano ozet [YOL]           bir deponun özeti: worktree'ler, devir kartları, okunmamış mesajlar
pano dal [DAL] [--kok YOL] dalların ana dala göre önde/geride ve birleşmiş durumu
pano ayar                 proje listesi dosyasının yolu
pano rehber [--duz]       kullanım rehberi (REHBER.md)
```

### Arayüz

Üstte projeler: geçerli dal, commit edilmemiş dosya sayısı, upstream'e göre ↑önde ↓geride, worktree sayısı, devir kartları (etkin/toplam, alan çakışmasında `ÇAKIŞMA`), asistan başına okunmamış mesaj, son commit. Altta seçili projenin sekmeleri:

1. **Worktree'ler**: her birinin dalı, değişen sayısı, upstream durumu, çakışma
2. **Dallar**: son commit tarihi, ana dala (origin/HEAD > main > master) göre önde/geride, birleşmiş mi
3. **Değişenler**: seçili worktree'nin değişen dosyaları ve fark önizlemesi
4. **Devir**: kartlar, okunmamış mesaj sayıları, çakışma uyarıları (mesajlar okundu sayılmaz)

| Tuş | İş |
|---|---|
| `Enter` | proje satırında: ana klasörde lazygit · worktree satırında: o worktree'de lazygit |
| `g` | seçili worktree'de lazygit |
| `a` / `x` | proje ekle / listeden çıkar (onaylı) |
| `r` | yenile (lazygit'ten dönünce kendiliğinden yenilenir) |
| `1`–`4` | sekmeler |
| `?` / `F1` | kullanım rehberi (Esc ile kapanır) |
| `Tab` | tablolar arasında gezin |
| `q` | çık |

### lazygit eklemeleri

lazygit'in panel düzeni değişmez; eksik kalan bilgiler `customCommands` ile eklenir ([pano/lazygit.yml](pano/lazygit.yml)). pano lazygit'i açarken bu dosyayı senin kendi `config.yml`'inin ardından `LG_CONFIG_FILE` ile ekler; kendi ayarın değişmez. lazygit'i doğrudan açtığında bu tuşlar yoktur.

| Tuş | Nerede | İş |
|---|---|---|
| `X` | her yerde | `pano ozet`: worktree'ler, devir kartları, okunmamış mesajlar |
| `Y` | Yerel dallar | seçili dalın ana dala göre önde/geride ve birleşmiş mi |
| `Y` | Worktree'ler | worktree'lerin dalı ve commit edilmemiş değişiklikleri |

Commit, birleştirme, push, dal silme gibi yazan her işlem lazygit'te, kendi onay pencereleriyle yapılır; pano hiçbir yazan git komutu çalıştırmaz.

## Geliştirme ve test

```powershell
python -m unittest discover -s devir
python -m unittest discover -s pano
python -m unittest test_kur.py
```

WSL'de aynı komutlar `python3` ile. Arayüz testleri Textual ister, yoksa atlanır; bir geliştirme venv'iyle çalıştır (`python -m venv .venv` ve `.venv\Scripts\pip install -r gereksinimler.txt`). WSL'de Windows'un açtığı worktree testi `/mnt/c/Users/<ad>` altında geçici depo kurar: `PANO_TEST_WIN_KULLANICI=<ad>` (varsayılan `Public`).

Düzen: `devir/devir.py` (tek dosya, standart kütüphane), `pano/cekirdek.py` (git ayrıştırma, yollar, proje listesi; standart kütüphane), `pano/komutlar.py` (komut satırı), `pano/arayuz.py` (Textual), `kur.py` (kurulum).
