# MiniWin 7 v0.5.0

**Автор:** Мартинів Д. · **DMM_Studio Pro** · Україна, Львів · 2026

Мінімальний дистрибутив у стилі Windows 7 на основі Debian 12 (Bookworm) + XFCE + Wine + Calamares.
Це **не Windows**: сумісність із Windows-програмами забезпечує Wine (більшість програм, але не 100 %:
деякі драйверні/античіт/DRM-програми працювати не будуть).

## Що нового у 0.4.0
- Wine 32/64-біт (на amd64 — мультиархітектура wine32), winetricks, майстер «Сумісність з Windows»
  (шрифти MS, VC++, DirectX 9, DXVK, VKD3D, .NET, режим Win7/Win10), запуск .exe/.msi подвійним кліком.
- Драйвери: Xorg (усі відеодрайвери), Mesa/Vulkan, прошивки Wi-Fi/Bluetooth/GPU/звуку, мікрокод CPU,
  друк (CUPS + printer-driver-all), сканування (SANE), Bluetooth (BlueZ).
- Швидкодія: zram (zstd), earlyoom, preload, irqbalance, TLP, планувальники I/O (NVMe/SSD/HDD),
  sysctl-тюнінг, BBR, noatime, fstrim, /tmp у RAM, швидке завантаження (без wait-online),
  esync/fsync для Wine, ліміти файлів 524288, перемикач `miniwin-perf {max|balanced|battery}`.
- Інтерфейс Aero-стилю: власна xfwm4-тема MiniAero, «скляна» панель 40 px, орб «Пуск», Arc + Papirus.
- Повна конфігурація інсталятора Calamares (BIOS/UEFI, EFI fallback, видалення live-користувача),
  брендинг і слайдшоу.
- GitHub Actions: збірка обох ISO (amd64, i386) і публікація релізу за тегом `v*`.
- Автор у: Calamares, /etc/os-release, /etc/miniwin-release, «Про MiniWin 7», шпалерах, ISO-метаданих.

## Що нового у 0.5.0 (надійність завантаження та встановлення)
Знайдено за логами збірки й виправлено:
- додано `user-setup`, `live-boot`, `live-config` (без `user-setup` не створювався live-користувач і автовхід);
- додано `dbus-user-session`, `python3-yaml`, QML-модулі для Calamares (слайдшоу), `libgtk-3-bin`, `zstd`;
- повні конфіги Calamares (mount, partition, locale, keyboard, grubcfg, users…), очищення live-залишків після встановлення;
- прибрано `r8168-dkms` (відключав кращий вбудований r8169 для новіших мережевих карт).
Додано автотести (`tests/`, workflow **Test ISO**): структура ISO, завантаження як USB (BIOS/UEFI),
Live-вхід, повна інсталяція на віртуальний диск (розмітка → unsquashfs → GRUB → initramfs) і завантаження встановленої системи.
Запуск: *Actions → Test ISO → Run workflow* з ID запуску збірки.

## Встановлення з Windows (папка `windows/`)
`Setup.bat` → `MiniWin7-Setup.ps1`: перевіряє BIOS/UEFI та Secure Boot, перевіряє SHA256, склеює частини `.part00…`,
записує ISO на обрану USB-флешку (з подвійним підтвердженням) і пропонує перезавантаження в меню завантаження.
Скрипт не перевірявся на реальному Windows — спершу випробуйте на непотрібній флешці.
Інсталятор також доступний у самій системі: меню «Пуск» → «Встановити MiniWin 7».

## Що нового у 0.4.0 (зручність)
- **Гарячі клавіші Windows:** Win (меню), Win+E (файли), Win+R (виконати), Win+D/M (робочий стіл), Win+L (блокування), Win+↑/↓/←/→ (вікна), Win+T/Win+Enter (термінал/cmd), Win+P (екрани), Win+Pause (про систему), Ctrl+Shift+Esc (диспетчер задач), Ctrl+Alt+Del (вихід), PrtSc (знімок).
- **Командний рядок:** `cmd` (Wine) і PowerShell 7 (встановлюється з меню, лише 64-біт).
- **Вітальне вікно Live-сесії:** «Встановити MiniWin 7» або «Спробувати без встановлення».
- **Secure Boot:** shim/signed GRUB додано в установлювану систему amd64 (Live-флешка потребує вимкненого Secure Boot).

## Що нового у 0.3.0 (обладнання)
- **CPU:** мікрокод Intel і AMD, thermald/irqbalance, cpupower, режими живлення TLP (USB-автосон вимкнено для телефонів і донглів).
- **Старі ноутбуки (Lenovo G580/G585 та ін.):** Intel HD/AMD Radeon (radeon/amdgpu/nouveau/vesa), Wi-Fi Atheros/Broadcom (wl через DKMS + b43/brcmsmac)/Realtek/Ralink/MediaTek, LAN Realtek (r8169, r8168-dkms)/Broadcom/Qlogic, тачпад Synaptics/libinput, кардрідер, веб-камера, BIOS-завантаження (grub-pc) і UEFI.
- **NVIDIA Optimus:** за замовчуванням nouveau; `miniwin-nvidia-install` підбирає драйвер через nvidia-detect (Fermi → 390xx, Kepler → 470xx).
- **USB:** USB-LAN/модеми (usb-modeswitch), USB-тетеринг (rndis/cdc_ncm/ipheth), udev-правила для Android.
- **Android (Xiaomi Redmi Note 11S/10S, Poco та ін.):** MTP-файли (Thunar `mtp://`), adb/fastboot, scrcpy, встановлення APK подвійним кліком, USB-модем; програма «Телефон Android». iPhone: usbmuxd/ifuse.
- **«Драйвери та обладнання»:** `isenkram` автоматично доставляє відсутні прошивки.

## Складання
Рекомендовано GitHub Actions (вкладка *Actions → Build MiniWin 7 ISO → Run workflow*) або локально:
```bash
sudo apt install -y live-build debootstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin \
  grub-efi-ia32-bin mtools dosfstools rsync
sudo ./scripts/build.sh amd64     # або i386
```
Результат: `dist/MiniWin7-0.4.0-<arch>.iso` + `.sha256`. Перед складанням `filter-packages.sh`
(на хості Debian 12) перевіряє пакети: відсутні необов'язкові пропускаються, обов'язкові — помилка.

## Обмеження
- ISO у цьому середовищі не збирався та не тестувався у VM (немає доступу до дзеркал Debian) —
  перший прогін варто виконати в Actions і перевірити в QEMU/VirtualBox.
- Secure Boot не налаштовано (потрібен підписаний shim). Драйвери NVIDIA (proprietary) — окремо.
- Генерація графіки: `python3 -I scripts/gen-assets.py` (потрібен Pillow).
