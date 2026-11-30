"""Bluetooth link to the ESP32 running ble_4_servos.ino.

Use it from the Streamlit app, or import it into your own agent code.
"""
import asyncio
import threading

from bleak import BleakClient, BleakScanner

DEVICE_NAME = "ESP32-Servos"
SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
COMMAND_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
NUM_SERVOS = 4
MAX_DEG = 270
CENTER_DEG = 135


class ServoController:
    """Normal (non-async) methods; Bluetooth runs on a background thread."""

    def __init__(self):
        self.angles = [CENTER_DEG] * NUM_SERVOS  # last angles sent, not measured
        self._client = None
        self._lock = threading.RLock()
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, daemon=True).start()

    @property
    def connected(self):
        return self._client is not None and self._client.is_connected

    def connect(self):
        with self._lock:
            if not self.connected:
                self._run(self._connect())

    def disconnect(self):
        with self._lock:
            if self._client is not None:
                self._run(self._client.disconnect())
                self._client = None

    def set_angle(self, servo, angle):
        """servo is 1 to 4, angle is 0 to 270 degrees."""
        if not 1 <= servo <= NUM_SERVOS:
            raise ValueError(f"servo must be 1 to {NUM_SERVOS}")
        angle = int(round(max(0, min(MAX_DEG, angle))))
        with self._lock:
            if not self.connected:
                raise RuntimeError("Not connected")
            message = f"{servo}:{angle}".encode()
            # response=False is faster; use True to have each write confirmed
            self._run(self._client.write_gatt_char(COMMAND_UUID, message, response=False))
            self.angles[servo - 1] = angle

    def set_angles(self, angles):
        """Set all four servos, e.g. set_angles([0, 90, 180, 270])."""
        if len(angles) != NUM_SERVOS:
            raise ValueError(f"expected {NUM_SERVOS} angles")
        with self._lock:
            for servo, angle in enumerate(angles, start=1):
                self.set_angle(servo, angle)

    def _run(self, coroutine, timeout=30):
        return asyncio.run_coroutine_threadsafe(coroutine, self._loop).result(timeout)

    async def _connect(self):
        device = await BleakScanner.find_device_by_filter(
            lambda d, adv: d.name == DEVICE_NAME or SERVICE_UUID in adv.service_uuids,
            timeout=10,
        )
        if device is None:
            raise RuntimeError(
                f"{DEVICE_NAME} not found. Check it is powered and not connected elsewhere."
            )
        client = BleakClient(device)
        await client.connect()
        self._client = client