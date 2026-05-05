import subprocess
import logging

logger = logging.getLogger(__name__)


class Player:
    def __init__(self, state):
        self.state = state
        self._process = None

    def play(self, url):
        self.stop()
        logger.info(f"Odtwarzanie: {url}")
        self._process = subprocess.Popen(
            ["mpv", "--no-video", "--really-quiet", url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.state.is_playing = True

    def stop(self):
        if self._process:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
            self._process = None
        self.state.is_playing = False
        logger.info("Odtwarzanie zatrzymane")

    def toggle(self):
        if self.state.is_playing:
            self.stop()
        else:
            station = self.state.get_current_station()
            if station:
                self.play(station["url"])

    def is_alive(self):
        """Sprawdza czy mpv nadal działa (np. nie padło połączenie)."""
        if self._process is None:
            return False
        return self._process.poll() is None

    def set_volume(self, volume):
        """Ustawia głośność systemu przez amixer (ALSA), 0-100."""
        volume = max(0, min(100, volume))
        self.state.volume = volume
        try:
            subprocess.run(
                ["amixer", "set", "Master", f"{volume}%"],
                capture_output=True,
                check=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            logger.warning(f"Błąd amixer: {e}")

    def change_volume(self, delta):
        """Zmienia głośność o delta (np. +5 lub -5)."""
        new_vol = self.state.volume + delta
        self.set_volume(new_vol)
