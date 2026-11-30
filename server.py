"""Run with:  python server.py   then open http://127.0.0.1:5000"""
import os

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from servo_ble import ServoController

FOLDER = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
controller = ServoController()  # the one Bluetooth connection, shared by everyone


def state():
    return jsonify(connected=controller.connected, angles=controller.angles)


@app.before_request
def require_json():
    # Stops other websites open in your browser from sending servo commands
    if request.method == "POST" and not request.is_json:
        return jsonify(error="Send JSON"), 415


@app.errorhandler(Exception)
def handle_error(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    if isinstance(error, (KeyError, TypeError, ValueError)):
        code = 400  # bad input
    elif isinstance(error, RuntimeError):
        code = 409  # not connected, or device not found
    else:
        code = 500
    return jsonify(error=str(error) or type(error).__name__), code


@app.get("/")
def index():
    return send_from_directory(FOLDER, "index.html")


@app.get("/api/state")
def get_state():
    return state()


@app.post("/api/scan")
def scan():
    return jsonify(devices=controller.scan())


@app.post("/api/connect")  # {} for the first board found, or {"address": "..."}
def connect():
    controller.connect(request.get_json().get("address"))
    return state()


@app.post("/api/disconnect")
def disconnect():
    controller.disconnect()
    return state()


@app.post("/api/servo")  # {"servo": 1, "angle": 90}
def set_servo():
    data = request.get_json()
    controller.set_angle(int(data["servo"]), data["angle"])
    return state()


@app.post("/api/servos")  # {"angles": [0, 90, 180, 270]}
def set_servos():
    controller.set_angles(request.get_json()["angles"])
    return state()


if __name__ == "__main__":
    # Reachable from this computer only. Leave debug off: its reloader runs two copies.
    app.run(host="127.0.0.1", port=5000)