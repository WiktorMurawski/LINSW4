import threading
import time
import logging

logger = logging.getLogger(__name__)

# ── Numery pinów GPIO (BCM) ──
PIN_CLK = 5    # enkoder CLK
PIN_DT  = 6    # enkoder DT
PIN_SW  = 13   # enkoder SW (przycisk w pokrętle)

PIN_BTN_PLAY = 17   # przycisk play/stop
PIN_BTN_NEXT = 18   # następna stacja
PIN_BTN_PREV = 10   # poprzednia stacja

PIN_LED_GREEN = 22  # odtwarzanie
PIN_LED_RED   = 27  # zatrzymane

VOLUME_STEP    = 5     # % na jeden krok enkodera
POLL_INTERVAL  = 0.001 #   1ms – interwał pętli pollowania
DEBOUNCE_TIME  = 0.200 # 200ms – dla przycisków
DEBOUNCE_ENC   = 0.100 # 100ms – dla enkodera

CHIP = "/dev/gpiochip0"

# Globalne uchwyty GPIO – potrzebne do update_leds() i cleanup()
_led_green = None
_led_red   = None
_stop_event = threading.Event()


def setup(player, state):
    global _led_green, _led_red

    try:
        from periphery import GPIO
    except ImportError:
        logger.warning("python-periphery niedostępne – tryb bez GPIO")
        return False

    try:
        # ── LEDy (wyjścia) ──
        _led_green = GPIO(CHIP, PIN_LED_GREEN, "out")
        _led_red   = GPIO(CHIP, PIN_LED_RED,   "out")
        _led_green.write(False)
        _led_red.write(True)

        # ── Wejścia ──
        btn_play = GPIO(CHIP, PIN_BTN_PLAY, "in")
        btn_next = GPIO(CHIP, PIN_BTN_NEXT, "in")
        btn_prev = GPIO(CHIP, PIN_BTN_PREV, "in")
        enc_sw   = GPIO(CHIP, PIN_SW,       "in")
        enc_clk  = GPIO(CHIP, PIN_CLK,      "in")
        enc_dt   = GPIO(CHIP, PIN_DT,       "in")

    except Exception as e:
        logger.error(f"Błąd inicjalizacji GPIO: {e}")
        return False

    # ── Wątki ──
    threading.Thread(
        target=_button_loop,
        args=(btn_play, btn_next, btn_prev, enc_sw, player, state),
        daemon=True,
        name="gpio-buttons",
    ).start()

    threading.Thread(
        target=_encoder_loop,
        args=(enc_clk, enc_dt, player, state),
        daemon=True,
        name="gpio-encoder",
    ).start()

    logger.info("GPIO zainicjalizowane (python-periphery)")
    return True


def _button_loop(btn_play, btn_next, btn_prev, enc_sw, player, state):
    """Polluje przyciski i reaguje na opadające zbocze (True→False)."""
    # Zapamiętaj poprzedni stan każdego przycisku
    prev = {
        "play": True,
        "next": True,
        "prev": True,
        "sw":   True,
    }
    last_trigger = {k: 0.0 for k in prev}

    while not _stop_event.is_set():
        now = time.monotonic()
        curr = {
            "play": btn_play.read(),
            "next": btn_next.read(),
            "prev": btn_prev.read(),
            "sw":   enc_sw.read(),
        }

        for name, pin_val in curr.items():
            # Opadające zbocze = przycisk wciśnięty (pull-up)
            if prev[name] and not pin_val:
                if now - last_trigger[name] >= DEBOUNCE_TIME:
                    last_trigger[name] = now
                    _handle_button(name, player, state)

        prev = curr
        time.sleep(POLL_INTERVAL)


def _handle_button(name, player, state):
    if name == "play":
        logger.info("Przycisk: play/stop")
        player.toggle()
        update_leds(state)

    elif name == "next":
        logger.info("Przycisk: następna stacja")
        _change_station(player, state, "next")

    elif name == "prev":
        logger.info("Przycisk: poprzednia stacja")
        _change_station(player, state, "prev")

    elif name == "sw":
        logger.info("Enkoder SW: wyciszenie/przywrócenie")
        if state.volume > 0:
            state._muted_volume = state.volume
            player.set_volume(0)
        else:
            player.set_volume(getattr(state, "_muted_volume", 50))


def _encoder_loop(enc_clk, enc_dt, player, state):
    """Polluje enkoder i wykrywa kierunek obrotu."""
    prev_dt = True          # śledzimy DT, nie CLK
    last_trigger = 0.0

    while not _stop_event.is_set():
        now = time.monotonic()
        curr_dt = enc_dt.read()

        if prev_dt and not curr_dt:          # opadające zbocze DT
            if now - last_trigger >= DEBOUNCE_ENC:
                last_trigger = now
                time.sleep(0.002)            # stabilizacja CLK
                clk_val = enc_clk.read()
                if clk_val:
                    player.change_volume(+VOLUME_STEP)
                    logger.debug(f"Enkoder: +{VOLUME_STEP}% → {state.volume}%")
                else:
                    player.change_volume(-VOLUME_STEP)
                    logger.debug(f"Enkoder: -{VOLUME_STEP}% → {state.volume}%")

        prev_dt = curr_dt
        time.sleep(POLL_INTERVAL)


def _encoder_loop_old(enc_clk, enc_dt, player, state):
    """Polluje enkoder i wykrywa kierunek obrotu."""
    prev_clk = True
    last_trigger = 0.0

    while not _stop_event.is_set():
        now = time.monotonic()
        curr_clk = enc_clk.read()

        # Opadające zbocze CLK
        if prev_clk and not curr_clk:
            if now - last_trigger >= DEBOUNCE_ENC:
                last_trigger = now
                dt_val = enc_dt.read()
                if dt_val:
                    player.change_volume(+VOLUME_STEP)
                    logger.debug(f"Enkoder: +{VOLUME_STEP}% → {state.volume}%")
                else:
                    player.change_volume(-VOLUME_STEP)
                    logger.debug(f"Enkoder: -{VOLUME_STEP}% → {state.volume}%")

        prev_clk = curr_clk
        time.sleep(POLL_INTERVAL)


def _change_station(player, state, direction):
    was_playing = state.is_playing
    player.stop()
    if direction == "next":
        state.next_station()
    else:
        state.prev_station()
    if was_playing:
        station = state.get_current_station()
        if station:
            player.play(station["url"])
    update_leds(state)


def update_leds(state):
    if _led_green is None:
        return
    try:
        _led_green.write(state.is_playing)
        _led_red.write(not state.is_playing)
    except Exception as e:
        logger.warning(f"Błąd zapisu LED: {e}")


def cleanup():
    _stop_event.set()
    for gpio in (_led_green, _led_red):
        if gpio is not None:
            try:
                gpio.close()
            except Exception:
                pass
