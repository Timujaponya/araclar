# Kurulum Rehberi

Bu rehber **Araçlar**'ı Windows (PowerShell, cmd, Git Bash), WSL, Linux veya macOS üzerinde kurmanın, güncellemenin ve kaldırmanın tüm yollarını anlatır.

## Gereksinimler

| Bileşen | Durum | Açıklama |
|---|---|---|
| **Python 3.10+** | Zorunlu | Windows'ta `winget install Python.Python.3.12` veya [python.org](https://www.python.org/downloads/) |
| **Git** | Önerilen | Pano, worktree yönetimi ve Devir için |
| **Edge / Chrome** | İsteğe bağlı | Masaüstü sohbet penceresi (`araclar sohbet`) için (yoksa varsayılan tarayıcıda açılır) |
| **lazygit** | İsteğe bağlı | Pano içinde hızlı Git ekranı (yoksa Pano kendi dahili Git ekranını kullanır) |
| **Asistan CLI'ları** | İsteğe bağlı | Claude Code (`claude`), Codex (`codex`), Antigravity (`antigravity`) veya yerel modeller için **Ollama** |

> [!TIP]
> Kurulumdan sonra her şeyin hazır olup olmadığını kontrol etmek için terminalde `araclar doktor` çalıştırabilirsin.

---

## 1. Yöntem: Windows Kurulum Sihirbazı (Önerilen)

Komut satırıyla uğraşmadan görsel arayüzle kurulum yapmak için:

1. [GitHub Releases](https://github.com/Timujaponya/araclar/releases) sayfasından **`Araclar-Kurulum-1.3.1.exe`** dosyasını indir.
2. Dosyaya çift tıkla — sihirbaz Python, Git ve lazygit durumunu otomatik kontrol eder.
3. Kurulum klasörünü ve isteğe bağlı kısayolları seç (PATH, Başlat menüsü, Masaüstü kısayolu, Windows Terminal profili, Textual ortamı).
4. **Kur / Güncelle** düğmesine tıkla. Kurulum bittiğinde **Araçlar'ı Aç →** düğmesiyle sohbet penceresini hemen başlatabilirsin.

Sihirbaz aynı zamanda mevcut bir kurulumu tek tıkla güncellemek ve kaldırmak için de kullanılabilir.

---

## 2. Yöntem: Taşınabilir ZIP Paketi (Kurulumsuz)

Bilgisayara hiçbir şey kurmadan, PATH'e dokunmadan hemen denemek için:

1. [GitHub Releases](https://github.com/Timujaponya/araclar/releases) sayfasından **`araclar-1.3.1-tasinabilir.zip`** arşivini indir ve istediğin bir klasöre çıkar.
2. **Windows'ta:**
   - Kurulumsuz çalıştırmak için **`Araclar.cmd`** dosyasına çift tıkla (sohbet penceresi doğrudan açılır).
   - İstersen sonradan kalıcı kurulum için **`Kur.cmd`** dosyasını çalıştırabilirsin.
3. **WSL / Linux / macOS'ta:**
   ```bash
   ./araclar.sh sohbet
   ```

> [!NOTE]
> İndirdiğin `.exe` veya `.zip` dosyasının bütünlüğünü aynı sürümdeki `SHA256SUMS.txt` dosyasıyla doğrulayabilirsin:
> ```powershell
> Get-FileHash .\Araclar-Kurulum-1.3.1.exe -Algorithm SHA256
> ```

---

## 3. Yöntem: Tek Satırlık Otomatik Kurulum

Depoyu el ile klonlamadan en güncel sürümü doğrudan GitHub'dan kurar:

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Timujaponya/araclar/main/kur.ps1 | iex
```

**WSL / Linux / macOS:**
```bash
curl -fsSL https://raw.githubusercontent.com/Timujaponya/araclar/main/kur.sh | sh
```

Kurulum tamamlandıktan sonra yeni bir terminal aç; `araclar`, `pano`, `bakim` ve `devir` komutları hazır olur.

---

## 4. Yöntem: `pip` ile Kurulum

Python paket yöneticisini tercih ediyorsan:

```bash
pip install git+https://github.com/Timujaponya/araclar.git
```

Yerel bir klondan kurmak için:
```bash
pip install .
```

Bu yöntem `araclar`, `pano`, `bakim` ve `devir` komutlarını mevcut Python ortamına (veya aktif `venv`'e) ekler.

---

## 5. Yöntem: Kaynaktan Kurulum (`kur.py`)

Depoyu klonlayıp kendi klasörüne kurmak için:

```bash
git clone https://github.com/Timujaponya/araclar.git
cd araclar
```

**Windows (PowerShell):**
```powershell
python kur.py yukle
```

**WSL / Linux / macOS:**
```bash
python3 kur.py yukle
```

### Kurulum seçenekleri

| Seçenek | Açıklama |
|---|---|
| `--evet` | Onay sormadan kurar |
| `--klasor YOL` | Özel bir kurulum klasörü belirler |
| `--masaustu-kisayolu` | Windows'ta Masaüstüne de **Araçlar** kısayolu ekler |
| `--path-ekleme` | Kullanıcı PATH'ine dokunmaz |
| `--terminal-profili-yok` | Windows Terminal profillerini eklemez |
| `--kisayol-yok` | Başlat menüsü kısayolunu oluşturmaz |
| `--pip-yok` | Textual için çevrimiçi paket kurulumunu atlar |

### Kurulum nerelere yazar?

| Bileşen | Windows | WSL / Linux |
|---|---|---|
| Uygulama ve `venv` | `%LOCALAPPDATA%\araclar\` | `~/.local/share/araclar/` |
| Komut başlatıcıları | `%LOCALAPPDATA%\araclar\bin\` (`araclar`, `pano`, `bakim`, `devir`) | `~/.local/bin/` |
| Proje listesi | `%USERPROFILE%\.config\pano\projeler.json` | Windows'taki ortak liste (`PANO_AYAR`) |
| Windows Terminal | `%LOCALAPPDATA%\Microsoft\Windows Terminal\Fragments\araclar\araclar.json` | — |
| Başlat menüsü | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Araçlar.lnk` | — |

Windows ve WSL ayrı Python ortamlarıyla kurulur ancak aynı proje listesini paylaşır.

---

## İsteğe Bağlı Araçlar

### lazygit

`kur.py` lazygit'i otomatik kurmaz; kurulu değilse Pano kendi dahili Git ekranıyla sorunsuz çalışır. Yine de kurmak istersen:

- **Windows:**
  ```powershell
  winget install --id JesseDuffield.lazygit -e
  ```
- **Ubuntu 25.10+ / Debian:**
  ```bash
  sudo apt install lazygit
  ```
- **Ubuntu 24.04 / WSL (sudo olmadan `~/.local/bin` içine):**
  ```bash
  V=$(curl -s https://api.github.com/repos/jesseduffield/lazygit/releases/latest | grep -Po '"tag_name": *"v\K[^"]*')
  cd "$(mktemp -d)"
  curl -sSLO "https://github.com/jesseduffield/lazygit/releases/download/v$V/lazygit_${V}_linux_x86_64.tar.gz"
  curl -sSLO "https://github.com/jesseduffield/lazygit/releases/download/v$V/checksums.txt"
  grep " lazygit_${V}_linux_x86_64.tar.gz\$" checksums.txt | sha256sum -c -
  tar xf "lazygit_${V}_linux_x86_64.tar.gz" lazygit && install -D -t ~/.local/bin lazygit
  ```

---

## Güncelleme, Geri Alma ve Kaldırma

**Ayarlar → Sürüm ve kurulum → Güncellemeleri denetle** ile GitHub’daki son kararlı sürümü kontrol et. Yeni sürüm varsa **İndir ve güncelle** düğmesine basıp onayla. İşlerin bitmesini bekle. Güncelleme tamamlandığında Araçlar’ı tamamen kapatıp yeniden aç.

Terminalden yüklemek için pencereyi kapatıp aşağıdaki komutlardan birini çalıştır.

~~~sh
araclar guncelle --kontrol  # yalnızca sürümleri karşılaştır
araclar guncelle            # onay verdikten sonra yükle
araclar guncelle --evet     # soru sormadan yükle
araclar guncelle --indir    # yalnızca ZIP’i geçerli klasöre indir
~~~

Taşınabilir pakette aynı komutları paket klasöründen `python araclar.py guncelle` ile kullanabilirsin. Linux ve WSL’de `python3` kullan. Bu komutu içermeyen eski sürümlerde önce [son sürümü](https://github.com/Timujaponya/araclar/releases/latest) elle yükle.

Denetim isteğin üzerine yapılır. Paket GitHub’ın bildirdiği SHA-256 özetiyle doğrulanır. Kurulum ve taşınabilir kopyalarda program dosyaları değiştirilir, geçerli sürüm `.onceki-surum` klasöründe saklanır. Sohbetler, ayarlar ve sanal ortam korunur. Git veya pip kopyasında doğrudan yükleme yerine ZIP indirme sunulur.


- **Güncelleme:** Kurulum sihirbazında **Kur / Güncelle**'ye tıkla, tek satırlık komutu tekrar çalıştır veya kaynak klasörde `python kur.py yukle` çalıştır. Önceki çalışan sürüm otomatik olarak `.onceki-surum` altında yedeklenir.
- **Önceki sürüme dönme:**
  ```powershell
  python kur.py gerial
  ```
- **Kurulum durumu:**
  ```powershell
  python kur.py durum
  ```
- **Kaldırma:** Kurulum sihirbazından **Kaldır**'a tıkla veya komut satırından çalıştır:
  ```powershell
  python kur.py kaldir
  # veya
  bakim kurulum kaldir
  ```
  Kaldırma işlemi uygulama dosyalarını, başlatıcıları ve kısayolları temizler; kayıtlı **proje listen** ve projelerindeki **`.git/devir/`** kayıtları güvenle korunur.

---

## Sorun Giderme

- **`araclar` komutu tanınmıyor:** Kurulumdan sonra açık terminal pencerelerini kapatıp yeniden aç. Hâlâ görünmüyorsa `python kur.py durum` ile PATH durumunu kontrol et.
- **Asistan veya ortam eksik görünüyor:** `araclar doktor` komutu Python, Git, asistan CLI'ları ve yerel kurulum sağlığını tek ekranda raporlar. Taşınabilir sürümde paket klasöründe `python araclar.py doktor` çalıştır. Codex terminalde çalıştığı hâlde görünmüyorsa [kılavuzdaki CLI yolu ayarını](REHBER.md) kullanabilirsin.
- **Sürüm kontrolü:** `araclar --surum`
- **Günlük kullanım rehberi:** Tüm özelliklerin ayrıntılı anlatımı için [REHBER.md](REHBER.md) dosyasına bak.
