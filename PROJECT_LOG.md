# Araçlar · Proje günlüğü

## Project Map

| Alan | Kaynak ve görev |
|---|---|
| Başlatma | `araclar.py` menü ve doktor, `ortak_menu.py` ortak ekranlar, `kur.py` kurulum |
| Git ve projeler | `pano/cekirdek.py`, `komutlar.py`, `arayuz.py`, `ekranlar.py`, `gitislem.py`, `gitekran.py` |
| Skills | `pano/skill.py` kütüphane ve kurulum, `pano/skill_ekrani.py` seçimler |
| Bakım | `bakim/merkez.py`, `bakim/eklentiler/` ve `bakim/arayuz.py` |
| Proje belgeleri ve devir | `devir/devir.py` kurucu ve kartlar, `devir/yonerge.md` ortak kural, `devir/SKILL.md` çalışma akışı |
| Asistanlar | `baglanti.py`, `asistanlar/temel.py`, `gecis.py`, `acp.py`, `claude.py`, `codex.py`, `antigravity.py` |
| Sohbet | `pencere/merkez.py`, `sunucu.py`, `isler.py`, `gerial.py`, `kayit.py`, `tarayici.py`, `web/` |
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
