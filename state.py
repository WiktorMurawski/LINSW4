import threading
import json
import os

STATIONS_FILE = os.path.join(os.path.dirname(__file__), "stations.json")


class RadioState:
    def __init__(self):
        self._lock = threading.Lock()
        self.stations = []
        self.current_index = 0
        self.is_playing = False
        self.volume = 50  # 0-100

    def load_stations(self):
        with open(STATIONS_FILE, "r", encoding="utf-8") as f:
            with self._lock:
                self.stations = json.load(f)

    def save_stations(self):
        with self._lock:
            data = list(self.stations)
        with open(STATIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def get_current_station(self):
        with self._lock:
            if not self.stations:
                return None
            return self.stations[self.current_index]

    def next_station(self):
        with self._lock:
            if self.stations:
                self.current_index = (self.current_index + 1) % len(self.stations)
            return self.stations[self.current_index] if self.stations else None

    def prev_station(self):
        with self._lock:
            if self.stations:
                self.current_index = (self.current_index - 1) % len(self.stations)
            return self.stations[self.current_index] if self.stations else None

    def select_station(self, index):
        with self._lock:
            if 0 <= index < len(self.stations):
                self.current_index = index
                return self.stations[index]
            return None

    def add_station(self, name, url, genre=""):
        with self._lock:
            self.stations.append({"name": name, "url": url, "genre": genre})

    def remove_station(self, index):
        with self._lock:
            if 0 <= index < len(self.stations):
                self.stations.pop(index)
                if self.current_index >= len(self.stations):
                    self.current_index = max(0, len(self.stations) - 1)
                return True
            return False

    def get_status(self):
        with self._lock:
            station = self.stations[self.current_index] if self.stations else None
            return {
                "is_playing": self.is_playing,
                "current_index": self.current_index,
                "current_station": station,
                "volume": self.volume,
                "station_count": len(self.stations),
            }
