import logging
import time

logger = logging.getLogger(__name__)

# ── Numery pinów GPIO (BCM) – dostosuj do swojego podłączenia ──
PIN_CLK = 17   # enkoder CLK
PIN_DT  = 18   # enkoder DT
PIN_SW  = 27   # enkoder SW (przycisk w pokrętle) – opcjonalnie wyciszenie

PIN_BTN_PLAY = 23   # przycisk play/stop
PIN_BTN_NEXT = 24   # następna stacja
PIN_BTN_PREV = 25   # poprzednia stacja

PIN_LED_GREEN = 5   # odtwarzanie
PIN_LED_RED   = 6   # zatrzymane

VOLUME_STEP = 3  # % na jeden krok enkodera


def setup(player, state):
    """Inicjalizuje GPIO. Zwraca False jeśli biblioteka niedostępna (np. na PC)."""
    try:
        import RPi.GPIO as GPIO
    except ImportError:
        logger.warning("RPi.GPIO niedostępne – tryb bez GPIO (np. komputer deweloperski)")
        return False

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    # Wyjścia – LEDy
    GPIO.setup(PIN_LED_GREEN, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(PIN_LED_RED,   GPIO.OUT, initial=GPIO.HIGH)

    # Wejścia – przyciski z podciąganiem wewnętrznym
    for pin in (PIN_BTN_PLAY, PIN_BTN_NEXT, PIN_BTN_PREV, PIN_SW):
        GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    # Wejścia – enkoder
    GPIO.setup(PIN_CLK, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    GPIO.setup(PIN_DT,  GPIO.IN, pull_up_down=GPIO.PUD_UP)

    # ── Callbacki przycisków ──

    def on_play(channel):
        logger.info("Przycisk: play/stop")
        player.toggle()
        update_leds(state, GPIO)

    def on_next(channel):
        logger.info("Przycisk: następna stacja")
        was_playing = state.is_playing
        player.stop()
        state.next_station()
        if was_playing:
            station = state.get_current_station()
            if station:
                player.play(station["url"])
        update_leds(state, GPIO)

    def on_prev(channel):
        logger.info("Przycisk: poprzednia stacja")
        was_playing = state.is_playing
        player.stop()
        state.prev_station()
        if was_playing:
            station = state.get_current_station()
            if station:
                player.play(station["url"])
        update_leds(state, GPIO)

    def on_encoder_sw(channel):
        logger.info("Enkoder SW: wyciszenie/przywrócenie")
        if state.volume > 0:
            state._muted_volume = state.volume
            player.set_volume(0)
        else:
            player.set_volume(getattr(state, "_muted_volume", 50))

    def on_rotate(channel):
        dt_val = GPIO.input(PIN_DT)
        if dt_val:
            player.change_volume(+VOLUME_STEP)
            logger.debug(f"Enkoder: +{VOLUME_STEP}% → {state.volume}%")
        else:
            player.change_volume(-VOLUME_STEP)
            logger.debug(f"Enkoder: -{VOLUME_STEP}% → {state.volume}%")

    GPIO.add_event_detect(PIN_BTN_PLAY, GPIO.FALLING, callback=on_play, bouncetime=200)
    GPIO.add_event_detect(PIN_BTN_NEXT, GPIO.FALLING, callback=on_next, bouncetime=200)
    GPIO.add_event_detect(PIN_BTN_PREV, GPIO.FALLING, callback=on_prev, bouncetime=200)
    GPIO.add_event_detect(PIN_SW,       GPIO.FALLING, callback=on_encoder_sw, bouncetime=300)
    GPIO.add_event_detect(PIN_CLK,      GPIO.FALLING, callback=on_rotate, bouncetime=5)

    logger.info("GPIO zainicjalizowane")
    return True


def update_leds(state, GPIO=None):
    """Aktualizuje LEDy na podstawie stanu odtwarzania."""
    if GPIO is None:
        try:
            import RPi.GPIO as GPIO
        except ImportError:
            return
    GPIO.output(PIN_LED_GREEN, GPIO.HIGH if state.is_playing else GPIO.LOW)
    GPIO.output(PIN_LED_RED,   GPIO.LOW  if state.is_playing else GPIO.HIGH)


def cleanup():
    try:
        import RPi.GPIO as GPIO
        GPIO.cleanup()
    except ImportError:
        pass
