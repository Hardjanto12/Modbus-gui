"""
Flask web server for the relay controller.
Provides REST API and SSE for real-time relay monitoring.
"""

import json
import os
import sys
import time
import threading
from flask import Flask, render_template, jsonify, request, Response


def _resource_path(relative):
    """Resolve path for both dev and PyInstaller bundled mode."""
    if getattr(sys, '_MEIPASS', None):
        return os.path.join(sys._MEIPASS, relative)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative)


def create_app(controller):
    """Create and configure the Flask app with the shared relay controller."""
    app = Flask(__name__, template_folder=_resource_path("templates"))
    app.config["controller"] = controller

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/status")
    def api_status():
        return jsonify(controller.get_status())

    @app.route("/api/relay/<int:channel>/toggle", methods=["POST"])
    def api_toggle(channel):
        success, error = controller.toggle_relay(channel)
        if success:
            return jsonify({"ok": True, "channel": channel})
        else:
            return jsonify({"ok": False, "error": error}), 400

    @app.route("/api/relay/<int:channel>/set", methods=["POST"])
    def api_set(channel):
        data = request.get_json(force=True)
        state = data.get("state", False)
        success, error = controller.set_relay(channel, bool(state))
        if success:
            return jsonify({"ok": True, "channel": channel, "state": state})
        else:
            return jsonify({"ok": False, "error": error}), 400

    @app.route("/api/connect", methods=["POST"])
    def api_connect():
        data = request.get_json(force=True)
        ip = data.get("ip", "192.168.1.200")
        port = int(data.get("port", 502))
        slave_id = int(data.get("slave_id", 1))
        num_channels = int(data.get("num_channels", 8))
        success, error = controller.connect(ip, port, slave_id, num_channels)
        if success:
            return jsonify({"ok": True})
        else:
            return jsonify({"ok": False, "error": error}), 400

    @app.route("/api/disconnect", methods=["POST"])
    def api_disconnect():
        controller.disconnect()
        return jsonify({"ok": True})

    @app.route("/api/events")
    def api_events():
        """Server-Sent Events stream for real-time status updates."""
        def stream():
            while True:
                data = json.dumps(controller.get_status())
                yield f"data: {data}\n\n"
                time.sleep(1)
        return Response(stream(), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app


def run_web_server(controller, host="0.0.0.0", port=6000):
    """Start the Flask web server (blocking). Run this in a daemon thread."""
    app = create_app(controller)
    # Use threaded=True so SSE doesn't block other requests
    app.run(host=host, port=port, threaded=True, use_reloader=False)
