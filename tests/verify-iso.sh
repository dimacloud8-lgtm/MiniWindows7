#!/usr/bin/env bash
# Статична перевірка готового ISO: завантажувальні записи, ядро/initrd, squashfs і ключові файли системи.
# Використання: tests/verify-iso.sh <файл.iso> [amd64|i386]
set -Eeuo pipefail
ISO="${1:?вкажіть ISO}"; ARCH="${2:-amd64}"
fail=0
ok()  { printf '  [OK]   %s\n' "$1"; }
bad() { printf '  [FAIL] %s\n' "$1"; fail=1; }

echo "== ${ISO}"
[[ -s "${ISO}" ]] && ok "файл існує ($(du -h "${ISO}" | cut -f1))" || { bad "ISO не знайдено"; exit 1; }

echo "== Завантажувальні записи (El Torito / гібридний MBR)"
et="$(xorriso -indev "${ISO}" -report_el_torito plain 2>&1 || true)"
grep -q "BIOS" <<<"${et}" && ok "BIOS-запис" || bad "немає BIOS-запису"
grep -q "UEFI" <<<"${et}" && ok "UEFI-запис" || bad "немає UEFI-запису"
sig="$(dd if="${ISO}" bs=1 skip=510 count=2 2>/dev/null | od -An -tx1 | tr -d " \n")"
[[ "${sig}" == "55aa" ]] && ok "гібридний MBR (підпис 55AA) — можна писати на флешку" || bad "немає MBR-підпису 55AA"

echo "== Файли на носії"
list="$(xorriso -indev "${ISO}" -find / -type f 2>/dev/null | tr -d "'")"
for pat in '^/live/vmlinuz' '^/live/initrd.img' '^/live/filesystem.squashfs$' '^/isolinux/isolinux.bin$|^/isolinux/live.cfg' '^/EFI/(boot|BOOT)/' '^/boot/grub/grub.cfg$'; do
  grep -Eq "${pat}" <<<"${list}" && ok "${pat}" || bad "відсутнє: ${pat}"
done

echo "== Вміст squashfs"
tmp="$(mktemp -d)"; trap 'rm -rf "${tmp}"' EXIT
xorriso -osirrox on -indev "${ISO}" -extract /live/filesystem.squashfs "${tmp}/fs.squashfs" >/dev/null 2>&1 || bad "не вдалось витягти squashfs"
sq="$(unsquashfs -ll "${tmp}/fs.squashfs" 2>/dev/null || true)"
need=(
  "usr/bin/calamares" "etc/calamares/settings.conf" "etc/calamares/modules/unpackfs.conf"
  "etc/calamares/branding/miniwin7/branding.desc" "etc/calamares/branding/miniwin7/show.qml"
  "usr/bin/wine" "usr/bin/winetricks" "usr/sbin/lightdm|usr/sbin/lightdm" "usr/bin/startxfce4"
  "usr/lib/live/config|lib/live/config" "var/lib/dpkg/info/user-setup.list" "var/lib/dpkg/info/live-config.list" "var/lib/dpkg/info/dbus-user-session.list" "usr/bin/xfce4-terminal"
  "usr/local/bin/miniwin-install" "usr/local/bin/miniwin-wine-setup" "usr/local/bin/miniwin-phone"
  "etc/miniwin-release" "usr/share/themes/MiniAero/xfwm4/themerc" "usr/share/miniwin7/start-orb.png"
  "usr/lib/grub/i386-pc" "etc/sysctl.d/99-miniwin-performance.conf" "etc/udev/rules.d/51-miniwin-android.rules"
)
[[ "${ARCH}" == "amd64" ]] && need+=("usr/lib/grub/x86_64-efi" "usr/bin/wine64|usr/lib/wine/wine64") || need+=("usr/lib/grub/i386-efi")
for n in "${need[@]}"; do
  if grep -Eq " squashfs-root/(${n})(/| |$)" <<<"${sq}"; then ok "${n}"; else bad "немає в системі: ${n}"; fi
done
grep -Eq " squashfs-root/boot/vmlinuz" <<<"${sq}" && ok "ядро в системі" || bad "немає ядра в системі"
grep -Eq " squashfs-root/etc/sudoers.d/live" <<<"${sq}" && echo "  [INFO] sudoers.d/live (очікувано відсутній у squashfs)" || true

echo
[[ ${fail} -eq 0 ]] && echo "ПІДСУМОК: ISO виглядає коректно" || { echo "ПІДСУМОК: знайдено проблеми"; exit 1; }
