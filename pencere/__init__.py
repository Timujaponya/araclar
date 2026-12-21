"""Sohbet penceresi: merkez.py (sohbetler, izinler, kayıt), sunucu.py (yerel sunucu), web/ (arayüz).

Pencere ile çekirdek yalnızca JSON iletileriyle konuşur: istekler Merkez.ISLEMLER'deki adlarla gider,
olaylar sözlük olarak akar. İletilere Python'a özgü nesne koyma; iki taraf ayrı ayrı değiştirilebilmeli.
"""
