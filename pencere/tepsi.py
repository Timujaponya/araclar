"""Windows görev çubuğu simgesi (C57). Ek paket istemez; başka sistemde sessizce devre dışı kalır."""
from __future__ import annotations

import ctypes
import os
import threading

WM_DESTROY, WM_CLOSE, WM_USER = 0x0002, 0x0010, 0x0400
WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
SIMGE = ("0000000000000000", "0000000110000000", "0000000110000000", "0000001111000000", "0000001111000000",
         "0000011001100000", "0000011001100000", "0000110000110000", "0000110000110000", "0001111111111000",
         "0001111111111000", "0011000000001100", "0011000000001100", "0110000000000110", "0000000000000000",
         "0000000000000000")


class SistemTepsisi:
    def __init__(self, baslik: str = "Araçlar", ac_islevi=None, cik_islevi=None):
        self.baslik, self.ac_islevi, self.cik_islevi = baslik, ac_islevi, cik_islevi
        self.durum, self.etkin = "hazır", False
        self._pencere = None
        self._hazir = threading.Event()

    def baslat(self) -> bool:
        if os.name != "nt":
            return False
        if not self.etkin:
            self._hazir.clear()
            threading.Thread(target=self._calis, daemon=True).start()
            self._hazir.wait(5)
        return self.etkin

    def durum_guncelle(self, yeni_durum: str) -> None:
        if yeni_durum == self.durum:
            return
        self.durum = yeni_durum
        if self.etkin:
            self._bildir(1)  # NIM_MODIFY

    def kapat(self) -> None:
        if self.etkin and self._pencere:
            self._user32.PostMessageW(self._pencere, WM_CLOSE, 0, 0)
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
                is_ = self.ac_islevi if lp == WM_LBUTTONUP else menu(pencere) if lp == WM_RBUTTONUP else None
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
        # 32 bit BGRA: mavi zemin üzerine beyaz A
        renk = b"".join(b"\xff\xff\xff\xff" if p == "1" else b"\xd8\x62\x2b\xff" for satir in SIMGE for p in satir)
        simge = u.CreateIcon(ornek, 16, 16, 1, 32, bytes(32), renk)
        self._veri = Veri(cbSize=ctypes.sizeof(Veri), hWnd=self._pencere, uID=1, uFlags=1 | 2 | 4, uCallbackMessage=WM_USER + 1, hIcon=simge)
        self.etkin = bool(self._bildir(0))  # NIM_ADD
