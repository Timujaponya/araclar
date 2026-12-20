"""Ollama üzerinde yalnızca bu bilgisayara indirilmiş metin modelleri."""
import http.client
import json
import os
import re
import socket
from pathlib import Path

from .temel import Oge, Oturum


def komut():
    yol = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    return str(yol) if os.name == "nt" and yol.is_absolute() and yol.is_file() else "ollama"


class Yerel(Oturum):
    BASLIK, KISA = "Yerel AI · Ollama", "Yerel AI"
    HARF, RENK = "Y", "#087e72"
    KOMUT = komut()
    KIPLER = {"sor": "sor", "planla": "planla"}
    YEREL = DURUMSUZ = True
    baglanti = None

    def baslat(self):
        # Her çağrı kendi HTTP bağlantısını açar. Yönlendirme ve sistem vekili kullanılmaz.
        pass

    def _oku(self, yol, veri=None):
        bag = http.client.HTTPConnection("127.0.0.1", 11434, timeout=180 if yol == "chat" else 4)
        self.baglanti = bag
        try:
            bag.request("POST" if veri else "GET", "/api/" + yol, json.dumps(veri).encode() if veri else None,
                        {"Content-Type": "application/json"})
            with bag.getresponse() as yanit:
                if yanit.status != 200:
                    raise RuntimeError(f"Ollama isteği başarısız ({yanit.status}). Modeli kontrol et.")
                if yol != "chat":
                    yield json.load(yanit)
                    return
                for satir in yanit:
                    if self.durduruldu:
                        return
                    parca = json.loads(satir)
                    if parca.get("error"):
                        raise RuntimeError(str(parca["error"]))
                    yield parca
        except (OSError, http.client.HTTPException, ValueError) as hata:
            if not self.durduruldu:
                raise RuntimeError("Ollama bağlantısı kesildi. Uygulamanın açık olduğunu kontrol et.") from hata
        finally:
            bag.close()
            self.baglanti = None

    def modeller(self):
        liste = next(self._oku("tags"))["models"]
        return [Oge(m["name"], f'{m["name"]} · {m["size"] / 1e9:.1f} GB') for m in liste
                if m.get("size", 0) > 0 and not self._uzak(m) and "cloud" not in m["name"].lower()]

    @staticmethod
    def _uzak(m):
        return bool(m.get("remote_host") or m.get("remote_model"))

    def secim(self, mesaj):
        modeller = [m.ad for m in self.modeller()]
        if self.model:
            if self.model not in modeller:
                raise RuntimeError("Seçili yerel model bulunamadı. Ayarlar’dan modeli yenile.")
            return self.model
        if not modeller:
            raise RuntimeError("Ollama’da yerel model yok. Önce bir metin modeli indir.")
        kod = any(k in mesaj.lower() for k in ("kod", "hata", "python", "test", "function", "sql", "debug"))
        return max(modeller, key=lambda ad: (("code" in ad.lower()) == kod, ad == "qwen2.5-coder:7b"))

    @staticmethod
    def yalniz_kod(mesaj):
        son = mesaj.rsplit("\nYeni mesaj:\n", 1)[-1].lower()
        return bool(re.search(r"\b(?:yalnızca|sadece|yalnız) (?:ham )?kod(?:u)?\b|\bcode only\b", son)
                    or ("başka metin yazma" in son and ("fonksiyon" in son or "kod" in son)))

    @staticmethod
    def kodu_ayir(metin):
        # Birden çok blokta dosya ayrımı ve açıklama kaybolmasın.
        if metin.count("```") == 2:
            blok = re.match(r"\s*```[^\n]*\n(.+?)\n```", metin, re.S)
            if blok:
                return blok[1]
        return metin

    @staticmethod
    def json_istendi(mesaj):
        son = mesaj.rsplit("\nYeni mesaj:\n", 1)[-1].lower()
        return bool(re.search(r"\b(?:(?:yalnızca|sadece|yalnız|aynı) json|json (?:döndür|biçiminde|only))\b", son))

    def tur(self, mesaj):
        ad = self.secim(mesaj)
        bilgi = next(self._oku("show", {"model": ad}))
        if self._uzak(bilgi) or not bilgi.get("model_info") or "completion" not in bilgi.get("capabilities", []):
            raise RuntimeError("Yalnızca yerel metin modelleri kullanılabilir.")
        self.gercek_model = ad
        sistem = ("Kullanıcının dilinde yanıtla. Dosya okuma, düzenleme ve komut çalıştırma yetkin yok. "
                  "Yalnızca verilen bağlamı kullan. Son isteğin çıktı biçimine kesinlikle uy. "
                  "Yalnız kod veya JSON istendiğinde Markdown, üç ters tırnak ve açıklama ekleme. "
                  "For code-only requests output raw source only. Never add prose or code fences. " + ("Önce bir plan sun." if self.mod == "planla" else ""))
        veri = {"model": ad, "stream": True, "options": {"num_ctx": 8192},
                "messages": [{"role": "system", "content": sistem},
                             {"role": "user", "content": mesaj}]}
        denetim = getattr(self, "denetim", False)
        if denetim:
            veri["options"].update(num_predict=240, temperature=0)
        if not denetim and self.yalniz_kod(mesaj):
            veri["options"]["temperature"] = 0
        if not denetim and self.json_istendi(mesaj):
            veri["format"] = "json"
            veri["options"]["temperature"] = 0
            veri["messages"][0]["content"] += (" Sadece geçerli JSON döndür. Önceki yanıtları doğrula. "
                                               "Değişen verilerle her sonucu baştan hesapla.")
        ham_kod, parcalar = not denetim and self.yalniz_kod(mesaj), []
        for parca in self._oku("chat", veri):
            if metin := parca.get("message", {}).get("content"):
                if ham_kod:
                    parcalar.append(metin)
                else:
                    yield "metin", metin
            if parca.get("done"):
                if parcalar:
                    yield "metin", self.kodu_ayir("".join(parcalar))
                self.olcum = {"girdi": parca.get("prompt_eval_count"), "cikti": parca.get("eval_count"), "usd": 0}
                return
        if not self.durduruldu:
            raise RuntimeError("Ollama yanıtı yarım kaldı.")

    def izin_gonder(self, izin, kabul):
        raise RuntimeError("Yerel model araç çalıştıramaz.")

    def durdur(self):
        super().durdur()
        self.durdur_gonder()

    def durdur_gonder(self):
        soket = getattr(self.baglanti, "sock", None)
        if soket:
            try:
                soket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


ADAPTOR = Yerel

