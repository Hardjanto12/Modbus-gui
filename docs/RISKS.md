# modbus-gui — Risiko Teknis & Operasional

- **Tanggal verifikasi**: `2026-12-03`
- **Git**: Branch `main`, commit `d3e57f7`

---

## CRITICAL

### 1. Kontrol Relay Fisik & Koneksi Target Tanpa Autentikasi pada `0.0.0.0:6000`
- **Bukti**: `app.py:L361-L367`; `web_server.py:L34-L69, L84-L88`.
- **Detail**: Server Flask mendengar di seluruh interface jaringan (`0.0.0.0:6000`) tanpa autentikasi, tanpa token CSRF, tanpa rate-limit, dan tanpa konfirmasi. Endpoint `POST /api/relay/<ch>/toggle` dan `/set` langsung memicu sakelar relay fisik; `POST /api/connect` mengizinkan klien mana pun mengarahkan koneksi Modbus ke IP/port arbitrer, dan `POST /api/disconnect` memutus koneksi aktif.
- **Dampak**: Pihak atau skrip tak berwenang di subnet LAN dapat menyalakan/mematikan perangkat keras lapangan secara tak sengaja maupun disengaja.
- **Mitigasi**: Tambahkan autentikasi (API key / Basic Auth / PIN operator), batasi host bind (`127.0.0.1` atau subnet khusus) dan nonaktifkan `/api/connect` arbitrer bila hanya dipakai memonitor satu relay tetap.

---

## HIGH

### 2. Return Value `write_coil()` Tidak Diperiksa (`isError()` Diabaikan)
- **Bukti**: `relay_controller.py:L118-L130, L140-L151`.
- **Detail**: Baik `toggle_relay()` maupun `set_relay()` memanggil `self._client.write_coil(...)` tanpa memeriksa `resp.isError()`. Pada `pymodbus`, respons error Modbus (mis. illegal address, device busy, timeout response tertentu) dikembalikan sebagai objek error alih-alih melempar exception.
- **Dampak**: Aplikasi tetap memperbarui `self.channel_states[channel]`, mengunci update hardware selama 2 detik (cooldown), dan mengembalikan `{"ok": true}` kepada pengguna meski relay fisik tidak berubah.
- **Mitigasi**: Periksa `if resp.isError(): return False, str(resp)` sebelum memperbarui `self.channel_states` dan `_cooldowns`.

### 3. Koneksi Putus Diam-Diam Diabaikan & Race Condition di `get_status()`
- **Bukti**: `relay_controller.py:L153-L172, L174-L198`.
- **Detail**:
  1. `_poll_loop()` menelan seluruh exception (`except Exception: pass`, `L188-L189`) dan tidak menghitung kegagalan beruntun untuk menandai `self.connected = False` atau melakukan auto-reconnect.
  2. `get_status()` (`L153-L172`) membaca `self.connected` dan mengiterasi `self.channel_states` tanpa mengambil `self._lock`, sementara `disconnect()` mereset `self.channel_states = []` di bawah lock.
- **Dampak**: Jika kabel LAN relay terputus atau modul Waveshare restart, UI desktop & web tetap tampil `Connected` dengan state lama; pemanggilan paralel `/api/status` atau SSE saat `disconnect()` berisiko mengembalikan state inkonsisten.
- **Mitigasi**: Lindungi `get_status()` dengan `self._lock`, tambahkan counter kegagalan poll beruntun (mis. 3–5x gagal → tandai terputus & jadwalkan reconnect).

### 4. Konversi `bool(state)` Keliru di `/api/relay/<ch>/set` & Desync UI Desktop vs Web
- **Bukti**: `web_server.py:L42-L50`; `app.py:L242, L264, L333-L342`.
- **Detail**:
  - `web_server.py:L45-L46` meneruskan `bool(state)` ke `set_relay()`: jika klien mengirim string `"false"` atau `"0"`, `bool("false")` bernilai `True` sehingga relay justru menyala.
  - `_poll_gui()` di `app.py:L333-L342` tidak menyinkronkan teks/state tombol `Connect`/`Disconnect` dan tombol `Toggle` apabila koneksi diubah melalui Web API (`/api/connect` / `/api/disconnect`).
  - `_auto_connect()` dan `_toggle_connection()` memanggil `controller.connect()` (timeout 5 dtk) langsung di main thread Tkinter sehingga membekukan jendela desktop saat relay offline.
- **Mitigasi**: Validasi tipe boolean ketat pada `/set`, sinkronkan seluruh state kontrol desktop pada `_poll_gui()`, dan pindahkan `connect()` ke background thread.

---

## MEDIUM

### 5. Drift API `pymodbus` & Framing RTU antara `relay_controller.py`, `diagnose.py`, dan `gui.py`
- **Bukti**: `relay_controller.py:L56, L68`; `diagnose.py:L29, L33`; `gui.py:L67, L79, L121, L125, L132`; `requirements.txt:L1-L5`.
- **Detail**: `requirements.txt` tidak mem-pin versi paket apa pun. `relay_controller.py` memakai `framer=FramerType.RTU` dan `device_id=` (`pymodbus` modern), sedangkan `diagnose.py` tidak menyetel `FramerType.RTU` (bisa gagal memverifikasi relay RTU-over-TCP di port `4196`), dan `gui.py` memakai parameter `slave=` (gagal di `pymodbus >= 3.10`) tanpa `FramerType.RTU`.
- **Dampak**: Instalasi ulang di PC baru rentan breaking change `pymodbus`, dan menjalankan `diagnose.py` atau `gui.py` dapat memberi hasil negatif palsu pada perangkat yang sebenarnya sehat.
- **Mitigasi**: Pin versi `requirements.txt`, tambahkan opsi/uji `FramerType.RTU` di `diagnose.py`, dan tandai atau arsipkan `gui.py` legacy.

### 6. Flask Dev Server untuk SSE Tak Terbatas & Keterbatasan Jaringan Offline
- **Bukti**: `web_server.py:L70-L88`; `templates/index.html:L8`; `app.py:L70-L79`.
- **Detail**:
  - Server WSGI development Flask dengan `threaded=True` membuka 1 thread permanen per klien SSE `/api/events` (`while True: time.sleep(1)`), tanpa mekanisme penghentian bersih saat shutdown.
  - `templates/index.html:L8` memuat Google Fonts dari internet (lambat/timeout di jaringan offline Nuctech), dan `get_local_ip()` (`app.py:L74`) menguji rute UDP ke `8.8.8.8:80` sehingga di subnet tanpa default gateway menampilkan `127.0.0.1`.
- **Dampak**: Tab browser yang menumpuk menghabiskan thread server dan halaman web lambat dimuat di LAN offline.
- **Mitigasi**: Hapus dependensi Google Fonts (pakai system font), gunakan Waitress/event stop pada stream SSE, dan deteksi IP lokal via interface LAN saat tidak ada rute internet.

---

## LOW

### 7. Keterbatasan Layout > 8 Channel, Default Port `/api/connect`, & Perubahan GUI Tidak Tersimpan
- **Bukti**: `app.py:L100-L101, L188-L197, L252-L278`; `web_server.py:L55-L58`.
- **Detail**: Jendela Tkinter berukuran tetap `420x520` tanpa scrollbar pada `relay_canvas` (channel ke-9 ke atas terpotong pada modul 16/32CH); perubahan IP/Port/Slave/Channels di GUI tidak ditulis kembali ke `config.json`; default `/api/connect` memakai `192.168.1.200:502` (berbeda dari default `app.py` `192.111.111.200:4196`).
- **Mitigasi**: Tambahkan scrollbar pada `relay_canvas`, selaraskan default `/api/connect` dengan `config.json`, dan sediakan tombol simpan konfigurasi.

---

## Area Belum Dibaca / Belum Diverifikasi

- `config.json` produksi (sengaja dilewati sesuai aturan secret/config).
- Perilaku aktual modul fisik Waveshare Modbus POE ETH Relay dan build `.exe` PyInstaller `[Belum diverifikasi di env ini]`.
