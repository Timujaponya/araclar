# Claude’un 100 fikri · Kaynak dizini

Kaynak belge “Araçlar için 100 geliştirme fikri”, 19 Aralık 2026. PDF’nin ilk dokuz sayfasındaki fikirlerin kısa dizini aşağıda. Son iki sayfa 1.0 planını değerlendiriyor. C numaraları PDF’ye, sağdaki numaralar [yerel yol haritasına](YOL_HARITASI.md) ait. Eşleştirmeler konu yakınlığını gösterir. Boş hücreler için eşleştirme yapılmadı.

Bu dosya kaynak dizinidir. Güncel durum ve zorluk sıralaması yalnızca [ortak yol haritasında](YOL_HARITASI.md) tutulur.

## PDF’deki ilk on öneri

Belgedeki sırayla C18, C14, C8, C43, C41, C62, C66, C56, C31 ve C93. C8 yerel 5 ile karşılandı. C93 için `araclar doktor` eklendi. C18 için öncelikle gizli ve izlenmeyen dosyaların kapsamı, yedeğin saklama süresi ve geri dönüş testi belirlenmeli. C14 için otomatik commit oluşturmadan kart ile mevcut commit arasında bağ kurmak mümkün.

## 1.0 risklerinin bugünkü karşılığı

- Yerel sunucu geri döngü adresini, anahtarı ve Host/Origin kontrollerini kullanıyor. Tarayıcı yedeği de var.
- Aynı kayıt klasöründe ikinci sunucu engelleniyor. Windows ile WSL’nin aynı SQLite dosyasına eşzamanlı erişimi ayrıca sınanmalı.
- Pencere çöktüğünde asistanın alt süreçlerinin sonlandığını, proje dışına yazma ve push izinlerinin sınırlarını ayrı testlerle doğrulamak gerekiyor.
- PDF’deki eski dal ve sürüm değerlendirmeleri bu çalışma kopyasının güncel durumu olarak kabul edilmedi.

## Sohbet ve yazma

| PDF | Fikir | Yerel plan |
|---|---|---|
| C1 | Tüm projelerde tam metin arama | 37 · sohbet içi arama daha dar |
| C2 | Kayıtlı istemler |  |
| C3 | @dosya ile bağlam |  |
| C4 | Sohbeti dallandırma | 39 |
| C5 | Otomatik başlık ve etiket |  |
| C6 | Markdown dışa aktarma |  |
| C7 | Kod bloğu eylemleri |  |
| C8 | Taslak koruma | 5 · uygulandı |
| C9 | Kısa yanıt düğmesi |  |
| C10 | Mesaj düzenleme ve yeniden gönderme |  |

## Devir

| PDF | Fikir | Yerel plan |
|---|---|---|
| C11 | Devir paketini düzenleme | 17 · yol çıkarma ve not ekleme var, serbest metin düzenleme yok |
| C12 | Gün sonu özeti |  |
| C13 | Kart zaman çizelgesi | 19 · sohbet içindeki asistan değişimleri var, commit zinciri yok |
| C14 | Kart ile commit bağlantısı |  |
| C15 | Devir kalitesini ölçme |  |
| C16 | Unutulan işi hatırlatma |  |
| C17 | Alt görevler ve bağımlılık |  |
| C18 | Kesintide proje yedeği | 7 · farklı kapsam, proje dosyaları ayrıca yedeklenmeli |
| C19 | Kapanan karttan öğrenim |  |
| C20 | Oturumu yeniden oynatma |  |

## Asistanlar arası iş birliği

| PDF | Fikir | Yerel plan |
|---|---|---|
| C21 | Asistan önerisi |  |
| C22 | İşi bölme |  |
| C23 | Üç asistana aynı soruyu sorma |  |
| C24 | Asistandan bağımsız roller |  |
| C25 | Talimatları eşitleme | 52 · yalnızca Skill karşılaştırması |
| C26 | Hakem asistan |  |
| C27 | Asistan karnesi |  |
| C28 | Ortak proje notları |  |
| C29 | Kilit rozetleri |  |
| C30 | İş maliyeti tahmini |  |

## Git ve projeler

| PDF | Fikir | Yerel plan |
|---|---|---|
| C31 | Commit mesajı önerisi |  |
| C32 | PR taslağı |  |
| C33 | Issue’dan kart açma |  |
| C34 | Karttan dal adı üretme |  |
| C35 | Commit öncesi kontroller |  |
| C36 | Çakışma çözüm yardımı |  |
| C37 | Erken çakışma uyarısı |  |
| C38 | Bugünkü değişiklikler |  |
| C39 | Sürüm notları |  |
| C40 | Çok depolu kart |  |

## Güvenlik

| PDF | Fikir | Yerel plan |
|---|---|---|
| C41 | Sır tarayıcı |  |
| C42 | Yapıştırılan sırları maskeleme |  |
| C43 | Denetim günlüğü | 12 · komut özeti var, tam denetim günlüğü yok |
| C44 | Konuşmaları şifreleme |  |
| C45 | Komutun etkisini açıklama |  |
| C46 | Komut rozetleri |  |
| C47 | Otomatik mod için kum havuzu |  |
| C48 | Talimat sızması uyarısı |  |
| C49 | .araclarignore |  |
| C50 | Saklama süresi |  |

## Kota ve bildirimler

| PDF | Fikir | Yerel plan |
|---|---|---|
| C51 | Kullanım geçmişi grafiği |  |
| C52 | Kota yenilenme bildirimi |  |
| C53 | Tur bilgisi |  |
| C54 | Kişisel kota kuralları | 25 · eşik uyarısı |
| C55 | Hata istatistiği |  |
| C56 | Masaüstü bildirimi |  |
| C57 | Sistem tepsisi |  |
| C58 | Telefona içeriksiz onay bildirimi |  |
| C59 | Haftalık rapor |  |
| C60 | Hata raporu paketi | 70 · günlük maskeleme |

## Proje bağlamı

| PDF | Fikir | Yerel plan |
|---|---|---|
| C61 | Proje kimliği |  |
| C62 | Test komutu algılama | 13 · çalıştırılan testin sürümü izleniyor, proje dosyalarından komut bulma ayrı |
| C63 | Bağlam bütçesi |  |
| C64 | Sabitlenen dosyalar |  |
| C65 | Karar kaydı |  |
| C66 | Hata çıktısını ekleme |  |
| C67 | Proje bağlantıları |  |
| C68 | Proje sözlüğü |  |
| C69 | Benzer eski işler |  |
| C70 | Bağımlılık güncelleme kartı |  |

## Test ve kalite

| PDF | Fikir | Yerel plan |
|---|---|---|
| C71 | Tur sonrası arka plan testi |  |
| C72 | Değişen satırlarda test kapsamı |  |
| C73 | Biçim düzeltme önerisi |  |
| C74 | Test silme uyarısı |  |
| C75 | Görsel fark |  |
| C76 | Test süresi takibi |  |
| C77 | Sahte asistanla uçtan uca test | 20 · üç adaptör çevrimdışı sınandı, tüm pencere testi ayrı |
| C78 | Testin hatayı yakaladığını sınama |  |
| C79 | İnceleme ölçütleri |  |
| C80 | Satır sahipliği |  |

## Arayüz

| PDF | Fikir | Yerel plan |
|---|---|---|
| C81 | Komut paleti | 82 |
| C82 | Yan yana sohbetler |  |
| C83 | Odak görünümü |  |
| C84 | Yazı boyu ve yoğunluk |  |
| C85 | Ekran okuyucu uyumu | 83–84 |
| C86 | Fark seçenekleri | 66 |
| C87 | Sohbet haritası |  |
| C88 | İngilizce arayüz |  |
| C89 | Pano görünümü |  |
| C90 | Durum çubuğu |  |

## Kurulum ve genişletme

| PDF | Fikir | Yerel plan |
|---|---|---|
| C91 | İlk çalıştırma sihirbazı | 81 |
| C92 | Yedekleme ve geri yükleme | 7–9 · sohbet yedeği, kurtarma ve deneme var, tam kurulum taşıma yok |
| C93 | araclar doktor |  |
| C94 | Veritabanı sürümleri | 7 · geçiş yedeği var, sürüm zinciri ayrı |
| C95 | Güvenli açılış |  |
| C96 | Yerel panel eklentileri |  |
| C97 | Adaptör iskeleti |  |
| C98 | Hazır ACP adaptörleri |  |
| C99 | Komut satırından iş başlatma |  |
| C100 | VS Code köprüsü |  |
