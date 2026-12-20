"""Windows test başlatıcısı. Dallara checkout yapmadan ayrı kopya çalıştırır."""
import hashlib
import html
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import messagebox
import zipfile

BETIK = Path(__file__).resolve()
ALAN = ("pencere", "asistanlar", "pano", "bakim", "devir", "araclar.py",
        "baglanti.py", "ortak_menu.py", "REHBER.md", "kur.py", "gereksinimler.txt")


def git(kok, *args):
    return subprocess.run(["git", "-C", str(kok), *args], capture_output=True,
                          check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def dallar(kok):
    # Yalnızca yerel test dalları. main daima kayıtlı sürümden okunur.
    satirlar = git(kok, "for-each-ref", "--sort=-committerdate",
                   "--format=%(refname:strip=2)%09%(objectname)%09%(worktreepath)",
                   "refs/heads/test/", "refs/heads/main").decode().splitlines()
    sonuc = {}
    for satir in satirlar:
        ad, sha, yol = satir.split("\t")
        if ad != "main" and not ad.startswith("test/"):
            continue
        calisma = None
        if ad != "main" and yol and Path(yol).is_dir():
            if git(yol, "status", "--porcelain", "--", *ALAN):
                calisma = Path(yol)
        sonuc[ad] = (sha, calisma)
    return dict(sorted(sonuc.items(), key=lambda d: (d[0] != "test/base", d[0] == "main")))


def kopyala(kok, kaynak, hedef):
    sha, calisma = kaynak
    if calisma:
        yollar = git(calisma, "ls-files", "-z", "--cached", "--others",
                     "--exclude-standard", "--", *ALAN).decode().split("\0")
        for yol in filter(None, yollar):
            dosya = calisma / yol
            if dosya.is_file() and dosya.resolve().is_relative_to(calisma.resolve()):
                (hedef / yol).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(dosya, hedef / yol)
    else:
        with zipfile.ZipFile(io.BytesIO(git(kok, "archive", "--format=zip", sha))) as z:
            for bilgi in z.infolist():
                if bilgi.filename.split("/")[0] in ALAN:
                    z.extract(bilgi, hedef)
    if not (hedef / "pencere/sunucu.py").is_file():
        raise ValueError("Bu dal sohbet penceresini içermiyor.")


def hazirla(hedef, ad, profil):
    # Başka dalların kaynaklarına veya gerçek kullanıcı profiline yazma.
    desen = re.compile(r'Path\.home\(\)\s*/\s*"\.config"\s*/\s*"araclar"')
    for py in hedef.rglob("*.py"):
        metin = py.read_text("utf-8")
        yeni, adet = desen.subn(lambda _: f"Path({str(profil)!r})", metin)
        if py == hedef / "pencere/sunucu.py" and not adet:
            raise ValueError("Bu sürümde ayrı test profili doğrulanamadı.")
        if adet:
            py.write_text(yeni, encoding="utf-8")
    # Eski dalların geçici kopyasında yalnız arka plan Git sorgularını sessizleştir.
    for yol, son in (("devir/devir.py", 'encoding="utf-8", env=ortam)'),
                     ("pano/cekirdek.py", 'capture_output=True, env=ortam)')):
        dosya = hedef / yol
        if dosya.is_file():
            metin = dosya.read_text("utf-8")
            if son in metin:
                ek = ', creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))'
                dosya.write_text(metin.replace(son, son[:-1] + ek), encoding="utf-8")
    web = hedef / "pencere/web"
    sayfa = web / "index.html"
    metin = sayfa.read_text("utf-8")
    etiket = "test" if ad == "test/base" else html.escape(ad)
    metin = metin.replace("<title>Araçlar</title>", f"<title>TEST · {etiket}</title>")
    metin, adet = re.subn(r'<nav id="yan"[^>]*>', lambda m: m[0] +
        f'<button id="dal-sec" title="Dal değiştir" translate="no">TEST · {etiket} ⇄</button>', metin, count=1)
    if not adet:
        raise ValueError("Bu sürümün kenar çubuğu uyumlu değil.")
    sayfa.write_text(metin, encoding="utf-8")
    with (web / "pencere.css").open("a", encoding="utf8") as f:
        f.write("""
#yan #dal-sec {background:transparent;color:var(--vurgu);text-align:left;cursor:pointer;
 border:0;border-radius:0;border-bottom:1px solid var(--cizgi);padding:8px 4px;
 overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:600 12px 'Segoe UI';flex:none}
#dal-sec:hover {text-decoration:underline}
""")
    with (web / "pencere.js").open("a", encoding="utf8") as f:
        f.write("""
document.getElementById('dal-sec').onclick = async () => {
  try {
    const r = await fetch('/dal-sec', {method:'POST', headers:{'X-Anahtar':anahtar}});
    if (!r.ok) throw Error();
  } catch { alert('Seçici açılamadı. Araçlar Test kısayolunu kullanabilirsin.'); }
};
""")


def calistir(kok, ad, adres=False):
    kaynak = dallar(kok)[ad]
    # Yeniden adlandırılan arayüz dalının mevcut test sohbetlerini koru.
    eski = "test/feature-test-debug"
    anahtar = {"test/ui": eski, eski: "yeni:" + eski}.get(ad, ad)
    profil = BETIK.parent / "profiller" / hashlib.sha256(anahtar.encode()).hexdigest()[:16]
    profil.mkdir(parents=True, exist_ok=True)
    os.environ["PANO_AYAR"] = str(profil / "projeler.json")
    with tempfile.TemporaryDirectory(prefix="araclar-test-", ignore_cleanup_errors=True) as tmp:
        hedef = Path(tmp)
        kopyala(kok, kaynak, hedef)
        hazirla(hedef, ad, profil)
        sys.path.insert(0, tmp)
        from pencere import sunucu

        class TestIstek(sunucu.Istek):
            def do_POST(self):
                if self.path != "/dal-sec":
                    return super().do_POST()
                if self.izinli():
                    self.close_connection = True
                    subprocess.Popen([sys.executable, "-I", str(BETIK), str(kok), ad], cwd=kok)
                    self.yanit(204)

        sunucu.Istek = TestIstek
        if sunucu.main(["--adres"] if adres else []):
            raise RuntimeError("Test sürümü başlatılamadı. Açık test penceresini kontrol et.")


def secici(kok, secili=""):
    w = tk.Tk()
    w.title("Araçlar  ·  Test")
    zemin, yazi, soluk, vurgu = "#101619", "#f2f5f6", "#adbbbf", "#ff996b"
    w.configure(bg=zemin, padx=28, pady=24)
    w.minsize(560, 390)
    w.geometry("670x460")
    def baslik(metin, renk, boy):
        tk.Label(w, text=metin, fg=renk, bg=zemin, font=("Segoe UI", boy, "bold")).pack(anchor="w")
    baslik("ARAÇLAR    /    TEST", vurgu, 10)
    baslik("Hangi sürümü açalım?", yazi, 20)
    ara = tk.Entry(w, bg=zemin, fg=yazi, insertbackground=yazi, relief="flat", font=("Segoe UI", 12))
    tk.Label(w, text="Dal ara", fg=soluk, bg=zemin).pack(anchor="w", pady=(15, 0))
    ara.pack(fill="x")
    tk.Frame(w, bg="#405056", height=1).pack(fill="x")
    liste = tk.Listbox(w, bg=zemin, fg=yazi, selectbackground="#283b40", selectforeground=yazi,
                       font=("Segoe UI", 13), borderwidth=0, highlightthickness=0, activestyle="none",
                       exportselection=False, height=5)
    liste.pack(fill="both", expand=True, pady=12)
    bilgi = tk.Label(w, bg=zemin, fg=soluk, justify="left", font=("Segoe UI", 10))
    bilgi.pack(side="left")
    veri = dallar(kok)
    adlar = {"test" if ad == "test/base" else ad: ad for ad in veri}
    if secili == "test/base":
        secili = "test"
    def guncelle(*_):
        sec = liste.curselection()
        if not sec:
            bilgi.config(text="Eşleşen dal yok")
            return
        sha, yol = veri[adlar[liste.get(sec[0])]]
        bilgi.config(text=sha[:8] + ("   ·   Yerel değişiklikler dahil" if yol else "   ·   Kayıtlı sürüm") +
                     "\nHer dal ayrı bir test profili kullanır.")
    def filtre(*_):
        liste.delete(0, "end")
        bulunan = [ad for ad in adlar if ara.get().casefold() in ad.casefold()]
        liste.insert("end", *bulunan)
        i = bulunan.index(secili) if secili in bulunan else 0
        liste.selection_set(i)
        liste.activate(i)
        liste.see(i)
        guncelle()
    def ac(*_):
        if liste.curselection():
            ad = adlar[liste.get(liste.curselection()[0])]
            subprocess.Popen([sys.executable, "-I", str(BETIK), str(kok), ad, "--ac"], cwd=kok)
            w.destroy()
    tk.Button(w, text="Sürümü aç   →", bg=vurgu, fg=zemin, relief="flat", cursor="hand2",
              font=("Segoe UI", 11, "bold"), padx=18, pady=8, command=ac).pack(side="right")
    liste.bind("<<ListboxSelect>>", guncelle)
    liste.bind("<Double-Button-1>", ac)
    ara.bind("<KeyRelease>", filtre)
    ara.bind("<Down>", lambda _: liste.focus_set())
    w.bind("<Return>", ac)
    w.bind("<Escape>", lambda _: w.destroy())
    filtre()
    ara.focus_set()
    w.mainloop()


if __name__ == "__main__":
    try:
        depo = Path(sys.argv[1]).resolve()
        if len(sys.argv) == 4 and sys.argv[3] == "--ac":
            calistir(depo, sys.argv[2])
        else:
            secici(depo, sys.argv[2] if len(sys.argv) > 2 else "")
    except Exception as hata:
        messagebox.showerror("Araçlar Test", str(hata))
        raise
