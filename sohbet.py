"""Yerel proje sohbetleri ve grafik çalışma alanı."""
import queue
import sqlite3
import sys
import threading
import tempfile
from contextlib import nullcontext
from degisiklik import Dosya
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

import baglanti
from pano import cekirdek

ADLAR = {"Codex": "codex", "Claude Code": "claude", "Antigravity": "antigravity"}
VARSAYILAN = "Varsayılan"
ZEMIN, YAN, KART = "#101720", "#161f2b", "#213044"
YAZI, SOLUK, VURGU = "#edf4fa", "#a6bad0", "#70e3c1"


def veritabani(yol):
    db = sqlite3.connect(yol)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS proje(yol TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS sohbet(id INTEGER PRIMARY KEY, yol TEXT, baslik TEXT);
    CREATE TABLE IF NOT EXISTS tur(id INTEGER PRIMARY KEY, sohbet INTEGER, ajan TEXT, model TEXT,
        mesaj TEXT, yanit TEXT DEFAULT '', durum TEXT DEFAULT 'yarım', oturum TEXT);
    CREATE INDEX IF NOT EXISTS tur_sohbet ON tur(sohbet,id);
    """)
    return db


def baglam(db, no):
    parcalar = []
    kalan = 16000
    for ajan, soru, cevap, durum in db.execute(
            "SELECT ajan,mesaj,yanit,durum FROM tur WHERE sohbet=? ORDER BY id DESC LIMIT 12", (no,)):
        parca = f"Kullanıcı: {soru}\n{ajan} ({durum}): {cevap}\n"
        parcalar.append(parca[-kalan:])
        kalan -= len(parca)
        if kalan <= 0:
            break
    return "".join(reversed(parcalar))


class Calisma:
    def __init__(self, pencere, db):
        self.p = pencere
        self.db = db
        self.kuyruk = queue.Queue()
        self.iptal = None
        self.sorgu = 0
        self.no = None
        self.yol = None
        self.taslaklar = {}
        self.dosya = self.geri = None
        pencere.title("Araçlar  ·  Sohbet")
        pencere.geometry("1080x720")
        pencere.minsize(780, 540)
        pencere.configure(bg=ZEMIN)
        pencere.option_add("*Font", "{Segoe UI} 10")
        stil = ttk.Style(pencere)
        stil.theme_use("clam")
        stil.configure("TCombobox", fieldbackground=KART, foreground=YAZI, background=KART,
                       arrowcolor=VURGU, bordercolor=KART, padding=6)
        stil.map("TCombobox", fieldbackground=[("readonly", KART)], foreground=[("readonly", YAZI)])
        sol = tk.Frame(pencere, bg=YAN, width=240, padx=16, pady=20)
        sol.pack(side="left", fill="y")
        sol.pack_propagate(False)
        self.etiket(sol, "ARAÇLAR", VURGU, 15)
        self.etiket(sol, "PROJE", SOLUK, 9)
        self.projeler = ttk.Combobox(sol, state="readonly")
        self.projeler.pack(fill="x")
        self.projeler.bind("<<ComboboxSelected>>", self.proje_sec)
        self.ekle = self.dugme(sol, "+  Klasör ekle", self.klasor)
        self.ekle.pack(fill="x", pady=8)
        self.yeni = self.dugme(sol, "+  Yeni sohbet", lambda: self.ac(None), True)
        self.yeni.pack(fill="x", pady=8)
        self.etiket(sol, "SOHBETLER", SOLUK, 9)
        self.liste = tk.Listbox(sol, bg=YAN, fg=YAZI, selectbackground=KART, selectforeground=VURGU,
                                exportselection=False, borderwidth=0, highlightthickness=0, activestyle="none")
        self.liste.pack(fill="both", expand=True)
        self.liste.bind("<<ListboxSelect>>", self.sec)
        sag = tk.Frame(pencere, bg=ZEMIN, padx=20, pady=14)
        sag.pack(fill="both", expand=True)
        self.baslik = self.etiket(sag, "Yeni sohbet", YAZI, 15)
        self.konum = self.etiket(sag, "", SOLUK, 9)
        ust = tk.Frame(sag, bg=ZEMIN)
        ust.pack(fill="x")
        self.ajan = ttk.Combobox(ust, values=list(ADLAR), state="readonly", width=15)
        self.ajan.current(0)
        self.ajan.pack(side="left")
        self.ajan.bind("<<ComboboxSelected>>", self.sorgula)
        self.yenile = self.dugme(ust, "Kota yenile", self.sorgula)
        self.yenile.pack(side="right")
        self.model = ttk.Combobox(ust, width=20)
        self.model.pack(side="left", expand=True, fill="x", padx=8)
        self.kota = self.etiket(sag, "", SOLUK, 9)
        self.kota.configure(justify="left")
        sag.bind("<Configure>", lambda e: self.kota.configure(wraplength=max(380, e.width-42)))
        self.durum = self.etiket(sag, "", SOLUK, 9, "bottom")
        satir = tk.Frame(sag, bg=ZEMIN)
        satir.pack(side="bottom", fill="x", pady=4)
        self.ek = self.dugme(satir, "Dosya düzenle", self.dosya_sec)
        self.ek.pack(side="left")
        self.geri_dugme = self.dugme(satir, "Geri al", self.geri_al)
        self.geri_dugme.pack(side="right")
        self.geri_dugme.config(state="disabled")
        self.hedef = tk.Label(satir, bg=ZEMIN, fg=SOLUK, anchor="w")
        self.hedef.pack(side="left", fill="x", expand=True, padx=8)
        alt = tk.Frame(sag, bg=KART, padx=10, pady=9)
        alt.pack(side="bottom", fill="x")
        self.gonder = self.dugme(alt, "Gönder", self.bas, True)
        self.gonder.pack(side="right", padx=5)
        self.girdi = tk.Text(alt, bg=KART, fg=YAZI, height=3, width=1, wrap="word", insertbackground=YAZI,
                             borderwidth=0, highlightthickness=0, undo=True)
        self.girdi.pack(fill="x", expand=True)
        self.girdi.bind("<Control-Return>", self.kisayol)
        alan = tk.Frame(sag, bg=ZEMIN)
        alan.pack(fill="both", expand=True, pady=8)
        self.metin = tk.Text(alan, bg=ZEMIN, fg=YAZI, wrap="word", spacing2=4, borderwidth=0,
                             width=1, height=1, highlightthickness=0, state="disabled", padx=4)
        kaydir = ttk.Scrollbar(alan, command=self.metin.yview)
        kaydir.pack(side="right", fill="y")
        self.metin.configure(yscrollcommand=kaydir.set)
        self.metin.pack(fill="both", expand=True)
        for tag, renk in (("sen", SOLUK), ("ajan", VURGU), ("uyari", "#ffca80")):
            self.metin.tag_configure(tag, foreground=renk, font=("Segoe UI", 10, "bold"), spacing1=10)
        self.p.protocol("WM_DELETE_WINDOW", self.kapat)
        self.projeleri_yukle()
        self.p.after(45, self.oku)

    def etiket(self, ata, yazi, renk, boy, taraf="top"):
        nesne = tk.Label(ata, text=yazi, bg=ata["bg"], fg=renk, anchor="w",
                         font=("Segoe UI", boy, "bold" if boy > 10 else "normal"))
        nesne.pack(side=taraf, fill="x", pady=5)
        return nesne

    def dugme(self, ata, yazi, komut, vurgu=False):
        return tk.Button(ata, text=yazi, command=komut, bg=VURGU if vurgu else KART,
                         fg=ZEMIN if vurgu else YAZI, activebackground="#a6f2da",
                         relief="flat", padx=10, pady=5, cursor="hand2")

    def projeleri_yukle(self, secilen=None):
        try:
            yollar = [str(Path(p.yerel).resolve()) for p in cekirdek.projeleri_oku() if p.yerel]
        except cekirdek.Hata as hata:
            messagebox.showwarning("Proje listesi", str(hata))
            yollar = []
        yollar.extend(r[0] for r in self.db.execute("SELECT yol FROM proje"))
        self.yollar = list(dict.fromkeys(yollar))
        self.projeler["values"] = [f"{Path(y).name}  ·  {y}" for y in self.yollar]
        if self.yollar:
            self.projeler.current(self.yollar.index(secilen) if secilen else 0)
            self.proje_sec()
        else:
            self.konum.config(text="Başlamak için soldan bir proje klasörü ekle.")
            self.gonder.config(state="disabled")

    def klasor(self):
        yol = filedialog.askdirectory(title="Güvendiğin proje klasörünü seç")
        if yol:
            yol = str(Path(yol).resolve())
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO proje VALUES (?)", (yol,))
            self.projeleri_yukle(yol)

    def proje_sec(self, olay=None):
        yol = self.yollar[self.projeler.current()]
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO proje VALUES (?)", (yol,))
        self.ac(None, yol)
        self.model.set(VARSAYILAN)
        self.model.config(values=[VARSAYILAN])
        self.sorgula()

    def sec(self, olay):
        if self.liste.curselection() and not self.iptal:
            self.ac(self.sohbetler[self.liste.curselection()[0]][0])

    def ac(self, no, yol=None, canli=False):
        if self.dosya:
            self.dosya_sec()
        if yol and yol != self.yol:
            self.geri = None
            self.geri_dugme.config(state="disabled")
        self.taslaklar[self.yol, self.no] = self.girdi.get("1.0", "end-1c")
        self.no, self.yol = no, yol or self.yol
        self.girdi.delete("1.0", "end")
        self.girdi.insert("1.0", self.taslaklar.get((self.yol, no), ""))
        self.girdi.edit_reset()
        self.konum.config(text=self.yol)
        self.sohbetler = self.db.execute("SELECT id,baslik FROM sohbet WHERE yol=? ORDER BY id DESC",
                                         (self.yol,)).fetchall()
        self.liste.delete(0, "end")
        self.baslik.config(text="Yeni sohbet")
        for i, (kimlik, ad) in enumerate(self.sohbetler):
            self.liste.insert("end", ad)
            if no == kimlik:
                self.liste.selection_set(i)
                self.baslik.config(text=ad)
        self.metin.config(state="normal")
        self.metin.delete("1.0", "end")
        self.metin.config(state="disabled")
        if no is None:
            self.yaz("Bu projede ne yapmak istiyorsun?\n", "ajan")
            self.yaz("Asistan ve model seç. Mesajın yalnızca Gönder'e bastığında iletilir.\n")
        for kimlik, ajan, model, soru, cevap, durum in self.db.execute(
                "SELECT id,ajan,model,mesaj,yanit,durum FROM tur WHERE sohbet=? ORDER BY id", (no,)):
            self.yaz("Sen\n", "sen")
            self.yaz(soru + "\n")
            self.yaz(f"{ajan}  ·  {model}\n", "ajan")
            if canli and kimlik == self.tur:
                continue
            self.yaz(cevap + "\n")
            if durum != "tamam":
                self.yaz(durum + "\n", "uyari")
        self.gonder.config(state="normal" if self.yol else "disabled")
        self.durum.config(text="Ctrl+Enter gönderir  ·  Geçmiş yerelde saklanır  ·  Hesap kotası kullanılır")
        self.girdi.focus_set()

    def yaz(self, metin, tag=""):
        self.metin.config(state="normal")
        self.metin.insert("end", metin, tag)
        self.metin.see("end")
        self.metin.config(state="disabled")

    def sorgula(self, olay=None):
        if not self.yol:
            return
        self.sorgu += 1
        kimlik, ajan, yol = self.sorgu, ADLAR[self.ajan.get()], Path(self.yol)
        if olay or not self.model.get():
            self.model.config(values=[VARSAYILAN])
            self.model.set(VARSAYILAN)
        self.kota.config(text="Hesap ve model bilgileri alınıyor…")
        def sorgu():
            satirlar = []
            gruplar = {}
            def bilgi(*parca):
                satir = " ".join(parca)
                if satir.startswith("Model kataloğu:") or "\n" in satir:
                    return
                if "\t" in satir:
                    if "%" not in satir:
                        return
                    alan = satir.split("\t")
                    if len(alan) >= 3:
                        grup, sure, oran = alan[:3]
                        sure = {"Weekly Limit Remaining": "Haftalık", "Five Hour Limit Remaining": "5 saat"}.get(sure, sure)
                        zaman = ""
                        if len(alan) > 3 and alan[3]:
                            try:
                                zaman = datetime.fromisoformat(alan[3].replace("Z", "+00:00")).astimezone().strftime(" (%d.%m %H:%M)")
                            except ValueError:
                                pass
                        gruplar.setdefault(grup, []).append(f"{sure} kalan {oran}{zaman}")
                        return
                satirlar.append(satir)
            try:
                modeller = baglanti.durum(ajan, yol, bilgi)
                satirlar.extend(grup + "  ·  " + "  ·  ".join(kalan) for grup, kalan in gruplar.items())
                self.kuyruk.put(("bilgi", (kimlik, modeller, "\n".join(satirlar))))
            except Exception as hata:
                self.kuyruk.put(("bilgi", (kimlik, [], str(hata))))
        threading.Thread(target=sorgu, daemon=True).start()

    def dosya_sec(self):
        if self.dosya:
            self.dosya = None
            self.ek.config(text="Dosya düzenle")
            self.hedef.config(text="")
            return
        if not self.yol:
            messagebox.showinfo("Proje gerekli", "Önce bir proje klasörü seç.")
            return
        yol = filedialog.askopenfilename(initialdir=self.yol, title="Düzenleme önerisi için bir dosya seç")
        if yol:
            try:
                self.dosya = Dosya(self.yol, yol)
            except (OSError, ValueError) as hata:
                messagebox.showerror("Dosya seçilemedi", str(hata))
                return
            self.ek.config(text="Seçimi kaldır")
            self.hedef.config(text=self.dosya.yol.name + " · Yalnız öneri")
            self.girdi.focus_set()

    def incele(self, dosya, yanit):
        try:
            yeni, fark = dosya.oneri(yanit)
        except ValueError as hata:
            self.durum.config(text="Öneri uygulanamadı · Dosya değişmedi")
            messagebox.showwarning("Dosya değişmedi", str(hata))
            return
        kutu = tk.Toplevel(self.p)
        kutu.title("Değişikliği incele")
        kutu.geometry("860x560")
        kutu.configure(bg=ZEMIN, padx=15, pady=12)
        kutu.transient(self.p)
        kutu.wait_visibility()  # Linux'ta görünmeyen pencere odağı alamaz
        kutu.grab_set()
        def vazgec(olay=None):
            self.durum.config(text="Vazgeçildi · Dosya değişmedi")
            kutu.destroy()
        kutu.bind("<Escape>", vazgec)
        kutu.protocol("WM_DELETE_WINDOW", vazgec)
        self.etiket(kutu, str(dosya.yol), YAZI, 10)
        alt = tk.Frame(kutu, bg=ZEMIN)
        alt.pack(side="bottom", fill="x", pady=8)
        def uygula():
            try:
                dosya.yaz(dosya.eski, yeni)
            except (OSError, ValueError) as hata:
                messagebox.showerror("Uygulanamadı", str(hata), parent=kutu)
                return
            self.geri = (dosya, yeni)
            self.geri_dugme.config(state="normal")
            self.durum.config(text=f"{dosya.yol.name} güncellendi · Son işlem geri alınabilir")
            kutu.destroy()
        self.dugme(alt, "Vazgeç", vazgec).pack(side="left")
        self.dugme(alt, "Dosyaya uygula", uygula, True).pack(side="right")
        alan = tk.Text(kutu, bg=YAN, fg=YAZI, font=("Consolas", 10), wrap="char", borderwidth=0)
        kaydir = ttk.Scrollbar(kutu, command=alan.yview)
        kaydir.pack(side="right", fill="y")
        alan.configure(yscrollcommand=kaydir.set)
        alan.pack(fill="both", expand=True)
        alan.tag_configure("+", foreground=VURGU)
        alan.tag_configure("-", foreground="#ff9999")
        for satir in fark.splitlines():
            alan.insert("end", satir+"\n", satir[:1])
        alan.config(state="disabled")

    def geri_al(self):
        dosya, yeni = self.geri
        if messagebox.askyesno("Son düzenlemeyi geri al", str(dosya.yol)):
            try:
                dosya.yaz(yeni, dosya.eski)
            except (OSError, ValueError) as hata:
                messagebox.showerror("Geri alınamadı", str(hata))
                return
            self.geri = None
            self.geri_dugme.config(state="disabled")
            self.durum.config(text="Düzenleme geri alındı")

    def kisayol(self, olay):
        if not self.iptal:
            self.bas()
        return "break"

    def kilitle(self, aktif):
        self.ek.config(state="disabled" if aktif else "normal")
        self.geri_dugme.config(state="normal" if self.geri and not aktif else "disabled")
        for nesne in (self.projeler, self.ajan):
            nesne.config(state="disabled" if aktif else "readonly")
        for nesne in (self.model, self.ekle, self.yeni, self.liste, self.yenile, self.girdi):
            nesne.config(state="disabled" if aktif else "normal")
        self.gonder.config(text="Durdur" if aktif else "Gönder", state="normal")

    def bas(self):
        if self.iptal:
            self.iptal.set()
            self.gonder.config(state="disabled")
            self.durum.config(text="Durduruluyor…")
            return
        soru = self.girdi.get("1.0", "end").strip()
        if not soru or not self.yol:
            return
        yol = Path(self.yol)
        if not yol.is_dir():
            messagebox.showerror("Proje bulunamadı", str(yol))
            return
        ad, model = self.ajan.get(), self.model.get().strip() or VARSAYILAN
        onceki = baglam(self.db, self.no)
        if onceki and self.db.execute("SELECT 1 FROM tur WHERE sohbet=? AND ajan<>? LIMIT 1",
                                     (self.no, ad)).fetchone():
            if not messagebox.askyesno("Bağlam paylaşımı",
                    f"Bu sohbette başka bir asistanın mesajları var. Son {len(onceki)} karakteri {ad} ile paylaşarak devam edilsin mi?"):
                return
        istem = ("Önceki konuşma (bağlam):\n" + onceki + "\nYeni istek:\n" if onceki else "") + soru
        dosya = self.dosya
        if dosya:
            if not messagebox.askyesno("Dosya paylaşımı",
                    f"{dosya.yol}\n\nDosyanın tamamı {ad} ile paylaşılacak. Yanıt yerel geçmişe kaydedilecek. Gönderilsin mi?"):
                return
            istem += dosya.istem()
            soru = f"[{dosya.yol.name}] {soru}"
            self.dosya_sec()
        self.oneri_dosyasi = dosya
        with self.db:
            if not self.no:
                self.no = self.db.execute("INSERT INTO sohbet(yol,baslik) VALUES (?,?)",
                                          (self.yol, soru.splitlines()[0][:48])).lastrowid
                self.taslaklar.pop((self.yol, None), None)
            self.tur = self.db.execute("INSERT INTO tur(sohbet,ajan,model,mesaj) VALUES (?,?,?,?)",
                                       (self.no, ad, model, soru)).lastrowid
        self.girdi.delete("1.0", "end")
        self.ac(self.no, canli=True)
        self.iptal = threading.Event()
        self.kilitle(True)
        self.durum.config(text=f"{ad} yanıtı bekleniyor…")
        def calis():
            try:
                with (tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if dosya else nullcontext(yol)) as klasor:
                    for tur, veri in baglanti.akis(ADLAR[ad], Path(klasor), istem, None if model == VARSAYILAN else model, self.iptal):
                        if self.iptal.is_set():
                            break
                        self.kuyruk.put((tur, veri))
                durum = "Durduruldu" if self.iptal.is_set() else "tamam"
            except Exception as hata:
                durum = "Durduruldu" if self.iptal.is_set() else f"Hata · {hata}"
            self.kuyruk.put(("son", durum))
        threading.Thread(target=calis, daemon=True).start()

    def oku(self):
        with self.db:
            for _ in range(150):
                try:
                    tur, veri = self.kuyruk.get_nowait()
                except queue.Empty:
                    break
                if tur == "bilgi":
                    kimlik, modeller, bilgi = veri
                    if kimlik == self.sorgu:
                        self.model.config(values=[VARSAYILAN, *modeller])
                        self.kota.config(text=bilgi)
                elif tur == "metin":
                    self.yaz(veri)
                    self.durum.config(text="Yanıt geliyor…")
                    self.db.execute("UPDATE tur SET yanit=yanit||? WHERE id=?", (veri, self.tur))
                elif tur == "oturum":
                    self.db.execute("UPDATE tur SET oturum=? WHERE id=?", (veri, self.tur))
                elif tur == "son":
                    if self.iptal.is_set():
                        veri = "Durduruldu"
                    self.db.execute("UPDATE tur SET durum=? WHERE id=?", (veri, self.tur))
                    self.yaz("\n" if veri == "tamam" else "\n" + veri + "\n", "uyari")
                    self.iptal = None
                    self.kilitle(False)
                    self.durum.config(text="Tamamlandı" if veri == "tamam" else "Yanıt tamamlanmadı")
                    self.girdi.focus_set()
                    if veri == "tamam" and self.oneri_dosyasi:
                        yanit = self.db.execute("SELECT yanit FROM tur WHERE id=?", (self.tur,)).fetchone()[0]
                        self.p.after_idle(self.incele, self.oneri_dosyasi, yanit)
        self.p.after(45, self.oku)

    def kapat(self):
        if self.iptal:
            self.bas()
            self.p.after(150, self.kapat)
            return
        self.db.close()
        self.p.destroy()


def main():
    try:
        db = veritabani(baglanti.ozel_klasor(Path.home()/".config"/"araclar")/"sohbetler.sqlite3")
    except (RuntimeError, sqlite3.Error) as hata:
        print(f"Sohbet açılamadı. {hata}", file=sys.stderr)
        return 1
    pencere = tk.Tk()
    Calisma(pencere, db)
    pencere.mainloop()
    return 0
