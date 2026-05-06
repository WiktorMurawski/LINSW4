from flask import Flask, jsonify, request, render_template
import logging
import gpio_handler

logger = logging.getLogger(__name__)

app = Flask(__name__)

# Wstrzyknięte z main.py
_state = None
_player = None


def init(state, player):
    global _state, _player
    _state = state
    _player = player


# ── Strona główna ──

@app.route("/")
def index():
    return render_template("index.html")


# ── API ──

@app.route("/api/status")
def api_status():
    return jsonify(_state.get_status())


@app.route("/api/stations")
def api_stations():
    with _state._lock:
        return jsonify(_state.stations)


@app.route("/api/play", methods=["POST"])
def api_play():
    _player.toggle()
    gpio_handler.update_leds(_state)
    return jsonify(_state.get_status())


@app.route("/api/next", methods=["POST"])
def api_next():
    was_playing = _state.is_playing
    _player.stop()
    _state.next_station()
    if was_playing:
        station = _state.get_current_station()
        if station:
            _player.play(station["url"])
    gpio_handler.update_leds(_state)
    return jsonify(_state.get_status())


@app.route("/api/prev", methods=["POST"])
def api_prev():
    was_playing = _state.is_playing
    _player.stop()
    _state.prev_station()
    if was_playing:
        station = _state.get_current_station()
        if station:
            _player.play(station["url"])
    gpio_handler.update_leds(_state)
    return jsonify(_state.get_status())


@app.route("/api/select/<int:index>", methods=["POST"])
def api_select(index):
    was_playing = _state.is_playing
    _player.stop()
    station = _state.select_station(index)
    if station is None:
        return jsonify({"error": "Nieprawidłowy indeks"}), 400
    if was_playing:
        _player.play(station["url"])
    gpio_handler.update_leds(_state)
    return jsonify(_state.get_status())


@app.route("/api/stations", methods=["POST"])
def api_add_station():
    data = request.get_json()
    name = (data.get("name") or "").strip()
    url  = (data.get("url")  or "").strip()
    genre = (data.get("genre") or "").strip()
    if not name or not url:
        return jsonify({"error": "Wymagane pola: name, url"}), 400
    _state.add_station(name, url, genre)
    _state.save_stations()
    return jsonify({"ok": True}), 201


@app.route("/api/stations/<int:index>", methods=["DELETE"])
def api_remove_station(index):
    was_current = (index == _state.current_index) and _state.is_playing
    if was_current:
        _player.stop()
    ok = _state.remove_station(index)
    if not ok:
        return jsonify({"error": "Nieprawidłowy indeks"}), 400
    _state.save_stations()
    return jsonify({"ok": True})


def run(host="0.0.0.0", port=5000):
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app.run(host=host, port=port, debug=False, use_reloader=False)
