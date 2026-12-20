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
    ├── web/           index.html, pencere.css, pencere.js, en.js (İngilizce metinler)
    ├── mobil.py       Telefon eşleştirme ve uzaktan kullanılabilen sohbet işlemleri
    ├── merkez.py      Sohbet, izin, kota ve SQLite işlemleri
    ├── sohbet_ek.py   Ekler, hepsine sorma ve hakem, yanıt sonrası test, görsel fark, taşınabilir yedek
    ├── dis_gecmis.py  Asistanların kendi sohbet geçmişini tarama, önizleme, Araçlar'a alma ve sohbet adlandırma
    ├── gorevler.py    Görev panosu, elle ve otomatik dağıtım
    ├── organizator.py İşi bir asistana böldürme, plan onayı ve sonuç özeti
    ├── isplani.py     İş planı, kapsam, test sınama ve panel eklentileri
    ├── temizlik.py    Bakım kurallarıyla seçili projede temizlik
    ├── isler.py       Devir kartları, çalışma kopyaları ve Pano özeti
    ├── gerial.py      Git görüntüleri ve güvenli geri alma
    ├── kayit.py       Veritabanı yedeği, sınama ve kurtarma
    ├── yardimci.py    Komut etkisi, ikili dosya, sır maskeleme, hata sınıflandırma, kelime farkı ve model gruplama
    ├── isakisi.py     Devir raporları, asistan karnesi, roller, kalite ölçümü ve Git yardımcıları
    ├── gelismis.py    Alt görevler, hakem, maliyet, çakışma, sır tarama, kapsam, görsel fark ve satır sahipliği
    │                  (kullanıcının bağlamamayı seçtiği beş işin yardımcıları da gelismis, ileri, isakisi ve kumhavuzu içindedir; listesi YOL_HARITASI.md'de)
    ├── ileri.py       Oturum oynatma, iş bölme, çok depolu kart, mutasyon sınama, içeriksiz bildirim ve panel eklentileri
    ├── sifrele.py     Parola koruması: `Kasa` yazarken şifreler, okurken çözer (PBKDF2, SHAKE-256 akışı, HMAC-SHA256)
    ├── kumhavuzu.py   Yalıtılmış komut kum havuzu (ürüne bağlı değil)
    ├── vscode_kopru.py VS Code CLI köprüsü
    ├── tepsi.py       Windows görev çubuğu simgesi (ek paket istemez)
    └── tarayici.py    Ortak tarayıcı
asistanlar/            Claude Code, Codex, Antigravity, deneysel Gemini CLI ve OpenCode, adaptör iskeleti (`iskelet.py`)
deneyler/              Tauri v2 köprü prototipi, Rust fark çekirdeği, VS Code eklentisi ve ölçüm betiği (`olcum.py`)
kur.py                 Bilgisayara kurulum, başlatıcılar ve başarısız güncellemede önceki sürüme dönüş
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

Proje ekranı `proje_ekrani` ile dalı ve son test sonucunu okur. `test_calistir` sohbet numarasıyla veya kayıtlı bir projenin yoluyla çağrılır. İki durumda da sunucuda kayıtlı komut çalışır. Test olayındaki yol, proje kartının ilgili sonucu göstermesini sağlar. Ortak not düzenlemeleri `ortak_not_yaz` çağrısıyla sırayla kaydedilir.

Sohbet kutusu dosya önerilerini `dosya_ara` ile, beceri listesini mevcut `araclar` verisiyle açar. Bir beceri seçimi tek başına mesaj göndermez. Masaüstü ve mobil onay ekranları aynı renk ve tipografi kurallarını paylaşır. Kararların denetimi sunucuda kalır.

Araçlar simgesi ve ana ekran çizimi tarayıcı içinde SVG olarak gösterilir. Çizim ilk gösterimde oluşturulur ve liste güncellemelerinde yeniden kullanılır. Yüksek karşıtlık modunda dekoratif çizim gizlenir. Harici yazı tipi veya görsel isteği gerekmez.

Genel bakış, açılıştaki asistan ve proje listesini, canlı `liste` olaylarını ve `bekleyenler` iş kartlarını birleştirir. Son kota kayıtlarını yalnızca gösterim için `son_kotalar` alanında taşır. Yerel denetimlerin aktif, başarılı ve hatalı çağrı sayıları ile başarılı çağrıların toplam süresi merkez kilidi altında bellekte tutulur. Paneli açmak modele istek göndermez.

Görev panosu `gorev` tablosu ile iş planı parçalarını ortak karta çevirir. Sütun, bağlı sohbetin durumundan hesaplanır. `gorev_basla` ve dağıtım döngüsü aynı kilidi kullanır, böylece bir kart iki kez başlamaz. Döngü tur bitince, kota değişince, görev eklenince ve dakikada bir uyanır. Başlatılamayan kart nedeniyle birlikte bekler, kullanıcı düzenleyene veya kendisi başlatana kadar yeniden denenmez. Genel anahtar yalnızca bellekte tutulur.

Organizatör kaydı iş planının `organizator` alanındadır. Aşamalar planlıyor, taslak, dağıtım, özetliyor ve bitti. Asistanın yanıtındaki son `parcalar` nesnesi taslağa çevrilir ve iş planıyla aynı denetimden geçer. `dagit` işareti planın tek onayıdır ve saklanır. Onaysız organizatör planını genel dağıtım da başlatmaz. Parçaların sonuçları özete veri olarak verilir, içlerindeki `@dosya` adları etkisizleştirilir.

Terminal raporları `pencere/raporlar.py` üzerinden açık masaüstü sunucusunda yalnızca `is_durumu` ve `kullanim` işlemlerini çağırır. Sunucu yokken ikinci merkez oluşturulmaz. SQLite salt okunur açılır, kilitli kasa reddedilir ve eski şemalarda eksik sütunlar geçici görünümle tamamlanır. `Raporlar` sorguları masaüstü ve terminalde ortaktır. Canlı izin bilgisi açık sunucunun belleğinden gelir. Durum sorgusu proje, asistan ve bekleyen onay filtrelerini kabul eder. Asistan filtresi kota devirlerinde alıcıyı seçer. Sohbet açılış hedefi URL parçasında oturum anahtarından sonra taşınır. Arayüz yalnız anahtarı oturumda tutar ve hedefi kilit açıldıktan sonra uygular.

Pencerenin `tam_otomatik` modu adaptöre `otomatik` olarak gider. Merkez yalnızca KotaBitti olayı, uygun hedef, geçerli seçim ve güvenli geçiş koşulları birlikte sağlanırsa kaynak turunu kapatır. Yeni tur, sohbet sahibi ve denetim kaydı aynı SQLite işleminde yazılır. Aynı çalışan iş parçacığı en fazla bir devam turu yürütür. Yerel modelin notu devir kararına veya asistan bağlamına girmez. Açık sohbette `kota_devri` olayı masaüstünü günceller ve `yerel_denetle` ile önceki tur için bir not ister. Bu not masaüstü belleğinde kalır.

Yerel adaptör `asistanlar/ollama.py` sabit geri döngü adresinde model listesi ve model bilgisi alır, uzak modelleri reddeder ve metni akışla okur. Durumsuz oturumlarda `gecis.py` önceki mesajları konuşmacı adlarıyla birlikte yeniden iletir. Öneri, yerel görev türü kurallarıyla mevcut kota ve geçmiş sonuçlarını kullanır. Seçim kullanıcıya aittir.

Tur bitiminde adaptörün bildirdiği model, girdi, çıktı ve varsa USD tahmini tekli ve çoklu konuşmalarda saklanır. Claude oturum toplamının farkı kullanılır. Devam ettirilen oturumun önceki değeri bilinmiyorsa ilk ücret boş kalır. Codex tur kimliğiyle eşleşen token bildirimleri toplanır.

Masaüstündeki `kullanim` işlemi, `tur` ve `sohbet` tablolarından yerel takvim gününe göre sayıları ve süreleri özetler. Mesajları ve yanıtları okumaz. Yeni tekli ve çoklu turlar başlangıç zamanını `tur.zaman` alanına yazar. Eski satırlar tarihsiz kalır. Dal açılırken geçmişe `kopya=1` yazılır. Kotalarda önce bellekteki son bildirim, yoksa `kota_gecmisi` tablosundaki son değişim gösterilir. `kota_yenile` işleminin ayrıntısı aşağıdaki test sürümü bölümündedir. Adaptörün `KANALSIZ` listesindeki bilgiler `liste()` ile okunurken asistan süreci açılmaz. `KOTA_ARALIGI` tanımlı asistanlar (Claude: 300 sn) için `sunucu.calistir` bir yoklama iş parçacığı başlatır; o asistan çalışırken yoklanmaz, çünkü kota yanıtla gelir. Yoklama ve **Yenile** son okuma zamanını `kota_okunan` içinde paylaşır. Claude kotası akış dışında `api.anthropic.com/api/oauth/usage` uç noktasından, Claude Code'un `.credentials.json` dosyasındaki oturum anahtarıyla okunur; anahtar yenilenmez ve hiçbir yere yazılmaz.

Mobil erişimi masaüstü oturumu açar. `sunucu.py` ikinci bir geri döngü adresi ayırır ve Tailscale Serve ile özel ağda HTTPS 8443 üzerinden sunar. Telefon görünümü `web/mobil.html` ile `web/mobil.js` dosyalarını ve ortak CSS'i kullanır. Tek kullanımlık eşleştirme kodu ve oturum bellekte tutulur. Telefonun izin verilen işlemleri `mobil.py` üzerinden mevcut merkeze ulaşır. Son masaüstü olay bağlantısı kapandığında mobil dinleyici ve Serve süreci kapatılır.

**Asistanların kendi geçmişi.** Adaptör isteğe bağlı `gecmis_listesi`, `gecmis_oku`, `gecmis_al` ve `dis_kimlik` sınıf yöntemlerini yazar; pencere biçimleri bilmez. Claude Code `~/.claude/projects/*/*.jsonl` (ya da `CLAUDE_CONFIG_DIR`) dosyalarını okur, listede dosyanın yalnızca başını ve sonunu açar. Codex geçici bir `codex app-server` ile `thread/list` ve `thread/turns/list` çağırır. Antigravity `~/.gemini/antigravity-cli/conversation_summaries.db` özetini ve arama dizinini salt okunur açar. `dis_sohbet_al` turları `kopya=1` ile yazar, oturum kimliğini `durumu.kimlikler` alanına koyar ve `gorulen` sayısını geçmiş kadar verir; böylece sohbet aynı asistan oturumuyla sürer, geçmiş yeniden gönderilmez.

Araçlar'da başlayan sohbetler de asistanın kendi listesinde görünür. Claude yeni oturumda `--name`, Codex `thread/name/set` ile sohbetin başlığını alır. Antigravity her sohbeti ayrı ayar klasöründe çalıştırdığı için her turdan sonra sohbet dosyası (`conversations/<kimlik>.db`, SQLite yedekleme API'siyle) ve `brain/<kimlik>` ana kayda kopyalanır; Antigravity açılışta özetini kendisi kurar. Sohbet Antigravity'de sürdürülmüşse ana kayıttaki daha yeni dosya ezilmez, Araçlar oturumu yeniden açarken onu alır. Son kopyanın zamanı ayar klasöründeki `araclar-paylasim.json` dosyasındadır.

Adaptörler ortak olay türleri üretir. İzin gerektiğinde çekirdek kararı bekler. Asistan değişince geçiş katmanı yeni asistanın görmediği metin geçmişini sınırlandırarak aktarır. Her adaptörün kendi oturum kimliği korunur. Ekran görüntüleri otomatik taşınmaz.

`Merkez`, `SohbetEk`, `PlanEk`, `GorevEk`, `OrganizatorEk` ve `DisGecmisEk` sınıflarını birleştirir. Pencerenin çağırabildiği işlemler `Merkez.ISLEMLER` listesindedir. Deneysel adaptör (`DENEYSEL = True`) yalnızca programı kuruluysa görünür.

Arayüz metni Türkçe yazılır ve `h()` içinde `cevir()` ile çevrilir. `en.js` içinde Türkçe metin anahtardır, `{0}` değişen kısımdır. Kullanıcının, asistanın ve projenin metni `ham()` ile verilir, çevrilmez. Yeni metin eklerken `en.js`'e de ekle.

Panel eklentisi `/eklenti/<id>` adresinden `allow-scripts` yalıtımlı çerçevede açılır. Sunucu anahtarını ve pencereyi göremez, ağ erişimi CSP ile kapalıdır. Yalnızca izin verilen veri üst pencereden `postMessage` ile gider.

Yanıt dosya değiştirince projenin test komutu arka planda çalışır ve `test` olayı yayılır. Ayrı çalışma kopyası kendi bilgisi yazılana kadar ana klasörün proje bilgisini kullanır. Test sınama sonucu `sinama` olayıyla gelir.

**Otomatik onay.** `ayar.oto_onay` açıkken `Merkez._izin`, `yardimci.oto_onay_engeli` engel bulmazsa izni beklemeden verir ve denetim kaydına `otomatik` yazar. Engel bulursa nedeni ögeye `engel` olarak ekler ve kullanıcıyı bekler. Kural adaptörden bağımsızdır. Planla modunda devre dışıdır.

### Kalıcı kayıtlar ve güvenlik

| Kayıt | Kapsam ve sorumlu |
|---|---|
| Git ortak dizinindeki `devir/` | Aynı depodaki çalışma kopyalarının ortak kart ve mesajları. Erişim `tools/devir/devir.py` ile yapılır. |
| `PROJECT_LOG.md` ve `PROJECT_ARCHITECTURE.md` | Çalışma klasöründeki proje bilgisi. Ekip paylaşımı için dosyaların Git'te izlenmesi gerekir. |
| `~/.config/araclar/sohbetler.sqlite3` | Sohbetler, taslaklar ve ayarlar. Parola koruması açılınca mesaj, yanıt, başlık, taslak, denetim ve test kayıtları şifrelenir. Önceden alınmış geçiş yedekleri şifresiz kalır. |
| `~/.config/araclar/` altındaki ekler, görüntüler ve `eklentiler/` | Mesaj ekleri, ekran görüntüleri ve panel eklentileri. Şifrelenmez. |
| Taşınabilir yedek (zip) | Sohbetler, ayarlar, proje listesi ve devir kartları. Yükleme hazırlanır, sonraki açılışta eski kaydın yedeği alınarak uygulanır. |
| `pencere.kilit` ve `pencere.json` | Tek sunucu kilidi ve yerel bağlantı bilgisi. Anahtarı paylaşma. |
| Git nesneleri | Geri alma için uygun dosyaların önceki ve sonraki içerikleri. Araya başka değişiklik girdiyse geri alma durur. |

### Bakım ve Git

`bakim/merkez.py` eklentileri bir araya getirir. `bakim/arayuz.py` işlemleri kullanıcıya sunar. Pano'da `gecmis.py`, `eylemler.py` ve `gitislem.py` Git işlemlerini, `ekranlar.py` ve `gitekran.py` görünümleri yönetir. Skill kurulumu `pano/skill.py` ile `pano/skill_ekrani.py` arasında ayrılır. Sohbet penceresinin Skills ekranı da skill klasörlerini (kullanıcı, proje, eklenti önbelleği) `pano/skill.py` üzerinden okur ve değiştirir; silinen klasörler ayar klasöründeki `skill-cop/` altına taşınır.

## Geliştirme ve doğrulama

- Kaynaktan çalıştırmak için `python araclar.py`, `python araclar.py sohbet` veya `python araclar.py doktor` kullan. WSL'de `python3` kullanılır.
- Python test komutları [AGENTS.md](AGENTS.md) içinde. `node --test test_akis.js` arayüz mantığını, `node --test test_ekran.js` Playwright ile tarayıcı davranışını sınar. `python test_acilis.py` ilk sohbet verisine kadar geçen süreyi ölçer.
- `python devir/devir.py kur` bu depodaki devir kopyalarını yeniler. Bilgisayara uygulama kurmak için ayrı olarak `python kur.py yukle` gerekir. Kaynak değişikliği kurulu kopyayı kendiliğinden güncellemez.

### Windows test başlatıcısı

`tools/surumler/kur.ps1` seçiciyi LocalAppData altında araclar-test dizinine kopyalar. secici.py yerel test/* ve main kaynaklarından geçici çalışma kopyası üretir. Yalnız o kopyada profil yolları ayrılır ve kenar çubuğuna seçici eklenir. /dal-sec yalnız masaüstü sunucusunun oturum denetiminden sonra sabit seçiciyi açar. Prod, main dalındaki kur.py ile kurulur.

Ortak test sürümü test/base dalıdır. Seçici bunu test etiketiyle gösterir. kota_yenile, kurulu adaptörlerden bağımsız sorgu destekleyenleri ayrı bağlantılarda okur. Codex oturum açmadan initialize ve account/rateLimits/read kullanır. Başarılı okumalar kota olayı ve raporla gösterilir.
