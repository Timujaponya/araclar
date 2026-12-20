# Araçlar · Proje günlüğü

## Project Map

| Alan | Kaynak ve görev |
|---|---|
| Başlatma | `tools/surumler/secici.py` ortak test, iş dalları ve eski sürümlerin konsolsuz Git sorguları, `araclar.py` menü, doktor ve terminal raporları, `ortak_menu.py` ortak ekranlar, `kur.py` kurulum |
| Git ve projeler | `pano/cekirdek.py`, `komutlar.py`, `arayuz.py`, `ekranlar.py`, `gitislem.py`, `gitekran.py` |
| Skills | `pano/skill.py` kütüphane, kurulum ve skill klasörleri (konum, oluştur, düzenle, kopyala, sil), `pano/skill_ekrani.py` seçimler, pencerede Skills ekranı |
| Bakım | `bakim/merkez.py`, `bakim/eklentiler/` ve `bakim/arayuz.py` |
| Proje belgeleri ve devir | `devir/devir.py` kurucu ve kartlar, `devir/yonerge.md` ortak kural, `devir/SKILL.md` çalışma akışı |
| Asistanlar | `baglanti.py`, `asistanlar/temel.py`, `gecis.py`, `acp.py`, `claude.py`, `codex.py`, `antigravity.py`, `ollama.py`, deneysel `gemini.py` ve `opencode.py`, `iskelet.py` |
| Sohbet | `pencere/merkez.py` hesap kotası yenileme, `pencere/web/pencere.js` proje seçimini kaldırma, şeffaf asistan logoları, seçim kontrolleri ve nötr durum metinleri ve hesap bazlı kota grupları, `sohbet_ek.py`, `dis_gecmis.py` (asistanların kendi sohbet geçmişi ve sohbet yönetimi), `isplani.py`, `gorevler.py` (görev panosu ve otomatik dağıtım), `organizator.py` (plan önerisi ve özet), `temizlik.py`, `sunucu.py`, `isler.py`, `gerial.py`, `kayit.py`, `yardimci.py`, `isakisi.py`, `gelismis.py`, `ileri.py`, `sifrele.py`, `kumhavuzu.py`, `vscode_kopru.py`, `tepsi.py`, `tarayici.py`, `mobil.py` (telefon erişimi), `raporlar.py` (canlı iş filtreleri ve kullanım), `web/` (Araçlar simgesi ve tema renkleri, genel bakış, görev kuyruğu, sohbet ve yazma kısayolları, asistan geçmişi, kategorili ayarlar ve Ayarlar → Sohbetler, mobil eşleştirme ve onaylar, yerel denetim, tam otomatik kota devri, token ve maliyet raporu, ayar araması, proje seçici, test ve not kartları, `en.js` İngilizce metinler) |
| Deneyler | `deneyler/olcum.py`, `tauri-deneme/`, `rust-hiz/`, `vscode-kopru/` |
| Testler | Bileşenlerin `test_*.py` dosyaları, kökte kurulum, adaptör, sohbet, açılış ve JavaScript testleri |
| Belgeler | [Mimari](PROJECT_ARCHITECTURE.md), [rehber](REHBER.md), [ortak plan](YOL_HARITASI.md), [Claude dizini](CLAUDE_FIKIRLERI.md) |

## Activity Log

İlk bölüm, bu çalışma kopyasının `442aae7` dahil Git geçmişinden geriye dönük derlendi. Birbirine bağlı değişiklikler birlikte anlatıldı. Tarihler commit yazarının tarihidir. Eski testler için sonuç varsayılmadı.

### [2026-12-04] Devir, Pano ve kurulum

- Change: `f88ebff` ile devir aracı taşındı. `178b8cc`, `e719d5e` ve `8c329e0` proje listesi, terminal ekranı ve kurulumu ekledi. `0f9d709`, `b31e028`, `0ac2650` ve `9c8f53d` öneri, geçmiş, tarama ve temizlik akışını genişletti.
- Logic: Git projelerini, dalları ve çalışma kopyalarını aynı yerden izlemek.
- Debt: O aşamada yeni projeye devir kurulumu ayrıydı. Ertesi gün Pano'ya bağlandı.

### [2026-12-05] Pano üzerinden devir kurulumu

- Change: `62d7eff`, `d766b4d` ve `c3d2efb` kurulumun proje eklemeye, taramaya ve Araçlar'a gelmesini sağladı. `3bea686` depo başlatmayı, `cb49771` ve `a904e81` yerel kurulumu ekledi.
- Logic: Mevcut ekip dosyalarını koruyarak kişisel kurulum yapabilmek.
- Debt: Proje günlüğü ve mimari bu sürümde kurulum kapsamına girmiyordu.

### [2026-12-08 – 2026-12-09] Git ekranı ve Bakım

- Change: `293326a`, `b142cde`, `367788a` bakım eklentilerini ve Git ekranını ekledi. `bc64811`, `292a7f4`, `11ad85a` ortak proje ayarını, geliştirici temizliğini ve sabit bağlantı hesabını düzenledi. `b34218c`–`753aafa` WSL küçültme akışını, `28f1842` ve `7ebc705` terminal arayüzünü geliştirdi.
- Logic: Bakım adımlarını tek merkezde yönetmek ve kazanılacak alanı daha doğru hesaplamak.
- Debt: WSL disk işlemlerinin gerçek cihazda etkisi bu geriye dönük incelemede sınanmadı.

### [2026-12-18 – 2026-12-19] Ortak asistan kuralları ve Skill kurulumu

- Change: `08d1c24` ortak talimatları ve Antigravity desteğini, `b094965` kesintiden devralmayı, `b89a9c0` Skill kütüphanesi ve paketlerini, `6e5c210` ana menü ve asistan bağlantılarını ekledi.
- Logic: Kota kesilse bile diğer asistanın aynı çalışma klasörünü bulabilmesi.
- Debt: Her asistanın model, izin ve kota bilgisini aynı ayrıntıda verdiği varsayılamaz.

### [2026-12-20] Sohbet penceresi ve 1.0

- Change: `dafab15` ve `075696b` adaptörleri ve MCP desteğini ekledi. `4eeb2ae` hedefli devri, `4df7bd6` onay kartları ve geri almayı, `442aae7` ortak tarayıcı, devir, Skill ve ayarları ekledi.
- Logic: Kullanıcı aynı sohbeti sürdürürken asistan değiştirebilsin.
- Debt: Asistan oturumları ayrıdır. Görüntüler ve henüz aktarılmamış araç sonuçları için metin geçmişi tek başına yeterli olmayabilir.

### [2026-12-20] Yerel çalışma · Kayıt güvenliği ve kesintisiz devir

- Change: Tek sunucu kilidi, olay sıralaması, taslaklar, tekrar gönderim koruması, SQLite geçiş yedeği ve kurtarma, devir özeti ve geçmişi eklendi. Üç asistanlı çevrimdışı devir ve eşzamanlı devralma sınandı.
- Logic: Kesintiden sonra isteğin tekrarlanması, yanıtın bozulması ve işin yanlış klasörde açılması riskini azaltmak.
- Debt: Sohbet yedeği çalışma dosyalarını içermez. Proje yedekleme C18 olarak açık.

### [2026-12-20] Yerel çalışma · Ortak plan ve düşük zorluklu işler

- Change: 200 kaynak fikri 172 işte toplandı. Kota zamanları, model araması, odak, alıntı, Markdown indirme, ikinci görüş ölçütleri, durum satırı ve doktor komutu eklendi. Windows'ta 219 Python ve 12 JavaScript/tarayıcı testi geçti, bir Python testi atlandı.
- Logic: Örtüşen fikirleri tek yerde izlemek ve bağımsız değişiklikleri önce teslim etmek.
- Debt: Kurulu uygulama kaynak değişikliklerini henüz içermiyor.

### [2026-12-20] Yerel çalışma · Y82 ve C81 ortak arama

- Change: Ctrl+K ve büyüteç ile işlemler, tüm projeler ve sohbet başlıkları aranabiliyor. Edge testi klavye seçimi, Türkçe karakterler, taslak koruma ve proje geçişini doğruladı.
- Logic: Açık sohbetten ayrılmadan doğru projeyi veya işlemi bulmak.
- Debt: Mesaj gövdesinde tam metin arama C1 kapsamında açık.

### [2026-12-20] Yerel çalışma · Proje günlüğü ve mimari kuralı, Pano kurulumu

- Change: `PROJECT_LOG.md` ve `PROJECT_ARCHITECTURE.md` Git geçmişinden geriye dönük yazıldı. Güncelleme kuralı `AGENTS.md` ve dağıtılan `devir/yonerge.md` içine eklendi. `devir kur` ve `pano ekle` eksik belgeleri projenin klasörlerine ve teknolojilerine göre oluşturuyor, mevcut belgelere dokunmuyor. Yerel kurulum, depoda izlenmeyen belgeleri `.git/info/exclude` ile dışarıda bırakıyor. Windows'ta devir 34, pano 99 (23 atlandı), bakım 28 (7 atlandı), kök 61 (1 atlandı) test geçti.
- Logic: Her projede asistanların aynı harita ve geçmişten başlaması. Yerel kurulumda push'lanacak yeni dosya kalmaması.
- Debt: Kurulumun oluşturduğu belgeler iskelettir. Bileşen görevleri ve test komutları ilk incelemede doğrulanmalı.

### [2026-12-20] Yerel çalışma · Y25 ve C54 düşük kota eşiği ve davranışı

- Change: Her asistan için düşük kota eşiği (`0`–`95`, varsayılan `%20`) ve eşik sonrası davranış (`uyar`, `oner`, `dur`) ayarı eklendi. Ayarlar ekranından seçilebiliyor, sohbet bilgi satırı ve gönderim öncesi kontrol (`pencere/merkez.py`) bu kuralı uyguluyor. `test_pencere.py` (31 test) ve `test_akis.js` (12 test) geçti.
- Logic: Kota dolmadan önce kullanıcıyı kendi belirlediği sınırda uyarmak, alternatif asistana geçmek veya gönderimi durdurmak.
- Debt: Yeni değişiklikler henüz commit edilmedi ve kurulu uygulamaya yeniden kurulmadı.

### [2026-12-20] Yerel çalışma · Orta zorluk grubu tamamlandı (107 / 172)

- Change: Orta gruptaki kalan 64 işin tamamı uygulandı (`YOL_HARITASI.md` 107 / 172, Orta açık iş: 0). `pencere/yardimci.py`, `pencere/isakisi.py` ve `asistanlar/iskelet.py` eklendi; `pencere/merkez.py`, `pencere/sunucu.py`, `pencere/web/`, `pano/cekirdek.py`, `pano/eylemler.py`, `pano/skill.py` ve `bakim/merkez.py` genişletildi. Windows'ta 15 JS testi ve 229 Python testi (devir 34, pano 100 [23 atlandı], bakım 29 [7 atlandı], kök 66 [1 atlandı]) geçti.
- Logic: Sohbet, devir, Pano, Skills ve Bakım genelinde günlük üretkenlik, güvenlik, raporlama ve erişilebilirlik eksiklerini topluca kapatmak.
- Debt: Yeni değişiklikler henüz commit edilmedi ve kurulu uygulamaya (`python kur.py yukle --evet`) aktarılmadı. Sırada Yüksek zorluk grubu (49 iş) var.

### [2026-12-20] Yerel çalışma · Yüksek zorluk grubu tamamlandı (156 / 172)

- Change: Yüksek gruptaki 49 işin tamamı uygulandı (`YOL_HARITASI.md` 156 / 172, Yüksek açık iş: 0). `pencere/gelismis.py`, `pencere/tepsi.py` ve `asistanlar/acp_hazir.py` eklendi; `pencere/merkez.py`, `pencere/gerial.py`, `pencere/kayit.py`, `pencere/yardimci.py`, `pencere/web/pencere.js`, `araclar.py`, `pano/cekirdek.py`, `pano/skill.py` ve `bakim/merkez.py` genişletildi. Windows'ta 16 JS testi ve 232 Python testi (devir 34, pano 100 [23 atlandı], bakım 29 [7 atlandı], kök 69 [1 atlandı]) geçti.
- Logic: Sohbet dallanması, seçmeli geri alma, denetim günlüğü, şema sürümü koruması, çoklu asistan, güvenlik taramaları ve bakım/skill korumalarını tamamlamak.
- Debt: Yeni değişiklikler henüz commit edilmedi ve kurulu uygulamaya yüklenmedi. NVDA ile gerçek ekran okuyucu denemesi ve `pystray` kurulu ortamda sistem tepsisi testi yerel kurulum sonrası yapılabilir. Sırada Çok yüksek grubu (16 iş) var.

### [2026-12-20] Yerel çalışma · Çok yüksek zorluk grubu tamamlandı (172 / 172)

- Change: Çok yüksek gruptaki son 16 işin tamamı uygulandı (`YOL_HARITASI.md` 172 / 172, açık iş: 0). `pencere/sifrele.py`, `pencere/kumhavuzu.py`, `pencere/ileri.py`, `pencere/vscode_kopru.py` ve `deneyler/` (`olcum.py`, `tauri-deneme/`, `rust-hiz/`, `vscode-kopru/`) eklendi; `pencere/kayit.py`, `pencere/gerial.py`, `pencere/merkez.py`, `pencere/web/` ve `kur.py` genişletildi. Ölçümde (`deneyler/olcum.py`) çekirdek açılış 77.75 ms, 2000 satır fark 48.39 ms (en yavaş CPU işlemi), kaynak paket 827 KB ölçüldü. Windows'ta 18 JS testi ve 234 Python testi (devir 34, pano 100 [23 atlandı], bakım 29 [7 atlandı], kök 71 [1 atlandı]) geçti.
- Logic: Taşınabilir yedek, kesinti Git ref koruması, şifreleme, kum havuzu, başarısız güncelleme geri alması, mutasyon sınama, oturum oynatma, yan yana sohbet, sesli dikte, VS Code köprüsü ve Rust/Tauri denemeleriyle ortak yol haritasını tamamlamak.
- Debt: Bu bilgisayarda `rustc`/`cargo` kurulu olmadığından Tauri v2 ve `araclar-fark` Rust ikilileri derlenmedi; Rust kurulu ortamda derlenip aynı `olcum.py` ile karşılaştırılabilir. Yeni değişiklikler henüz commit edilmedi ve kurulu uygulamaya yüklenmedi.

### [2026-12-20] Yerel çalışma · Yol haritası denetimi, hata düzeltmeleri ve Windows testleri

- Change: 172 işin her biri için çağrı yeri arandı; 82'sinin yardımcı kodu var ama ürün onu kullanmıyor, `YOL_HARITASI.md` 90 / 172 olarak düzeltildi. Pencereye bağlananlar: mesajı düzenleyip yeni sohbette gönderme, yanıttan dal açma, dosya seçerek geri alma, `@dosya` önerisi. Düzeltilen hatalar: `araclar baslat` asistanın süren kartını eziyordu; `@dosya` `.env` ve `.araclarignore` içeriğini gönderebiliyordu; saklama süresi sormadan siliyor, devir kartını açık bırakıyor ve açılışta çalışmıyordu; kesinti yedekleri birikiyor ve kartta görünmüyordu; sır maskeleme yapıştırılan kodu bozuyordu; bildirim yanıt başlarken de çıkıyordu; taşınabilir yedek kayıt klasörü dışına yazabiliyordu. Pano Windows'un kısa klasör adlarını (`RUNNER~1`) uzun adla eşliyor. Windows'ta 242 Python testi (devir 34, pano 101 [1 atlandı], bakım 29, kök 78), 21 JS testi ve Edge ekran testi geçti; yeni özellikler sahte asistanla Edge'de denendi. WSL diski başka bir işlemde açık olduğu için WSL testleri çalıştırılamadı.
- Logic: Yardımcı işlevin testinin geçmesi işin kullanıcıya ulaştığını göstermiyor. Tamamlanma ölçütü yol haritasına yazıldı.
- Debt: Bağlı olmayan işlerin hangilerinin bağlanacağı, hangilerinin kaldırılacağı kullanıcı kararını bekliyor. Şifreleme ve kum havuzu gibi modüller bu yüzden kurulumda duruyor ama çalışmıyor. Değişiklikler gerçek asistanla denenmedi, commit edilmedi ve kurulu uygulamaya yüklenmedi.

### [2026-12-20] Yerel çalışma · Seçilen 77 iş ürüne bağlandı

- Change: Kullanıcı bağlı olmayan 82 işin 77'sine evet, 5'ine hayır dedi; `YOL_HARITASI.md` 167 / 172 oldu. Pencereye Proje ekranı, roller, skill ve temizlik bölümleri, ekler ve kırpma, hepsine sorma ve hakem, oynatma, yan yana ve görsel fark, yanıt sonrası test, kapsam, test sınama, iş planı, panel eklentileri, kota ve izin geçmişi, parola koruması, taşınabilir yedek, tepsi simgesi ve İngilizce arayüz eklendi. Gemini CLI ve OpenCode adaptörleri ayrı dosyalara alındı (`acp_hazir.py` yerine). Ayrı çalışma kopyası ana klasörün test komutunu ve notlarını kullanıyor. Windows'ta Python testleri (kök 103, devir 34, pano 101 [1 atlandı], bakım 31), 24 JS testi ve Edge ekran testi geçti. Yeni ekranlar Edge'de sahte asistanla, tepsi simgesi Windows'ta gerçek çalıştırmayla denendi.
- Logic: Yazılmış kod silinmedi, kullanıcının seçtikleri ekrana ulaştı. Sık kullanılmayanlar sohbeti kalabalıklaştırmasın diye Proje, Araçlar ve Ayarlar ekranlarında duruyor. Şifreleme ve tepsi ek paket istemesin diye standart kütüphaneyle yazıldı.
- Debt: WSL bu sırada açılmadığı için testler orada çalıştırılmadı. Yeni özellikler gerçek Claude, Codex ve Antigravity ile, Gemini CLI ve OpenCode ise hiç denenmedi. Çekirdekten gelen bazı ayrıntılı iletiler İngilizce arayüzde Türkçe kalıyor.

### [2026-12-20] Doktor deneysel asistanları eksik saymıyor

- Change: `araclar doktor` kurulu olmayan Gemini CLI ve OpenCode için hata vermiyor. `test_kur.py` geçti.
- Logic: İsteğe bağlı deneysel asistan yüzünden sağlam kurulum hep 1 koduyla bitiyordu.
- Debt: Yok.

### [2026-12-20] Sohbet ve Proje ekranları

- Change: Üst çubuk sadeleşti. Devret asistan seçiciyi açıyor. Sohbetler duruma göre gruplanıyor. Son projeler, proje araması, simgeli mesaj kutusu, ayar kısayolları, proje kartları ve otomatik ortak not kaydı eklendi. Windows'ta 270 Python testinden 269'u geçti, biri atlandı. 24 JavaScript testi ve Edge ekran testi geçti.
- Logic: Sık kullanılan işlemler görünür kaldı. Kayıtlı test komutu artık sohbet açmadan da çalışıyor. Sonuç olayları ilgili proje kartını güncelliyor.
- Debt: Yerel WSL disk kilidi nedeniyle doğrulanamadı. Edge testi örnek sohbet verileri kullanıyor.

### [2026-12-20] Sohbet penceresinde akıcılık ve geri bildirim

- Change: Yeni gelen tur bir kez kayarak gelir. Menüler hafif büyüyerek açılır. "Çalışıyor…" yerine üç nokta ve geçen süre, yanıt akarken satır sonunda imleç görünür. Uygula düğmesi basılınca dönen gösterge gösterir, sonra üstte kısa bir bildirim çıkar; Geri al da bildirim verir. Proje ekranı ve bekleyen işler yüklenirken iskelet kartlar görünür. Gönder boşken soluk, durdur düğmesi kırmızı yerine koyu. Kenar çubuğundaki "plan" durum simgesinin ayrı satıra düşmesi (genel `.plan` kuralı) ve sürekli yanan mesaj kutusu çerçevesi düzeltildi. Linux'ta 26 JavaScript testi (yeni: canlı tur süresi ve tek seferlik kayma) ve Chromium ekran testi geçti.
- Logic: Arayüz işlevi değişmeden daha akıcı hissettirmek için. Sohbet her olayda yeniden çizildiğinden kayma yalnızca tur sayısının arttığı çizimde verilir. Hareketi azalt açıksa animasyon ve geçişler kapanır. Satır içi `style` CSP'ye takıldığı için iskelet boyları sınıfla verilir.
- Debt: Geçen süre turun bu pencerede ilk görüldüğü andan sayılır; sayfa yenilenirse sıfırdan başlar. Windows/Edge'de ve gerçek asistanlarla denenmedi.

### [2026-12-20] Mobil uzaktan kullanım

- Change: Ayarlar ekranından süreli telefon eşleştirmesi, mobil sohbet listesi, yeni istek, canlı durum, onay ve durdurma eklendi. Windows'ta 271 Python testi geçti, biri atlandı. 26 JavaScript ve Edge testi geçti. Kurulu uygulamada yerel deneme bağlantısıyla iki Edge görünümünde eşleşme ve iptal doğrulandı.
- Logic: Telefon için kısıtlı işlemlerle ayrı bir geri döngü adresi ve Tailscale Serve kullanılır. Son masaüstü bağlantısı kesilince erişim kapanır.
- Debt: Tailscale kurulumu Windows yönetici onayı bekliyor. Gerçek telefonla özel ağ testi henüz yapılmadı.

### [2026-12-20] Uygulama genelinde kullanım ve aranabilir ayarlar

- Change: Dönem, asistan ve proje filtreleri, günlük grafik, hesap kotaları ve aramalı yedi ayar bölümü eklendi. Windows’ta 272 Python testi geçti, biri atlandı. 26 JavaScript ve Edge testi geçti.
- Logic: Kaydedilen turlar sayılır. Yeni dal kopyaları dışarıda bırakılır. Dönem filtreleri tarihli turlara uygulanır. Hesap kotaları bağımsız gösterilir.
- Debt: Eski dal kopyaları özgün turlardan geriye dönük olarak ayırt edilemiyor. Ortak token ve ücret ölçümü yok.

### [2026-12-20] Yerel AI, model önerisi ve maliyet

- Change: Ollama adaptörü, yerel model seçimi, kota ve görev temelli öneri, tur başına ölçümler ve Git dışı klasör düzeltmesi eklendi. Windows’ta 278 Python ve 26 JS/Edge testi geçti. Bir test atlandı. Gerçek asistan sonuçları [kalite raporunda](KALITE_RAPORU.md).
- Logic: Durumsuz yerel modele geçmiş yeniden verilir. Ücretli asistan seçimi kullanıcıdadır. Bildirilmeyen maliyetler hesap dışındadır.
- Debt: Yerel modelin takip sorusunda sayısal hata görüldü. Codex maliyet göndermedi. Claude gerçek hesapla sınanmadı.

### [2026-12-20] Yönetim amaçlı yerel model ve tam otomatik kota devri

- Change: Yerel model varsayılan olarak yalnızca kontrol notu üretir. Tam otomatik modda kota kesintisi için tek adımlı devir ve denetim kaydı eklendi. Windows’ta 283 Python testi ve 26 JS/Edge testi geçti, biri atlandı. Kurulu uygulama iki test asistanı ve gerçek Ollama ile denendi.
- Logic: Devir seçimi uygulamaya aittir. Uygunluk, izinler, çalışan komutlar ve kota denetlenir. Yerel not kullanıcıya gösterilir, görevi ve yetkileri değiştiremez.
- Debt: Gerçek sağlayıcı kotaları tüketilmedi. Kaynak ve hedefler test adaptörleriyle canlandırıldı. Codex otomatik mod desteklemiyor. Yerel kontrol notları sohbet turu sayılmaz.

### [2026-12-20] Terminal raporları ve canlı işler

- Change: Terminalde `araclar durum`, `araclar kullanim` ve masaüstünde Kullanım → Canlı işler eklendi. Windows’ta 285 Python testi ve 26 JS/Edge testi geçti, bir test atlandı. İptal edilen Pano testi tek başına tekrar geçti.
- Logic: Terminal ve masaüstü ortak sorguları kullanır. Pencere kapalıyken terminal salt okunur bağlantıyla yalnızca kayıtlı verileri gösterir. Onayı incele düğmesi ilgili sohbeti açar.
- Debt: Terminal üç saniyede bir okur. İki okuma arasında başlayıp biten kısa işleri canlı listede kaçırabilir. WSL’de denenmedi.

### [2026-12-20] Canlı iş filtreleri ve terminalden sohbet açma

- Change: Durum komutuna proje, asistan ve onay filtreleri eklendi. Sohbet numarası veya canlı işler sekmesi terminalden açılabiliyor. Masaüstüne arama, sayaç filtreleri ve bekleyen onaylar kısayolu eklendi.
- Logic: Onaylar yalnızca listelenir. Kota devirlerinde asistan filtresi devralanı seçer. Windows'ta 286 Python ve 26 JS testi geçti, bir test atlandı. Kurulu sürümde iki test asistanı arasında kota devri ve filtreler doğrulandı.
- Debt: WSL üzerinde doğrulanmadı. Bu turda gerçek hesap kotası tüketilmedi.

### [2026-12-20] Genel bakış paneli

- Change: Ana ekran görev kuyruğunu, onayları, asistan durumlarını, kalan kotaları ve yerel denetim sürelerini bir araya getiriyor.
- Logic: Geçmiş kotalar yalnızca gösteriliyor. 121 Python ve 26 JS testi geçti. Son sorgu düzenlemesi 12 hedefli testle doğrulandı. Kurulu sürümde iki test asistanı arasında otomatik devir sonrası gerçek Ollama denetimi 4,19 saniyede tamamlandı ve panel güncellendi.
- Debt: Yerel sayaçlar sunucu oturumu süresince tutuluyor. Tek ölçüm genel performansı temsil etmiyor.

### [2026-12-20] Görev panosu, otomatik dağıtım ve asistan grafikleri

- Change: Görevler ekranı eklendi. Kendi görevlerin ve iş planı parçaları Yapılacak, Sürüyor, Kontrol et ve Bitti sütunlarında görünür, sürükleyerek ya da kartın Taşı listesiyle taşınır. Otomatik dağıtım boştaki ve kotası uygun asistanlara sırayla iş verir. Kullanım ekranına asistan başına günlük grafikler eklendi.
- Logic: Kartın sütunu sohbetinden okunur, ayrıca saklanmaz. Dağıtım varsayılan olarak kapalıdır ve Araçlar kapanınca durur. Her asistan aynı anda tek iş alır. Git projelerinde her görev ayrı kopyada çalışır. Onaylar kullanıcıda kalır. Plan parçasının bitti işareti sonraki parçayı açar.
- Debt: Gerçek asistanlarla ve WSL’de denenmedi. Sürükleme telefonda çalışmaz, Taşı listesi kullanılır.

### [2026-12-20] Organizatör modu

- Change: Görevler ekranından bir asistana iş böldürülebilir. Önerilen parçalar panoya düşer, plan bir kez onaylanır, parçalar dağıtılır ve aynı asistan sonunda özet yazar. 300 Python testi (31 atlanan) ve 26 JavaScript testi geçti; akış Edge'de sahte asistanlarla uçtan uca denendi.
- Logic: Organizatör Planla modunda çalışır. Arda'nın kararıyla onay plan başınadır. Eksik parça önerileri plana kullanıcı ekleyince girer ve yeniden onay ister. Dal birleştirme kullanıcıdadır.
- Debt: Gerçek asistanlarla denenmedi. İş planı metinleri `ayar` tablosunda durduğu için parola koruması onları şifrelemez.

### [2026-12-20] Otomatik onay ve dalların birleşmesi

- Change: PR 7'deki otomatik onay bu tasarıma taşındı (`yardimci.oto_onay_engeli`, `Merkez._izin`, Ayarlar). Codex silmeyi `Izin.silme` ile bildiriyor. Veri gönderen `curl` komutları da onay bekliyor. Otomatik dağıtım testindeki zamanlama yarışı giderildi. 303 Python testi (31 atlanan) ve 26 JavaScript testi geçti.
- Logic: Arda tasarımda PR 6'yı, telefon kontrolünde `mobil.py` çözümünü seçti. Bu yüzden PR 7'nin `telefon.py` dosyası ve PR 8 alınmadı.
- Debt: Gerçek asistanlarla ve gerçek telefonla denenmedi. Bir betiğin içinde ne yaptığı ve tarayıcıdaki tıklamanın sonucu görülemez.

### [2026-12-20] Sohbet, ayarlar ve mobil arayüz revizyonu

- Change: PR 10 üstünde simge şeridi ve tema renkleri uyarlandı. Dosya ve skill kısayolları, işlem durumu, ayarlarda kategori gezinmesi ve telefon eşleştirme düzeni yenilendi.
- Logic: Beceri seçimi taslağı korur. Onay isteği simge ve başlıkla vurgulanır. Durdur ve Gönder ayrı renk ve etiketlerle gösterilir. 27 JS ve Edge testi ile 32 Python testi geçti. Kurulum dosyaları doğrulandı. Geçici sunucuda dosya menüsü, organizatör ve ayar araması açıldı.
- Debt: Mobil kontrol 360 piksel genişliğinde Edge ile sınandı. Gerçek telefonda denenmedi. Açık masaüstü oturumu kesilmedi.

### [2026-12-20] Araçlar görsel kimliği

- Change: Araçlar işareti, bakır vurgu renkleri, açık ve koyu yüzeyler, ana ekran çizimi ve simgeli durum sayaçları eklendi.
- Logic: Durumlar metin ve simgelerle ayrılır. Yüksek karşıtlıkta çizim gizlenir. 27 JavaScript ve Edge testi geçti. Windows kurulumundaki altı web dosyası kaynakla eşleşti. Geçici projede iki tema ve gezinme denendi.
- Debt: Mobil ekranlar Edge üzerinde sınandı. Fiziksel telefon testi yapılmadı.

### [2026-12-20] Prod ve test ayrımı

- Özgün temalar main üzerinde. Test dalında ayarlar ve genel bakış üzerindeki tekrarlı kutular azaltıldı.
- Windows seçicisi, dal başına profil ve test penceresinden dal değiştirme eklendi.
- Test profili, asistan hesabını veya proje dosyalarını yalıtmaz. Yeni sunucu sürümlerinde profil yolu eşlemesi kontrol edilmeli.

### [2026-12-20] Ortak test sürümü ve kota yenileme

- Change — Ortak test tabanı, proje seçimini kaldırma, panel ve kullanım ekranlarından elle kota okuma eklendi.
- Logic — Proje kaydını silmeden seçimi temizle. Aynı yüzde tekrar ölçülürse son doğrulama zamanını güncelle.
- Debt — Claude kotası yalnız sohbet akışından okunuyor.

### [2026-12-20] Test kontrolleri ve konsolsuz Git sorguları

- Change — Ayarlara anahtarlar, tema uyumlu menüler ve yerleşik LobeHub logoları eklendi. Codex SVG simgesinin beyaz zemini kaldırıldı ve iki temada doğrulandı.
- Logic — Windows arka plan Git komutlarını CREATE_NO_WINDOW ile başlat. Eski dallarda yalnız geçici test kopyasına uygula.
- Debt — base-select desteklemeyen tarayıcılar yerleşik listeyi kullanır. Geçici uyumluluk kuralı bilinen eski Git çağrılarına özgüdür.

### [2026-12-20] Durum metinleri

- Change — Sohbet listesi, genel bakış, yazma alanı ve asistan kurulum durumları ikincil metin rengine geçti.
- Logic — Onay ve çalışmayı metinle birlikte küçük bir halka veya dolu nokta ayırır.
- Debt — İki temada örnek durumlar Edge ile doğrulandı. Telefonun fiziksel ekranında kontrol edilmedi.

### [2026-12-20] Hesap kotaları

- Change — Asistan ve model ailesi başlıkları altında dönemleri karşılaştırmalı göster.
- Logic — Ortak ölçüm zamanı başlıkta, farklı ölçümler ve yenilenme saatleri ilgili dönemde yer alır.
- Debt — Model ailesi için bilinen dönem son ekleri ayrılır. Bilinmeyen etiketler aynen gösterilir.

### [2026-12-20] GitHub güvenlik ve açık kaynak hazırlığı

- Change — Depo ve git geçmişi sır için tarandı (yalnızca maskeleme düzenli ifadeleri çıktı). `REHBER.md` içindeki kişisel kullanıcı yolu genel örnekle değişti. `LICENSE` (MIT), `SECURITY.md`, `.github/dependabot.yml`, `codeql.yml` (depo herkese açılınca çalışır) ve `sir-taramasi.yml` (gitleaks) eklendi, README'ye lisans bölümü girdi.
- Logic — Herkese açmadan önce asgari koruma: bağımlılık ve action güncellemesi, kod taraması, sır taraması, özel açık bildirimi.
- Debt — Dependabot uyarıları ve `main` dal koruması (testler ve gitleaks zorunlu) açıldı. Özel depoda GitHub sır taraması ve CodeQL yok, depo herkese açılınca açılabilir.

### [2026-12-20] Mobil erişim: Tailscale Serve kapalıyken açık hata

- Change: `pencere/mobil.py` içine `serve_baslat` ve `surec_bitir` eklendi. `tailscale serve` çıktısı okunuyor; Serve tailnet'te kapalıysa süreç kapatılıp etkinleştirme linki hata olarak dönüyor, pencere linki **Tailscale sayfasını aç** düğmesiyle gösteriyor. Serve hemen çıkarsa son satırı gösteriliyor. `test_pencere.py` içine sahte serve süreçleriyle test eklendi.
- Logic: Kullanıcının bilgisayarında Serve kapalıydı; `tailscale serve` hata vermeden etkinleştirme linki yazıp beklediği ve çıktı atıldığı için pencere çalışmayan adresi gösteriyordu.
- Debt: Serve açıldıktan sonra gerçek telefonla uçtan uca denenmedi.

### [2026-12-20] Claude kotası Yenile ile güncelleniyor

- Change: Claude adaptörüne `kota_oku` eklendi (hesap kullanım uç noktası, modele mesaj yok). Pencere açıkken `KOTA_ARALIGI` tanımlı asistanlar (Claude: 5 dk) `kota_yoklamasini_baslat` ile kendiliğinden okunur; çalışan asistan atlanır. **Yenile** düğmesi ve `kota_yenile` işlemi main'deki ortak sürümdür (Codex), Claude artık orada `akis` yerine `ok` döner. main ile birleştirmede PR'ın ayrı `kota_yenile` sürümü ve Kullanım açılışındaki otomatik sorgu bırakıldı, yoklama main'in okuma yoluna taşındı ve `test_kota_yoklamasi` eklendi.
- Logic: Claude kotayı yalnızca yanıt akışında (`rate_limit_event`) bildiriyordu; Araçlar dışında kullanılan Claude'un kotası saatlerce eski kalabiliyordu. Aynı iş için iki ayrı API tutulmasın diye main'deki arayüz korundu.
- Debt: Uç nokta belgelenmemiş ve sık sorguda 429 dönebilir; aralık bu yüzden 5 dakika. macOS'ta anahtar zincirindeki oturum okunmaz. Gerçek hesapla Windows'ta denenmedi.

### [2026-12-20] Sohbet penceresine Skills ekranı

- Change: `pano/skill.py` içine skill klasörleri için `konumlar`, `dosya_oku`, `dosya_yaz`, `olustur`, `kopyala` ve `sil` eklendi. `pencere/merkez.py` bunları `skill_konumlari`, `skill_dosya`, `skill_dosya_yaz`, `skill_olustur`, `skill_kopyala`, `skill_sil` ve `skill_kutuphaneye_al` işlemleriyle açıyor. Pencerede sol alta **Skills** ekranı eklendi: asistan sütunlu tablo, ayrıntıda düzenle, kopyala, kütüphaneye al ve sil; kütüphane ve paket bölümü Araçlar'dan buraya taşındı. Testler: devir, pano (yeni `test_skill_dosyalari_olustur_kopyala_duzenle_sil`), bakım, kök (`test_skills_ekrani_asistanlar_arasinda_kopyalar`), `test_akis.js` (yeni Skills ekranı testi) ve `test_ekran.js` Linux'ta geçti. Ekran gerçek sunucu ve Chromium'la sahte ev klasöründe denendi.
- Logic: Skill yönetimi Araçlar'ın içinde, kapalı bir bölümde ve yalnızca kütüphane üzerinden vardı; hangi asistanda hangi skill'in olduğu ve kütüphane dışı skill'ler yönetilemiyordu. Antigravity kullanıcı klasörü olarak `~/.gemini/antigravity/skills`, projede `.agent/skills` kullanılıyor.
- Debt: Silinen skill'i pencereden geri getirme yok (çöp klasöründen elle alınır). Windows'ta ve gerçek asistanlarla denenmedi. Ad değiştirme kopyala ve sil ile yapılıyor.

### [2026-12-20] Asistanların kendi sohbet geçmişi ve Ayarlar → Sohbetler

- Change: Sol menüye **Asistan geçmişi** eklendi. Claude Code, Codex ve Antigravity'nin bu bilgisayardaki sohbetleri başlık ve içerikte aranır, önizlenir ve Araçlar'a alınır. Alınan sohbet aynı asistan oturumuyla sürer. Araçlar sohbetleri Claude'da `--name`, Codex'te `thread/name/set` ile başlığıyla görünür. Antigravity sohbetleri her turdan sonra `~/.gemini/antigravity-cli` ana kaydına kopyalanır. Ayarlar'a sohbet arama, seçme, yeniden adlandırma ve toplu silme bölümü eklendi, Görünüm ayarları alt alta dizildi. Linux’ta 147 kök Python testi (2 atlandı), devir, pano ve bakım paketleri, 25 akış ve 2 Chromium ekran testi geçti. Ekran gerçek sunucuyla Chromium'da denendi: Claude ve Antigravity kayıtları ile Codex 0.179.0 `app-server` geçmişi listelendi, arandı, alındı.
- Logic: Biçimler adaptörlerde kalır, pencere ortak sözleşmeyi kullanır. Codex geçmişi dosyadan değil kendi API'sinden okunur, sürüm değişince bozulmasın diye. Antigravity'de kullanıcının ayarlarına dokunmamak için ayrı ayar klasörü korunur, yalnızca sohbet dosyası eşitlenir. Çakışmada Antigravity'deki daha yeni hal kazanır.
- Debt: Antigravity'nin kopyalanan sohbeti kendi listesine aldığı, kayıttaki `reconcile_summaries` satırına dayanıyor; gerçek `agy` ile Windows'ta denenmedi. Antigravity IDE (`~/.gemini/antigravity`) kapsanmıyor, yalnızca `agy` CLI. Claude masaüstü uygulamasının listesi doğrulanmadı; `claude --resume` ve VS Code eklentisi aynı kayıttan okur. Araçlar'ın iç yardımcı oturumları (öneri, inceleme) asistanların listesinde de görünebilir.
