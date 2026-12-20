# Yerel AI ve ücretli asistan kalite raporu

20 Aralık 2026 · Windows · Kurulu Araçlar sürümü

**Karar** — Kısa kod taslakları için yerel modeli kullanıp sonucunu test etmek uygun. Birden çok turdaki sayısal değişiklikleri modele tek başına hesaplatmak güvenilir bulunmadı.

## Gerçek devir testi

Geçici ve boş bir Git deposunda Codex (gpt-6.3-astra) bir fonksiyonun kurallarını tanımladı. Yerel Qwen2.5-Coder 7B önceki kuralları kullanıcıdan yeniden almadan kodu üretti ve ikinci etiketi ekledi. Codex geri döndüğünde yerel yanıtı okuyup iki etiketi ve sekiz test sonucunu verdi. Ücretli asistanlara gerçek proje dosyası gönderilmedi.

Beş denemede toplam on asistan değişikliği yapıldı. Her değişiklikte önceki kart devredildi, yeni kart aynı görev etiketini taşıdı. Dört denemede turlar arasında uygulamanın sohbet servisi yeniden oluşturuldu. Son sürümde çalışma ağacında değişiklik yoktu.

| Son kurulumda aşama | Süre | Giriş tokenı | Çıkış tokenı |
|---|---:|---:|---:|
| Codex ile kuralları tanımlama | 6,56 sn | 15.819 | 37 |
| Yerel modelle kod üretme | 1,21 sn | 396 | 44 |
| Codex ile sonuç kontrolü | 5,00 sn | 17.717 | 47 |
| Toplam | 12,77 sn | 33.932 | 128 |

Beş denemenin tamamında Codex 156.197 giriş ve 430 çıkış tokenı bildirdi. Önbellek dahil olabileceğinden bunlar faturalanacak miktarı göstermez. USD bilgisi gelmedi. Yerel API için ücret yok, elektrik ve donanım maliyeti hesaplanmadı. Ollama, RTX 5070 Laptop GPU üzerinde %100 GPU yerleşimi ve 8.192 token bağlam bildirdi.

## Çıktı doğruluğu

- Son kod Python ayrıştırıcısında tek fonksiyon olarak doğrulandı. İşlevi üç katından dört çıkarıp sonucu 0 ile 17 arasında sınırlamak. Aynı fonksiyonun incelenmiş gövdesi −1.000 ile 1.000 arasındaki 2.001 tam sayıda bağımsız parçalı referansla karşılaştırıldı. Tümü doğruydu.
- Codex sekiz örneği doğru değerlendirdi. İki etiket de korundu. İlk iki denemede model fazladan açıklama yazdı. Rol ayrımı denemesinde satır sonları bozuldu. Son sürüm konuşmacı adlarını kullanıyor, yalnız kod istendiğinde tek bir Markdown kod bloğunu ayıklıyor.
- Yerel JSON testinde A=15, B=12, C=15, D=9 için toplam 51 ve en yüksek A ile C doğruydu. Sonraki turda B=20 yapıldığında beklenen toplam 59 ve tek kazanan B idi. Model 58 ve A, B, C verdi. Son sürümde her iki yanıt geçerli JSON olmasına rağmen ikinci yanıtın içeriği yanlıştı.
- Uzun yanıtı durdurma testi geçti. Çalışan görev kalmadı. Edge’de yerel modeli listeleme, öneriden seçme, yanıt alma ve kullanım kaydı doğrulandı. Git deposu olmayan klasörlerdeki ortak not hatası giderildi.

## Kapsam ve öneri

Windows testlerinde 278 Python testi geçti, biri atlandı. 26 JavaScript ve Edge testi geçti. Son adaptör değişikliklerinden sonra ilgili 25 test yeniden geçti. Gerçek ücretli test Codex ile sınırlıydı. Claude maliyet farkı yapay olaylarla denendi. WSL, gerçek telefon ve büyük projelerde uzun bağlam ölçülmedi.

Bu küçük deney genel bir model sıralaması değildir. Sayısal sonuçları programla doğrula. Hassas yerel sohbetleri ücretli asistana geçirirken geçmişin paylaşılabileceğini dikkate al. Öneri tek başına mesaj göndermez.

