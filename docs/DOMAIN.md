# modbus-gui — Domain & Aturan Bisnis

- **Tanggal verifikasi**: `2026-12-03`
- **Git**: Branch `main`, commit `d3e57f7`

---

## 1. Kontrak Hardware Modbus Waveshare

- **Transport & Framing (`relay_controller.py:L56`)**: menggunakan TCP socket (default port `4196`) dengan **Modbus RTU framing** (`FramerType.RTU`), bukan Modbus TCP MBAP standar.
- **Verifikasi Handshake Koneksi (`relay_controller.py:L66-L76`)**: koneksi TCP dianggap sah hanya jika uji baca awal `read_coils(0, count=1, device_id=slave_id)` berhasil tanpa error.
- **Pemetaan Alamat Coil vs Label Channel (`relay_controller.py:L155-L163`, `app.py:L213`)**:
  - Alamat Modbus coil & endpoint API `/api/relay/<channel>/*` berbasis **0-indexed** (`0` s.d. `num_channels - 1`).
  - Kunci `relay_names` pada `config.json` berbasis string **1-indexed** (`"1"` s.d. `"8"`, fallback `"Relay {i + 1}"`).

---

## 2. Aturan State Cache, Toggle, & Anti-Flicker Cooldown

Diterapkan di `relay_controller.py:L31-L34, L105-L151, L180-L187`:
- **Cached-state toggle**: `toggle_relay(channel)` membalik nilai `self.channel_states[channel]` di memori tanpa membaca ulang coil dari perangkat terlebih dahulu untuk menghindari race condition dengan `_poll_loop()`.
- **Global cooldown 2,0 detik**: setiap operasi `toggle_relay()` atau `set_relay()` menyetel stempel waktu `_cooldowns[i] = now` untuk **seluruh channel** (`0..num_channels-1`). Selama `now - _cooldowns[i] < 2.0` detik, hasil baca `_poll_loop()` tidak akan menimpa `self.channel_states[i]`, mencegah kedipan status UI akibat keterlambatan/error baca sesaat setelah penulisan coil.

---

## 3. Aturan Operasional Desktop

- **Single-instance Windows (`app.py:L346-L354`)**: hanya 1 instance `RelayController` diizinkan per host (ditegakkan via `CreateMutexW("WaveshareRelayController_SingleInstance_Mutex")`, error `183`).
- **Auto-connect & background persistence (`app.py:L112, L234-L250, L373-L386`)**: otomatis mencoba menyambung ke `config.json` 500 ms setelah jendela tampil (gagal secara diam-diam bila perangkat belum terjangkau); tombol tutup jendela (`X`) meminimalkan ke system tray agar web server `:6000` tetap berjalan di latar belakang.

---

## 4. Area Belum Dibaca / Belum Diverifikasi

- Fungsi fisik masing-masing channel relay (`1..8`) pada instalasi lapangan Nuctech `[Belum diverifikasi — nama asli ada di config.json produksi yang tidak dibaca]`.
