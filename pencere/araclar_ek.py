"""Terminaldeki araçların sohbet penceresindeki karşılıkları: Bakım Merkezi, kurulum sağlığı (doktor),
sürüm ve kurulum (kur.py), kullanım kılavuzu, Pano'nun proje yönetimi (tara, arşiv, depo, çalışma
kopyaları, lazygit) ve devir kayıtları (kartlar, mesajlar, bırakma).

Bakım eklentileri alt süreçte çalışır (`python bakim ARAÇ EYLEM`): eklentinin sorduğu her şey işaretli
satırla bildirilir (bakim/merkez.py PENCERE_ISARETI), pencere soruları gösterir ve yanıtlarla eylemi
yeniden çalıştırır. Yanıtı olmayan soru "hayır / hiçbiri" sayıldığından ilk çalıştırma hiçbir şeyi
değiştirmez. Yalnızca standart kütüphane."""
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import guncelle
from baglanti import gizli_surec_secenekleri, kurulum_denetimi
from pano import cekirdek

from .sohbet_ek import Hata, sureci_bitir

KOK = Path(__file__).resolve().parent.parent
BAKIM_SURESI = 900  # tek bir bakım eylemi bundan uzun sürerse durdurulur
CIKTI_SINIRI = 60_000


def _pano_yolu():
    yol = str(KOK / "pano")
    if yol not in sys.path:  # pano/eylemler.py `import cekirdek` der
        sys.path.insert(0, yol)


def _bakim():
    yol = str(KOK / "bakim")
    if yol not in sys.path:
        sys.path.insert(0, yol)
    import merkez as bakim_merkezi  # noqa: PLC0415 - bakim/merkez.py; pencere/merkez.py ile karışmasın diye geç
    return bakim_merkezi


def _devir():
    return cekirdek.devir


def bakim_ciktisi(metin, isaret):
    """Alt sürecin çıktısını düz metin ve soru listesine ayırır."""
    satirlar, sorular = [], []
    for satir in metin.splitlines():
        if satir.startswith(isaret):
            try:
                sorular.append(json.loads(satir[len(isaret):]))
            except ValueError:
                pass
        else:
            satirlar.append(satir)
    duz = "\n".join(satirlar).strip("\n")
    if len(duz) > CIKTI_SINIRI:
        duz = "…\n" + duz[-CIKTI_SINIRI:]
    return duz, sorular


class AracEk:
    """Merkez'e eklenir."""
    ISLEMLER = ("bakim_liste", "bakim_calistir", "bakim_durdur", "doktor", "kurulum_bilgisi", "kurulum_gerial", "rehber",
                "surum_kontrol", "surum_guncelle",
                "proje_tara", "proje_gizle", "gizli_projeler", "depo_yap", "tum_kopyalar", "lazygit_ac",
                "devir_kayitlari", "devir_mesaj", "devir_birak")

    # --- Bakım Merkezi ---
    def bakim_liste(self):
        m = _bakim()
        k = m.kesfet()
        return {"araclar": [{"ad": a.ad, "baslik": a.baslik, "aciklama": a.aciklama, "kapali": a.ad in k.kapali,
                             "engel": a.engel() or "",
                             "eylemler": [{"ad": e.ad, "aciklama": e.aciklama, "yazar": e.yazar,
                                           "pencerede": e.pencerede and not e.yalniz_komut}
                                          for e in a.eylemler]} for a in k.sirali()],
                "hatalar": k.hatalar}

    def bakim_calistir(self, arac, eylem, yanitlar=None):
        """Bakım eylemini çalıştırır. yanitlar: [{"soru", "yanit"}]; seçimde yanıt öge metinleri listesidir."""
        m = _bakim()
        k = m.kesfet()
        a = k.araclar.get(arac)
        e = a.eylem(eylem) if a else None
        if not e or e.yalniz_komut or not e.pencerede:
            raise Hata(f"Bu eylem pencereden çalışmaz. Terminalde: bakim {arac} {eylem}")
        ortam = {**os.environ, "BAKIM_PENCERE": "1", "BAKIM_YANIT": json.dumps(yanitlar or [], ensure_ascii=False),
                 "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
        with self.kilit:
            if getattr(self, "bakim_sureci", None) and self.bakim_sureci.poll() is None:
                raise Hata("Bir bakım işi zaten sürüyor. Bitmesini bekle ya da durdur.")
            ek = gizli_surec_secenekleri(alt_surec=True) if os.name == "nt" else {"start_new_session": True}  # grubuyla kapanabilsin
            surec = subprocess.Popen(
                [sys.executable, str(KOK / "bakim"), arac, eylem], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, env=ortam, cwd=str(Path.home()), **ek)
            surec.durduruldu = False  # Windows zorla kapatılan sürece eksi kod vermez, durdurma ayrıca işaretlenir
            self.bakim_sureci = surec
        zamanlayici = threading.Timer(BAKIM_SURESI, self.bakim_durdur)
        zamanlayici.start()
        try:
            with surec.stdout:
                cikti = surec.stdout.read().decode("utf-8", "replace")
            kod = surec.wait()
        finally:
            zamanlayici.cancel()
        metin, sorular = bakim_ciktisi(cikti, m.PENCERE_ISARETI)
        return {"arac": arac, "eylem": eylem, "kod": kod, "cikti": metin, "sorular": sorular,
                "durduruldu": surec.durduruldu or kod is not None and kod < 0}

    def bakim_durdur(self):
        surec = getattr(self, "bakim_sureci", None)
        if surec and surec.poll() is None:
            surec.durduruldu = True
            sureci_bitir(surec)  # eylemin açtığı komutlar da kapansın
        return {}

    # --- Kurulum sağlığı, sürüm ve kurulum, kılavuz ---
    def doktor(self):
        return {"satirlar": kurulum_denetimi()}

    @staticmethod
    def _kur():
        import importlib.util  # noqa: PLC0415
        spec = importlib.util.spec_from_file_location("araclar_kur", KOK / "kur.py")
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        return modul

    def surum_kontrol(self):
        from araclar import SURUM
        try:
            bilgi = guncelle.kontrol(SURUM)
        except guncelle.Hata as hata:
            raise Hata(str(hata)) from None
        return {"son": bilgi["son"], "yeni": bilgi["yeni"], "yerinde": guncelle.yerinde(KOK)}

    def surum_guncelle(self, surum):
        from araclar import SURUM
        try:
            # İstemci URL, hedef klasör veya doğrulama özeti belirleyemez.
            bilgi = guncelle.kontrol(SURUM)
            if bilgi["son"] != surum:
                raise Hata("Sürüm değişti. Güncellemeleri yeniden denetle.")
            if not guncelle.yerinde(KOK):
                return {"dosya": guncelle.indir(bilgi, Path.home() / "Downloads")}
            if not bilgi["yeni"]:
                raise Hata("Araçlar güncel.")
            guncelle.uygula(bilgi, KOK, merkez=self)
            return {"surum": bilgi["son"]}
        except guncelle.Hata as hata:
            raise Hata(str(hata)) from None

    def kurulum_bilgisi(self):
        from araclar import SURUM  # noqa: PLC0415
        from . import isler  # noqa: PLC0415
        depodan = (KOK / ".git").exists()
        bilgi = {"surum": SURUM, "kok": str(KOK), "depodan": depodan, "python": sys.executable,
                 "yeni_surum": isler.yeni_surum(), "kurulu": False, "onceki": False, "satirlar": []}
        try:
            kur = self._kur()
            varsayilan = kur.varsayilan_klasor().resolve()
            klasor = KOK if guncelle.yerinde(KOK) else varsayilan
            bin_ = kur.bin_klasoru(klasor, klasor != varsayilan)
            bilgi.update(klasor=str(klasor), kurulu=(klasor / "pano").is_dir(), onceki=(klasor / ".onceki-surum/araclar.py").is_file(),
                         satirlar=[{"ad": b.name, "durum": b.exists()} for b in kur.baslaticilar(bin_)]
                         + [{"ad": "PATH", "durum": kur.path_te_mi(bin_)}],
                         lazygit=kur.lazygit_durumu())
        except Exception as hata:  # noqa: BLE001 - kur.py okunamazsa ekran yine açılsın
            bilgi["hata"] = str(hata)
        return bilgi

    def kurulum_gerial(self):
        if self.mesgul():
            raise Hata("Güncellemeden önce çalışan görevlerin bitmesini bekle.")
        klasor = KOK if guncelle.yerinde(KOK) else self._kur().varsayilan_klasor()
        try:
            with guncelle._kilit(klasor / ".guncelle.kilit"):
                r = subprocess.run([sys.executable, str(KOK / "kur.py"), "gerial", "--klasor", str(klasor)],
                                   stdin=subprocess.DEVNULL, capture_output=True, timeout=300,
                                   env={**os.environ, "PYTHONIOENCODING": "utf-8"}, **gizli_surec_secenekleri(alt_surec=True))
        except guncelle.Hata as hata:
            raise Hata(str(hata)) from None
        metin = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
        if r.returncode:
            raise Hata(metin.splitlines()[-1] if metin else "Önceki sürüme dönülemedi.")
        return {"metin": metin}

    def rehber(self):
        dosya = KOK / "REHBER.md"
        try:
            return {"metin": dosya.read_text("utf-8")}
        except OSError as hata:
            raise Hata(f"Kılavuz bulunamadı: {dosya}") from hata

    # --- Pano: projeler ---
    def _gizliler(self):
        return [str(x) for x in self.ayar_oku().get("gizli_projeler") or []]

    def proje_tara(self, klasor, derinlik=3):
        _pano_yolu()
        import eylemler  # noqa: PLC0415 - pano/eylemler.py
        kok = Path(str(klasor).strip().strip('"')).expanduser()
        if not str(klasor).strip() or not kok.is_dir():
            raise Hata("Bu klasör bulunamadı.")
        try:
            bulunan = eylemler.depolari_tara(str(kok.resolve()), max(1, min(int(derinlik), 6)))
        except cekirdek.Hata as hata:
            raise Hata(str(hata)) from hata
        kayitli = {p["yol"] for p in self.projeler()}
        return {"depolar": [{"yol": str(Path(b).resolve()), "kayitli": str(Path(b).resolve()) in kayitli} for b in bulunan]}

    def proje_gizle(self, yol, gizle=True):
        """Projeyi silmeden listeden gizler (pano arsivle) ya da geri getirir. Dosyalara ve sohbetlere dokunmaz."""
        tam = str(Path(yol).resolve())
        with self.kilit:
            self._ayar("gizli_projeler", [g for g in self._gizliler() if g != tam] + ([tam] if gizle else []))
        try:
            cekirdek.proje_arsivle(tam, arsiv=bool(gizle))
        except cekirdek.Hata:
            pass  # Pano listesinde olmayan proje yalnızca pencerede gizlenir
        if gizle:
            with self.kilit, self.db:
                self.db.execute("DELETE FROM proje WHERE yol=?", (tam,))
        else:
            with self.kilit, self.db:
                self.db.execute("INSERT OR IGNORE INTO proje VALUES (?)", (tam,))
        return {"projeler": self.projeler(), "gizli": self.gizli_projeler()["gizli"]}

    def gizli_projeler(self):
        return {"gizli": [{"ad": Path(g).name, "yol": g, "var": Path(g).is_dir()} for g in self._gizliler()]}

    def depo_yap(self, yol):
        try:
            return {"metin": cekirdek.depo_yap(str(Path(yol).resolve()))}
        except cekirdek.Hata as hata:
            raise Hata(str(hata)) from hata

    def tum_kopyalar(self):
        """Bütün projelerin çalışma kopyaları (worktree); kaydedilmemiş iş kalanlar işaretli."""
        def oku(p):
            try:
                return cekirdek.proje_ozeti(cekirdek.Proje(p["ad"], p["yol"]))
            except (cekirdek.Hata, OSError):
                return None
        projeler = [p for p in self.projeler() if (Path(p["yol"]) / ".git").exists()]
        with ThreadPoolExecutor(8) as havuz:
            ozetler = [o for o in havuz.map(oku, projeler) if o]
        try:
            gruplar = cekirdek.worktree_grupla(ozetler)
        except (cekirdek.Hata, OSError) as hata:
            raise Hata(str(hata)) from hata
        return {"projeler": gruplar}

    def lazygit_ac(self, yol):
        kok = str(Path(yol).resolve())
        try:
            argv, ortam = cekirdek.lazygit_komutu(kok)
        except cekirdek.Hata as hata:
            raise Hata(str(hata)) from hata
        if os.name == "nt":
            subprocess.Popen(argv, env=ortam, cwd=kok, creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            import shutil  # noqa: PLC0415
            terminal = next((t for t in ("x-terminal-emulator", "gnome-terminal", "konsole", "xterm") if shutil.which(t)), None)
            if not terminal:
                raise Hata("Terminal bulunamadı. Proje klasöründe lazygit çalıştır.")
            subprocess.Popen([terminal, "-e", *argv], env=ortam, cwd=kok, start_new_session=True)
        return {}

    # --- Devir kayıtları ---
    def devir_kayitlari(self, yol):
        kok = Path(yol).resolve()
        d = _devir()
        try:
            kayit = d.kayit_klasoru(kok)
            kartlar = d.kartlar(kayit)
            mesajlar = d.mesajlar(kayit)
        except (d.Hata, OSError) as hata:
            raise Hata(str(hata)) from hata
        return {"kartlar": [{"ajan": ad, "durum": k.get("durum", ""), "gorev": k.get("gorev", ""), "sonraki": k.get("sonraki", ""),
                             "alan": k.get("alan") or [], "zaman": k.get("zaman", ""), "yas": d.yas(k.get("zaman")),
                             "devredilen": k.get("devredilen", ""), "devralan": k.get("devralan", "")}
                            for ad, k in sorted(kartlar.items())],
                "mesajlar": mesajlar[-40:][::-1]}

    def devir_mesaj(self, yol, kime, metin):
        """Kullanıcının asistanlara devir kaydına bıraktığı not (terminaldeki `devir mesaj kullanici KİME`)."""
        d = _devir()
        try:
            kime = "hepsi" if not kime or kime.lower() == "hepsi" else d.ad_dogrula(kime, "alıcı")
            if not (metin or "").strip():
                raise Hata("Mesaj boş.")
            kayit = d.kayit_klasoru(Path(yol).resolve())
            kayit.mkdir(parents=True, exist_ok=True)
            satir = json.dumps({"zaman": d.simdi(), "kimden": "kullanici", "kime": kime, "metin": metin.strip()}, ensure_ascii=False)
            with open(kayit / "mesajlar.jsonl", "a", encoding="utf-8", newline="\n") as f:
                f.write(satir + "\n")
        except (d.Hata, OSError) as hata:
            raise Hata(str(hata)) from hata
        return self.devir_kayitlari(yol)

    def devir_birak(self, yol, ajan):
        """Kartı boşa çıkarır: alan bırakılır, devralan ve devredilen silinir (terminaldeki `devir birak`)."""
        d = _devir()
        try:
            kayit = d.kayit_klasoru(Path(yol).resolve())
            kartlar = d.kartlar(kayit)
            if ajan not in kartlar:
                raise Hata(f"Kart bulunamadı: {ajan}")
            kart = kartlar[ajan]
            kart.pop("devralan", None)
            kart.pop("devredilen", None)
            kart.update({"durum": "boşta", "alan": [], "zaman": d.simdi()})
            d.kart_yaz(kayit, ajan, kart)
        except (d.Hata, OSError) as hata:
            raise Hata(str(hata)) from hata
        return self.devir_kayitlari(yol)
