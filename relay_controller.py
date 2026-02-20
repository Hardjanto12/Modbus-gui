"""
Thread-safe Modbus relay controller.
Manages connection, polling, and control of a Waveshare Modbus POE ETH Relay.
"""

import threading
import time
from pymodbus.client import ModbusTcpClient
from pymodbus.framer import FramerType


class RelayController:
    def __init__(self):
        self._client = None
        self._lock = threading.Lock()
        self._poll_thread = None
        self._polling = False

        # Connection settings
        self.ip = ""
        self.port = 4196
        self.slave_id = 1
        self.num_channels = 8

        # Cached state
        self.connected = False
        self.channel_states = []  # list of bools, True = ON

        # Callbacks for UI updates
        self._on_status_change = None

    def set_on_status_change(self, callback):
        """Register a callback: callback(controller) called on every poll."""
        self._on_status_change = callback

    def connect(self, ip, port, slave_id=1, num_channels=8):
        """Connect to the relay module. Returns (success: bool, error: str)."""
        with self._lock:
            if self.connected:
                return False, "Already connected"

            self.ip = ip
            self.port = port
            self.slave_id = slave_id
            self.num_channels = num_channels
            self.channel_states = [False] * num_channels

            self._client = ModbusTcpClient(ip, port=port, framer=FramerType.RTU, timeout=5)

            try:
                if not self._client.connect():
                    self._client = None
                    return False, f"Failed to connect to {ip}:{port}"
            except Exception as e:
                self._client = None
                return False, str(e)

            # Verify Modbus communication with a test read
            try:
                test = self._client.read_coils(0, count=1, device_id=slave_id)
                if test.isError():
                    self._client.close()
                    self._client = None
                    return False, f"TCP connected but Modbus read failed (slave_id={slave_id}): {test}"
            except Exception as e:
                self._client.close()
                self._client = None
                return False, f"TCP connected but Modbus communication failed: {e}"

            self.connected = True

        # Start polling thread
        self._polling = True
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

        return True, ""

    def disconnect(self):
        """Disconnect from the relay module."""
        self._polling = False
        if self._poll_thread:
            self._poll_thread.join(timeout=3)
            self._poll_thread = None

        with self._lock:
            if self._client:
                try:
                    self._client.close()
                except Exception:
                    pass
                self._client = None
            self.connected = False
            self.channel_states = []

    def toggle_relay(self, channel):
        """Toggle a relay channel. Returns (success: bool, error: str)."""
        with self._lock:
            if not self.connected or not self._client:
                return False, "Not connected"
            if channel < 0 or channel >= self.num_channels:
                return False, f"Invalid channel: {channel}"

            try:
                result = self._client.read_coils(channel, count=1, device_id=self.slave_id)
                if result.isError():
                    return False, f"Failed to read relay {channel + 1}"
                current = result.bits[0]
                self._client.write_coil(channel, not current, device_id=self.slave_id)
                self.channel_states[channel] = not current
                return True, ""
            except Exception as e:
                return False, str(e)

    def set_relay(self, channel, state):
        """Set a relay channel to a specific state. Returns (success: bool, error: str)."""
        with self._lock:
            if not self.connected or not self._client:
                return False, "Not connected"
            if channel < 0 or channel >= self.num_channels:
                return False, f"Invalid channel: {channel}"

            try:
                self._client.write_coil(channel, state, device_id=self.slave_id)
                self.channel_states[channel] = state
                return True, ""
            except Exception as e:
                return False, str(e)

    def get_status(self):
        """Return current status as a dict."""
        channels = []
        for i, state in enumerate(self.channel_states):
            channels.append({
                "id": i,
                "name": f"Relay {i + 1}",
                "state": state
            })

        return {
            "connected": self.connected,
            "ip": self.ip,
            "port": self.port,
            "slave_id": self.slave_id,
            "num_channels": self.num_channels,
            "channels": channels
        }

    def _poll_loop(self):
        """Background polling loop that reads all coil states."""
        while self._polling and self.connected:
            with self._lock:
                if self._client and self.connected:
                    try:
                        result = self._client.read_coils(0, count=self.num_channels, device_id=self.slave_id)
                        if not result.isError():
                            for i in range(self.num_channels):
                                self.channel_states[i] = result.bits[i]
                    except Exception:
                        pass  # Silently handle intermittent poll failures

            # Notify listeners
            if self._on_status_change:
                try:
                    self._on_status_change(self)
                except Exception:
                    pass

            time.sleep(0.5)
