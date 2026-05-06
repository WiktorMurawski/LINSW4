# Radio internetowe – Raspberry Pi 4

## Wymagania

```bash
sudo apt update
sudo apt install mpv python3-pip alsa-utils

pip3 install flask RPi.GPIO
```

## Podłączenie GPIO (BCM)

| Element           | Pin GPIO |
|-------------------|----------|
| Enkoder CLK       | 5        |
| Enkoder DT        | 6        |
| Enkoder SW        | 13       |
| Przycisk play/stop| 17       |
| Przycisk next     | 18       |
| Przycisk prev     | 10       |
| LED zielony       | 22       |
| LED czerwony      | 24       |

Piny + enkodera → 3.3V, GND → GND. Przyciski i LEDy → GND przez rezystor ~330Ω.

## Uruchomienie

```bash
python3 main.py
```

Interfejs WWW dostępny pod: `http://<ip-raspberry>:5000`

Adres IP Raspberry sprawdzisz komendą: `hostname -I`

## Dostosowanie pinów GPIO

Numery pinów zmienisz na górze pliku `gpio_handler.py` (stałe PIN_*).

## Sterowanie

### Fizyczne (GPIO)
- **Pokrętło** – głośność (w lewo / w prawo)
- **Wciśnięcie pokrętła** – wyciszenie / przywrócenie głośności
- **Przycisk play/stop** – start / zatrzymanie odtwarzania
- **Przycisk następna/poprzednia** – zmiana stacji (podczas odtwarzania automatycznie gra nową)
- **LED zielona** – trwa odtwarzanie
- **LED czerwona** – zatrzymane

### Interfejs WWW
- Odtwarzaj / zatrzymaj / zmiana stacji
- Dodawanie i usuwanie stacji z listy (zapisywane do `stations.json`)
- Podgląd aktualnego stanu i głośności

## Struktura plików

```
radio/
├── main.py           # punkt wejścia
├── player.py         # sterowanie mpv i głośnością (amixer)
├── gpio_handler.py   # enkoder, przyciski, LEDy
├── web.py            # serwer Flask + REST API
├── state.py          # wspólny stan (wątkobezpieczny)
├── stations.json     # lista stacji (edytowalna przez WWW)
└── templates/
    └── index.html    # interfejs webowy
```
