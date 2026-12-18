"""
--------------------------------------------------------------------------
Morning Routine Lamp - Sunrise Alarm with Medication Reminder
--------------------------------------------------------------------------
EDES 301 Project 1 - Safa Merani

Builds on the ENGI 301 Sunrise Alarm Clock (Sahana P.) and course code
by Erik Welsh (opc client, Buzzer template). Buttons and indicator
LEDs use my own 3buttons.py and led.py drivers.

What it does:
  * Webpage (http://192.168.7.2:8081) to set the wake-up time, the
    medication time and the sunrise length, and turn each on or off.
  * Sunrise: the LED strip shifts dark -> blue -> purple -> pink -> red
    -> orange -> yellow -> warm white while getting brighter, finishing
    at the wake-up time. Lights stay on for a while, then turn off.
  * Wake-up alarm: at the wake-up time the buzzer plays Carol of the Bells.
      Snooze button    -> quiet for SNOOZE_MINUTES, then plays again
      Stop alarm button -> stops the wake-up alarm
  * Medication reminder: at the medication time the buzzer plays a song
    until the medication button is pressed.
  * Indicator LEDs: one lights while the wake-up alarm is set, the other
    while the medication reminder is set.
  * Repeats every day.

Needs (in the same folder): opc.py, buzzer_template.py
Needs (in project_01, one level up): 3buttons.py, led.py
Needs running: opc-server (sudo ./run-opc-server in LED_strip)
Run with:  sudo python3 sunrise_alarm.py
--------------------------------------------------------------------------
"""

import json
import os
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import importlib
import sys

import Adafruit_BBIO.GPIO as GPIO
import opc
from buzzer_template import Buzzer

# Button class from my own 3buttons.py and LED class from my own led.py
# (both in the project_01 folder, one level up). 3buttons starts with a
# number, so it is loaded with importlib.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
Button = importlib.import_module("3buttons").Button
from led import LED    # my own led.py (also in project_01)

# ------------------------------------------------------------------------
# Pins (Adafruit_BBIO names)
# ------------------------------------------------------------------------

SNOOZE_PIN     = "P2_7"    # snooze button
STOP_ALARM_PIN = "P2_9"    # stop wake-up alarm button
MED_BUTTON_PIN = "P2_11"   # "I took my medicine" button
BUZZER_PIN     = "P2_1"    # buzzer (must be a PWM pin)
WAKE_LED_PIN   = "P2_2"    # indicator: wake-up alarm is set
MED_LED_PIN    = "P2_10"   # indicator: medication reminder is set

BUTTONS_PRESS_LOW = False  # pull-down wiring: button reads 1 when pressed

# ------------------------------------------------------------------------
# Settings you can change
# ------------------------------------------------------------------------

NUM_LEDS     = 30        # LEDs on the strip
MAX_BRIGHT   = 0.4       # 0.4 on PocketBeagle power; up to 1.0 on wall adapter
START_BRIGHT = 0.6       # starting glow, as a fraction of MAX_BRIGHT
SEND_EVERY   = 0.5       # seconds between LED updates (don't flood the server)

SNOOZE_MINUTES = 9       # how long snooze lasts
SOUND_TIMEOUT_MIN = 30   # give up on an alarm/reminder after this long

WEB_PORT     = 8081      # webpage port (8080 is used by nginx)

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "alarm_settings.json")

DEFAULT_SETTINGS = {
    "wake_enabled": False,      # nothing goes off until you turn it on
    "wake_time": "07:00",       # sunrise finishes + wake alarm plays
    "med_enabled": False,
    "med_time": "07:30",        # medication reminder
    "sunrise_minutes": 15,      # how long the sunrise takes
    "lights_on_minutes": 30,    # how long lights stay on after wake time
}

# Sunrise colors, from night to full morning light (R, G, B)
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

# Songs: (frequency in Hz, beats). None = rest. All are public domain.
B4, C5, D5, E5, F5, G5 = 493.88, 523.25, 587.33, 659.25, 698.46, 783.99
A5, BB5, C6, D6 = 880.00, 932.33, 1046.50, 1174.66
BEAT = 0.25  # seconds per beat

# Wake-up: Carol of the Bells - the bell motif from Mykola Leontovych's
# "Shchedryk" (1916)
_BELL = [(BB5, 1), (A5, 0.5), (BB5, 0.5), (G5, 1)]
_BELL_HIGH = [(D6, 1), (C6, 0.5), (D6, 0.5), (BB5, 1)]
WAKE_SONG = _BELL * 4 + _BELL_HIGH * 2 + _BELL * 2 + [(None, 3)]

# Other choice: Deck the Halls (traditional Welsh melody). To use it for the
# wake-up alarm, change the line above to:  WAKE_SONG = DECK_THE_HALLS
DECK_THE_HALLS = [
    (G5, 1.5), (F5, 0.5), (E5, 1), (D5, 1), (C5, 1), (D5, 1), (E5, 1), (C5, 1),
    (D5, 0.5), (E5, 0.5), (F5, 0.5), (D5, 0.5), (E5, 1.5), (D5, 0.5),
    (C5, 1), (B4, 1), (C5, 2),
    (None, 2),
]

# Medication: Jingle Bells (1857)
MED_SONG = [
    (E5, 1), (E5, 1), (E5, 2),
    (E5, 1), (E5, 1), (E5, 2),
    (E5, 1), (G5, 1), (C5, 1.5), (D5, 0.5), (E5, 4),
    (F5, 1), (F5, 1), (F5, 1.5), (F5, 0.5),
    (F5, 1), (E5, 1), (E5, 1), (E5, 0.5), (E5, 0.5),
    (E5, 1), (D5, 1), (D5, 1), (E5, 1), (D5, 2), (G5, 2),
    (None, 4),
]

# ------------------------------------------------------------------------
# Settings storage
# ------------------------------------------------------------------------

settings_lock = threading.Lock()


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE) as f:
            settings.update(json.load(f))
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2)


def parse_hhmm(text):
    """'07:30' -> (7, 30); raises ValueError if not a valid time."""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    if not m:
        raise ValueError("bad time")
    h, mi = int(m.group(1)), int(m.group(2))
    if not (0 <= h < 24 and 0 <= mi < 60):
        raise ValueError("bad time")
    return h, mi


def at_time(day, hhmm):
    h, m = parse_hhmm(hhmm)
    return datetime(day.year, day.month, day.day, h, m)


# ------------------------------------------------------------------------
# Sunrise lights
# ------------------------------------------------------------------------

def blend(a, b, t):
    """Mix color a into color b; t from 0.0 (all a) to 1.0 (all b)."""
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def sunrise_color(progress):
    """Color for a sunrise that is `progress` (0.0 - 1.0) of the way done."""
    progress = max(0.0, min(progress, 1.0))
    pos = progress * (len(STAGES) - 1)
    i = min(int(pos), len(STAGES) - 2)
    color = blend(STAGES[i], STAGES[i + 1], pos - i)
    brightness = MAX_BRIGHT * (START_BRIGHT + (1 - START_BRIGHT) * progress)
    return tuple(int(v * brightness) for v in color)


class Lights:
    """Runs one sunrise at a time on the LED strip."""

    def __init__(self):
        # Short connections: connect, send, close every time (like the test
        # scripts). Keeping one connection open all the time let the LED
        # server fall behind or ignore this program.
        self.client = opc.Client("localhost:7890", long_connection=False)
        self.send_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None
        self.status = "off"
        self.warned = False

    def show(self, color):
        with self.send_lock:
            ok = self.client.put_pixels([color] * NUM_LEDS, channel=0)
        if not ok and not self.warned:
            print("WARNING: can't reach the LED server (is opc-server running?)")
        self.warned = not ok
        return ok

    def off(self):
        self.stop_event.set()
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout=2)
        self.show((0, 0, 0))
        self.status = "off"

    def start_sunrise(self, start, end, off_at):
        """Sunrise from `start` to `end` (datetimes), lights off at `off_at`."""
        self.off()
        self.stop_event = threading.Event()
        self.thread = threading.Thread(
            target=self._run, args=(start, end, off_at, self.stop_event),
            daemon=True)
        self.thread.start()

    def _run(self, start, end, off_at, stop_event):
        total = max((end - start).total_seconds(), 1)
        self.status = "sunrise"
        last_color, last_sent = None, 0.0
        while not stop_event.is_set():
            now = datetime.now()
            if now >= off_at:
                break
            progress = (now - start).total_seconds() / total
            if progress >= 1:
                self.status = "on"
            color = sunrise_color(progress)
            # Only send when the color changes, and at most every SEND_EVERY
            # seconds. Sending 10 updates a second made the LED server fall
            # behind, so the strip lagged and "Lights off" arrived late.
            if color != last_color and time.time() - last_sent >= SEND_EVERY:
                self.show(color)
                last_color, last_sent = color, time.time()
            stop_event.wait(0.1)
        if not stop_event.is_set():
            self.show((0, 0, 0))
            self.status = "off"


# ------------------------------------------------------------------------
# Sounds (wake-up alarm and medication reminder share one buzzer)
# ------------------------------------------------------------------------

class SoundPlayer:
    """Plays songs on the buzzer, one at a time."""

    def __init__(self):
        self.buzzer = Buzzer(BUZZER_PIN)
        self.lock = threading.Lock()

    def play_until(self, song, buttons, cancel):
        """Play `song` on repeat until one of `buttons` is pressed, `cancel`
        is set, or the timeout passes. Returns the pressed button, "cancel"
        or "timeout"."""
        give_up = time.time() + SOUND_TIMEOUT_MIN * 60

        def wait(seconds):
            end = time.time() + seconds
            while time.time() < end:
                if cancel.is_set():
                    return "cancel"
                for b in buttons:
                    if b.is_pressed():
                        return b
                time.sleep(0.02)
            return None

        with self.lock:
            try:
                while time.time() < give_up:
                    for freq, beats in song:
                        length = beats * BEAT
                        if freq is None:
                            hit = wait(length)
                        else:
                            self.buzzer.play(freq, 0, False)   # start the tone
                            hit = wait(length * 0.85)
                            self.buzzer.stop()
                            hit = hit or wait(length * 0.15)
                        if hit:
                            return hit
                return "timeout"
            finally:
                self.buzzer.stop()


class WakeAlarm:
    """Wake-up song with snooze and stop buttons."""

    def __init__(self, sound):
        self.sound = sound
        self.snooze_button = Button(SNOOZE_PIN, press_low=BUTTONS_PRESS_LOW)
        self.stop_button = Button(STOP_ALARM_PIN, press_low=BUTTONS_PRESS_LOW)
        self.state = "idle"            # idle / ringing / snoozed
        self.snooze_until = None
        self.cancel = threading.Event()

    def start(self):
        if self.state != "idle":
            return
        self.cancel = threading.Event()
        self.state = "ringing"
        threading.Thread(target=self._run, args=(self.cancel,), daemon=True).start()

    def _run(self, cancel):
        print("Wake-up alarm! Snooze or stop.")
        while not cancel.is_set():
            self.state = "ringing"
            hit = self.sound.play_until(
                WAKE_SONG, [self.snooze_button, self.stop_button], cancel)
            if hit is self.snooze_button:
                self.snooze_until = datetime.now() + timedelta(minutes=SNOOZE_MINUTES)
                self.state = "snoozed"
                print("Snoozed until", self.snooze_until.strftime("%H:%M"))
                # wait out the snooze; stop button still cancels
                while datetime.now() < self.snooze_until and not cancel.is_set():
                    if self.stop_button.is_pressed():
                        cancel.set()
                    time.sleep(0.05)
                continue
            if hit is self.stop_button:
                print("Wake-up alarm stopped.")
            elif hit == "timeout":
                print("Wake-up alarm timed out.")
            break
        self.state = "idle"
        self.snooze_until = None

    def stop(self):
        self.cancel.set()


class MedReminder:
    """Medication song until the medication button is pressed."""

    def __init__(self, sound):
        self.sound = sound
        self.button = Button(MED_BUTTON_PIN, press_low=BUTTONS_PRESS_LOW)
        self.active = False
        self.last_taken = None
        self.cancel = threading.Event()

    def start(self):
        if self.active:
            return
        self.active = True
        self.cancel = threading.Event()
        threading.Thread(target=self._run, args=(self.cancel,), daemon=True).start()

    def _run(self, cancel):
        print("Medication reminder! Press the button after taking medicine.")
        hit = self.sound.play_until(MED_SONG, [self.button], cancel)
        if hit is self.button:
            self.last_taken = datetime.now()
            print("Medication taken at", self.last_taken.strftime("%H:%M"))
        elif hit == "timeout":
            print("Medication reminder timed out (button not pressed).")
        self.active = False

    def stop(self):
        self.cancel.set()


# ------------------------------------------------------------------------
# Main app: schedule
# ------------------------------------------------------------------------

class App:
    def __init__(self):
        self.settings = load_settings()
        self.lights = Lights()
        self.sound = SoundPlayer()
        self.wake_alarm = WakeAlarm(self.sound)
        self.reminder = MedReminder(self.sound)
        self.wake_led = LED(WAKE_LED_PIN)   # from led.py
        self.med_led = LED(MED_LED_PIN)
        self.sunrise_done_for = None   # wake datetime whose sunrise started
        self.alarm_done_for = None     # wake datetime whose alarm rang
        self.med_done_for = None       # date the reminder ran

    def sunrise_window(self, wake):
        s = self.settings
        start = wake - timedelta(minutes=int(s["sunrise_minutes"]))
        off_at = wake + timedelta(minutes=int(s["lights_on_minutes"]))
        return start, off_at

    def check_schedule(self):
        now = datetime.now()
        with settings_lock:
            s = dict(self.settings)

        # indicator LEDs show which alarms are set
        if s["wake_enabled"]:
            self.wake_led.on()
        else:
            self.wake_led.off()
        if s["med_enabled"]:
            self.med_led.on()
        else:
            self.med_led.off()

        if s["wake_enabled"]:
            # check today's and tomorrow's wake time (an early wake-up's
            # sunrise can start before midnight)
            for day in (now.date(), now.date() + timedelta(days=1)):
                wake = at_time(day, s["wake_time"])
                start, off_at = self.sunrise_window(wake)
                if start <= now < off_at and self.sunrise_done_for != wake:
                    self.sunrise_done_for = wake
                    print("Sunrise starting for wake-up at", wake.strftime("%H:%M"))
                    self.lights.start_sunrise(start, wake, off_at)
                if wake <= now < wake + timedelta(minutes=2) and self.alarm_done_for != wake:
                    self.alarm_done_for = wake
                    self.wake_alarm.start()

        if s["med_enabled"]:
            med = at_time(now.date(), s["med_time"])
            if med <= now < med + timedelta(minutes=2) and self.med_done_for != now.date():
                self.med_done_for = now.date()
                self.reminder.start()

    # ---- text for the webpage ----------------------------------------------
    def next_sunrise_text(self):
        if not self.settings["wake_enabled"]:
            return "wake-up alarm is off"
        now = datetime.now()
        for day in (now.date(), now.date() + timedelta(days=1)):
            start, off_at = self.sunrise_window(at_time(day, self.settings["wake_time"]))
            if now < off_at:
                return "running now" if start <= now else start.strftime("%a %H:%M")
        return "-"

    def alarm_status_text(self):
        if self.wake_alarm.state == "ringing":
            return "ringing - press snooze or stop"
        if self.wake_alarm.state == "snoozed":
            return "snoozed until " + self.wake_alarm.snooze_until.strftime("%H:%M")
        return "quiet"

    def med_status_text(self):
        if not self.settings["med_enabled"]:
            return "reminder is off"
        if self.reminder.active:
            return "buzzing now - press the button"
        t = self.reminder.last_taken
        if t and t.date() == datetime.now().date():
            return "taken at " + t.strftime("%H:%M")
        return "not yet (reminder at %s)" % self.settings["med_time"]

    def run(self):
        while True:
            try:
                self.check_schedule()
            except Exception as e:      # keep the alarm alive no matter what
                print("Schedule error:", e)
            time.sleep(0.5)


def sync_clock(browser_time):
    """Set the PocketBeagle clock from the browser's time ('YYYY-MM-DD HH:MM:SS')
    if it is off by more than a minute (no WiFi = no internet time)."""
    try:
        t = datetime.strptime(browser_time, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return False
    if abs((t - datetime.now()).total_seconds()) < 60:
        return False
    result = subprocess.run(["date", "-s", browser_time],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode == 0:
        print("Clock set from browser to", browser_time)
        return True
    return False


# ------------------------------------------------------------------------
# Webpage
# ------------------------------------------------------------------------

PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Morning Routine Lamp</title>
<style>
 body {{ font-family: sans-serif; max-width: 420px; margin: 24px auto;
        padding: 0 16px; background: #1b1b2f; color: #f4f1ea; }}
 h1 {{ font-size: 1.5em; margin-bottom: 4px; }}
 .now {{ color: #ffb86b; margin-top: 0; }}
 .card {{ background: #26264a; border-radius: 12px; padding: 16px; margin: 16px 0; }}
 label {{ display: block; margin: 12px 0 4px; }}
 label.check {{ display: flex; align-items: center; gap: 8px; font-weight: bold; }}
 label.check input {{ width: 22px; height: 22px; }}
 input {{ font-size: 1.2em; padding: 6px; width: 100%; box-sizing: border-box; }}
 button {{ font-size: 1.1em; padding: 10px; width: 100%; margin-top: 12px;
           border: 0; border-radius: 8px; background: #ff9f43; color: #1b1b2f; }}
 button.alt {{ background: #44446e; color: #f4f1ea; }}
 .msg {{ background: #2e5e3a; padding: 8px 12px; border-radius: 8px; }}
 .row {{ margin: 4px 0; }}
</style></head>
<body>
<h1>Morning Routine Lamp</h1>
<p class="now">Lamp clock: <span id="now">{now}</span> &nbsp;|&nbsp; Lights: <span id="lights">{light_status}</span></p>
{message}
<form class="card" method="post" action="/save" onsubmit="stamp(this)">
 <label class="check"><input type="checkbox" name="wake_enabled" {wake_checked}> Wake-up alarm on</label>
 <label>Wake-up time (sunrise finishes, alarm plays)</label>
 <input type="time" name="wake_time" value="{wake_time}" required>
 <label>Sunrise length (minutes)</label>
 <input type="number" name="sunrise_minutes" min="1" max="120" value="{sunrise_minutes}">
 <label>Lights stay on after wake-up (minutes)</label>
 <input type="number" name="lights_on_minutes" min="1" max="240" value="{lights_on_minutes}">
 <hr>
 <label class="check"><input type="checkbox" name="med_enabled" {med_checked}> Medication reminder on</label>
 <label>Medication time</label>
 <input type="time" name="med_time" value="{med_time}" required>
 <input type="hidden" name="browser_time">
 <button type="submit">Save</button>
</form>
<div class="card">
 <div class="row">Next sunrise: <b id="next_sunrise">{next_sunrise}</b></div>
 <div class="row">Wake-up alarm: <b id="alarm_status">{alarm_status}</b></div>
 <div class="row">Medication today: <b id="med_status">{med_status}</b></div>
 <form method="post" action="/test_sunrise"><button class="alt">Test sunrise (1 minute)</button></form>
 <form method="post" action="/test_alarm"><button class="alt">Test wake-up alarm</button></form>
 <form method="post" action="/test_reminder"><button class="alt">Test medication reminder</button></form>
 <form method="post" action="/stop_all"><button class="alt">Lights off / stop all sounds</button></form>
</div>
<script>
function pad(n) {{ return (n < 10 ? "0" : "") + n; }}
function stamp(form) {{
  var d = new Date();
  form.browser_time.value = d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" +
    pad(d.getDate()) + " " + pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" +
    pad(d.getSeconds());
}}
// Update the status every 3 seconds without reloading the page
function refreshStatus() {{
  fetch("/status").then(function (r) {{ return r.json(); }}).then(function (s) {{
    for (var k in s) {{
      var el = document.getElementById(k);
      if (el) {{ el.textContent = s[k]; }}
    }}
  }}).catch(function () {{}});
}}
setInterval(refreshStatus, 3000);
</script>
</body></html>"""

app = None


class Handler(BaseHTTPRequestHandler):
    def _page(self, message=""):
        s = app.settings
        body = PAGE.format(
            now=datetime.now().strftime("%a %b %d, %H:%M"),
            light_status=app.lights.status,
            message=('<p class="msg">%s</p>' % message) if message else "",
            wake_checked="checked" if s["wake_enabled"] else "",
            med_checked="checked" if s["med_enabled"] else "",
            wake_time=s["wake_time"], med_time=s["med_time"],
            sunrise_minutes=s["sunrise_minutes"],
            lights_on_minutes=s["lights_on_minutes"],
            next_sunrise=app.next_sunrise_text(),
            alarm_status=app.alarm_status_text(),
            med_status=app.med_status_text(),
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _redirect(self, message):
        # Post/Redirect/Get so refreshing the page doesn't resubmit
        self.send_response(303)
        self.send_header("Location", "/?msg=" + message.replace(" ", "+"))
        self.end_headers()

    def _status(self):
        body = json.dumps({
            "now": datetime.now().strftime("%a %b %d, %H:%M"),
            "lights": app.lights.status,
            "next_sunrise": app.next_sunrise_text(),
            "alarm_status": app.alarm_status_text(),
            "med_status": app.med_status_text(),
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/status":
            return self._status()
        msg = ""
        if "?msg=" in self.path:
            msg = parse_qs(self.path.split("?", 1)[1]).get("msg", [""])[0]
            msg = re.sub(r"[^A-Za-z0-9 :.,!-]", "", msg)   # keep it plain text
        self._page(msg)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        form = parse_qs(self.rfile.read(length).decode())

        if self.path == "/save":
            try:
                new = {
                    "wake_enabled": "wake_enabled" in form,
                    "wake_time": form["wake_time"][0],
                    "med_enabled": "med_enabled" in form,
                    "med_time": form["med_time"][0],
                    "sunrise_minutes": int(form["sunrise_minutes"][0]),
                    "lights_on_minutes": int(form["lights_on_minutes"][0]),
                }
                parse_hhmm(new["wake_time"])
                parse_hhmm(new["med_time"])
                if not (1 <= new["sunrise_minutes"] <= 120 and
                        1 <= new["lights_on_minutes"] <= 240):
                    raise ValueError
            except (KeyError, ValueError):
                return self._redirect("Could not save - check the times")
            clock_fixed = sync_clock(form.get("browser_time", [""])[0])
            with settings_lock:
                app.settings = new
                save_settings(new)
                # allow the new times to trigger today
                app.sunrise_done_for = None
                app.alarm_done_for = None
                app.med_done_for = None
            if not new["wake_enabled"]:
                app.lights.off()
                app.wake_alarm.stop()
            print("Settings saved:", new)
            return self._redirect("Saved! Clock updated too." if clock_fixed else "Saved!")

        if self.path == "/test_sunrise":
            now = datetime.now()
            app.lights.start_sunrise(now, now + timedelta(minutes=1),
                                     now + timedelta(minutes=1, seconds=30))
            return self._redirect("Test sunrise running")

        if self.path == "/test_alarm":
            app.wake_alarm.start()
            return self._redirect("Wake-up alarm ringing - press snooze or stop")

        if self.path == "/test_reminder":
            app.reminder.start()
            return self._redirect("Reminder buzzing - press the medication button")

        if self.path == "/stop_all":
            app.lights.off()
            app.wake_alarm.stop()
            app.reminder.stop()
            return self._redirect("Lights off, sounds stopped")

        self.send_error(404)

    def log_message(self, fmt, *args):
        pass   # keep the terminal quiet


# ------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------

if __name__ == "__main__":
    app = App()
    if not app.lights.client.can_connect():
        print("WARNING: LED server not running. Start it with: sudo ./run-opc-server")
    server = ThreadingHTTPServer(("0.0.0.0", WEB_PORT), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("Webpage running on port %d" % WEB_PORT)
    s = app.settings
    print("Wake-up %s (%s), medication %s (%s)" % (
        s["wake_time"], "on" if s["wake_enabled"] else "off",
        s["med_time"], "on" if s["med_enabled"] else "off"))
    try:
        app.run()
    except KeyboardInterrupt:
        pass
    finally:
        app.wake_alarm.stop()
        app.reminder.stop()
        app.lights.off()
        app.wake_led.off()
        app.med_led.off()
        app.sound.buzzer.cleanup()
        server.shutdown()
        print("Program Complete.")
