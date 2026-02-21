"""
Waveshare Modbus POE ETH Relay Controller
Main entry point — launches Desktop GUI + Web Server.
"""

import sys
import os
import json
import socket
import threading
import tkinter as tk
from tkinter import messagebox
import ctypes

import pystray
from PIL import Image, ImageDraw

from relay_controller import RelayController
from web_server import run_web_server


DEFAULT_CONFIG = {
    "web_port": 6000,
    "relay_ip": "192.111.111.200",
    "relay_port": 4196,
    "slave_id": 1,
    "num_channels": 8,
    "relay_names": {
        "1": "Custom Button 1",
        "2": "Custom Button 2",
        "3": "Custom Button 3",
        "4": "Custom Button 4",
        "5": "Custom Button 5",
        "6": "Custom Button 6",
        "7": "Custom Button 7",
        "8": "Custom Button 8"
    }
}


def get_config_path():
    """Get config.json path next to the exe (or script in dev mode)."""
    if getattr(sys, 'frozen', False):
        return os.path.join(os.path.dirname(sys.executable), "config.json")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def load_config():
    """Load config from config.json. Creates a default one if missing."""
    path = get_config_path()
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                cfg = json.load(f)
            merged = {**DEFAULT_CONFIG, **cfg}
            return merged
        except Exception as e:
            print(f"Warning: Failed to read config.json: {e}. Using defaults.")
            return dict(DEFAULT_CONFIG)
    else:
        try:
            with open(path, "w") as f:
                json.dump(DEFAULT_CONFIG, f, indent=4)
            print(f"Created default config at: {path}")
        except Exception:
            pass
        return dict(DEFAULT_CONFIG)


def get_local_ip():
    """Get the machine's LAN IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def create_tray_icon():
    """Generate a small relay-themed icon for the system tray."""
    img = Image.new("RGBA", (64, 64), (30, 30, 46, 255))
    draw = ImageDraw.Draw(img)
    # Draw a simple power symbol circle
    draw.ellipse([12, 12, 52, 52], outline=(137, 180, 250, 255), width=3)
    draw.line([32, 8, 32, 32], fill=(166, 227, 161, 255), width=3)
    return img


class App:
    def __init__(self, master, controller, config):
        self.master = master
        self.controller = controller
        self.config = config
        self.tray_icon = None

        master.title("Waveshare Relay Controller")
        master.geometry("420x520")
        master.resizable(False, False)
        master.configure(bg="#1e1e2e")

        self._build_ui()
        
        # Pass custom names to controller
        self.controller.relay_names = self.config.get("relay_names", {})
        
        self._poll_gui()

        # Auto-connect after the window is drawn
        self.master.after(500, self._auto_connect)

    # ─── UI Construction ───────────────────────────────────────

    def _build_ui(self):
        bg = "#1e1e2e"
        fg = "#cdd6f4"
        accent = "#89b4fa"
        entry_bg = "#313244"

        # ── Connection frame ──
        conn_frame = tk.LabelFrame(self.master, text=" Connection ", fg=accent,
                                   bg=bg, font=("Segoe UI", 10, "bold"),
                                   padx=10, pady=8)
        conn_frame.pack(fill="x", padx=16, pady=(12, 4))

        row0 = tk.Frame(conn_frame, bg=bg)
        row0.pack(fill="x")

        tk.Label(row0, text="IP:", fg=fg, bg=bg, font=("Segoe UI", 9)).pack(side="left")
        self.ip_entry = tk.Entry(row0, width=15, bg=entry_bg, fg=fg,
                                 insertbackground=fg, relief="flat",
                                 font=("Segoe UI", 9))
        self.ip_entry.insert(0, self.config["relay_ip"])
        self.ip_entry.pack(side="left", padx=(4, 12))

        tk.Label(row0, text="Port:", fg=fg, bg=bg, font=("Segoe UI", 9)).pack(side="left")
        self.port_entry = tk.Entry(row0, width=6, bg=entry_bg, fg=fg,
                                   insertbackground=fg, relief="flat",
                                   font=("Segoe UI", 9))
        self.port_entry.insert(0, str(self.config["relay_port"]))
        self.port_entry.pack(side="left", padx=(4, 0))

        row1 = tk.Frame(conn_frame, bg=bg)
        row1.pack(fill="x", pady=(6, 0))

        tk.Label(row1, text="Slave ID:", fg=fg, bg=bg, font=("Segoe UI", 9)).pack(side="left")
        self.slave_entry = tk.Entry(row1, width=4, bg=entry_bg, fg=fg,
                                    insertbackground=fg, relief="flat",
                                    font=("Segoe UI", 9))
        self.slave_entry.insert(0, str(self.config["slave_id"]))
        self.slave_entry.pack(side="left", padx=(4, 12))

        tk.Label(row1, text="Channels:", fg=fg, bg=bg, font=("Segoe UI", 9)).pack(side="left")
        self.ch_entry = tk.Entry(row1, width=4, bg=entry_bg, fg=fg,
                                 insertbackground=fg, relief="flat",
                                 font=("Segoe UI", 9))
        self.ch_entry.insert(0, str(self.config["num_channels"]))
        self.ch_entry.pack(side="left", padx=(4, 12))

        self.btn_connect = tk.Button(row1, text="Connect", width=10,
                                     bg="#a6e3a1", fg="#1e1e2e",
                                     activebackground="#94e2d5",
                                     font=("Segoe UI", 9, "bold"),
                                     relief="flat", cursor="hand2",
                                     command=self._toggle_connection)
        self.btn_connect.pack(side="right")

        # ── Status bar (web server URL) ──
        self.status_var = tk.StringVar()
        local_ip = get_local_ip()
        self.status_var.set(f"Web UI:  http://{local_ip}:{self.config['web_port']}")

        status_bar = tk.Label(self.master, textvariable=self.status_var,
                              fg="#a6adc8", bg="#181825",
                              font=("Segoe UI", 8), anchor="w",
                              padx=8, pady=4)
        status_bar.pack(fill="x", padx=16, pady=(4, 4))

        # ── Relay frame ──
        relay_outer = tk.LabelFrame(self.master, text=" Relays ", fg=accent,
                                    bg=bg, font=("Segoe UI", 10, "bold"),
                                    padx=10, pady=8)
        relay_outer.pack(fill="both", expand=True, padx=16, pady=(4, 12))

        # Scrollable canvas for relay rows
        self.relay_canvas = tk.Canvas(relay_outer, bg=bg, highlightthickness=0)
        self.relay_canvas.pack(fill="both", expand=True)

        self.relay_inner = tk.Frame(self.relay_canvas, bg=bg)
        self.relay_canvas.create_window((0, 0), window=self.relay_inner, anchor="nw")

        self.relay_labels = []
        self.relay_status = []
        self.relay_buttons = []
        self._build_relay_rows(self.config["num_channels"])

    def _build_relay_rows(self, num):
        bg = "#1e1e2e"
        fg = "#cdd6f4"

        for w in self.relay_inner.winfo_children():
            w.destroy()
        self.relay_labels.clear()
        self.relay_status.clear()
        self.relay_buttons.clear()

        for i in range(num):
            row = tk.Frame(self.relay_inner, bg=bg)
            row.pack(fill="x", pady=2)

            name_text = self.config.get("relay_names", {}).get(str(i+1), f"Relay {i+1}")
            lbl = tk.Label(row, text=name_text, fg=fg, bg=bg,
                           font=("Segoe UI", 9), width=16, anchor="w")
            lbl.pack(side="left")
            self.relay_labels.append(lbl)

            st = tk.Label(row, text="—", fg="#6c7086", bg=bg,
                          font=("Segoe UI", 9, "bold"), width=6)
            st.pack(side="left", padx=(8, 0))
            self.relay_status.append(st)

            btn = tk.Button(row, text="Toggle", width=8, state="disabled",
                            bg="#313244", fg="#6c7086",
                            disabledforeground="#45475a",
                            font=("Segoe UI", 8), relief="flat",
                            command=lambda ch=i: self._toggle_relay(ch))
            btn.pack(side="right", padx=(8, 0))
            self.relay_buttons.append(btn)

    # ─── Actions ───────────────────────────────────────────────

    def _auto_connect(self):
        """Auto-connect on startup using config values."""
        ip = self.config["relay_ip"]
        port = self.config["relay_port"]
        slave_id = self.config["slave_id"]
        num_ch = self.config["num_channels"]

        self._build_relay_rows(num_ch)
        success, error = self.controller.connect(ip, port, slave_id, num_ch)

        if success:
            self.btn_connect.config(text="Disconnect", bg="#f38ba8")
            for btn in self.relay_buttons:
                btn.config(state="normal", bg="#45475a", fg="#cdd6f4")
        else:
            # Silently fail auto-connect — user can manually connect via button
            print(f"Auto-connect failed: {error}")

    def _toggle_connection(self):
        if not self.controller.connected:
            ip = self.ip_entry.get().strip()
            try:
                port = int(self.port_entry.get().strip())
                slave_id = int(self.slave_entry.get().strip())
                num_ch = int(self.ch_entry.get().strip())
            except ValueError:
                messagebox.showerror("Error", "Port, Slave ID, and Channels must be numbers.")
                return

            self._build_relay_rows(num_ch)
            success, error = self.controller.connect(ip, port, slave_id, num_ch)

            if success:
                self.btn_connect.config(text="Disconnect", bg="#f38ba8")
                for btn in self.relay_buttons:
                    btn.config(state="normal", bg="#45475a", fg="#cdd6f4")
            else:
                messagebox.showerror("Connection Error", error)
        else:
            self.controller.disconnect()
            self.btn_connect.config(text="Connect", bg="#a6e3a1")
            for i in range(len(self.relay_status)):
                self.relay_status[i].config(text="—", fg="#6c7086")
                self.relay_buttons[i].config(state="disabled", bg="#313244", fg="#6c7086")

    def _toggle_relay(self, channel):
        success, error = self.controller.toggle_relay(channel)
        if not success:
            messagebox.showerror("Relay Error", error)

    # ─── Minimize to Tray ──────────────────────────────────────

    def minimize_to_tray(self):
        """Hide the window and show a system tray icon."""
        self.master.withdraw()

        menu = pystray.Menu(
            pystray.MenuItem("Show", self._restore_from_tray, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._quit_from_tray)
        )

        self.tray_icon = pystray.Icon(
            "RelayController",
            create_tray_icon(),
            "Waveshare Relay Controller",
            menu
        )

        # Run tray icon in a background thread
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _restore_from_tray(self, icon=None, item=None):
        """Restore the window from the system tray."""
        if self.tray_icon:
            self.tray_icon.stop()
            self.tray_icon = None
        self.master.after(0, self._show_window)

    def _show_window(self):
        """Bring the window back to the foreground."""
        self.master.deiconify()
        self.master.lift()
        self.master.focus_force()

    def _quit_from_tray(self, icon=None, item=None):
        """Quit the app from the tray menu."""
        if self.tray_icon:
            self.tray_icon.stop()
            self.tray_icon = None
        self.master.after(0, self._do_quit)

    def _do_quit(self):
        """Clean shutdown."""
        self.controller.disconnect()
        self.master.destroy()

    # ─── Polling ───────────────────────────────────────────────

    def _poll_gui(self):
        if self.controller.connected:
            for i, state in enumerate(self.controller.channel_states):
                if i < len(self.relay_status):
                    if state:
                        self.relay_status[i].config(text="ON", fg="#a6e3a1")
                    else:
                        self.relay_status[i].config(text="OFF", fg="#f38ba8")

        self.master.after(500, self._poll_gui)


def main():
    if sys.platform == "win32":
        mutex_name = "WaveshareRelayController_SingleInstance_Mutex"
        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, mutex_name)
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            dummy_root = tk.Tk()
            dummy_root.withdraw()
            messagebox.showinfo("Already Running", "The Waveshare Relay Controller is already running.")
            sys.exit(0)
        main.mutex = mutex  # Keep a reference to the mutex so it isn't garbage collected

    config = load_config()
    controller = RelayController()

    # Start web server in a daemon thread
    web_port = config["web_port"]
    web_thread = threading.Thread(
        target=run_web_server,
        args=(controller,),
        kwargs={"host": "0.0.0.0", "port": web_port},
        daemon=True
    )
    web_thread.start()

    # Start tkinter GUI (blocks until window is closed)
    root = tk.Tk()
    app = App(root, controller, config)

    def on_close():
        """Minimize to tray instead of closing."""
        app.minimize_to_tray()

    def on_quit():
        """Actual quit — only from tray menu or Ctrl+Q."""
        controller.disconnect()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    # Ctrl+Q to actually quit
    root.bind("<Control-q>", lambda e: on_quit())

    root.mainloop()


if __name__ == "__main__":
    main()
