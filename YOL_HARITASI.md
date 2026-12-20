# Araçlar · Ortak yol haritası

**167 / 172 tamamlandı.** Açık iş yok, 5 iş kullanıcının kararıyla bağlanmayacak. İlk iki listedeki 200 öneri, aynı çıktıyı veya aynı iş akışını paylaşanlar birleştirilerek düzenlendi.

Y numaraları ilk yerel listeyi, C numaraları [Claude’un PDF dizinini](CLAUDE_FIKIRLERI.md) gösterir. İşleri bu sabit numaralarla takip et. Tamamlanınca satırı kaynak numaralarıyla birlikte en alta taşı ve sayıları güncelle. Bir işin yalnızca bir bölümü hazırsa kalan kısmı açık bırak.

Bir iş, kullanıcı ona pencereden, Pano'dan, Bakım'dan ya da komut satırından ulaşabildiğinde tamamlanmış sayılır. 2026-12-20'de yardımcı kodu olup ürüne bağlanmamış 82 iş kullanıcıya soruldu: 77'si bağlandı, 5'i bağlanmayacak.

## Uygulama sırası

| Zorluk | Açık iş | Kapsam |
|---|---:|---|
| Düşük | 0 | Tek ekran, küçük komut veya sınırlı bir test |
| Orta | 0 | Birden fazla işlem, ayar veya bileşen |
| Yüksek | 0 | Asistanlar arası uyum, kalıcı kayıt veya geri alma riski |
| Çok yüksek | 0 | Mimari, işletim sistemi veya çoklu süreç değişikliği |

Zorluk tahmini mevcut koda göre yapıldı. Her grupta bağımsız işler önce gelir. Önkoşul varsa onu önce tamamla.

## Açık işler

Açık iş kalmadı. Yeni iş eklenince zorluğuna göre burada gruplanır.

## Bağlanmayacaklar

Kullanıcının 2026-12-20 kararı. Yardımcı kodları ve testleri depoda duruyor, ürün bunları çağırmıyor. Karar değişirse buradan sürdürülür.

- **C27 · C55** Asistan karnesinde biten işleri, kesintileri ve hata türlerini göster.
- **C33** Issue’dan kart açma
- **C80** Satır sahipliği
- **C47** Otomatik mod için kum havuzu
- **C58** Telefona içeriksiz onay bildirimi

## Tamamlananlar

### Önceki 20 iş

- [x] **Y5 · C8** Gönderilmemiş mesajı sohbet ve proje bazında sakla.
- [x] **Y1** Aynı kayıt klasöründe ikinci sunucunun canlı yanıtı yarım saymasını önle.
- [x] **Y2** Çift tıklamada ilk pencere hazır olunca otomatik bağlan.
- [x] **Y3** Bağlantı kopunca son alınan parçadan itibaren yanıtı tamamla.
- [x] **Y4** Ağ hatasında aynı isteğin iki kez gönderilmesini engelle.
- [x] **Y6** Disk dolduğunda kaydedilemeyen yanıtı kopyalama seçeneği ver.
- [x] **Y7** Veritabanı biçimi değişmeden önce doğrulanmış yedek al.
- [x] **Y8** Bozuk kaydı değiştirmeden sağlam sohbetleri dışarı aktar.
- [x] **Y9** Yedeği geçici klasörde açarak geri yüklemeyi önce doğrula.
- [x] **Y10** Toplu silmeden önce etkilenen proje ve sohbet sayılarını göster.
- [x] **Y11** Kota kesintisinde son isteğin altına uygun asistanları getir.
- [x] **Y12** Devralmadan önce son başarılı komutla yarım kalan komutu ayır.
- [x] **Y13** Devir özetine son testin çalıştığı sürümü ekle.
- [x] **Y14** Özet yazıldıktan sonra değişen dosyaları işaretle.
- [x] **Y15** Başka çalışma kopyasında kalan işe doğrudan geçiş ver.
- [x] **Y16** Devralma sırasında iki asistanın aynı kartı almasını engelleyen yarış testi ekle.
- [x] **Y17** Devir metninden seçili dosya yollarını çıkarabilmeyi sağla.
- [x] **Y18** Yeni asistanın göremediği ekleri göndermeden önce bildir.
- [x] **Y19** Sohbet içinde önceki devirlerin zaman çizelgesini göster.
- [x] **Y20** Kota kesintisinden devralmaya kadar üç asistanla çevrimdışı senaryo testi ekle.
### Düşük zorlukta tamamlanan 21 iş

- [x] **Y21 · Y22 · Y24** Kota menüsünde son ölçümü, yerel yenilenme saatini ve kalan süreyi göster. Veri alınamazsa oturumdaki son bilgiyi tarihiyle koru.
- [x] **Y26 · Y28** Model listesini yeniden yükle ve modelleri kısa adla ara.
- [x] **Y41 · Y42** Proje menüsünde son sohbeti ve aynı adlı klasörleri ayıran yol parçasını göster.
- [x] **C9** Uzun yanıtın altından aynı asistandan üç satırlık özet iste.
- [x] **C83** Odak görünümünde yan listeyi gizle ve tek tıkla geri getir.
- [x] **Y35** Yanıtı okurken yukarı kaydırınca otomatik kaydırmayı durdur.
- [x] **Y61** Onay kartında proje dışındaki yolları belirginleştir.
- [x] **Y81** İlk açılışta örnek isteklerle kısa bir başlangıç sun.
- [x] **Y85** Hareket azaltma tercihini uygula.
- [x] **Y88** Dar pencerede proje listesini tek hareketle aç.
- [x] **Y90** Türkçe aramada I, ı, İ ve i eşleşmelerini ortaklaştır.
- [x] **Y38** Seçili yanıt bölümünü yeni isteğe alıntıla.
- [x] **Y45** Pano özetinden bekleyen devir kartına geç.
- [x] **C6** Sohbeti kod blokları ve görünen farklarla Markdown dosyasına aktar.
- [x] **C93** `araclar doktor` ile Python, Git, asistan sürümleri, PATH ve Windows’ta WSL erişimini denetle.
- [x] **Y63** Komutun çalışacağı klasörü onay düğmesinin yanında göster.
- [x] **Y86** Yüksek karşıtlıkta onay ve ret düğmelerini sınayacak test ekle.
- [x] **Y87** Yüzde 200 yakınlaştırmada mesaj kutusunu görünür tut.
- [x] **Y91** Soğuk açılış süresini örnek projelerle ölç.
- [x] **C79** İkinci görüş isterken inceleme ölçütlerini seçtir.
- [x] **C90** Durum çubuğunda etkin dalı, değişen dosya sayısını, son testi ve kotayı göster.

### Orta zorlukta tamamlanan işler (65 iş)

- [x] **Y82 · C81** Ctrl+K ile eylem, sohbet ve proje araması aç.
- [x] **Y25 · C54** Her asistan için düşük kota eşiği ve eşik sonrası davranış seçtir.
- [x] **Y40 · C66** Son test veya derleme hatasını çevresindeki satırlarla göster ve tek tıkla mesaja ekle.
- [x] **Y46 · C76** Proje başına son başarılı ve başarısız testlerle çalışma sürelerini göster.
- [x] **C45 · C46** Komutun neyi okuyup değiştireceğini onay öncesi kısa açıklama ve rozetle göster.
- [x] **C11** Dosya yolu çıkarmanın ötesinde, devir paketindeki metin bölümlerini gönderimden önce düzenle.
- [x] **Y23** Ortak kotayı kullanan modelleri aynı başlıkta grupla.
- [x] **Y27** Kaldırılan model yerine geçiş yapmadan kullanıcıya seçim sun.
- [x] **Y30** Bağlantı hatasında kurulum, oturum ve kota sorunlarını ayır.
- [x] **Y36** Uzun yanıtta son okunmayan satıra dön.
- [x] **Y37** Sohbet içinde eşleşmeler arasında klavyeyle gezin.
- [x] **Y62** Birden fazla silme işlemini klasöre göre grupla.
- [x] **Y65** Asistan değişiminde devredilmeyen izinleri özetle.
- [x] **Y69** İkili dosyalarda fark yerine boyut ve tür göster.
- [x] **Y89** Terminalde 60 sütunda ana işlemlerin taşmadığını otomatik denetle.
- [x] **Y93** Uzun yanıt akarken bellek kullanımına üst sınır testi ekle.
- [x] **Y94** Asistan bağlantı denetimlerini birbirini beklemeden yürüt.
- [x] **C1** Tüm projelerde tam metin arama
- [x] **C2** Kayıtlı istemler
- [x] **C5** Otomatik başlık ve etiket
- [x] **C42** Yapıştırılan sırları maskeleme
- [x] **C50** Saklama süresi
- [x] **C56** Masaüstü bildirimi
- [x] **C95** Güvenli açılış
- [x] **C97** Adaptör iskeleti
- [x] **C53** Yanıtın altında süreyi ve tur bilgilerini göster.
- [x] **C63** Geçişte aktarılacak bağlam boyutunu ve kırpılan bölümü göster.
- [x] **C84** Yazı boyu, satır aralığı ve yüksek karşıtlık tercihlerini ekle.
- [x] **C87** Uzun sohbetlerde onay, hata ve farklara atlama bağlantıları sun.
- [x] **Y55 · Y58** Skill kurulumunda proje ve kullanıcı hedeflerini, çakışan dosyalarla birlikte göster.
- [x] **C61 · C62** Projenin dilini, giriş noktalarını, test ve derleme komutlarını proje dosyalarından çıkar.
- [x] **C12 · C59** Proje ve asistan bazında günlük devir özeti ve haftalık çalışma raporu hazırla.
- [x] **C13** Sohbet geçişlerine ek olarak kartın tur ve commit geçmişini göster.
- [x] **C91** Örnek isteklere ek olarak kurulu asistanları ve bağlantılarını ilk açılışta doğrula.
- [x] **C14** Commit ile devir kartı arasında karşılıklı bağlantı kur.
- [x] **Y44** Projeyi silmeden listeden arşivle.
- [x] **Y47** Dal değiştirmeden önce çalışan sohbetleri bildir.
- [x] **Y50** Pano taramasında yavaş klasörleri atlama seçeneği ver.
- [x] **Y52** Aynı adlı farklı talimatları yan yana karşılaştır.
- [x] **Y54** Yapıştırılan talimattan düzenlenebilir Skill taslağı oluştur.
- [x] **Y56** Hazır kurulum paketini kopyalayıp özelleştirmeyi sağla.
- [x] **Y57** Paket değiştiğinde etkilenen projeleri listele.
- [x] **Y74** Temizlik adaylarını yeniden oluşturma maliyetine göre sırala.
- [x] **Y80** Başarısız temizlik adımlarını ayrı yeniden dene.
- [x] **C15** Devir kalitesini ölçme
- [x] **C19** Kapanan karttan öğrenim
- [x] **C21** Asistan önerisi
- [x] **C24** Asistandan bağımsız roller
- [x] **C28** Ortak proje notları
- [x] **C29** Kilit rozetleri
- [x] **C31** Commit mesajı önerisi
- [x] **C32** PR taslağı
- [x] **C35** Commit öncesi kontroller
- [x] **C39** Sürüm notları
- [x] **C64** Sabitlenen dosyalar
- [x] **C65** Karar kaydı
- [x] **C73** Biçim düzeltme önerisi
- [x] **C74** Test silme uyarısı
- [x] **C89** Pano görünümü
- [x] **C67 · C68** Proje bağlantıları ve ortak terimler için düzenlenebilir başvuru alanı oluştur.
- [x] **Y76** Hariç tutulan klasörün nedenini göster.
- [x] **Y79** Tahmini ve gerçekten açılan alanı karşılaştır.
- [x] **C16** İki günden uzun süredir açık kalan kartlar için kapatma, devretme ve erteleme seçenekleri sun.
- [x] **C34** Karttan dal adı üretme
- [x] **C38** Bugünkü değişiklikler

### Yüksek zorlukta tamamlanan işler (47 iş)

- [x] **Y39 · C4** Geçmişteki mesajdan bağımsız bir sohbet dalı aç.
- [x] **Y83 · Y84 · C85** İletişim kutusu kapanınca odağı geri ver. Akan yanıtı paragraf olarak seslendir ve NVDA ile sına.
- [x] **Y96 · C94** Kayıt şeması sürümlerini izle. Güncellemeden önce uyumu kontrol et ve yedekli geçiş uygula.
- [x] **C77** Sahte asistanla tüm pencereyi açılıştan devre kadar uçtan uca sına.
- [x] **Y29** Model seçerken desteklenen ek türlerini göster.
- [x] **Y67** Geri almadan önce sonradan düzenlenen satırları işaretle.
- [x] **Y68** Geri alınacak dosyaları tek tek seçtir.
- [x] **Y92** On bin mesajlık sohbette yalnızca görünür bölümü çiz.
- [x] **Y95** Windows ve WSL arasında taşınan kayıtları örnek verilerle sına.
- [x] **C3** @dosya ile bağlam
- [x] **C7** Kod bloğu eylemleri
- [x] **C10** Mesaj düzenleme ve yeniden gönderme
- [x] **C49** .araclarignore
- [x] **C99** Komut satırından iş başlatma
- [x] **Y66 · C86** Yan yana ve iç içe fark görünümüne kelime vurgusu ve boşlukları gizleme seçeneği ekle.
- [x] **Y70 · C60** Hata raporunu sürümler ve günlüklerle paketle, dışa aktarmadan erişim anahtarlarını maskele.
- [x] **Y31 · Y33** Sürüklenen dosyaları boyutları ve gönderim sınırlarıyla göster.
- [x] **Y71 · Y72 · Y73** Temizlenebilir alanı sohbetten tara, sonuçları geldikçe göster ve silmeden durdur.
- [x] **Y48 · Y49** Çalışma kopyalarını ana projede grupla ve kullanılmayanlarda kayıtsız değişiklikleri işaretle.
- [x] **Y51 · Y53** Kurulu Skill’leri asistan ve kategoriyle süzülebilen ortak tabloda göster.
- [x] **C51 · C52** Kota geçmişini çiz ve hak yenilendiğinde isteğe bağlı bildirim gönder.
- [x] **C43** Onay, ret, komut ve dosya işlemlerini geçmişten denetlenebilir kıl.
- [x] **Y32** Panodan yapıştırılan görseli göndermeden önce kırp.
- [x] **Y43** Taşınan proje klasörünü geçmişi koruyarak yeniden bağla.
- [x] **Y59** Kısmi kurulum hatasında yalnızca başarısız hedefleri yeniden dene.
- [x] **Y60** Skill güncellemesini önceki sürüme döndür.
- [x] **Y64** Verilmiş geçici izinleri tek yerden iptal et.
- [x] **Y75** Çalışan projelerin kullandığı klasörleri temizlikten koru.
- [x] **Y77** Silme öncesinde değişen adayları yeniden doğrula.
- [x] **Y78** Uygun dosyaları geri dönüşüm kutusuna taşı.
- [x] **C17** Alt görevler ve bağımlılık
- [x] **C23** Üç asistana aynı soruyu sorma
- [x] **C25** Talimatları eşitleme
- [x] **C26** Hakem asistan
- [x] **C30** İş maliyeti tahmini
- [x] **C36** Çakışma çözüm yardımı
- [x] **C37** Erken çakışma uyarısı
- [x] **C41** Sır tarayıcı
- [x] **C48** Talimat sızması uyarısı
- [x] **C57** Sistem tepsisi
- [x] **C69** Benzer eski işler
- [x] **C70** Bağımlılık güncelleme kartı
- [x] **C71** Tur sonrası arka plan testi
- [x] **C72** Değişen satırlarda test kapsamı
- [x] **C75** Görsel fark
- [x] **C88** İngilizce arayüz
- [x] **C98** Hazır ACP adaptörleri: Gemini CLI ve OpenCode. Deneysel, gerçek sürümleriyle henüz denenmedi ve kurulu değilse görünmez.

### Çok yüksek zorlukta tamamlanan işler (14 iş)

- [x] **Y98 · Y100** Mevcut JSON iletileriyle Tauri denemesi yap. Açılış süresini, belleği ve paket boyutunu karşılaştır.
- [x] **C18** Kota veya hata kesintisinde çalışma dosyalarını ayrı bir Git referansında koru.
- [x] **Y34** Sesli dikteyi düzenlenebilir taslak olarak aç.
- [x] **Y97** Başarısız güncellemede önceki çalışan sürümü geri getir.
- [x] **Y99** Rust geçişini ölçümde en yavaş çıkan tek işlemle dene.
- [x] **C82** Yan yana sohbetler
- [x] **C92** Ayarları, kartları ve sohbetleri tek yedekten başka bilgisayara taşı.
- [x] **C20** Oturumu yeniden oynatma
- [x] **C22** İşi bölme
- [x] **C40** Çok depolu kart
- [x] **C44** Konuşmaları şifreleme
- [x] **C78** Testin hatayı yakaladığını sınama
- [x] **C96** Yerel panel eklentileri
- [x] **C100** VS Code köprüsü
