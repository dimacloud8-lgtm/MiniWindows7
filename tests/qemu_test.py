#!/usr/bin/env python3
"""Автотести MiniWin 7 у QEMU. Автор: Мартинів Д., DMM_Studio Pro, Львів, 2026.

  qemu_test.py screen  --iso X.iso --firmware bios|uefi   # завантаження як з флешки: екран не порожній
  qemu_test.py live    --iso X.iso                        # Live: вхід, LightDM, Xorg, Calamares
  qemu_test.py install --iso X.iso --firmware bios|uefi   # розмітка + розгортання squashfs + GRUB + завантаження з диска

Залежності: qemu-system-x86, ovmf (для uefi), python3-pexpect, xorriso.
"""
from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time

import pexpect

KVM = os.access("/dev/kvm", os.W_OK)
CPU = ["-enable-kvm", "-cpu", "host"] if KVM else ["-cpu", "qemu64"]
SCALE = 1 if KVM else 4  # без KVM усе значно повільніше


def log(msg: str) -> None:
    print(f"[test] {msg}", flush=True)


def find_ovmf() -> tuple[str, str]:
    for code, vars_ in (
        ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
        ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd"),
        ("/usr/share/ovmf/OVMF.fd", "/usr/share/ovmf/OVMF.fd"),
    ):
        if os.path.exists(code):
            return code, vars_
    raise SystemExit("OVMF не знайдено (встановіть пакет ovmf)")


def firmware_args(fw: str, workdir: str) -> list[str]:
    if fw == "bios":
        return []
    code, vars_ = find_ovmf()
    vcopy = os.path.join(workdir, "OVMF_VARS.fd")
    if not os.path.exists(vcopy):
        shutil.copy(vars_, vcopy)
    return [
        "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
        "-drive", f"if=pflash,format=raw,file={vcopy}",
    ]


def extract_kernel(iso: str, workdir: str) -> tuple[str, str]:
    kdir = os.path.join(workdir, "live")
    os.makedirs(kdir, exist_ok=True)
    subprocess.run(["xorriso", "-osirrox", "on", "-indev", iso, "-extract", "/live", kdir],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    vm = sorted(glob.glob(os.path.join(kdir, "vmlinuz*")))[0]
    rd = sorted(glob.glob(os.path.join(kdir, "initrd.img*")))[0]
    return vm, rd


# ---------------------------------------------------------------- screen
def ppm_stats(path: str) -> tuple[int, float]:
    with open(path, "rb") as f:
        data = f.read()
    parts = data.split(b"\n", 3)
    px = parts[3] if len(parts) > 3 else b""
    seen, black, total = set(), 0, 0
    for i in range(0, len(px) - 2, 3 * 97):  # вибірка
        c = px[i:i + 3]
        seen.add(c)
        total += 1
        black += c == b"\x00\x00\x00"
    return len(seen), (black / total if total else 1.0)


def cmd_screen(a: argparse.Namespace) -> int:
    work = tempfile.mkdtemp()
    shot = os.path.join(work, "s.ppm")
    # ISO підключено як USB-накопичувач (імітація флешки)
    args = ["qemu-system-x86_64", *CPU, "-m", "3072", "-smp", "2", "-vga", "std",
            "-display", "none", "-monitor", "stdio", "-serial", "none",
            "-drive", f"if=none,id=usb,format=raw,readonly=on,file={a.iso}",
            "-device", "qemu-xhci", "-device", "usb-storage,drive=usb,bootindex=0",
            *firmware_args(a.firmware, work)]
    mon = pexpect.spawn(args[0], args[1:], encoding="utf-8", timeout=30)
    deadline = time.time() + 900 * SCALE
    best = (0, 1.0)
    pressed = False
    started = time.time()
    try:
        time.sleep(30 * SCALE)
        while time.time() < deadline:
            mon.sendline(f"screendump {shot}")
            time.sleep(5)
            if os.path.exists(shot):
                colors, black = ppm_stats(shot)
                best = max(best, (colors, 1 - black))
                log(f"кольорів={colors}, чорного={black:.0%}")
                if colors > 400 and black < 0.5:
                    log("ОК: на екрані графічне зображення (меню завантаження/робочий стіл)")
                    return 0
            if not pressed and time.time() - started > 120:
                log("ПОПЕРЕДЖЕННЯ: меню завантаження не стартувало саме — натискаю Enter")
                mon.sendline("sendkey ret")
                pressed = True
            time.sleep(25)
    finally:
        mon.close(force=True)
    log(f"ПОМИЛКА: екран залишився порожнім/без графіки (найкраще: {best})")
    return 1


# ---------------------------------------------------------------- serial helpers
class Console:
    def __init__(self, child: pexpect.spawn) -> None:
        self.c = child

    def login(self, user: str, pw: str, timeout: int) -> None:
        self.c.expect(r"login: ", timeout=timeout)
        self.c.sendline(user)
        self.c.expect(r"(?:[Pp]assword|Пароль): ", timeout=60)
        self.c.sendline(pw)
        self.c.expect(r"[\$#] ", timeout=120)
        self.c.sendline("export PS1='RDY> '; stty -echo 2>/dev/null; export LANG=C")
        self.c.expect("RDY> ", timeout=60)

    def run(self, cmd: str, timeout: int = 120) -> tuple[int, str]:
        self.c.sendline(f"{cmd}; echo __DO''NE_$?__")
        self.c.expect(r"__DONE_(\d+)__", timeout=timeout)
        code = int(self.c.match.group(1))
        out = self.c.before
        self.c.expect("RDY> ", timeout=30)
        return code, out.strip()


def serial_vm(extra: list[str], append: str | None, kernel: tuple[str, str] | None) -> pexpect.spawn:
    args = ["qemu-system-x86_64", *CPU, "-m", "3072", "-smp", "2", "-nographic", "-vga", "std",
            "-net", "nic", "-net", "user", *extra]
    if kernel and append is not None:
        args += ["-kernel", kernel[0], "-initrd", kernel[1], "-append", append]
    child = pexpect.spawn(args[0], args[1:], encoding="utf-8", timeout=600 * SCALE)
    child.logfile_read = sys.stdout
    return child


LIVE_APPEND = ("boot=live components username=miniwin hostname=miniwin7 locales=uk_UA.UTF-8 "
               "keyboard-layouts=us timezone=Europe/Kyiv console=ttyS0,115200n8 console=tty0")


# ---------------------------------------------------------------- live
def cmd_live(a: argparse.Namespace) -> int:
    work = tempfile.mkdtemp()
    kern = extract_kernel(a.iso, work)
    child = serial_vm(["-cdrom", a.iso, "-boot", "d"], LIVE_APPEND, kern)
    con = Console(child)
    failures: list[str] = []
    try:
        con.login("miniwin", "live", 1500 * SCALE)
        checks = {
            "live-користувач miniwin існує": "id miniwin",
            "LightDM запущено": "systemctl is-active lightdm",
            "Xorg працює": "pgrep -x Xorg",
            "Calamares встановлено": "command -v calamares",
            "Wine встановлено": "wine --version",
            "інсталятор запускається без пароля (sudo)": "sudo -n true",
            "os-release містить MiniWin": "grep -q MiniWin /etc/os-release",
            "файл автора": "grep -q 'Мартинів' /etc/miniwin-release",
            "мова за замовчуванням uk_UA": "locale -a | grep -qi uk_UA",
            "NetworkManager активний": "systemctl is-active NetworkManager",
            "zram/swap налаштовано": "test -f /etc/default/zramswap",
        }
        for name, cmd in checks.items():
            code, out = con.run(cmd, 180)
            log(f"{'OK  ' if code == 0 else 'FAIL'} {name} {out[-80:] if code else ''}")
            if code:
                failures.append(name)
        # Calamares: завантаження конфігурації без GUI (offscreen); шукаємо фатальні помилки модулів/брендингу
        con.run("sudo -n env QT_QPA_PLATFORM=offscreen timeout 40 calamares -d >/tmp/cal.log 2>&1; true", 120)
        _, cal = con.run("grep -Ei 'error|cannot|failed|not found' /tmp/cal.log | head -30", 60)
        log("Calamares (помилки у журналі, якщо є):\n" + cal)
        fatal = ("Cannot find branding", "Failed to load module", "Could not load module", "No configuration for module",
                 "Branding component not found", "Cannot load module")
        for f in fatal:
            if f.lower() in cal.lower():
                failures.append(f"Calamares: {f}")
        _, failed = con.run("systemctl --failed --no-legend | head -20", 60)
        log("Невдалі сервіси:\n" + failed)
        con.run("sudo poweroff", 30)
    except (pexpect.TIMEOUT, pexpect.EOF) as e:
        log(f"ПОМИЛКА: {type(e).__name__} — система не дійшла до входу/відповіді")
        return 1
    finally:
        child.close(force=True)
    if failures:
        log("ПРОВАЛЕНО: " + "; ".join(failures))
        return 1
    log("ПРОЙДЕНО: Live-система працює")
    return 0


# ---------------------------------------------------------------- install
def cmd_install(a: argparse.Namespace) -> int:
    work = tempfile.mkdtemp()
    disk = os.path.join(work, "disk.qcow2")
    subprocess.run(["qemu-img", "create", "-f", "qcow2", disk, "20G"], check=True, stdout=subprocess.DEVNULL)
    kern = extract_kernel(a.iso, work)
    uefi = a.firmware == "uefi"
    fw = firmware_args(a.firmware, work)
    drive = ["-drive", f"file={disk},if=virtio,format=qcow2"]

    # ---- фаза 1: Live -> «інсталяція» (ті самі кроки, що виконує Calamares)
    child = serial_vm(["-cdrom", a.iso, "-boot", "d", *drive, *fw], LIVE_APPEND, kern)
    con = Console(child)
    try:
        con.login("miniwin", "live", 1500 * SCALE)
        steps: list[tuple[str, str, int]] = []
        if uefi:
            steps += [
                ("розмітка GPT+ESP", "sudo parted -s /dev/vda mklabel gpt mkpart ESP fat32 1MiB 301MiB set 1 esp on "
                                     "mkpart root ext4 301MiB 100% && sudo partprobe /dev/vda && sleep 3", 120),
                ("форматування ESP", "sudo mkfs.vfat -F32 /dev/vda1", 60),
                ("форматування root", "sudo mkfs.ext4 -F /dev/vda2", 120),
                ("монтування", "sudo mount /dev/vda2 /mnt && sudo mkdir -p /mnt/boot/efi && sudo mount /dev/vda1 /mnt/boot/efi", 60),
            ]
        else:
            steps += [
                ("розмітка MBR", "sudo parted -s /dev/vda mklabel msdos mkpart primary ext4 1MiB 100% set 1 boot on && sudo partprobe /dev/vda && sleep 3", 120),
                ("форматування root", "sudo mkfs.ext4 -F /dev/vda1", 120),
                ("монтування", "sudo mount /dev/vda1 /mnt", 60),
            ]
        root = "/dev/vda2" if uefi else "/dev/vda1"
        steps += [
            ("розгортання squashfs (unpackfs)",
             "sudo unsquashfs -f -d /mnt /run/live/medium/live/filesystem.squashfs", 3600 * SCALE),
            ("bind-монтування", "for d in dev proc sys run; do sudo mount --bind /$d /mnt/$d; done", 60),
            ("fstab", f"echo \"UUID=$(sudo blkid -s UUID -o value {root}) / ext4 defaults,noatime 0 1\" | sudo tee /mnt/etc/fstab", 30),
            ("користувач (модуль users)",
             "sudo chroot /mnt useradd -m -s /bin/bash -G sudo,audio,video,plugdev tester && "
             "echo tester:test | sudo chroot /mnt chpasswd", 60),
            ("видалення live-користувача (removeuser)",
             "sudo chroot /mnt userdel -r miniwin; sudo rm -f /mnt/etc/sudoers.d/live*", 60),
            ("консоль для тесту", "echo 'GRUB_CMDLINE_LINUX_DEFAULT=\"console=ttyS0,115200 console=tty0\"' | "
                                  "sudo tee /mnt/etc/default/grub.d/zz-test.cfg", 30),
            ("initramfs", "sudo chroot /mnt update-initramfs -u -k all", 900 * SCALE),
        ]
        if uefi:
            steps += [("GRUB (UEFI)", "sudo chroot /mnt grub-install --target=x86_64-efi --efi-directory=/boot/efi "
                                      "--bootloader-id=MiniWin7 --removable --no-nvram --no-uefi-secure-boot", 300 * SCALE)]
        else:
            steps += [("GRUB (BIOS)", "sudo chroot /mnt grub-install --target=i386-pc /dev/vda", 300 * SCALE)]
        steps += [("grub.cfg", "sudo chroot /mnt update-grub", 300 * SCALE), ("синхронізація", "sync", 120)]
        for name, cmd, to in steps:
            code, out = con.run(cmd, to)
            log(f"{'OK  ' if code == 0 else 'FAIL'} {name}")
            if code:
                log(out[-1500:])
                return 1
        con.run("sudo poweroff", 30)
        child.expect(pexpect.EOF, timeout=180)
    except (pexpect.TIMEOUT, pexpect.EOF) as e:
        log(f"ПОМИЛКА на етапі встановлення: {type(e).__name__}")
        return 1
    finally:
        child.close(force=True)

    # ---- фаза 2: завантаження ВСТАНОВЛЕНОЇ системи з диска (без ISO)
    child = serial_vm([*drive, "-boot", "c", *fw], None, None)
    con = Console(child)
    failures: list[str] = []
    try:
        con.login("tester", "test", 1500 * SCALE)
        checks = {
            "система завантажилась з диска": "findmnt -n / | grep -q vda",
            "os-release: MiniWin 7": "grep -q MiniWin /etc/os-release",
            "live-користувача немає": "! id miniwin",
            "LightDM увімкнено": "systemctl is-enabled lightdm",
            "Wine працює": "wine --version",
            "ядро запущене": "uname -r",
        }
        for name, cmd in checks.items():
            code, out = con.run(cmd, 180)
            log(f"{'OK  ' if code == 0 else 'FAIL'} {name} {out[-60:] if code else ''}")
            if code:
                failures.append(name)
        con.run("sudo poweroff", 30)
    except (pexpect.TIMEOUT, pexpect.EOF) as e:
        log(f"ПОМИЛКА: встановлена система не завантажилась до входу ({type(e).__name__})")
        return 1
    finally:
        child.close(force=True)
    if failures:
        log("ПРОВАЛЕНО: " + "; ".join(failures))
        return 1
    log(f"ПРОЙДЕНО: встановлення ({a.firmware}) і завантаження встановленої системи")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("screen", "live", "install"):
        p = sub.add_parser(n)
        p.add_argument("--iso", required=True)
        p.add_argument("--firmware", choices=["bios", "uefi"], default="bios")
    a = ap.parse_args()
    return {"screen": cmd_screen, "live": cmd_live, "install": cmd_install}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
