#!/bin/sh
# Araçlar WSL / Linux / macOS kurulum betiği.
# Doğrudan depodan: ./kur.sh
# Tek satırla:      curl -fsSL https://raw.githubusercontent.com/Timujaponya/araclar/main/kur.sh | sh
set -eu

DAL="${ARACLAR_DAL:-main}"
KOMUT="yukle"
EK_ARGLAR=""

for arg in "$@"; do
  case "$arg" in
    --kaldir) KOMUT="kaldir" ;;
    *) EK_ARGLAR="$EK_ARGLAR $arg" ;;
  esac
done

PY=""
for aday in python3 python; do
  if command -v "$aday" >/dev/null 2>&1; then
    if "$aday" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
      PY="$aday"
      break
    fi
  fi
done

if [ -z "$PY" ]; then
  echo "Hata: Python 3.10 veya üzeri gerekli." >&2
  echo "Ubuntu/WSL kurulumu: sudo apt update && sudo apt install -y python3 python3-venv" >&2
  exit 1
fi

GECICI=""
temizle() {
  [ -n "$GECICI" ] && rm -rf "$GECICI"
}
trap temizle EXIT

BETIK_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd || true)"
if [ -n "$BETIK_DIR" ] && [ -f "$BETIK_DIR/kur.py" ]; then
  KOK="$BETIK_DIR"
else
  GECICI="$(mktemp -d)"
  ARSIV="$GECICI/araclar.tar.gz"
  URL="https://github.com/Timujaponya/araclar/archive/refs/heads/$DAL.tar.gz"
  echo "Araçlar indiriliyor ($DAL)..."
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$URL" -o "$ARSIV"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$ARSIV" "$URL"
  else
    echo "Hata: curl veya wget bulunamadı." >&2
    exit 1
  fi
  tar -xzf "$ARSIV" -C "$GECICI"
  KOK="$(find "$GECICI" -maxdepth 2 -name kur.py -exec dirname {} \; | head -n 1)"
  if [ -z "$KOK" ]; then
    echo "Hata: İndirilen arşivde kur.py bulunamadı." >&2
    exit 1
  fi
fi

# shellcheck disable=SC2086
exec "$PY" "$KOK/kur.py" "$KOMUT" --evet $EK_ARGLAR
