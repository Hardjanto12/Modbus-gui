# modbus-gui — Agent Context Guide

Kontroler desktop (Tkinter + system tray `pystray`) dan web real-time (Flask `:6000` + SSE) untuk modul **Waveshare Modbus POE ETH Relay** (default `192.111.111.200:4196`, 8 channel). Berdiri sendiri di subnet lapangan `192.111.111.x` `[Inference: kontrol fisik relay/perangkat lapangan]`.

## Perintah Terverifikasi
- **Install deps**: `pip install -r requirements.txt` (`requirements.txt:L1-L5` — `pymodbus`, `flask`, `pystray`, `Pillow`, `pyinstaller`, tanpa pin versi).
- **Run aplikasi utama (GUI + Web Server `:6000`)**: `python app.py` (`app.py:L345-L391`; single-instance via Windows Mutex `WaveshareRelayController_SingleInstance_Mutex`).
- **Run diagnostik konektivitas & port relay**: `python diagnose.py` (`diagnose.py:L11-L84`; target hardcoded `192.111.111.200`).
- **Run GUI standalone lama (legacy)**: `python gui.py` (`gui.py:L147-L150` — tanpa web server & memakai API `pymodbus` lama; lihat jebakan).
- **Build `.exe` (PyInstaller)** `[Belum diverifikasi di env ini — pyinstaller tidak ada di PATH global]`:
  - `build.bat` atau `pyinstaller --clean -y RelayController.spec` → `dist/RelayController.exe` (`build.bat:L3`, `RelayController.spec:L4-L39`).
- **Unit test**: Tidak ada test suite otomatis di repositori.

## Aturan Wajib & Larangan
- **Wajib** gunakan `FramerType.RTU` pada `ModbusTcpClient` untuk Waveshare relay di port `4196` (`relay_controller.py:L56` — protokolnya RTU-over-TCP, bukan Modbus TCP standar).
- **Wajib** gunakan state cache (`self.channel_states[channel]`) saat `toggle_relay()` dan pertahankan mekanisme cooldown pasca-tulis (`_cooldown_duration = 2.0` dtk) agar poll latar belakang tidak membalik UI saat relay merespons lambat (`relay_controller.py:L31-L34, L113-L127, L182-L187`).
- **Wajib** jaga `datas=[('templates', 'templates')]` dan `hiddenimports=['pystray._win32']` di `RelayController.spec:L8-L9`, serta `_resource_path()` di `web_server.py:L14-L18` agar template Flask ditemukan saat dibundel PyInstaller.
- **Dilarang** membaca/menyalin isi `config.json` produksi ke dokumen (ambil nama kunci hanya dari `DEFAULT_CONFIG` di `app.py:L22-L38`).
- **Dilarang** memaparkan port Flask `:6000` ke jaringan tak tepercaya tanpa menambahkan autentikasi — semua endpoint kontrol relay fisik (`POST /api/relay/*/toggle`, `/set`, `/connect`, `/disconnect`) terbuka tanpa auth (`web_server.py:L34-L69, L84-L88`).

## Jebakan Tidak Terlihat dari Kode
- **Ketidakcocokan `gui.py` & `diagnose.py` terhadap `relay_controller.py`**: `relay_controller.py:L56, L68` memakai `framer=FramerType.RTU` dan parameter `device_id=` (`pymodbus` baru), sedangkan `diagnose.py:L29` & `gui.py:L67` tidak memakai `FramerType.RTU`, dan `gui.py:L79, L121, L125, L132` memakai parameter `slave=` (`pymodbus` versi lama).
- **`write_coil()` tidak mengecek `result.isError()`**: jika perangkat mengembalikan Modbus error response (tanpa exception), `toggle_relay()`/`set_relay()` tetap mengubah `channel_states` dan melaporkan sukses (`relay_controller.py:L118-L151`).
- **Koneksi putus tidak pernah terdeteksi oleh `_poll_loop()`**: seluruh exception poll diabaikan diam-diam (`except Exception: pass`) tanpa mengubah `self.connected = False` (`relay_controller.py:L174-L198`).
- **Tombol tutup jendela (`X`) tidak mematikan aplikasi**: `WM_DELETE_WINDOW` hanya meminimalkan ke system tray (`app.py:L373-L385`); keluar penuh hanya lewat menu tray `Quit` atau `Ctrl+Q`.
- **Edit IP/Port di GUI tidak disimpan ke `config.json`** (`app.py:L48-L68, L252-L278`), dan perubahan koneksi dari Web API (`/api/connect`, `/api/disconnect`) tidak menyinkronkan tombol Connect/Toggle di jendela desktop (`app.py:L333-L342`).
- **Jendela desktop terpotong untuk > 8 channel**: `master.geometry("420x520")` tidak bisa di-resize (`L100-L101`) dan `relay_canvas` tidak memiliki scrollbar (`L188-L197`).

## Jika Mengubah X, Baca File Y
| Perubahan | Wajib Baca Dulu |
|---|---|
| Komunikasi Modbus, lock, polling, atau cooldown channel | `docs/ARCHITECTURE.md`, `docs/DOMAIN.md`, `docs/RISKS.md`, `relay_controller.py` |
| Endpoint REST, SSE `/api/events`, atau halaman monitor web | `docs/ARCHITECTURE.md`, `docs/RISKS.md`, `web_server.py`, `templates/index.html` |
| Desktop GUI Tkinter, auto-connect, system tray, atau `config.json` | `docs/ARCHITECTURE.md`, `docs/RISKS.md`, `app.py` |
| Packaging `.exe` PyInstaller atau alat diagnostik | `RelayController.spec`, `build.bat`, `diagnose.py`, `gui.py` |

## Referensi Dokumen (Baca Saat Diperlukan)
- `docs/ARCHITECTURE.md` — baca saat menelusuri struktur modul, thread GUI/Flask/poll, REST/SSE API, atau packaging PyInstaller.
- `docs/DOMAIN.md` — baca saat mengubah protokol RTU-over-TCP, pemetaan indeks coil vs nama relay, aturan cooldown 2 detik, atau skema `config.json`.
- `docs/RISKS.md` — baca sebelum hardening keamanan port `:6000`, perbaikan penanganan error Modbus, atau kompatibilitas `pymodbus`.

## Pemeliharaan
- **Kode adalah sumber kebenaran** jika bertentangan dengan dokumen.
- Setiap perubahan pada alur, skema, perintah, atau integrasi **wajib** memperbarui `AGENTS.md`, `docs/` terkait, dan indeks root `../AGENTS.md` dalam task yang sama.
