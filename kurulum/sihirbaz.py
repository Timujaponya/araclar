"""Araçlar grafik kurulum ve kaldırma sihirbazı (yalnızca standart kütüphane + Tkinter).

Doğrudan kaynaktan (`python kurulum/sihirbaz.py`) veya PyInstaller ile tek dosya `.exe`
olarak paketlenip çalıştırılabilir.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

SURUM = "1.2.0"
BAYRAK = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def kaynak_kok() -> Path:
    """Paketlenmiş (.exe) ya da kaynak depodaki Araçlar kök klasörü."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        gomulu = Path(sys._MEIPASS) / "kaynak"
        if (gomulu / "kur.py").is_file():
            return gomulu
    return Path(__file__).resolve().parent.parent


def simge_yolu() -> Path | None:
    adaylar = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        adaylar.append(Path(sys._MEIPASS) / "araclar.ico")
    kok = kaynak_kok()
    adaylar.append(kok / "pencere" / "web" / "araclar.ico")
    for a in adaylar:
        if a.is_file():
            return a
    return None


def _python_uygun(komut: list[str]) -> tuple[str, str] | None:
    try:
        r = subprocess.run(
            [*komut, "-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}'); print(sys.executable); raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=10, stdin=subprocess.DEVNULL, creationflags=BAYRAK,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    satirlar = [s.strip() for s in r.stdout.splitlines() if s.strip()]
    if len(satirlar) >= 2 and Path(satirlar[1]).is_file():
        return satirlar[0], satirlar[1]
    return None


def sistem_python_bul() -> tuple[str, str] | None:
    """Sistemdeki gerçek Python 3.10+ yorumlayıcısını (sürüm, tam yol) döndürür."""
    if not getattr(sys, "frozen", False) and sys.version_info >= (3, 10):
        return ".".join(map(str, sys.version_info[:3])), str(Path(sys.executable).resolve())
    adaylar: list[list[str]] = []
    if os.name == "nt":
        if py := shutil.which("py"):
            adaylar.append([py, "-3"])
        if p := shutil.which("python"):
            adaylar.append([p])
        yerel = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        for kok in (yerel / "Programs" / "Python", yerel / "Python"):
            if kok.is_dir():
                for exe in sorted(kok.glob("**/python.exe"), reverse=True):
                    adaylar.append([str(exe)])
    else:
        for ad in ("python3", "python"):
            if p := shutil.which(ad):
                adaylar.append([p])
    denenen = set()
    for komut in adaylar:
        anahtar = tuple(komut)
        if anahtar in denenen:
            continue
        denenen.add(anahtar)
        sonuc = _python_uygun(komut)
        if sonuc:
            return sonuc
    return None


def ortam_denetle() -> dict:
    """Python, Git ve lazygit durumunu özetler."""
    py = sistem_python_bul()
    git_yol = shutil.which("git")
    lg_yol = shutil.which("lazygit")
    return {
        "python": py,
        "git": git_yol,
        "lazygit": lg_yol,
    }


def kur_modulu():
    kok = kaynak_kok()
    if str(kok) not in sys.path:
        sys.path.insert(0, str(kok))
    import kur
    return kur


def kurulum_yap(
    klasor: Path,
    python_yolu: str,
    *,
    path_ekle: bool = True,
    baslat_kisayol: bool = True,
    masaustu_kisayol: bool = True,
    wt_profil: bool = True,
    venv_kur: bool = True,
    bildir=print,
) -> Path:
    """kur.py motorunu kullanarak güvenli kurulum/güncelleme yapar."""
    kur = kur_modulu()
    kok = kaynak_kok()
    klasor = Path(klasor).resolve()
    ozel = klasor != kur.varsayilan_klasor().resolve()
    bin_ = kur.bin_klasoru(klasor, ozel)

    bildir(f"Hedef klasör: {klasor}")
    klasor.mkdir(parents=True, exist_ok=True)
    yedek = kur.onceki_surumu_yedekle(klasor)
    if yedek:
        bildir("Mevcut kurulum yedeklendi (.onceki-surum).")
    try:
        bildir("Araçlar dosyaları kopyalanıyor…")
        kur.dosyalari_kopyala(klasor, kaynak=kok)
        bildir("Python ortamı hazırlanıyor…" if venv_kur else "Temel ortam oluşturuluyor…")
        kur.venv_kur(klasor, pip=venv_kur, python_yolu=python_yolu)
        bildir("Komut başlatıcıları yazılıyor (araclar, pano, devir, bakim)…")
        kur.baslaticilari_yaz(klasor, bin_, None, python_yolu=python_yolu)
    except Exception:
        if yedek and kur.onceki_surume_don(klasor):
            bildir("Kurulum başarısız oldu; önceki çalışan sürüm geri yüklendi.")
        raise

    if path_ekle:
        bildir(f"PATH: {kur.path_guncelle(bin_, True)}")
    if os.name == "nt":
        if wt_profil:
            bildir(kur.wt_profili_yaz(bin_))
        if baslat_kisayol:
            bildir(kur.kisayol_yaz(kur.baslat_kisayolu(), klasor))
        if masaustu_kisayol:
            bildir(kur.kisayol_yaz(kur.masaustu_kisayolu(), klasor).replace("Başlat menüsüne", "Masaüstüne"))
    bildir("Kurulum tamamlandı.")
    return klasor


def kaldirma_yap(klasor: Path, *, path_temizle: bool = True, bildir=print) -> None:
    kur = kur_modulu()
    klasor = Path(klasor).resolve()
    ozel = klasor != kur.varsayilan_klasor().resolve()
    bin_ = kur.bin_klasoru(klasor, ozel)
    bildir(f"Kaldırılıyor: {klasor}")
    for b in kur.baslaticilar(bin_):
        if b.exists() and kur.bizim_mi(b):
            b.unlink()
    for alt in ("devir", "pano", "bakim", "asistanlar", "pencere", "venv", ".onceki-surum"):
        shutil.rmtree(klasor / alt, ignore_errors=True)
    for ad in (*kur.KOK_DOSYALARI, *kur.ESKI_DOSYALAR, "kurulum.json"):
        (klasor / ad).unlink(missing_ok=True)
    for bos in (klasor / "bin", klasor):
        try:
            bos.rmdir()
        except OSError:
            pass
    if os.name == "nt":
        kur.wt_profili_sil()
        kur.baslat_kisayolu().unlink(missing_ok=True)
        kur.masaustu_kisayolu().unlink(missing_ok=True)
    if path_temizle:
        bildir(f"PATH: {kur.path_guncelle(bin_, False)}")
    bildir("Kaldırıldı. Proje listeniz ve .git/devir kayıtlarınız korundu.")


def pencere_baslat(klasor: Path) -> None:
    """Kurulu Araçlar sohbet penceresini konsol göstermeden açar."""
    kur = kur_modulu()
    py = kur.venv_python(klasor)
    ek: dict = {}
    if os.name == "nt":
        pyw = py.with_name("pythonw.exe")
        hedef_py = pyw if pyw.is_file() else py
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        ek["startupinfo"] = si
        ek["creationflags"] = BAYRAK
    else:
        hedef_py = py
        ek["start_new_session"] = True
    subprocess.Popen(
        [str(hedef_py), str(klasor / "araclar.py"), "sohbet"],
        cwd=str(Path.home()),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        **ek,
    )


def arayuz_baslat() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox

    kur = kur_modulu()
    ortam = ortam_denetle()

    zemin, kart, yazi, soluk = "#101518", "#161d20", "#f5f3ed", "#a3b0b1"
    vurgu, vurgu_yazi, kenar = "#ff8250", "#22160f", "#2a3538"
    basari, uyari, hata = "#5ad9bc", "#ffc164", "#ff8e82"

    w = tk.Tk()
    w.title(f"Araçlar {SURUM} · Kurulum Sihirbazı")
    w.configure(bg=zemin, padx=26, pady=22)
    w.minsize(620, 560)
    w.geometry("660x600")
    if ico := simge_yolu():
        try:
            w.iconbitmap(default=str(ico))
        except tk.TclError:
            pass

    tk.Label(w, text=f"ARAÇLAR  ·  v{SURUM}", fg=vurgu, bg=zemin, font=("Segoe UI", 10, "bold")).pack(anchor="w")
    tk.Label(w, text="Kurulum ve Yönetim", fg=yazi, bg=zemin, font=("Segoe UI", 19, "bold")).pack(anchor="w", pady=(2, 4))
    tk.Label(w, text="Claude Code, Codex, Antigravity ve Ollama için yerel sohbet penceresi, Git panosu ve bakım merkezi.",
             fg=soluk, bg=zemin, font=("Segoe UI", 10), wraplength=600, justify="left").pack(anchor="w", pady=(0, 14))

    # Sistem gereksinimleri kartı
    durum_kart = tk.Frame(w, bg=kart, highlightbackground=kenar, highlightthickness=1, padx=14, pady=10)
    durum_kart.pack(fill="x", pady=(0, 14))
    py_bilgi = ortam["python"]
    py_metin = f"✓ Python {py_bilgi[0]}" if py_bilgi else "✗ Python 3.10+ bulunamadı (zorunlu)"
    git_metin = "✓ Git kurulu" if ortam["git"] else "⚠ Git bulunamadı (pano/devir için önerilir)"
    lg_metin = "✓ lazygit kurulu" if ortam["lazygit"] else "• lazygit yok (isteğe bağlı, pano kendi git ekranını kullanır)"
    tk.Label(durum_kart, text=py_metin, fg=basari if py_bilgi else hata, bg=kart, font=("Segoe UI", 10, "bold")).pack(anchor="w")
    tk.Label(durum_kart, text=git_metin, fg=basari if ortam["git"] else uyari, bg=kart, font=("Segoe UI", 9)).pack(anchor="w", pady=(2, 0))
    tk.Label(durum_kart, text=lg_metin, fg=basari if ortam["lazygit"] else soluk, bg=kart, font=("Segoe UI", 9)).pack(anchor="w", pady=(2, 0))
    if not py_bilgi:
        tk.Button(durum_kart, text="Python indir (python.org)", bg=kenar, fg=yazi, relief="flat", cursor="hand2",
                  font=("Segoe UI", 9), padx=10, pady=4,
                  command=lambda: webbrowser.open("https://www.python.org/downloads/")).pack(anchor="w", pady=(6, 0))

    # Kurulum klasörü
    tk.Label(w, text="Kurulum klasörü", fg=soluk, bg=zemin, font=("Segoe UI", 9)).pack(anchor="w")
    yol_satir = tk.Frame(w, bg=zemin)
    yol_satir.pack(fill="x", pady=(4, 12))
    klasor_var = tk.StringVar(value=str(kur.varsayilan_klasor()))
    yol_girdi = tk.Entry(yol_satir, textvariable=klasor_var, bg=kart, fg=yazi, insertbackground=yazi,
                         relief="flat", font=("Segoe UI", 10), highlightbackground=kenar, highlightthickness=1)
    yol_girdi.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

    def gozat():
        sec = filedialog.askdirectory(initialdir=klasor_var.get() or str(Path.home()))
        if sec:
            klasor_var.set(sec)

    tk.Button(yol_satir, text="Gözat…", bg=kart, fg=yazi, relief="flat", cursor="hand2",
              font=("Segoe UI", 10), padx=12, pady=5, highlightbackground=kenar, highlightthickness=1,
              command=gozat).pack(side="right")

    # Seçenekler
    sec_kart = tk.Frame(w, bg=zemin)
    sec_kart.pack(fill="x", pady=(0, 12))
    v_path = tk.BooleanVar(value=True)
    v_baslat = tk.BooleanVar(value=True)
    v_masaustu = tk.BooleanVar(value=True)
    v_wt = tk.BooleanVar(value=True)
    v_venv = tk.BooleanVar(value=True)

    secenekler = [
        (v_path, "Komutları kullanıcı PATH'ine ekle (araclar, pano, devir, bakim)"),
        (v_venv, "Terminal arayüzü (Textual) için ayrı Python ortamı kur (önerilir)"),
    ]
    if os.name == "nt":
        secenekler += [
            (v_baslat, "Başlat menüsüne Araçlar kısayolu ekle"),
            (v_masaustu, "Masaüstüne Araçlar kısayolu ekle"),
            (v_wt, "Windows Terminal'e pano profili ekle"),
        ]
    for deg, metin in secenekler:
        tk.Checkbutton(
            sec_kart, text=metin, variable=deg, bg=zemin, fg=yazi, selectcolor=kart,
            activebackground=zemin, activeforeground=yazi, font=("Segoe UI", 10), anchor="w",
        ).pack(fill="x", pady=1)

    # Canlı günlük
    gunluk = tk.Text(w, height=8, bg=kart, fg=soluk, font=("Consolas", 9), relief="flat",
                     highlightbackground=kenar, highlightthickness=1, state="disabled", wrap="word", padx=10, pady=8)
    gunluk.pack(fill="both", expand=True, pady=(4, 14))

    def log_yaz(metin: str):
        def ekle():
            gunluk.configure(state="normal")
            gunluk.insert("end", metin + "\n")
            gunluk.see("end")
            gunluk.configure(state="disabled")
        w.after(0, ekle)

    # Alt eylem çubuğu
    alt = tk.Frame(w, bg=zemin)
    alt.pack(fill="x")
    calisiyor = {"aktif": False}
    kurulu_hedef = {"yol": None}

    def dugme_durumu(aktif: bool):
        hal = "normal" if aktif else "disabled"
        kur_btn.configure(state="normal" if (aktif and py_bilgi) else "disabled")
        kaldir_btn.configure(state=hal)

    def kur_baslat():
        if calisiyor["aktif"] or not py_bilgi:
            return
        calisiyor["aktif"] = True
        dugme_durumu(False)
        ac_btn.pack_forget()
        log_yaz("--- Kurulum başlatılıyor ---")

        def calistir():
            try:
                hedef = kurulum_yap(
                    Path(klasor_var.get().strip()),
                    py_bilgi[1],
                    path_ekle=v_path.get(),
                    baslat_kisayol=v_baslat.get(),
                    masaustu_kisayol=v_masaustu.get(),
                    wt_profil=v_wt.get(),
                    venv_kur=v_venv.get(),
                    bildir=log_yaz,
                )
                kurulu_hedef["yol"] = hedef
                w.after(0, lambda: ac_btn.pack(side="right", padx=(0, 8)))
            except Exception as err:
                log_yaz(f"HATA: {err}")
                w.after(0, lambda mesaj=str(err): messagebox.showerror("Araçlar Kurulum", mesaj))
            finally:
                calisiyor["aktif"] = False
                w.after(0, lambda: dugme_durumu(True))

        threading.Thread(target=calistir, daemon=True).start()

    def kaldir_baslat():
        if calisiyor["aktif"]:
            return
        hedef = Path(klasor_var.get().strip())
        if not messagebox.askyesno("Araçlar Kaldır", f"{hedef} içindeki Araçlar kurulumu kaldırılsın mı?\nProje listeniz ve devir kayıtlarınız korunur."):
            return
        calisiyor["aktif"] = True
        dugme_durumu(False)
        ac_btn.pack_forget()
        log_yaz("--- Kaldırma başlatılıyor ---")

        def calistir():
            try:
                kaldirma_yap(hedef, path_temizle=True, bildir=log_yaz)
            except Exception as err:
                log_yaz(f"HATA: {err}")
                w.after(0, lambda mesaj=str(err): messagebox.showerror("Araçlar Kaldır", mesaj))
            finally:
                calisiyor["aktif"] = False
                w.after(0, lambda: dugme_durumu(True))

        threading.Thread(target=calistir, daemon=True).start()

    kaldir_btn = tk.Button(alt, text="Kaldır", bg=kart, fg=hata, relief="flat", cursor="hand2",
                           font=("Segoe UI", 10), padx=14, pady=8, command=kaldir_baslat)
    kaldir_btn.pack(side="left")

    kur_btn = tk.Button(alt, text="Kur / Güncelle", bg=vurgu, fg=vurgu_yazi, relief="flat", cursor="hand2",
                        font=("Segoe UI", 10, "bold"), padx=20, pady=8, command=kur_baslat,
                        state="normal" if py_bilgi else "disabled")
    kur_btn.pack(side="right")

    ac_btn = tk.Button(alt, text="Araçlar'ı Aç  →", bg=basari, fg="#071911", relief="flat", cursor="hand2",
                       font=("Segoe UI", 10, "bold"), padx=16, pady=8,
                       command=lambda: (pencere_baslat(kurulu_hedef["yol"]), w.destroy()))

    if "--test-ac" in sys.argv:
        w.after(150, w.destroy)
    w.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(arayuz_baslat())
