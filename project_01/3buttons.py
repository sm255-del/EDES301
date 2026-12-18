
"""
--------------------------------------------------------------------------
Button Driver
--------------------------------------------------------------------------
Supports buttons using either pull-up or pull-down resistor configurations.

For pull-up wiring:
    Not pressed = HIGH
    Pressed     = LOW
    Use press_low=True

For pull-down wiring:
    Not pressed = LOW
    Pressed     = HIGH
    Use press_low=False

This project uses pull-down wiring.
--------------------------------------------------------------------------
"""

import time
import Adafruit_BBIO.GPIO as GPIO


# ------------------------------------------------------------------------
# Constants
# ------------------------------------------------------------------------

HIGH = GPIO.HIGH
LOW = GPIO.LOW


# ------------------------------------------------------------------------
# Button Class
# ------------------------------------------------------------------------

class Button:
    """Button Class"""

    def __init__(self, pin=None, press_low=True, sleep_time=0.1):

        if pin is None:
            raise ValueError("Pin not provided for Button()")

        self.pin = pin

        # Select pull-up or pull-down configuration
        if press_low:
            self.unpressed_value = HIGH
            self.pressed_value = LOW
        else:
            self.unpressed_value = LOW
            self.pressed_value = HIGH

        self.sleep_time = sleep_time
        self.press_duration = 0.0

        # Callback variables
        self.pressed_callback = None
        self.pressed_callback_value = None

        self.unpressed_callback = None
        self.unpressed_callback_value = None

        self.on_press_callback = None
        self.on_press_callback_value = None

        self.on_release_callback = None
        self.on_release_callback_value = None

        self._setup()

    # --------------------------------------------------------------------
    # Hardware Setup
    # --------------------------------------------------------------------

    def _setup(self):
        """Set up the GPIO pin."""
        GPIO.setup(self.pin, GPIO.IN)

    # --------------------------------------------------------------------
    # Button State
    # --------------------------------------------------------------------

    def is_pressed(self):
        """Return True if the button is pressed."""
        return GPIO.input(self.pin) == self.pressed_value

    # --------------------------------------------------------------------
    # Wait for Button Press
    # --------------------------------------------------------------------

    def wait_for_press(self):
        """
        Wait until the button is pressed and released.
        Executes callbacks while waiting.
        """

        # Wait for button press
        while GPIO.input(self.pin) == self.unpressed_value:

            if self.unpressed_callback is not None:
                self.unpressed_callback_value = self.unpressed_callback()

            time.sleep(self.sleep_time)

        # Record press time
        button_press_time = time.time()

        # Execute on-press callback
        if self.on_press_callback is not None:
            self.on_press_callback_value = self.on_press_callback()

        # Wait for button release
        while GPIO.input(self.pin) == self.pressed_value:

            if self.pressed_callback is not None:
                self.pressed_callback_value = self.pressed_callback()

            time.sleep(self.sleep_time)

        # Calculate press duration
        self.press_duration = time.time() - button_press_time

        # Execute on-release callback
        if self.on_release_callback is not None:
            self.on_release_callback_value = self.on_release_callback()

    # --------------------------------------------------------------------
    # Press Duration
    # --------------------------------------------------------------------

    def get_last_press_duration(self):
        """Return the duration of the last button press."""
        return self.press_duration

    # --------------------------------------------------------------------
    # Cleanup
    # --------------------------------------------------------------------

    def cleanup(self):
        """Clean up button hardware."""
        pass

    # --------------------------------------------------------------------
    # Callback Functions
    # --------------------------------------------------------------------

    def set_pressed_callback(self, function):
        self.pressed_callback = function

    def get_pressed_callback_value(self):
        return self.pressed_callback_value

    def set_unpressed_callback(self, function):
        self.unpressed_callback = function

    def get_unpressed_callback_value(self):
        return self.unpressed_callback_value

    def set_on_press_callback(self, function):
        self.on_press_callback = function

    def get_on_press_callback_value(self):
        return self.on_press_callback_value

    def set_on_release_callback(self, function):
        self.on_release_callback = function

    def get_on_release_callback_value(self):
        return self.on_release_callback_value


# ------------------------------------------------------------------------
# Main Script: Test All Three Buttons
# ------------------------------------------------------------------------

if __name__ == '__main__':

    print("Three-Button Test")

    # CHANGE THESE TO YOUR ACTUAL GPIO PINS
    SNOOZE_PIN = "P2_7"
    STOP_ALARM_PIN = "P2_9"
    STOP_MEDS_PIN = "P2_11"

    # Create the three button objects.
    # press_low=False because this project uses pull-down wiring.

    snooze_button = Button(SNOOZE_PIN, press_low=False)
    stop_alarm_button = Button(STOP_ALARM_PIN, press_low=False)
    stop_meds_button = Button(STOP_MEDS_PIN, press_low=False)

    try:

        print("Testing buttons. Press Ctrl+C to exit.")

        while True:

            if snooze_button.is_pressed():
                print("Snooze button pressed!")
                snooze_button.wait_for_press()

            if stop_alarm_button.is_pressed():
                print("Stop alarm button pressed!")
                stop_alarm_button.wait_for_press()

            if stop_meds_button.is_pressed():
                print("Stop medication reminder button pressed!")
                stop_meds_button.wait_for_press()

            time.sleep(0.05)

    except KeyboardInterrupt:
        print("\nButton test stopped.")

    finally:
        snooze_button.cleanup()
        stop_alarm_button.cleanup()
        stop_meds_button.cleanup()

        print("Test complete.")
