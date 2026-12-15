# modbus-gui — Arsitektur Sistem

- **Tanggal verifikasi**: `2026-12-03`
- **Git**: Branch `main`, commit `d3e57f7` (clean)
- **Stack**: Python 3, `pymodbus`, Flask (`:6000`), Tkinter (stdlib), `pystray`, `Pillow`, PyInstaller (`RelayController.spec`)

---

## 1. Inventaris Modul & Path Kunci

| Path | Peran | Detail Kunci |
|---|---|---|
| `app.py` | Entry point utama (391 baris) | Windows Named Mutex single-instance, loader `config.json`, launcher thread Flask `:6000`, GUI Tkinter + minimize-to-tray (`pystray`). |
| `relay_controller.py` | Inti komunikasi Modbus ber-lock (198 baris) | `RelayController` (`ModbusTcpClient` + `FramerType.RTU`), thread polling 1 dtk, cache `channel_states`, cooldown 2 dtk. |
| `web_server.py` | Web server Flask & SSE (88 baris) | `create_app(controller)`, REST API kontrol relay & koneksi, stream SSE `/api/events`, helper `_resource_path()` untuk PyInstaller `_MEIPASS`. |
| `templates/index.html` | Antarmuka Web Live Monitor (377 baris) | Single-file HTML/CSS/JS; berlangganan `EventSource('/api/events')`, merender kartu relay & tombol `TOGGLE`. |
| `diagnose.py` | Utilitas CLI diagnostik jaringan/Modbus (84 baris) | Ping ICMP, scan 8 port TCP umum, dan uji `read_coils` pada `slave_id` `1/0/255`. |
| `gui.py` | Prototipe GUI Tkinter lama (150 baris) | Versi awal sebelum pemisahan `RelayController` + Flask; tidak dipanggil oleh `app.py` maupun `RelayController.spec`. |
| `RelayController.spec`, `build.bat` | Packaging Windows `.exe` (`console=False`) | Output `dist/RelayController.exe` dengan `templates/` terbundel dan hidden import `pystray._win32`. |

---

## 2. Konfigurasi Runtime (`config.json`)

Lokasi file ditentukan `get_config_path()` (`app.py:L41-L45`): di samping `.exe` saat frozen (`sys.frozen`), atau di direktori `app.py` saat development. Jika belum ada, `load_config()` (`L48-L67`) membuatnya otomatis dari `DEFAULT_CONFIG` (`L22-L38`). Daftar nama kunci (tanpa membaca isi file produksi):
- `web_port` (default `6000`)
- `relay_ip` (default `192.111.111.200`)
- `relay_port` (default `4196`)
- `slave_id` (default `1`)
- `num_channels` (default `8`)
- `relay_names` (map string `"1".."N"` → label tampilan tombol/kartu)

---

## 3. Alur Data & Endpoint API

```text
                        ┌────────────────────────────────────┐
Desktop Tkinter (app.py)┼─► Shared RelayController (in-mem)  ◄── Flask HTTP/SSE (:6000)
  • auto-connect (500ms)│    • threading.Lock                │    • GET  / (index.html)
  • _poll_gui (500ms)   │    • _poll_loop thread (1s)        │    • GET  /api/status
  • pystray thread      │    • ModbusTcpClient(RTU, :4196)   │    • GET  /api/events (SSE 1s)
                        └───────────────┬────────────────────┘    • POST /api/relay/<ch>/toggle
                                        │ TCP (RTU-over-TCP)      • POST /api/relay/<ch>/set
                                        ▼                         • POST /api/connect
                         Waveshare POE ETH Relay                  • POST /api/disconnect
                           (192.111.111.200:4196)
```

### Detail Endpoint Web (`web_server.py:L26-L80`)
- `GET /`: menyajikan `templates/index.html`.
- `GET /api/status`: mengembalikan JSON `controller.get_status()` (`connected`, `ip`, `port`, `slave_id`, `num_channels`, `channels[]`).
- `GET /api/events`: stream `text/event-stream` (SSE) yang mengirim `json.dumps(controller.get_status())` tiap 1 detik.
- `POST /api/relay/<int:channel>/toggle`: memanggil `controller.toggle_relay(channel)` (channel 0-indexed).
- `POST /api/relay/<int:channel>/set`: membaca JSON `{"state": bool}` dan memanggil `controller.set_relay(channel, bool(state))`.
- `POST /api/connect` & `POST /api/disconnect`: membuka/menutup koneksi Modbus dari web (default fallback `ip="192.168.1.200"`, `port=502`).

---

## 4. Concurrency & Siklus Hidup Thread

Satu proses `app.py` menjalankan 3–4 thread bersama:
1. **Main thread (Tkinter)**: event loop UI + polling label status tiap `500 ms` (`_poll_gui`, `app.py:L333-L342`) + pemanggilan `connect()` / `toggle_relay()` secara sinkron.
2. **Daemon thread Flask (`web_server.py:L84-L88`)**: `app.run(host="0.0.0.0", port=web_port, threaded=True, use_reloader=False)`, membuat thread baru per koneksi HTTP dan per klien SSE aktif.
3. **Daemon thread `_poll_loop` (`relay_controller.py:L81-L83, L174-L198`)**: dibuat saat `connect()`, membaca semua coil tiap 1 detik di bawah `self._lock`, lalu memanggil callback `_on_status_change` (saat ini belum didaftarkan oleh `app.py` maupun `web_server.py`).
4. **Daemon thread `pystray` (`app.py:L304`)**: dibuat saat jendela diminimalkan ke system tray (`WM_DELETE_WINDOW` → `minimize_to_tray()`).

---

## 5. Integrasi Eksternal

- **Waveshare Modbus POE ETH Relay** (`192.111.111.200:4196`, TCP, framing RTU, timeout `5 dtk`): satu-satunya perangkat target eksternal.
- **Browser klien LAN** (`http://<local_ip>:6000`): komunikasi HTTP JSON & SSE; memuat stylesheet Google Fonts eksternal di `templates/index.html:L8` (tidak tersedia di LAN offline).
- **Isolasi terhadap sistem inti Nuctech**: tidak berinteraksi dengan `ServiceBPM`, `ServiceIDR`, `ServiceMDST`, maupun database Nuctech lainnya.

---

## 6. Area Belum Dibaca / Belum Diverifikasi

- `config.json` sengaja tidak dibaca sesuai aturan secret/config produksi (nama kunci diverifikasi dari `app.py:L22-L38`).
- Pengujian koneksi langsung terhadap perangkat fisik Waveshare `192.111.111.200:4196` dan build `build.bat` (`pyinstaller` tidak tersedia di `PATH` global) `[Belum diverifikasi di env ini]`.
