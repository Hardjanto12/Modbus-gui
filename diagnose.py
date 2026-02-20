"""
Waveshare Relay - Connection Diagnostics
Tests TCP connectivity and Modbus communication on common ports.
"""

import socket
import sys
import subprocess
from pymodbus.client import ModbusTcpClient

# ---- CONFIGURE THESE ----
IP = "192.111.111.200"
PORTS = [502, 4196, 8080, 9090, 1024, 4000, 23, 80]
SLAVE_IDS = [1, 0, 255]
TIMEOUT = 3
# --------------------------

def test_tcp(ip, port):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(TIMEOUT)
        result = s.connect_ex((ip, port))
        s.close()
        return result == 0
    except Exception:
        return False

def test_modbus(ip, port, slave_id):
    client = ModbusTcpClient(ip, port=port, timeout=TIMEOUT)
    try:
        if not client.connect():
            return "TCP_FAIL"
        result = client.read_coils(0, count=1, device_id=slave_id)
        client.close()
        if result.isError():
            return "MODBUS_ERROR: %s" % result
        return "OK (coil 0 = %s)" % result.bits[0]
    except Exception as e:
        return "EXCEPTION: %s" % e

print("=== Waveshare Relay Diagnostics ===")
print("Target: %s" % IP)
print("")

# Step 1: Ping
print("[1] Ping check...")
ping = subprocess.run(["ping", "-n", "2", "-w", "2000", IP],
                      capture_output=True, text=True)
if "TTL=" in ping.stdout:
    print("    PING: OK")
else:
    print("    PING: FAILED")
    print("    Cannot reach device. Check IP/network.")

# Step 2: TCP port scan
print("")
print("[2] TCP port scan (%d ports)..." % len(PORTS))
open_ports = []
for port in PORTS:
    ok = test_tcp(IP, port)
    status = "OPEN" if ok else "closed"
    print("    Port %5d: %s" % (port, status))
    if ok:
        open_ports.append(port)

if not open_ports:
    print("")
    print("    WARNING: No open TCP ports found!")
    print("    - Check if the relay is in Modbus TCP mode (DIP switches)")
    print("    - Check if the relay has a different IP")
    print("    - Check Windows Firewall / antivirus")
    print("    Tip: Use 'nmap -p 1-65535 %s' for a full scan" % IP)

# Step 3: Modbus test
if open_ports:
    print("")
    print("[3] Modbus test on open ports...")
    for port in open_ports:
        for sid in SLAVE_IDS:
            result = test_modbus(IP, port, sid)
            print("    Port %d, Slave %d: %s" % (port, sid, result))

print("")
print("=== Done ===")
