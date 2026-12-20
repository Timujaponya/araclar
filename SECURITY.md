# Güvenlik politikası

## Açık bildirme

Güvenlik açığı bulursan herkese açık issue açma. GitHub'da bu deponun **Security → Report a vulnerability** (özel güvenlik bildirimi) bölümünden bildir. Bildirimde etkilenen bileşeni (`pencere/`, `pano/`, `bakim/`, `devir/`, `kur.py`), adımları ve beklenen etkiyi yaz.

## Kapsam ve tasarım sınırları

- Sohbet penceresi sunucusu (`pencere/sunucu.py`) yalnızca bu bilgisayara (loopback) açılır ve anahtar ister.
- Telefondan erişim (`pencere/mobil.py`) isteğe bağlıdır. Yalnızca kullanıcının Tailscale özel ağı üzerinden, süreli eşleşme koduyla ve kısıtlı işlemlerle açılır. Herkese açık internete açmak desteklenen bir kullanım değildir.
- Araçlar kullanıcının kendi hesabıyla, kendi dosyaları üzerinde çalışır. Asistan izinleri ve onay kartları `pencere/merkez.py` içinde yönetilir.
- Sırlar (anahtar, token) yanıtlarda ve kayıtlarda maskelenir (`pencere/yardimci.py`). Maskelemede kaçak bulursan bildir.

## Desteklenen sürüm

Yalnızca `main` dalının son hali desteklenir.
