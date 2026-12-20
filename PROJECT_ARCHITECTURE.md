# Araçlar · Proje mimarisi

Bu belge mevcut kaynak ağacını anlatır. [Çalışma günlüğü](PROJECT_LOG.md) değişikliklerin nedenlerini, [yol haritası](YOL_HARITASI.md) açık işleri tutar.

## Genel yapı

Araçlar, aynı Git projelerini Windows ve WSL'den yönetmek için bir terminal menüsü ve yerel bir sohbet penceresi sunar. Python 3.10 ve üzeri gerekir. Çekirdekler standart kütüphaneyi, terminal ekranları Textual'ı kullanır. Sohbet arayüzü HTML, CSS ve JavaScript'tir.

```text
araclar.py
├── ortak_menu.py      Ana menü ve rehber
├── pano/              Projeler, Git, Skills ve projeye kurulum
├── bakim/             Bakım merkezi ve eklentiler
├── devir/             Asistan kartları, mesajlar, kurulum şablonları
├── baglanti.py        Komut satırından asistan bağlantısı
└── pencere/           Yerel sohbet sunucusu ve arayüz
    ├── web/           index.html, pencere.css, pencere.js
    ├── merkez.py      Sohbet, izin, kota ve SQLite işlemleri
    ├── isler.py       Devir kartları, çalışma kopyaları ve Pano özeti
    ├── gerial.py      Git görüntüleri ve güvenli geri alma
    ├── kayit.py       Veritabanı yedeği, sınama ve kurtarma
    ├── yardimci.py    Komut etkisi, ikili dosya, sır maskeleme, hata sınıflandırma, kelime farkı ve model gruplama
    ├── isakisi.py     Devir raporları, asistan karnesi, roller, kalite ölçümü ve Git yardımcıları
    ├── gelismis.py    Alt görevler, hakem, maliyet, çakışma, sır tarama, kapsam, görsel fark ve satır sahipliği
    ├── tepsi.py       İsteğe bağlı sistem tepsisi denetleyicisi
    └── tarayici.py    Ortak tarayıcı
asistanlar/            Claude Code, Codex, Antigravity, hazır ACP (`acp_hazir.py`) ve adaptör iskeleti (`iskelet.py`)
kur.py                 Bilgisayara kurulum ve başlatıcılar
```

## Başlıca veri akışları

### Pano ve proje kurulumu

1. `pano/komutlar.py` ve `pano/arayuz.py` aynı `pano/cekirdek.py` işlevlerini çağırır. Proje listesi `PANO_AYAR` ile seçilebilir. Varsayılan yol `~/.config/pano/projeler.json`.
2. Pano ana çalışma klasörünü belirler ve eksikleri denetler. `pano ekle` veya **i** ile kurulum `devir/devir.py` üzerinden yapılır. `--devirsiz` proje kaydıyla yetinir.
3. Kurucu eksik günlük ve mimari dosyalarını oluşturur. İlk harita kök dizinlerden ve Git'in izlediği kök dosyalardan çıkarılır. Teknoloji ipuçları izlenen manifest adlarına dayanır. Son on commit'in tarih ve kısa kimlikleri başlangıç günlüğüne girer. Kod veya sohbet içerikleri aktarılmaz.
4. `devir/yonerge.md` ortak talimat bloğunun, `devir/SKILL.md` iki skill kopyasının kaynağıdır. `tools/devir/`, `.agents/skills/devir/` ve `.claude/skills/devir/` yeniden üretilir. Kopyaları elle düzenleme.
5. Yerel kurulum yeni belgeleri Git'in yerel dışlama listesine alır. Paylaşılan kurulum ekipçe izlenebilecek dosyalar hazırlar. Mevcut belge içeriklerini kurucu değiştirmez. Günlük ve mimariyi kod üzerinde çalışan asistanlar günceller.

### Sohbet ve izinler

`araclar sohbet` → `pencere/sunucu.py` → `pencere/merkez.py` → `asistanlar/gecis.py` → seçili adaptör.

Sunucu geri döngü adresini dinler. Pencere anahtarlı JSON isteklerini `/islem` yoluna gönderir. `/olaylar` üzerinden satır satır JSON gelir. Yeniden bağlantıda sohbetin olay numarası eski parçaların tekrar eklenmesini önler. Ctrl+K araması pencereye yüklenmiş projeleri, sohbet başlıklarını ve işlemleri kullanır.

Adaptörler ortak olay türleri üretir. İzin gerektiğinde çekirdek kararı bekler. Asistan değişince geçiş katmanı yeni asistanın görmediği metin geçmişini sınırlandırarak aktarır. Her adaptörün kendi oturum kimliği korunur. Ekran görüntüleri otomatik taşınmaz.

### Kalıcı kayıtlar ve güvenlik

| Kayıt | Kapsam ve sorumlu |
|---|---|
| Git ortak dizinindeki `devir/` | Aynı depodaki çalışma kopyalarının ortak kart ve mesajları. Erişim `tools/devir/devir.py` ile yapılır. |
| `PROJECT_LOG.md` ve `PROJECT_ARCHITECTURE.md` | Çalışma klasöründeki proje bilgisi. Ekip paylaşımı için dosyaların Git'te izlenmesi gerekir. |
| `~/.config/araclar/sohbetler.sqlite3` | Sohbetler, taslaklar ve ayarlar. Kayıtlar ve geçiş yedekleri şifrelenmez. |
| `pencere.kilit` ve `pencere.json` | Tek sunucu kilidi ve yerel bağlantı bilgisi. Anahtarı paylaşma. |
| Git nesneleri | Geri alma için uygun dosyaların önceki ve sonraki içerikleri. Araya başka değişiklik girdiyse geri alma durur. |

### Bakım ve Git

`bakim/merkez.py` eklentileri bir araya getirir. `bakim/arayuz.py` işlemleri kullanıcıya sunar. Pano'da `gecmis.py`, `eylemler.py` ve `gitislem.py` Git işlemlerini, `ekranlar.py` ve `gitekran.py` görünümleri yönetir. Skill kurulumu `pano/skill.py` ile `pano/skill_ekrani.py` arasında ayrılır.

## Geliştirme ve doğrulama

- Kaynaktan çalıştırmak için `python araclar.py`, `python araclar.py sohbet` veya `python araclar.py doktor` kullan. WSL'de `python3` kullanılır.
- Python test komutları [AGENTS.md](AGENTS.md) içinde. `node --test test_akis.js` arayüz mantığını, `node --test test_ekran.js` Playwright ile tarayıcı davranışını sınar. `python test_acilis.py` ilk sohbet verisine kadar geçen süreyi ölçer.
- `python devir/devir.py kur` bu depodaki devir kopyalarını yeniler. Bilgisayara uygulama kurmak için ayrı olarak `python kur.py yukle` gerekir. Kaynak değişikliği kurulu kopyayı kendiliğinden güncellemez.
