#!/usr/bin/env python3
"""
Radio internetowe na Raspberry Pi 4
Uruchomienie: python3 main.py
Interfejs WWW: http://<adres-rpi>:5000
"""

import threading
import logging
import signal
import sys

from state import RadioState
from player import Player
import gpio_handler
import web

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main")


def main():
    state = RadioState()
    state.load_stations()

    player = Player(state)

    # Ustaw głośność startową
    player.set_volume(state.volume)

    # GPIO (zwraca False jeśli nie ma RPi.GPIO – wtedy działa sam interfejs WWW)
    gpio_ok = gpio_handler.setup(player, state)
    if not gpio_ok:
        logger.warning("Działam bez GPIO – tylko interfejs WWW")

    # Flask w osobnym wątku (daemon = ginie razem z procesem głównym)
    web.init(state, player)
    flask_thread = threading.Thread(
        target=web.run,
        kwargs={"host": "0.0.0.0", "port": 5000},
        daemon=True,
    )
    flask_thread.start()
    logger.info("Serwer WWW uruchomiony na porcie 5000")

    # Obsługa Ctrl+C i SIGTERM
    def shutdown(sig, frame):
        logger.info("Zamykanie...")
        player.stop()
        gpio_handler.cleanup()
        sys.exit(0)

    signal.signal(signal.SIGINT,  shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    logger.info("Radio gotowe. Ctrl+C aby zakończyć.")
    signal.pause()  # czeka na sygnał – GPIO callbacki działają w osobnych wątkach


if __name__ == "__main__":
    main()
