"""Windows görev çubuğu simgesi (C57) ve Araçlar .ico üreticisi. Ek paket istemez."""
from __future__ import annotations

import ctypes
import os
import struct
import threading
import zlib
from pathlib import Path

WM_DESTROY, WM_CLOSE, WM_USER = 0x0002, 0x0010, 0x0400
WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
NIN_BALLOONUSERCLICK = WM_USER + 5

# index.html içindeki 40x40 Araçlar amblemi: mercan turuncu yuvarlak kare, koyu A şeritleri ve krem iç üçgen.
_TURUNCU = (255, 121, 70)
_KOYU = (22, 29, 34)
_KREM = (255, 241, 213)
_SOL_SERIT = ((5.0, 31.0), (17.0, 8.0), (24.0, 8.0), (12.0, 31.0))
_SAG_SERIT = ((15.0, 31.0), (18.8, 24.0), (25.0, 24.0), (21.9, 17.8), (25.6, 10.7), (36.0, 31.0))
_IC_UCGEN = ((15.0, 31.0), (18.8, 24.0), (25.0, 24.0), (28.4, 31.0))


def _icinde(x: float, y: float, cokgen: tuple[tuple[float, float], ...]) -> bool:
    ic = False
    n = len(cokgen)
    x1, y1 = cokgen[-1]
    for i in range(n):
        x2, y2 = cokgen[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            ic = not ic
        x1, y1 = x2, y2
    return ic


def _yuvarlak_karede(x: float, y: float) -> bool:
    if not (0.0 <= x <= 40.0 and 0.0 <= y <= 40.0):
        return False
    dx = max(11.0 - x, x - 29.0, 0.0)
    dy = max(11.0 - y, y - 29.0, 0.0)
    return dx * dx + dy * dy <= 121.0


def _rgba_piksel(boyut: int = 32, ornek: int = 4) -> bytes:
    """Araçlar amblemini boyut x boyut, yukarıdan aşağıya 32 bit RGBA baytlarına çizer."""
    olcek = 40.0 / boyut
    adim = olcek / ornek
    yarim = adim * 0.5
    payda = ornek * ornek
    cikti = bytearray(boyut * boyut * 4)
    konum = 0
    for py in range(boyut):
        y0 = py * olcek
        for px in range(boyut):
            x0 = px * olcek
            sr = sg = sb = sa = 0
            for sy in range(ornek):
                y = y0 + sy * adim + yarim
                for sx in range(ornek):
                    x = x0 + sx * adim + yarim
                    if not _yuvarlak_karede(x, y):
                        continue
                    sa += 1
                    if _icinde(x, y, _IC_UCGEN):
                        r, g, b = _KREM
                    elif _icinde(x, y, _SOL_SERIT) or _icinde(x, y, _SAG_SERIT):
                        r, g, b = _KOYU
                    else:
                        r, g, b = _TURUNCU
                    sr += r
                    sg += g
                    sb += b
            if sa:
                cikti[konum] = sr // sa
                cikti[konum + 1] = sg // sa
                cikti[konum + 2] = sb // sa
                cikti[konum + 3] = (sa * 255 + payda // 2) // payda
            konum += 4
    return bytes(cikti)


def simge_piksel(boyut: int = 32, ornek: int = 4) -> bytes:
    """Araçlar amblemini boyut x boyut, yukarıdan aşağıya 32 bit BGRA baytlarına çizer."""
    rgba = _rgba_piksel(boyut, ornek)
    cikti = bytearray(len(rgba))
    cikti[0::4] = rgba[2::4]
    cikti[1::4] = rgba[1::4]
    cikti[2::4] = rgba[0::4]
    cikti[3::4] = rgba[3::4]
    return bytes(cikti)


def png_baytlari(boyut: int = 256, ornek: int | None = None) -> bytes:
    """Standart sıkıştırılmış 32 bit RGBA PNG üretir (yüksek DPI görev çubuğu ve ICO için)."""
    ornek = ornek or (2 if boyut >= 128 else 4)
    rgba = _rgba_piksel(boyut, ornek)
    satir = boyut * 4
    ham = b"".join(b"\x00" + rgba[y * satir:(y + 1) * satir] for y in range(boyut))

    def parca(tur: bytes, veri: bytes) -> bytes:
        return struct.pack(">I", len(veri)) + tur + veri + struct.pack(">I", zlib.crc32(tur + veri) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + parca(b"IHDR", struct.pack(">IIBBBBB", boyut, boyut, 8, 6, 0, 0, 0))
            + parca(b"IDAT", zlib.compress(ham, 9))
            + parca(b"IEND", b""))


def _dib_simge(boyut: int) -> bytes:
    """Windows ICO ve CreateIconFromResourceEx için 32 bit BGRA BITMAPINFOHEADER + pikseller + AND maskesi."""
    ust = simge_piksel(boyut)
    satir = boyut * 4
    # BMP DIB satırları aşağıdan yukarıyadır
    ters = b"".join(ust[y * satir:(y + 1) * satir] for y in range(boyut - 1, -1, -1))
    maske_satir = ((boyut + 31) // 32) * 4
    maske = bytearray(maske_satir * boyut)
    for y in range(boyut):
        kaynak_y = boyut - 1 - y
        for x in range(boyut):
            if ust[(kaynak_y * boyut + x) * 4 + 3] == 0:
                maske[y * maske_satir + (x >> 3)] |= 0x80 >> (x & 7)
    baslik = struct.pack("<IiiHHIIiiII", 40, boyut, boyut * 2, 1, 32, 0, len(ters) + len(maske), 0, 0, 0, 0)
    return baslik + ters + bytes(maske)


def ico_baytlari(boyutlar: tuple[int, ...] = (16, 20, 24, 32, 40, 48, 64, 128, 256)) -> bytes:
    """Çok çözünürlüklü standart Windows .ico dosyası üretir (100/125/150/200% DPI + 128/256 PNG gömülü)."""
    resimler = [(b, png_baytlari(b) if b >= 128 else _dib_simge(b)) for b in boyutlar]
    girisler, veri = bytearray(), bytearray()
    baslangic = 6 + 16 * len(resimler)
    for b, icerik in resimler:
        olcu = 0 if b >= 256 else b
        girisler += struct.pack("<BBBBHHII", olcu, olcu, 0, 0, 1, 32, len(icerik), baslangic + len(veri))
        veri += icerik
    return struct.pack("<HHH", 0, 1, len(resimler)) + bytes(girisler) + bytes(veri)


def ico_yaz(yol: Path) -> Path:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(ico_baytlari())
    return yol


_PENCERE_SIMGELERI: list[int] = []


def gorev_cubugu_dpi() -> int:
    """Windows görev çubuğunun gerçek DPI değerini okur (100%=96, 125%=120, 150%=144, 200%=192)."""
    if os.name != "nt":
        return 96
    try:
        u = ctypes.WinDLL("user32", use_last_error=True)
        h = u.FindWindowW("Shell_TrayWnd", None)
        dpi = u.GetDpiForWindow(h) if h and hasattr(u, "GetDpiForWindow") else 0
        return int(dpi) if 72 <= dpi <= 480 else 96
    except (OSError, AttributeError):
        return 96


def _hicon_olustur(u, ornek, boyut: int):
    png = png_baytlari(boyut, ornek=4)
    simge = u.CreateIconFromResourceEx(png, len(png), True, 0x00030000, boyut, boyut, 0)
    if not simge:
        dib = _dib_simge(boyut)
        simge = u.CreateIconFromResourceEx(dib, len(dib), True, 0x00030000, boyut, boyut, 0)
    if not simge:
        simge = u.CreateIcon(ornek, 16, 16, 1, 32, bytes(32), simge_piksel(16))
    return simge


def pencere_simgesini_netlestir(basliklar: tuple[str, ...] = ("Araçlar", "TEST ·"), sure: float = 6.0) -> None:
    """Windows'ta açılan Edge --app penceresine gerçek görev çubuğu DPI'sında 1:1 net simge atar."""
    if os.name != "nt":
        return

    def uygula():
        import time
        from ctypes import wintypes as w
        try:
            u = ctypes.WinDLL("user32", use_last_error=True)
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.GetModuleHandleW.restype, k.GetModuleHandleW.argtypes = w.HMODULE, [w.LPCWSTR]
            u.CreateIcon.restype = w.HICON
            u.CreateIcon.argtypes = [w.HINSTANCE, ctypes.c_int, ctypes.c_int, w.BYTE, w.BYTE, ctypes.c_char_p, ctypes.c_char_p]
            u.CreateIconFromResourceEx.restype = w.HICON
            u.CreateIconFromResourceEx.argtypes = [ctypes.c_char_p, w.DWORD, w.BOOL, w.DWORD, ctypes.c_int, ctypes.c_int, w.UINT]
            u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
            u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
            u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
            u.IsWindowVisible.argtypes = [w.HWND]
            enum_t = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
            u.EnumWindows.argtypes = [enum_t, w.LPARAM]

            dpi = gorev_cubugu_dpi()
            buyuk_boy = max(32, min(128, round(32 * dpi / 96)))
            kucuk_boy = max(16, min(64, round(16 * dpi / 96)))
            ornek = k.GetModuleHandleW(None)
            h_buyuk = _hicon_olustur(u, ornek, buyuk_boy)
            h_kucuk = _hicon_olustur(u, ornek, kucuk_boy)
            if not h_buyuk:
                return
            _PENCERE_SIMGELERI.extend([h_buyuk, h_kucuk])
            WM_SETICON = 0x0080

            def bul():
                hedefler = []
                sinif_tampon = ctypes.create_unicode_buffer(64)
                ad_tampon = ctypes.create_unicode_buffer(256)

                def gez(hwnd, _):
                    if u.IsWindowVisible(hwnd):
                        u.GetClassNameW(hwnd, sinif_tampon, 64)
                        if sinif_tampon.value.startswith("Chrome_WidgetWin"):
                            u.GetWindowTextW(hwnd, ad_tampon, 256)
                            if any(ad_tampon.value.startswith(b) for b in basliklar):
                                hedefler.append(hwnd)
                    return True

                u.EnumWindows(enum_t(gez), 0)
                return hedefler

            son = time.monotonic() + sure
            bulundu = False
            while time.monotonic() < son:
                hedefler = bul()
                if hedefler:
                    for hwnd in hedefler:
                        u.SendMessageW(hwnd, WM_SETICON, 1, h_buyuk)  # ICON_BIG (görev çubuğu)
                        if h_kucuk:
                            u.SendMessageW(hwnd, WM_SETICON, 0, h_kucuk)  # ICON_SMALL (başlık çubuğu)
                    if bulundu:
                        return
                    bulundu = True
                    time.sleep(1.5)  # Edge kendi favicon yüklemesini bitirince bir kez daha uygula
                    continue
                time.sleep(0.25)
        except (OSError, AttributeError, ctypes.ArgumentError):
            pass

    threading.Thread(target=uygula, daemon=True, name="pencere-simge").start()


class SistemTepsisi:
    def __init__(self, baslik: str = "Araçlar", ac_islevi=None, cik_islevi=None):
        self.baslik, self.ac_islevi, self.cik_islevi = baslik, ac_islevi, cik_islevi
        self.durum, self.etkin = "hazır", False
        self._pencere = None
        self._ip = None
        self._hazir = threading.Event()

    def baslat(self) -> bool:
        if os.name != "nt":
            return False
        if not self.etkin:
            self._hazir.clear()
            self._ip = threading.Thread(target=self._calis, daemon=True, name="sistem-tepsisi")
            self._ip.start()
            self._hazir.wait(5)
        return self.etkin

    def durum_guncelle(self, yeni_durum: str) -> None:
        if yeni_durum == self.durum:
            return
        self.durum = yeni_durum
        if self.etkin:
            self._bildir(1)  # NIM_MODIFY

    def bildirim(self, baslik: str, metin: str) -> bool:
        """Simgeden bir kez Windows bildirimi gösterir."""
        if not self.etkin:
            return False
        self._veri.szInfoTitle, self._veri.szInfo, self._veri.dwInfoFlags = baslik[:63], metin[:255], 1  # NIIF_INFO
        self._veri.uFlags |= 0x10  # NIF_INFO
        try:
            return bool(self._bildir(1))
        finally:
            self._veri.uFlags &= ~0x10  # sonraki durum güncellemesi bildirimi yinelemesin

    def kapat(self) -> None:
        pencere, ip = self._pencere, self._ip
        if self.etkin and pencere:
            try:
                self._user32.PostMessageW(pencere, WM_CLOSE, 0, 0)
            except OSError:
                pass
        if ip and ip.is_alive() and threading.current_thread() is not ip:
            ip.join(timeout=2)
        self.etkin = False

    # --- Windows ---
    def _bildir(self, islem):
        self._veri.szTip = f"{self.baslik} · {self.durum}"[:127]
        return self._shell32.Shell_NotifyIconW(islem, ctypes.byref(self._veri))

    def _calis(self):
        try:
            self._kur()
        except (OSError, AttributeError, ctypes.ArgumentError):
            self.etkin = False
        finally:
            self._hazir.set()
        if not self.etkin:
            return
        from ctypes import wintypes
        ileti = wintypes.MSG()
        while self._user32.GetMessageW(ctypes.byref(ileti), None, 0, 0) > 0:
            self._user32.DispatchMessageW(ctypes.byref(ileti))
        self._bildir(2)  # NIM_DELETE
        self._user32.DestroyIcon(self._veri.hIcon)
        self._pencere = None
        self.etkin = False

    def _kur(self):
        from ctypes import wintypes as w
        u = self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        s = self._shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        sonuc = ctypes.c_ssize_t
        islev = ctypes.WINFUNCTYPE(sonuc, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

        class Sinif(ctypes.Structure):
            _fields_ = [("style", w.UINT), ("lpfnWndProc", islev), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", w.HINSTANCE), ("hIcon", w.HICON), ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH),
                        ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]

        class Veri(ctypes.Structure):
            _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT), ("uCallbackMessage", w.UINT),
                        ("hIcon", w.HICON), ("szTip", w.WCHAR * 128), ("dwState", w.DWORD), ("dwStateMask", w.DWORD),
                        ("szInfo", w.WCHAR * 256), ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                        ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", w.HICON)]

        k.GetModuleHandleW.restype, k.GetModuleHandleW.argtypes = w.HMODULE, [w.LPCWSTR]
        u.DefWindowProcW.restype, u.DefWindowProcW.argtypes = sonuc, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        u.CreateWindowExW.restype = w.HWND
        u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[ctypes.c_int] * 4, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
        u.CreateIcon.restype = w.HICON
        u.CreateIcon.argtypes = [w.HINSTANCE, ctypes.c_int, ctypes.c_int, w.BYTE, w.BYTE, ctypes.c_char_p, ctypes.c_char_p]
        u.CreateIconFromResourceEx.restype = w.HICON
        u.CreateIconFromResourceEx.argtypes = [ctypes.c_char_p, w.DWORD, w.BOOL, w.DWORD, ctypes.c_int, ctypes.c_int, w.UINT]
        u.GetSystemMetrics.restype, u.GetSystemMetrics.argtypes = ctypes.c_int, [ctypes.c_int]
        u.DestroyIcon.argtypes, u.DestroyWindow.argtypes, u.SetForegroundWindow.argtypes = [w.HICON], [w.HWND], [w.HWND]
        u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        u.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
        u.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
        u.CreatePopupMenu.restype, u.DestroyMenu.argtypes = w.HMENU, [w.HMENU]
        u.AppendMenuW.argtypes = [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]
        u.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID]
        u.UnregisterClassW.argtypes = [w.LPCWSTR, w.HINSTANCE]
        s.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(Veri)]

        def menu(pencere):
            m, yer = u.CreatePopupMenu(), w.POINT()
            u.AppendMenuW(m, 0, 1, "Araçlar’ı aç")
            u.AppendMenuW(m, 0, 2, "Kapat")
            u.GetCursorPos(ctypes.byref(yer))
            u.SetForegroundWindow(pencere)  # yoksa menü başka yere tıklanınca kapanmaz
            secim = u.TrackPopupMenu(m, 0x0100, yer.x, yer.y, 0, pencere, None)  # TPM_RETURNCMD
            u.DestroyMenu(m)
            return {1: self.ac_islevi, 2: self.cik_islevi}.get(secim)

        yeniden = u.RegisterWindowMessageW("TaskbarCreated")  # Explorer yeniden başlarsa simge kaybolur

        def isle(pencere, ileti, wp, lp):
            if ileti == WM_USER + 1:
                is_ = self.ac_islevi if lp in (WM_LBUTTONUP, NIN_BALLOONUSERCLICK) else menu(pencere) if lp == WM_RBUTTONUP else None
                if is_:
                    threading.Thread(target=is_, daemon=True).start()
                return 0
            if ileti == yeniden:
                self._bildir(0)
                return 0
            if ileti == WM_CLOSE:
                u.DestroyWindow(pencere)
                return 0
            if ileti == WM_DESTROY:
                u.PostQuitMessage(0)
                return 0
            return u.DefWindowProcW(pencere, ileti, wp, lp)

        ornek, ad = k.GetModuleHandleW(None), f"AraclarTepsi{id(self)}"
        self._isle = islev(isle)  # çöp toplayıcı almasın
        self._sinif = Sinif(lpfnWndProc=self._isle, hInstance=ornek, lpszClassName=ad)
        if not u.RegisterClassW(ctypes.byref(self._sinif)):
            raise ctypes.WinError(ctypes.get_last_error())
        self._pencere = u.CreateWindowExW(0, ad, self.baslik, 0, 0, 0, 0, 0, None, None, ornek, None)
        if not self._pencere:
            raise ctypes.WinError(ctypes.get_last_error())
        boyut = max(16, min(64, round(16 * gorev_cubugu_dpi() / 96)))  # görev çubuğu DPI'sında 1:1 net simge
        simge = _hicon_olustur(u, ornek, boyut)
        self._veri = Veri(cbSize=ctypes.sizeof(Veri), hWnd=self._pencere, uID=1, uFlags=1 | 2 | 4, uCallbackMessage=WM_USER + 1, hIcon=simge)
        self.etkin = bool(self._bildir(0))  # NIM_ADD
