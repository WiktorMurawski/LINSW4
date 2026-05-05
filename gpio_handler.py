import threading
import time
import logging

logger = logging.getLogger(__name__)

# ── Numery pinów GPIO (BCM) – dostosuj do swojego podłączenia ──
PIN_CLK = 17   # enkoder CLK
PIN_DT  = 18   # enkoder DT
PIN_SW  = 27   # enkoder SW (przycisk w pokrętle) – wyciszenie

PIN_BTN_PLAY = 23   # przycisk play/stop
PIN_BTN_NEXT = 24   # następna stacja
PIN_BTN_PREV = 25   # poprzednia stacja

PIN_LED_GREEN = 5   # odtwarzanie
PIN_LED_RED   = 6   # zatrzymane

VOLUME_STEP   = 3           # % na jeden krok enkodera
DEBOUNCE_NS   = 200_000_000 # 200 ms – dla przycisków
DEBOUNCE_ENC  = 5_000_000   # 5 ms  – dla enkodera CLK

CHIP = "gpiochip0"  # na RPi4 zazwyczaj gpiochip0

# Globalne uchwyty – potrzebne do update_leds() i cleanup()
_led_request = None
_stop_event  = threading.Event()


def setup(player, state):
    """Inicjalizuje GPIO. Zwraca False jeśli gpiod niedostępny."""
    global _led_request

    try:
        import gpiod
        from gpiod.line import Direction, Edge, Bias, Value
    except ImportError:
        logger.warning("gpiod niedostępne – tryb bez GPIO")
        return False

    try:
        chip = gpiod.Chip(CHIP)
    except Exception as e:
        logger.error(f"Nie można otworzyć {CHIP}: {e}")
        return False

    # ── LEDy (wyjścia) ──
    _led_request = chip.request_lines(
        config={
            PIN_LED_GREEN: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE),
            PIN_LED_RED:   gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.ACTIVE),
        },
        consumer="radio-leds",
    )

    # ── Przyciski (wejścia z detekcją opadającego zbocza) ──
    btn_request = chip.request_lines(
        config={
            PIN_BTN_PLAY: gpiod.LineSettings(
                direction=Direction.INPUT,
                bias=Bias.PULL_UP,
                edge_detection=Edge.FALLING,
                debounce_period=DEBOUNCE_NS,
            ),
            PIN_BTN_NEXT: gpiod.LineSettings(
                direction=Direction.INPUT,
                bias=Bias.PULL_UP,
                edge_detection=Edge.FALLING,
                debounce_period=DEBOUNCE_NS,
            ),
            PIN_BTN_PREV: gpiod.LineSettings(
                direction=Direction.INPUT,
                bias=Bias.PULL_UP,
                edge_detection=Edge.FALLING,
                debounce_period=DEBOUNCE_NS,
            ),
            PIN_SW: gpiod.LineSettings(
                direction=Direction.INPUT,
                bias=Bias.PULL_UP,
                edge_detection=Edge.FALLING,
                debounce_period=DEBOUNCE_NS,
            ),
        },
        consumer="radio-buttons",
    )

    # ── Enkoder (CLK z detekcją zbocza, DT odczyt poziomu) ──
    enc_request = chip.request_lines(
        config={
            PIN_CLK: gpiod.LineSettings(
                direction=Direction.INPUT,
                bias=Bias.PULL_UP,
                edge_detection=Edge.FALLING,
                debounce_period=DEBOUNCE_ENC,
            ),
            PIN_DT: gpiod.LineSettings(
                direction=Direction.INPUT,
                bias=Bias.PULL_UP,
            ),
        },
        consumer="radio-encoder",
    )

    # ── Wątki nasłuchujące ──
    threading.Thread(
        target=_button_loop,
        args=(btn_request, player, state),
        daemon=True,
        name="gpio-buttons",
    ).start()

    threading.Thread(
        target=_encoder_loop,
        args=(enc_request, player, state),
        daemon=True,
        name="gpio-encoder",
    ).start()

    logger.info("GPIO zainicjalizowane (gpiod v2)")
    return True


def _button_loop(request, player, state):
    """Wątek obsługujący przyciski – blokuje się na read_edge_events()."""
    from gpiod.line import Value

    while not _stop_event.is_set():
        try:
            # timeout=0.5s – żeby _stop_event był regularnie sprawdzany
            events = request.read_edge_events(max_events=4, timeout=0.5)
        except Exception as e:
            logger.error(f"Błąd odczytu przycisków: {e}")
            break

        for event in events:
            pin = event.line_offset

            if pin == PIN_BTN_PLAY:
                logger.info("Przycisk: play/stop")
                player.toggle()
                update_leds(state)

            elif pin == PIN_BTN_NEXT:
                logger.info("Przycisk: następna stacja")
                _change_station(player, state, direction="next")

            elif pin == PIN_BTN_PREV:
                logger.info("Przycisk: poprzednia stacja")
                _change_station(player, state, direction="prev")

            elif pin == PIN_SW:
                logger.info("Enkoder SW: wyciszenie/przywrócenie")
                if state.volume > 0:
                    state._muted_volume = state.volume
                    player.set_volume(0)
                else:
                    player.set_volume(getattr(state, "_muted_volume", 50))


def _encoder_loop(request, player, state):
    """Wątek obsługujący enkoder obrotowy."""
    from gpiod.line import Value

    while not _stop_event.is_set():
        try:
            events = request.read_edge_events(max_events=4, timeout=0.5)
        except Exception as e:
            logger.error(f"Błąd odczytu enkodera: {e}")
            break

        for event in events:
            if event.line_offset != PIN_CLK:
                continue
            # Odczyt poziomu DT określa kierunek obrotu
            dt_val = request.get_value(PIN_DT)
            if dt_val == Value.ACTIVE:
                player.change_volume(+VOLUME_STEP)
                logger.debug(f"Enkoder: +{VOLUME_STEP}% → {state.volume}%")
            else:
                player.change_volume(-VOLUME_STEP)
                logger.debug(f"Enkoder: -{VOLUME_STEP}% → {state.volume}%")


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
    """Aktualizuje LEDy na podstawie stanu odtwarzania."""
    if _led_request is None:
        return
    try:
        from gpiod.line import Value
        _led_request.set_values({
            PIN_LED_GREEN: Value.ACTIVE   if state.is_playing else Value.INACTIVE,
            PIN_LED_RED:   Value.INACTIVE if state.is_playing else Value.ACTIVE,
        })
    except Exception as e:
        logger.warning(f"Błąd zapisu LED: {e}")


def cleanup():
    _stop_event.set()
    if _led_request is not None:
        try:
            _led_request.release()
        except Exception:
            pass
