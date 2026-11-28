#!/usr/bin/env bash
# Перевіряє доступність пакетів у Debian bookworm.
#  - списки *core*  : відсутній пакет => помилка;
#  - списки *extra* : відсутній пакет => видаляється з готового списку з попередженням.
# Використання: filter-packages.sh <arch> <каталог з package-lists>
set -Eeuo pipefail

ARCH="${1:?arch}"
DIR="${2:?dir}"

# shellcheck disable=SC1091
. /etc/os-release
if [[ "${VERSION_CODENAME:-}" != "bookworm" || "${ID:-}" != "debian" ]]; then
  echo "[filter] Хост не Debian 12 — перевірку пакетів пропущено."
  exit 0
fi

echo "[filter] Підготовка APT для ${ARCH}"
[[ "${ARCH}" != "$(dpkg --print-architecture)" ]] && dpkg --add-architecture "${ARCH}"
cat > /etc/apt/sources.list.d/miniwin-check.sources <<'SRC'
Types: deb
URIs: http://deb.debian.org/debian
Suites: bookworm
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
SRC
# Базове джерело образу debian:bookworm вже містить main — вимикаємо дублікат.
rm -f /etc/apt/sources.list.d/debian.sources
apt-get update -qq

# Пакет доступний, якщо є збірка для ARCH або він архітектурно-незалежний (Architecture: all).
# Пакет лише для архітектури хоста (напр. nvidia-detect на amd64) не підходить.
is_available() {
  apt-cache show --no-all-versions "$1:${ARCH}" >/dev/null 2>&1 && return 0
  apt-cache show --no-all-versions "$1" 2>/dev/null | grep -qx 'Architecture: all'
}

missing_core=0
while IFS= read -r -d '' file; do
  tmp="${file}.filtered"; : > "${tmp}"
  strict=1; [[ "${file}" == *extra* ]] && strict=0
  while IFS= read -r line; do
    pkg="${line%%#*}"; pkg="${pkg//[[:space:]]/}"
    if [[ -z "${pkg}" ]]; then printf '%s\n' "${line}" >> "${tmp}"; continue; fi
    if is_available "${pkg}"; then
      printf '%s\n' "${pkg}" >> "${tmp}"
    elif (( strict )); then
      echo "[filter] ПОМИЛКА: обов'язковий пакет відсутній: ${pkg} (${file##*/})" >&2
      missing_core=1
    else
      echo "[filter] ПОПЕРЕДЖЕННЯ: пакет пропущено: ${pkg}"
    fi
  done < "${file}"
  mv "${tmp}" "${file}"
done < <(find "${DIR}" -name '*.list.chroot' -print0)

exit "${missing_core}"
