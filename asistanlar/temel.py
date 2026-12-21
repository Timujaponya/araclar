"""Bütün asistan adaptörlerinin uyduğu sözleşme. Yalnızca standart kütüphane.

Olaylar: ("metin", parça), ("izin", Izin), ("plan", metin), ("kota", [Kota]), ("bitti", "tamam" | "durduruldu").
Yanıtlanmadan ilerlenen izin reddedilir.
"""
import base64
import shutil
import threading
from dataclasses import dataclass, field
from pathlib import Path

from baglanti import Kanal, ozel_klasor  # noqa: F401

MODLAR = {"planla": "Planla", "sor": "Sor", "duzenle": "Düzenlemeye izin ver", "otomatik": "Otomatik"}
RET = "Kullanıcı reddetti. Aynı işi başka yolla deneme."
BEKLEME = 3600  # uzun süren komutlarda asistan sessiz kalabilir
RISKLI_KOMUTLAR = ("git commit", "git push", "git reset", "git clean", "rm", "del", "rmdir", "Remove-Item")


class KotaBitti(RuntimeError):
    """Asistanın kullanım hakkı doldu; iş başka asistana devredilebilir."""


class BaglantiKoptu(RuntimeError):
    """Asistan süreci beklenmedik biçimde kapandı; aynı kimlikle yeniden açılabilir."""


@dataclass
class Izin:
    tur: str        # komut | dosya | arac
    baslik: str     # çalışacak komut, yazılacak dosya ya da araç (MCP için "sunucu · araç")
    ayrinti: str = ""
    ham: dict = field(default_factory=dict, repr=False)
    yanitlandi: bool = False
    yeni: str | None = None  # tek dosyanın bilinen tam yeni içeriği; pencere farkı bundan çıkarır
    klasor: str | None = None
    silme: bool = False  # değişiklik bir dosyayı siliyor; otomatik onayda her zaman sorulur


@dataclass
class Kota:
    ad: str
    kullanilan: int  # yüzde
    yenilenme: int | None = None  # epoch saniye


@dataclass
class Oge:
    """Asistanın listelediği bir skill, MCP sunucusu ya da model."""
    ad: str
    baslik: str = ""
    aciklama: str = ""
    durum: str = ""


@dataclass
class DisSohbet:
    """Asistanın kendi geçmişindeki bir sohbet (Araçlar dışında ya da Araçlar'da başlamış olabilir)."""
    kimlik: str
    baslik: str
    klasor: str = ""
    zaman: float = 0  # son değişiklik, epoch saniye
    onizleme: str = ""
    kaynak: str = ""  # aramada içeriğine bakılan metin dosyası
    metin: str = ""   # dosyası olmayanlar için aranacak metin


def normal(metin):
    """Büyük/küçük harf ve Türkçe i/ı farkı gözetmeyen arama biçimi."""
    return (metin or "").replace("İ", "i").replace("I", "i").lower().replace("ı", "i").replace("i\u0307", "i")


def eslesir(oge, ara):
    """Başlık, klasör, önizleme ya da sohbetin içeriği aranan metni taşıyor mu?"""
    ara = normal(ara).strip()
    if not ara:
        return True
    if any(ara in normal(m) for m in (oge.baslik, oge.klasor, oge.onizleme, oge.metin)):
        return True
    if oge.kaynak:
        try:
            with open(oge.kaynak, "rb") as f:
                return ara in normal(f.read(64 << 20).decode("utf-8", "ignore"))
        except OSError:
            return False
    return False


@dataclass(frozen=True)
class Secenek:
    """Asistana özel ayar. Pencere bunu asistanı tanımadan açılır liste olarak gösterebilir."""
    baslik: str
    degerler: tuple


def gorsel_oku(yol):
    """(mime türü, base64): JSON iletisine konacak biçim."""
    uzanti = Path(yol).suffix.lower()[1:]
    return f"image/{'jpeg' if uzanti == 'jpg' else uzanti}", base64.b64encode(Path(yol).read_bytes()).decode()


def calistirici(komut):
    yol = shutil.which(komut)
    if not yol:
        raise RuntimeError(f"{komut} bulunamadı. Kurulumu ve PATH ayarını kontrol et.")
    return yol


def yerine_koy(yol, eski, yeni, hepsi=False):
    """Dosyanın düzenleme sonrası tam metni; hesaplanamıyorsa None."""
    try:
        metin = Path(yol).read_text("utf-8")
    except (OSError, ValueError):
        return None
    adet = metin.count(eski) if eski else 0
    return metin.replace(eski, yeni) if adet == 1 or (adet and hepsi) else None


def altinda(yol, klasor):
    try:
        return Path(yol).resolve().is_relative_to(Path(klasor).resolve())
    except (OSError, ValueError):
        return False


def siradan_dosya(yol, kok):
    """Proje içinde ve git ya da asistan ayarı klasöründe değil."""
    tam = Path(kok) / yol
    return altinda(tam, kok) and not any(p.lower() in (".git", ".claude", ".codex", ".agents", ".agent")
                                         for p in tam.resolve().relative_to(Path(kok).resolve()).parts)


class Oturum:
    """Adaptör BASLIK, KOMUT, KIPLER alanlarını ve "asistana özel" yöntemleri doldurur. skiller, mcpler,
    modeller ve kota_oku isteğe bağlıdır; yazılan yöntem ozellikler() içinde kendiliğinden görünür."""
    BASLIK = ""      # kullanıcının gördüğü ad
    KISA = ""        # dar yerlerde görünen ad; boşsa BASLIK
    SIRA = 100       # listelerdeki yeri; küçük olan önce
    HARF, RENK = "", "#5c616b"  # pencerede simge; harf boşsa adın ilk harfi
    DENENEN = ""     # izinlerin gerçekten sorulduğu denenen sürüm
    KOMUT = ""       # PATH'te aranan program
    YAZMAYI_DENETLE = False  # True: asistan her yazmayı bildirir, Düzenlemeye izin ver ve Otomatik modda proje içindekiler burada kabul edilir
    KIPLER = {}      # desteklenen modlar ve asistandaki karşılıkları; yazılmayan mod kapalıdır
    SECENEKLER = {}  # asistana özel ayarlar: {"efor": Secenek(...)}
    SKILL_ONEKI = "/"
    DENEYSEL = False  # True: gerçek sürümle denenmedi; yalnızca kuruluysa gösterilir
    YEREL = False
    DURUMSUZ = False
    GORSEL = False   # True: tur(), self.gorseller içindeki dosyaları mesajla birlikte gönderir
    gorseller = ()
    LISTELER = {"skill": "skiller", "mcp": "mcpler", "model": "modeller", "kota": "kota_oku"}
    KANALSIZ = ()    # asistan süreci açılmadan okunabilen listeler, ör. ("kota",)
    KOTA_ARALIGI = 0  # saniye; >0 ise pencere açıkken kota bu aralıkla kendiliğinden okunur

    def __init__(self, kok, mod="sor", kimlik=None, model=None, kayit=None, mcp=None, ad=None, **secenekler):
        self.mod_denetle(mod)
        self.kok, self.mod, self.kimlik, self.model = Path(kok), mod, kimlik, model
        self.ad = ad  # sohbetin başlığı; asistan destekliyorsa kendi listesinde bu adla görünür
        for ad, deger in secenekler.items():
            if ad not in self.SECENEKLER or deger not in self.SECENEKLER[ad].degerler:
                raise ValueError(f"{self.BASLIK} bu ayarı desteklemiyor: {ad}={deger}")
        self.secenekler = secenekler
        self.mcp = dict(mcp or {})  # pencerenin paylaştırdığı HTTP MCP sunucuları: {ad: adres}; araçları her modda sorulur
        self.kayit = Path(kayit) if kayit else Path.home() / ".config" / "araclar"
        self.kanal = None
        self.bekleyen = None
        self.calisiyor = self.durduruldu = False
        self.kilit = threading.RLock()

    @classmethod
    def mod_denetle(cls, mod):
        if mod not in MODLAR:
            raise ValueError(f"Bilinmeyen mod: {mod}")
        if mod not in cls.KIPLER:
            raise ValueError(f"{MODLAR[mod]} modu bu asistanda kapalı: riskli işlerin sorulması sağlanamıyor.")

    @classmethod
    def gecmis_okunur(cls):
        """Asistanın kendi sohbet geçmişi listelenebiliyor mu?"""
        yontem = cls.gecmis_listesi
        return getattr(yontem, "__func__", yontem) is not Oturum.gecmis_listesi.__func__

    @classmethod
    def ozellikler(cls):
        """Listelenebilen özellikler: yöntemi adaptörde yazılmış olanlar."""
        return {ad for ad, yontem in cls.LISTELER.items() if getattr(cls, yontem) is not getattr(Oturum, yontem)}

    # --- ortak akış ---
    def kanal_ac(self, *arglar):
        return Kanal([calistirici(self.KOMUT), *arglar], self.kok)

    def liste(self, ad):
        """skill, mcp, model ya da kota bilgisi. Asistana mesaj göndermez."""
        if ad not in self.ozellikler():
            raise ValueError(f"{self.BASLIK} için {ad} bilgisi okunamıyor.")
        with self.kilit:
            if self.calisiyor:
                raise RuntimeError("Asistan çalışırken liste okunamaz.")
            try:
                if self.kanal is None and ad not in self.KANALSIZ:
                    self.baslat()
                return getattr(self, self.LISTELER[ad])()
            except Exception:
                self.kapat()
                raise

    def gorsel_alir(self):
        """Görsel mesajla birlikte gönderilebiliyor mu? Değilse asistana dosyanın yeri yazılır. Bağlantı açıkken sorulur."""
        return self.GORSEL

    def gonder(self, mesaj, skill=None, baglam="", gorseller=()):
        if skill:  # skill çağrısı mesajın en başında olmalı
            mesaj = f"{self.SKILL_ONEKI}{skill} {mesaj}"
            mesaj = f"{mesaj}\n\n{baglam}" if baglam else mesaj
        elif baglam:
            mesaj = f"{baglam}\n\nYeni mesaj:\n{mesaj}"
        with self.kilit:
            if self.calisiyor:
                raise RuntimeError("Asistan hâlâ çalışıyor. Önce durdur.")
            self.olcum = {}
            self.calisiyor, self.durduruldu = True, False
        try:
            if self.kanal is None:
                self.baslat()
            if self.durduruldu:
                yield "bitti", "durduruldu"
                return
            self.gorseller = list(gorseller) if self.gorsel_alir() else []
            if gorseller and not self.gorseller:
                mesaj += "\n\nKullanıcının eklediği görseller: " + ", ".join(map(str, gorseller))
            for tur, veri in self.tur(mesaj):
                if tur != "izin":
                    yield tur, veri
                    continue
                self.bekleyen = veri
                if self.durduruldu:
                    self.yanitla(veri, False)
                    continue
                if (self.YAZMAYI_DENETLE and self.mod in ("duzenle", "otomatik") and veri.tur == "dosya"
                        and siradan_dosya(veri.baslik, self.kok)):
                    self.yanitla(veri, True)
                    continue
                yield tur, veri
                if not veri.yanitlandi:
                    self.yanitla(veri, False)
            yield "bitti", "durduruldu" if self.durduruldu else "tamam"
        except (RuntimeError, OSError, ValueError) as hata:
            koptu = self.kanal is None or self.kanal.surec.poll() is not None or not isinstance(hata, RuntimeError)
            self.kapat()
            if koptu and not isinstance(hata, (KotaBitti, BaglantiKoptu)):
                raise BaglantiKoptu(f"Asistan bağlantısı kapandı: {hata}") from hata
            raise
        except GeneratorExit:  # tur yarıda bırakıldı; süreç eski turun olaylarıyla kalmasın
            self.kapat()
            raise
        finally:
            self.bekleyen, self.calisiyor = None, False

    def yanitla(self, izin, kabul):
        with self.kilit:
            if izin.yanitlandi:
                return
            if izin is not self.bekleyen:
                raise RuntimeError("Bu izin isteği artık geçerli değil.")
            izin.yanitlandi = True
            self.izin_gonder(izin, bool(kabul))

    def durdur(self):
        with self.kilit:
            if not self.calisiyor or self.durduruldu:
                return
            self.durduruldu = True
            if self.kanal:
                self.durdur_gonder()

    def mod_sec(self, mod):
        """Sonraki mesajdan geçerli olur: kurallar süreç açılırken verildiği için bağlantı yenilenir."""
        self.mod_denetle(mod)
        with self.kilit:
            if self.calisiyor:
                raise RuntimeError("Mod değiştirmek için asistanın durmasını bekle.")
            if mod != self.mod:
                self.mod = mod
                self.kapat()

    def yaz(self, veri):
        with self.kilit:
            self.kanal.gonder(veri)

    def kapat(self):
        with self.kilit:
            kanal, self.kanal = self.kanal, None
        if kanal:
            kanal.__exit__()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.kapat()

    # --- asistana özel ---
    def baslat(self):
        raise NotImplementedError

    def tur(self, mesaj):
        raise NotImplementedError

    def izin_gonder(self, izin, kabul):
        raise NotImplementedError

    def durdur_gonder(self):
        raise NotImplementedError

    # --- isteğe bağlı: bağlantı açıkken ve asistan boştayken çağrılır ---
    def skiller(self):
        raise NotImplementedError

    def mcpler(self):
        raise NotImplementedError

    def modeller(self):
        raise NotImplementedError

    def kota_oku(self):
        raise NotImplementedError

    # --- isteğe bağlı: asistanın kendi sohbet geçmişi; bağlantı açmadan, sınıftan çağrılır ---
    @classmethod
    def gecmis_listesi(cls):
        """[DisSohbet]: asistanın bu bilgisayarda sakladığı sohbetler."""
        raise NotImplementedError

    @classmethod
    def gecmis_oku(cls, kimlik):
        """[(kullanıcı mesajı, asistan yanıtı)], eskiden yeniye."""
        raise NotImplementedError

    @classmethod
    def gecmis_al(cls, kimlik, kayit):
        """Sohbet Araçlar'da sürdürülürken kullanılacak oturum kimliği."""
        return kimlik

    @classmethod
    def dis_kimlik(cls, kimlik):
        """Araçlar'ın sakladığı oturum kimliğinin asistanın kendi listesindeki karşılığı."""
        return kimlik
