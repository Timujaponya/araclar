# Kullanım rehberi

Günlük işler için adım adım anlatım. Bütün komutlar ve ayrıntılar için [README.md](README.md) dosyasına bak.

Kısaca: **pano** hangi projede, hangi worktree'de ne olduğunu gösterir ama hiçbir şeyi değiştirmez. Commit, birleştirme, push gibi işler **lazygit**'te yapılır; pano onu doğru klasörde açar. **devir** asistanlar (Claude, Codex) arasında kimin ne yaptığını tutar.

Bu rehberi her zaman açabilirsin: terminalde `pano rehber`, panoda `?` (ya da `F1`; `Esc` kapatır).

Komutlar PowerShell'de, Git Bash'te ve WSL'de aynıdır. Kurulumdan sonra ilk kez yeni bir terminal aç.

---

## 1. İlk kez: projeyi panoya ekle

```powershell
pano ekle "C:\Users\Timucin\Documents\Godot Projects\project"
```

- İstediğin klasörü ver; worktree verirsen ana depo eklenir.
- Proje içindeysen yol vermene gerek yok: `cd` ile gir, `pano ekle` yaz.
- Liste Windows'ta ve WSL'de ortaktır. Birinde eklediğin proje diğerinde de görünür.
- `pano liste` kayıtlı projeleri gösterir. `pano cikar project` projeyi listeden çıkarır, dosyalara dokunmaz.

## 2. Güne başlarken: panoyu aç

```powershell
pano
```

Üst tabloda her proje bir satırdır:

| Sütun | Anlamı |
|---|---|
| Dal | ana klasörde açık olan dal |
| Değişen | commit edilmemiş dosya sayısı (sarı: var, yeşil: temiz) |
| Upstream | uzak dala göre ↑ gönderilmemiş, ↓ çekilmemiş commit (`-`: uzak dal yok) |
| Worktree | çalışma klasörü sayısı (Claude'un açtıkları dahil) |
| Devir | etkin/toplam asistan kartı; kırmızı `ÇAKIŞMA` iki asistanın aynı dosyalara dokunduğu demek |
| Okunmamış | asistan başına bekleyen devir mesajı |

↑/↓ ile proje seç. Alttaki sekmeler seçili projeyi gösterir:

- **1 Worktree'ler**: her çalışma klasörünün dalı ve kaç değişikliği olduğu. Ana klasörde mi, Claude'un worktree'sinde mi iş bekliyor, buradan görürsün.
- **2 Dallar**: her dal ana dala göre ↑ kaç commit önde, ↓ kaç commit geride ve **birleşmiş** mi. "Birleşmiş: evet" ise dal ana dala tamamen girmiştir, silinebilir.
- **3 Değişenler**: seçili worktree'deki dosyalar. Bir dosyaya gelince sağda farkı görünür.
- **4 Devir**: asistan kartları (görev, dal, sıradaki adım, açık karar) ve okunmamış mesaj sayısı.

Gezinme: `Tab` proje tablosu ile alt sekmedeki tablo arasında geçer, `1`–`4` sekme değiştirir, `r` yeniler, `?` bu rehberi açar, `q` çıkar.

En alttaki satır `g`'ye basınca lazygit'in hangi projede ve hangi worktree'de açılacağını gösterir.

## 3. Bir worktree'de çalışmak: lazygit'e geç

1. Projeyi seç, `Tab` ile Worktree'ler tablosuna geç, ↑/↓ ile worktree'yi seç.
2. `Enter` ya da `g` bas: lazygit o klasörde açılır.
3. İşin bitince lazygit'ten `q` ile çık; pano kendiliğinden yenilenir.

Proje satırında `Enter` lazygit'i ana klasörde açar.

## 4. lazygit'te sık işler

lazygit'te paneller solda numaralıdır: `1` durum, `2` dosyalar (ve `]` ile worktree'ler), `3` dallar, `4` commit'ler, `5` stash. `?` bulunduğun panelin bütün tuşlarını gösterir, `Esc` geri döner.

| Ne yapmak istiyorsun | lazygit'te |
|---|---|
| Dosyayı commit'e ekle / çıkar | `2` → dosya → `boşluk` (hepsi için `a`) |
| Commit at | `2` → `c` → mesajı yaz → `Enter` |
| Değişiklikleri kenara koy (stash) | `2` → `s` · geri almak: `5` → `g` |
| Dal değiştir | `3` → dal → `boşluk` |
| Yeni dal | `3` → `n` |
| Seçili dalı şu anki dala birleştir | `3` → dal → `M` |
| Gönder / çek | `P` / `p` |
| Birleşmiş dalı sil | `3` → dal → `d` |
| Worktree'leri gör, aç, sil | `2` → `]` ile Worktrees sekmesi → `boşluk` ile o worktree'ye geç, `d` sil |
| Geri al | `z` (yinele: `Z`) |

Pano'nun eklediği iki tuş (yalnızca lazygit pano'dan açılınca çalışır):

- `X`: her yerde. Worktree'lerin durumu, devir kartları, okunmamış mesajlar.
- `Y`: dallar panelinde, seçili dalın ana dala göre önde/geride olduğunu ve birleşip birleşmediğini gösterir; worktree sekmesinde worktree özetini gösterir.

## 5. Claude'un dalını ana dala almak (örnek akış)

1. `pano` → projeyi seç → `2` Dallar: Claude'un dalı ↑ kaç commit önde, bak.
2. `4` Devir: kartında "son test" ve "açık karar" ne diyor, bak. Açık karar varsa önce onu çöz.
3. Proje satırında `Enter`: lazygit ana klasörde açılır. Ana dalda olduğunu `1` panelinde kontrol et.
4. Ana klasörde commit edilmemiş değişiklik varsa önce commit'le ya da `s` ile stash'le.
5. `3` → Claude'un dalı → `M` → birleştirme yöntemini seç.
6. Çakışma çıkarsa 6. bölüme geç. Çıkmazsa `q` ile pano'ya dön; dal artık "birleşmiş: evet" görünür.
7. İstersen worktree'yi ve dalı kaldır: lazygit'te `2` → `]` → worktree → `d`, sonra `3` → dal → `d`.

## 6. Çakışma çözmek

Pano'da çakışan worktree "N çakışma" notuyla görünür; dosyalar Değişenler sekmesinde `UU` koduyla kırmızıdır.

1. O worktree'de lazygit'i aç (`Enter`).
2. `2` → çakışan dosya → `Enter`.
3. `←` `→` çakışmalar arasında gezer, `↑` `↓` hangi tarafın kalacağını seçer, `boşluk` seçili tarafı alır, `b` ikisini birden alır. Elle düzenlemek için `e`.
4. Bütün çakışmalar bitince lazygit birleştirmeyi tamamlamayı sorar; onayla.

## 7. Asistanlarla çalışırken: devir

Asistanlar oturum başında ve iş bittiğinde kendi kartlarını günceller; sen çoğunlukla yalnızca okursun.

```powershell
devir durum                  # bütün kartlar ve çakışma uyarıları
devir durum --ajan codex --isaretleme   # Codex'e bırakılmış mesajlar (okundu saymadan)
devir mesaj --ajan ben --kime claude "master'a birleştirdim, yeni worktree aç"
```

- Pano'daki **Okunmamış** sayısı, o asistanın bir sonraki oturumunda göreceği mesajlardır. Pano bakarken mesajları okundu saymaz.
- **ÇAKIŞMA** görürsen iki asistan aynı dosya alanını üstlenmiş demektir; birini durdur ya da alanları ayır.
- Yeni bir projede devir'i kurmak için: `cd <proje>` ve `devir kur`, sonra çıkan dosyaları commit'le.

## 8. Sorun olursa

| Belirti | Çözüm |
|---|---|
| `pano` ya da `devir` bulunamadı | Yeni bir terminal aç. Hâlâ yoksa: `python kur.py durum` (araclar klasöründe) |
| "lazygit bulunamadı" | README'deki lazygit bölümüne bak |
| WSL'de proje "bu ortamdan erişilemez" | Proje bir Linux yolunda (`/home/...`); Windows'tan açılamaz, yalnızca WSL'de görünür |
| Worktree'de "klasör yok (budanabilir)" | Klasör silinmiş; lazygit'te `2` → `]` → worktree'yi seç → `d` |
| Liste bozuldu | `pano ayar` dosyanın yerini söyler; JSON'u düzelt ya da sil ve projeleri yeniden ekle |
| Araçları güncellemek | araclar klasöründe `git pull` (varsa), sonra `python kur.py yukle` (WSL'de `python3`) |
