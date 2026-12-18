import time
import opc

client = opc.Client('localhost:7890')
print('connected' if client.can_connect() else 'NOT connected')

NUM_LEDS = 30        # LEDs on your strip
DURATION = 60        # seconds for the whole sunrise (use 300+ for a real alarm)
MAX_BRIGHT = 0.4     # brightness at the end: 0.4 on PocketBeagle power, up to 1.0 on wall adapter
START_BRIGHT = 0.3   # brightness at the start, as a fraction of MAX_BRIGHT (faint glow)

# Sunrise stages, from night to full morning light
STAGES = [
    (0, 0, 0),        # dark
    (0, 0, 150),      # deep night blue
    (120, 0, 200),    # purple
    (220, 50, 140),   # pink
    (255, 30, 0),     # red-orange
    (255, 110, 0),    # orange
    (255, 200, 40),   # yellow
    (255, 220, 150),  # warm white (full sunrise)
]

def blend(a, b, t):
    """Mix color a into color b; t goes from 0.0 (all a) to 1.0 (all b)."""
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

start = time.time()
while True:
    progress = min((time.time() - start) / DURATION, 1.0)   # 0.0 -> 1.0

    # Color: move through the stages
    pos = progress * (len(STAGES) - 1)
    i = min(int(pos), len(STAGES) - 2)
    color = blend(STAGES[i], STAGES[i + 1], pos - i)

    # Brightness: ramp from START_BRIGHT up to full MAX_BRIGHT
    brightness = MAX_BRIGHT * (START_BRIGHT + (1 - START_BRIGHT) * progress)
    color = tuple(int(v * brightness) for v in color)

    client.put_pixels([color] * NUM_LEDS, channel=0)
    time.sleep(0.1)
