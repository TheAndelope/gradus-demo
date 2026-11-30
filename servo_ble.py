"""Bluetooth link to the ESP32 running ble_4_servos.ino.

Used by server.py. You can also import it into your own Python code.
"""
import asyncio
import math
import threading

from bleak import BleakClient, BleakScanner

DEVICE_NAME = "ESP32-Servos"
SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
COMMAND_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
NUM_SERVOS = 4
MAX_DEG = 270
CENTER_DEG = 135


def is_servo_board(device, adv):
    return DEVICE_NAME in (device.name, adv.local_name) or SERVICE_UUID in adv.service_uuids


class ServoController:
    """Normal (non-async) methods; Bluetooth runs on a background thread."""

    def __init__(self):
        self.angles = [CENTER_DEG] * NUM_SERVOS  # last angles sent, not measured
        # (angle at action -1, angle at action +1) for servos 1 to 4
        self.limits = [(0, MAX_DEG)] * NUM_SERVOS
        self._client = None
        self._found = {}  # address -> device, from the last scans
        self._lock = threading.RLock()
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, daemon=True).start()

    @property
    def connected(self):
        return self._client is not None and self._client.is_connected

    def scan(self, timeout=5):
        """List the nearby servo boards as {"name": ..., "address": ...}."""
        return self._run(self._scan(timeout))

    def connect(self, address=None):
        """Connect to the given address, or to the first servo board found."""
        with self._lock:
            if not self.connected:
                self._run(self._connect(address))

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

    def action_to_angle(self, servo, action):
        """Map -1..1 onto this servo's limits. Values outside -1..1 are clipped."""
        if servo not in range(1, NUM_SERVOS + 1):
            raise ValueError(f"servo must be 1 to {NUM_SERVOS}")
        action = float(action)
        if not math.isfinite(action):
            raise ValueError(f"action must be a finite number, got {action}")
        low, high = self.limits[servo - 1]
        action = max(-1.0, min(1.0, action))
        return round(low + (action + 1) / 2 * (high - low))

    def set_action(self, servo, action):
        """Move one servo (1 to 4) with an action from -1 to 1. Returns the angle."""
        angle = self.action_to_angle(servo, action)
        self.set_angle(servo, angle)
        return angle

    def set_actions(self, actions):
        """Move all four, e.g. set_actions([-1, 0, 0.5, 1]). Returns the angles."""
        if len(actions) != NUM_SERVOS:
            raise ValueError(f"expected {NUM_SERVOS} actions")
        angles = [self.action_to_angle(n, a) for n, a in enumerate(actions, start=1)]
        self.set_angles(angles)
        return angles

    def _run(self, coroutine, timeout=30):
        return asyncio.run_coroutine_threadsafe(coroutine, self._loop).result(timeout)

    async def _scan(self, timeout):
        results = await BleakScanner.discover(timeout=timeout, return_adv=True)
        boards = []
        for device, adv in results.values():
            if is_servo_board(device, adv):
                self._found[device.address] = device
                name = adv.local_name or device.name or DEVICE_NAME
                boards.append({"name": name, "address": device.address})
        return boards

    async def _connect(self, address):
        if address is None:
            device = await BleakScanner.find_device_by_filter(is_servo_board, timeout=10)
            if device is None:
                raise RuntimeError(
                    f"{DEVICE_NAME} not found. Check it is powered and not connected elsewhere."
                )
        else:
            device = self._found.get(address, address)
        client = BleakClient(device)
        await client.connect()
        self._client = client