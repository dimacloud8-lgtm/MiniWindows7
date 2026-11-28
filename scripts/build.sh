#!/usr/bin/env bash
# MiniWin 7 — складання Live/Install ISO. Автор: Мартинів Д., DMM_Studio Pro, Львів, Україна, 2026.
set -Eeuo pipefail

ARCH="${1:-}"
VERSION="0.5.2"
if [[ "${ARCH}" != "amd64" && "${ARCH}" != "i386" ]]; then
  echo "Usage: sudo $0 {amd64|i386}"; exit 2
fi
if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root: sudo $0 ${ARCH}"; exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${ROOT}/work/${ARCH}"
DIST="${ROOT}/dist"
mkdir -p "${WORK}" "${DIST}"
rm -rf "${WORK:?}/"*

# Конфігурація + архітектурні списки пакетів
cp -a "${ROOT}/config" "${WORK}/config"
cp -a "${ROOT}/config/package-lists-arch/${ARCH}/." "${WORK}/config/package-lists/"
rm -rf "${WORK}/config/package-lists-arch"
echo "${ARCH}" > "${WORK}/config/includes.chroot/etc/miniwin-arch"

# Скрипт мультиархітектури wine32 потрібен лише для amd64
[[ "${ARCH}" == "amd64" ]] || rm -f "${WORK}/config/hooks/normal/0050-wine32-multiarch.hook.chroot"

"${ROOT}/scripts/filter-packages.sh" "${ARCH}" "${WORK}/config/package-lists"

# Меню завантаження: автостарт через 5 с (за замовчуванням live-build чекає натискання клавіші) і брендинг
BL_SRC="/usr/share/live/build/bootloaders"
if [[ -d "${BL_SRC}" ]]; then
  cp -a "${BL_SRC}" "${WORK}/config/bootloaders"
  while IFS= read -r -d '' f; do
    sed -i -E 's/^([[:space:]]*)timeout[[:space:]]+[0-9]+/\1timeout 50/' "${f}"
    sed -i -E 's/^([[:space:]]*)set timeout=.*/\1set timeout=5/' "${f}"
    sed -i -E 's/^(menu title ).*/\1MiniWin 7 - DMM_Studio Pro/' "${f}"
  done < <(find "${WORK}/config/bootloaders" -type f \( -name '*.cfg' -o -name '*.cfg.in' \) -print0)
  # grub: якщо таймаут не заданий — додаємо
  for g in "${WORK}"/config/bootloaders/grub-*/config.cfg; do
    [[ -f "${g}" ]] && ! grep -q 'set timeout' "${g}" && printf 'set timeout=5\n' >> "${g}"
  done
  echo "[build] bootloaders: таймаут меню встановлено"
else
  echo "[build] ПОПЕРЕДЖЕННЯ: ${BL_SRC} не знайдено — меню лишається за замовчуванням"
fi

FLAVOUR="amd64"; [[ "${ARCH}" == "i386" ]] && FLAVOUR="686-pae"

cd "${WORK}"
lb config \
  --mode debian \
  --distribution bookworm \
  --architectures "${ARCH}" \
  --linux-flavours "${FLAVOUR}" \
  --binary-images iso-hybrid \
  --archive-areas "main contrib non-free non-free-firmware" \
  --debian-installer none \
  --apt-recommends false \
  --apt-indices false \
  --firmware-chroot true \
  --memtest none \
  --chroot-squashfs-compression-type zstd \
  --iso-application "MiniWin 7" \
  --iso-volume "MINIWIN7_${ARCH}" \
  --iso-publisher "DMM_Studio Pro; Martyniv D.; Lviv, Ukraine; 2026" \
  --iso-preparer "DMM_Studio Pro" \
  --bootappend-live "boot=live components username=miniwin hostname=miniwin7 locales=uk_UA.UTF-8 keyboard-layouts=us,ua keyboard-options=grp:alt_shift_toggle timezone=Europe/Kyiv" \
  --bootappend-live-failsafe "boot=live components username=miniwin hostname=miniwin7 locales=uk_UA.UTF-8 keyboard-layouts=us,ua timezone=Europe/Kyiv nomodeset noapic noapm nodma nomce nolapic nosmp nosplash vga=normal"

lb build

ISO="$(find . -maxdepth 1 -type f -name '*.iso' -print -quit)"
[[ -n "${ISO}" ]] || { echo "ISO was not produced."; exit 1; }
OUT="${DIST}/MiniWin7-${VERSION}-${ARCH}.iso"
cp "${ISO}" "${OUT}"
( cd "${DIST}" && sha256sum "$(basename "${OUT}")" > "$(basename "${OUT}").sha256" )
echo "Created: ${OUT}"
