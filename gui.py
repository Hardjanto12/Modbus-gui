import tkinter as tk
from tkinter import messagebox
from pymodbus.client import ModbusTcpClient

class WaveshareRelayController:
    def __init__(self, master):
        self.master = master
        master.title("Waveshare Modbus POE ETH Relay Controller")
        master.geometry("380x450")

        self.client = None
        self.is_connected = False
        
        # Modify this if you are using the 16CH or 32CH version
        self.num_channels = 8  
        self.slave_id = 1

        # Connection Frame
        conn_frame = tk.Frame(master)
        conn_frame.pack(pady=10)

        tk.Label(conn_frame, text="IP:").grid(row=0, column=0)
        self.ip_entry = tk.Entry(conn_frame, width=15)
        self.ip_entry.insert(0, "192.168.1.200") # Default Waveshare IP
        self.ip_entry.grid(row=0, column=1, padx=5)

        tk.Label(conn_frame, text="Port:").grid(row=0, column=2)
        self.port_entry = tk.Entry(conn_frame, width=5)
        self.port_entry.insert(0, "4196")
        self.port_entry.grid(row=0, column=3, padx=5)

        self.btn_connect = tk.Button(conn_frame, text="Connect", command=self.toggle_connection)
        self.btn_connect.grid(row=0, column=4, padx=5)

        # Relays Frame
        self.relay_frame = tk.Frame(master)
        self.relay_frame.pack(pady=10)
        
        self.relay_buttons = []
        self.status_labels = []

        for i in range(self.num_channels):
            lbl = tk.Label(self.relay_frame, text=f"Relay {i+1}", width=10)
            lbl.grid(row=i, column=0, pady=5)
            
            status = tk.Label(self.relay_frame, text="Unknown", fg="gray", width=10)
            status.grid(row=i, column=1, pady=5)
            self.status_labels.append(status)
            
            btn = tk.Button(self.relay_frame, text="Toggle", state=tk.DISABLED, 
                            command=lambda ch=i: self.toggle_relay(ch))
            btn.grid(row=i, column=2, padx=10, pady=5)
            self.relay_buttons.append(btn)

        # Start the hardware status polling loop
        self.update_gui_status()

    def toggle_connection(self):
        if not self.is_connected:
            ip = self.ip_entry.get()
            try:
                port = int(self.port_entry.get())
            except ValueError:
                messagebox.showerror("Error", "Invalid port number.")
                return

            self.client = ModbusTcpClient(ip, port=port, timeout=5)
            
            try:
                connected = self.client.connect()
            except Exception as e:
                messagebox.showerror("Connection Error", f"Exception while connecting:\n{e}")
                self.client = None
                return

            if connected:
                # Verify the Modbus link works by doing a test read
                try:
                    test = self.client.read_coils(0, 1, slave=self.slave_id)
                    if test.isError():
                        messagebox.showerror("Modbus Error",
                            f"TCP connected but Modbus read failed.\n"
                            f"Response: {test}\n\n"
                            f"Check slave ID (current: {self.slave_id}) "
                            f"and relay configuration.")
                        self.client.close()
                        self.client = None
                        return
                except Exception as e:
                    messagebox.showerror("Modbus Error",
                        f"TCP connected but Modbus communication failed:\n{e}")
                    self.client.close()
                    self.client = None
                    return

                self.is_connected = True
                self.btn_connect.config(text="Disconnect")
                for btn in self.relay_buttons:
                    btn.config(state=tk.NORMAL)
            else:
                messagebox.showerror("Connection Error",
                    f"Failed to connect to {ip}:{port}.\n\n"
                    f"Possible causes:\n"
                    f"• Wrong IP or port\n"
                    f"• Relay is powered off\n"
                    f"• Firewall blocking port {port}\n"
                    f"• PC not on the same subnet")
        else:
            self.client.close()
            self.is_connected = False
            self.btn_connect.config(text="Connect")
            for i in range(self.num_channels):
                self.relay_buttons[i].config(state=tk.DISABLED)
                self.status_labels[i].config(text="Unknown", fg="gray")

    def toggle_relay(self, channel):
        if not self.is_connected:
            return
            
        # Read the current state directly from the coil before sending the flip instruction
        result = self.client.read_coils(channel, 1, slave=self.slave_id)
        if not result.isError():
            current_state = result.bits[0]
            # Write the inverse of the fetched hardware state
            self.client.write_coil(channel, not current_state, slave=self.slave_id)
        else:
            print(f"Modbus Error: Failed to read Relay {channel+1} before toggling.")

    def update_gui_status(self):
        if self.is_connected and self.client:
            # Poll all coils starting at address 0x0000
            result = self.client.read_coils(0, self.num_channels, slave=self.slave_id)
            if not result.isError():
                for i in range(self.num_channels):
                    is_on = result.bits[i]
                    if is_on:
                        self.status_labels[i].config(text="ON", fg="green")
                    else:
                        self.status_labels[i].config(text="OFF", fg="red")
            else:
                # Silently pass on intermittent read failures to avoid UI freezing
                pass
                
        # Reschedule loop for every 500ms
        self.master.after(500, self.update_gui_status)

if __name__ == "__main__":
    root = tk.Tk()
    app = WaveshareRelayController(root)
    root.mainloop()