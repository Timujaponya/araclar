<div align="center">

<img src="pencere/web/araclar-256.png" alt="Araçlar logosu" width="84" height="84">

# Araçlar

**Claude Code, Codex, Antigravity ve yerel Ollama modelleri için tek masaüstü çalışma ortamı — Git Analizi, Git Panosu, Skills, Proje Talimatları, İş Devri ve Bakım Merkezi.**

[![Sürüm](https://img.shields.io/github/v/release/Timujaponya/araclar?style=flat-square&color=ff8250&label=s%C3%BCr%C3%BCm)](https://github.com/Timujaponya/araclar/releases/latest)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20WSL%20%7C%20Linux%20%7C%20macOS-1f2937?style=flat-square)](KURULUM.md)
[![Lisans](https://img.shields.io/badge/lisans-MIT-10b981?style=flat-square)](LICENSE)

[Hızlı Kurulum](#h%C4%B1zl%C4%B1-kurulum) · [Özellikler](#%C3%B6zellikler) · [Desteklenen Asistanlar](#desteklenen-asistanlar) · [Kurulum Rehberi](KURULUM.md) · [Kullanım Kılavuzu](REHBER.md)

</div>

---

## Neden Araçlar?

Birden fazla yapay zekâ kodlama asistanıyla aynı projede çalışırken yaşanan dağınıklığı tek bir yerel uygulamada toplar:

- **Tek pencerede tüm asistanlar:** Claude Code, Codex, Antigravity ve yerel Ollama arasında **aynı sohbet içinde** geçiş yap; kota dolduğunda işi kaybetmeden diğer asistana devret.
- **Tam denetim ve güvenlik:** Yalnızca `127.0.0.1` üzerinde, oturum anahtarıyla çalışır. Dosya değişikliklerini fark görünümüyle onayla, beğenmediğini tek tıkla (hatta dosya seçerek) geri al.
- **Sıfır ek sunucu, minimal çekirdek:** Çekirdek kod yalnızca Python standart kütüphanesiyle çalışır; üçüncü parti telemetri veya bulut hesabı gerektirmez.
- **Windows ve WSL'de ortak çalışma:** PowerShell, cmd, Git Bash ve WSL'de aynı proje listesini ve devir kayıtlarını paylaşır.

---

## Hızlı Kurulum

> [!TIP]
> **Windows'ta en kolay yol:** [v1.3.1 Releases](https://github.com/Timujaponya/araclar/releases/tag/v1.3.1) sayfasından **`Araclar-Kurulum-1.3.1.exe`** görsel kurulum sihirbazını veya kurulumsuz aç-çalıştır **`araclar-1.3.1-tasinabilir.zip`** paketini indir.

**Güncelleme** için `araclar guncelle` komutunu veya **Ayarlar → Sürüm ve kurulum → Güncellemeleri denetle** seçeneğini kullan. [Güncelleme ve geri alma](KURULUM.md#güncelleme-geri-alma-ve-kaldırma)

### Tek Satırlık Otomatik Kurulum

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Timujaponya/araclar/main/kur.ps1 | iex
```

**WSL / Linux / macOS:**
```bash
curl -fsSL https://raw.githubusercontent.com/Timujaponya/araclar/main/kur.sh | sh
```

### `pip` ile Kurulum

```bash
pip install git+https://github.com/Timujaponya/araclar.git
```

Kurulumdan sonra yeni bir terminal açıp her şeyin hazır olduğunu doğrula:

```powershell
araclar doktor      # Python, Git, asistan CLI'ları ve kurulum sağlığını denetler
araclar sohbet      # Masaüstü sohbet penceresini açar
```

Güncelleme, geri alma (`kur.py gerial`), kaldırma ve tüm kurulum seçenekleri için → **[KURULUM.md](KURULUM.md)**

---

## Özellikler

### Masaüstü Sohbet Penceresi (`araclar sohbet`)
- **Canlı animasyonlu görev adımları:** Asistan çalışırken tamamladığı, aktif yürüttüğü ve sıradaki adımları canlı zaman sayacıyla tek kartta izle.
- **Kesintisiz asistan geçişi ve kota devri:** Aynı sohbetin ortasında asistan değiştir, düşük kota eşiği belirle, tam otomatik modda kota dolduğunda görevi uygun diğer asistana otomatik aktar.
- **Hepsine sor & İkinci görüş:** Aynı soruyu kurulu tüm asistanlara paralel sor (isteğe bağlı hakemle), yanıt sonrası başka asistandan odaklanmış kod incelemesi iste.
- **Onay kartları ve seçmeli geri alma:** Komut risk etiketleri, yan yana diff görünümü, görsel fark karşılaştırması ve dosya seçerek geri alma. Geri alınca istek yazma kutusuna döner, **Yinele** geri getirir.
- **İzin kuralları ve yasaklar:** Onay kartında **Bu projede hep izin ver** ile desen kaydet (ör. `npm test *`); **Yasaklar**'daki desenler her asistanda ve her modda sormadan reddedilir.
- **Özel komutlar ve referanslar:** Projedeki `.araclar/komutlar/*.md` dosyaları `/ad` komutu olur; `@ad` ile başka bir klasörü mesaja ekle. Yanıttan sonra projenin biçimlendiricisi isteğe bağlı çalışır.
- **Asistan geçmişi:** Claude Code, Codex ve Antigravity'nin kendi uygulamalarında başlattığın sohbetleri tek listeden tara, önizle ve Araçlar'a al.
- **Modern arayüz:** Sürüklenebilir/daraltılabilir kenar çubuğu, açılır **Ayarlar** penceresi (`Ctrl+,`), **9 renk teması + 6 vurgu rengi**, Türkçe/İngilizce dil desteği, köşe bildirimleri, yerel parola şifrelemesi, taşınabilir `.zip` yedekleme ve Tailscale üzerinden **mobil erişim**.

### Git Analizi & Git Panosu (`pano`)
- **Git Analizi ekranı (Sohbet penceresi):** Seçili projenin 30 günlük commit aktivite grafiği, dal/dönem filtresi, sayfalı commit listesi ve tıklayınca açılan diff önizlemesi, en çok değişen sıcak dosyalar, yazar dağılımı, çalışma kopyaları (worktree) ve stash özeti.
- **Terminal Git Panosu (`pano`):** Kayıtlı tüm projeleri, dalları, worktree'leri ve devir durumlarını tek ekranda izler. `Enter`/`g` ile **lazygit**, `G` ile Pano'nun dahili Git ekranını açar (lazygit yoksa otomatik dahili ekran açılır). Hiçbir yerde `--force` kullanmaz.

### Skills & Proje Talimat Şablonları
- **Tek tabloda beceri yönetimi:** Kullanıcı, proje ve eklenti skill'lerinin hangi asistanda kurulu olduğunu gör; oluştur, düzenle, asistanlar arasında kopyala, kütüphaneye al ve paket olarak dağıt.
- **Proje talimatları (`CLAUDE.md` / `AGENTS.md`):** Kendi talimat şablonlarını yönet, istediğin projeye önizleyerek kur veya **yeni proje eklerken otomatik kurulumu** aç. İstersen `.git/info/exclude` ile yalnızca kendi bilgisayarında tut.

### Asistanlar Arası İş Devri (`devir`)
- Aynı depoda çalışan farklı asistanlar (Claude Code, Codex, Antigravity vb.) görev kartları, dosya alanları ve mesajlar üzerinden çakışmadan çalışır.
- Kota veya oturum kesildiğinde diğer asistana yalnızca **"devral"** demek yeterlidir. Ayrıntılar: [devir/README.md](devir/README.md).

### Bakım Merkezi (`bakim`)
- Eklenti tabanlı terminal bakım merkezi: birleşmiş worktree/dal temizliği (`pano`), eski devir kartı arşivi (`devir`), geliştirici önbellekleri ve derleme klasörleri (`gelistirici`), Windows Downloads/Temp/PATH/WSL disk küçültme (`sistem`) ve kurulum yönetimi (`kurulum`).
- Aynı araçlar sohbet penceresinde **Ayarlar → Bakım** altında: önce tarar, sen seçmeden hiçbir şey silinmez.
- `bakim yeni <ad>` ile `~/.config/bakim/eklentiler/` altında kendi eklentini saniyeler içinde oluşturabilirsin.

---

## Desteklenen Asistanlar

| Asistan | Modlar | Kota Takibi | Canlı Adımlar | Geçmiş İçe Aktarma | Görsel / Ek |
|---|---|:---:|:---:|:---:|:---:|
| **Claude Code** | Planla, Sor, Düzenle, Otomatik, Tam Otomatik | ✓ | ✓ | ✓ | ✓ |
| **Codex** | Planla, Sor, Düzenle | ✓ | ✓ | ✓ | ✓ |
| **Antigravity** | Planla, Sor, Düzenle, Otomatik, Tam Otomatik | ✓ | ✓ | ✓ | ✓ |
| **Ollama (Yerel AI)** | Planla, Sor *(+ denetim / özet)* | Yerel | — | — | Metin |
| **Gemini CLI / OpenCode** *(deneysel)* | ACP üzerinden | — | ✓ | — | — |

---

## Komutlar ve Kısayollar

### Komut Satırı

| Komut | Ne Yapar? |
|---|---|
| `araclar` | Proje özetini ve ana menüyü açar (`--metin`, `--surum`, `--help`) |
| `araclar sohbet` | Masaüstü sohbet penceresini açar (`--canli`, `--guvenli`, `--no N`) |
| `araclar doktor` | Kurulum, Python, Git ve asistan CLI sağlığını kontrol eder |
| `araclar baglanti` | Yerel asistan istemcilerinin bağlantısını sınar |
| `pano` | Git projeleri terminal panosunu açar (`pano ekle`, `pano tara`, `pano git`, `pano temizle`) |
| `bakim` | Bakım ve temizlik merkezini açar (`bakim durum`, `bakim temizle`, `bakim yeni AD`) |
| `devir` | Asistanlar arası görev devri komutları (`devir durum`, `devir kaydet`, `devir devral`) |

### Sohbet Penceresi Kısayolları

| Kısayol | İşlev |
|---|---|
| `Ctrl+K` | Ortak arama — işlem, proje, sohbet ve mesajlarda anında ara |
| `Ctrl+,` | Ayarlar penceresini aç / kapat |
| `Ctrl+F` | Açık sohbet içinde ara |
| `/` · `@` | Mesaj kutusunda skill seç (`/`) veya proje dosyası ekle (`@`) |
| `Esc` | Açık menü, modal veya düzenleme modundan çık |

---

## Güvenlik ve Gizlilik

- **Yalnızca yerel sunucu:** Web arayüzü yalnızca `127.0.0.1` üzerinde rastgele port ve tek kullanımlık oturum anahtarıyla çalışır.
- **Sır koruması:** Yapıştırılan API anahtarları, token'lar ve özel anahtarlar otomatik maskelenir; `.env` ve `.araclarignore` dosyaları `@dosya` bağlamına alınmaz.
- **Hata günlüğü:** Beklenmeyen hatalar `~/.config/araclar/hatalar.log` dosyasına, sırlar ve ev klasörü gizlenerek yazılır. **Ayarlar → Denetim → Hata raporu hazırla** son kayıtları rapora ekler. Hiçbir yere gönderilmez.
- **Şifreli saklama:** İstersen Ayarlar → Kayıtlar altından tüm sohbetlerini yerel parola ile şifreleyebilirsin.
- **Güvenli Git:** Pano ve Git Analizi hiçbir zaman `--force` kullanmaz; silme işlemleri onaylıdır ve birleşmemiş dalları reddeder.

Güvenlik açığı bildirmek için → [SECURITY.md](SECURITY.md)

---

## Paketleme ve Proje Yapısı

### Dağıtım Paketlerini Üretme

```powershell
python paketle.py --zip       # dist/araclar-1.3.1-tasinabilir.zip
python paketle.py --setup     # dist/Araclar-Kurulum-1.3.1.exe (Windows + PyInstaller)
python paketle.py --hepsi     # Her ikisi + dist/SHA256SUMS.txt
```

### Klasör Yapısı

| Yol | Sorumluluk |
|---|---|
| `araclar.py` | Ana giriş noktası, sürüm bilgisi ve alt komut yönlendiricisi |
| `pencere/` | Yerel sohbet sunucusu, görev panosu, Git Analizi (`git_analiz.py`), proje talimatları (`talimatlar.py`), şifreleme ve `web/` arayüzü |
| `asistanlar/` | Claude Code, Codex, Antigravity, Ollama ve ortak ACP adaptörleri |
| `pano/` | Git projeleri panosu, dahili Git ekranı ve skill kütüphanesi |
| `bakim/` | Eklenti tabanlı bakım merkezi ve dahili eklentiler (`bakim/eklentiler/`) |
| `devir/` | Asistanlar arası görev devri kaydı (tek dosya, standart kütüphane) |
| `kurulum/` | Windows görsel kurulum/kaldırma sihirbazı (`sihirbaz.py`) |
| `kur.py`, `kur.ps1`, `kur.sh`, `paketle.py`, `pyproject.toml` | Kurulum, tek satırlık yükleyiciler ve paketleme araçları |

---

## Belgeler ve Lisans

- **[KURULUM.md](KURULUM.md)** — Tüm kurulum yöntemleri, güncelleme, geri alma ve sorun giderme
- **[REHBER.md](REHBER.md)** — Günlük kullanım kılavuzu ve tüm ekranların ayrıntılı anlatımı
- **[devir/README.md](devir/README.md)** — Asistanlar arası devir komut referansı
- **[LICENSE](LICENSE)** — MIT Lisansı · **[SECURITY.md](SECURITY.md)** — Güvenlik politikası
