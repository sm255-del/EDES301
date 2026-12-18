#!/bin/bash
# --------------------------------------------------------------------------
# Morning Routine Lamp - Configure Pins
# --------------------------------------------------------------------------
# Run once after every boot (pin settings reset on reboot):
#   sudo ./configure_pins_alarm.sh
# --------------------------------------------------------------------------

# LED strip data pin
config-pin P1_08 gpio

# Buttons (pull-down: read 0 when not pressed, 1 when pressed)
config-pin P2_07 gpio_pd    # snooze
config-pin P2_09 gpio_pd    # stop wake-up alarm
config-pin P2_11 gpio_pd    # medication taken

# Indicator LEDs (outputs)
config-pin P2_02 gpio       # wake-up alarm is set
config-pin P2_10 gpio       # medication reminder is set

# Buzzer (needs a PWM pin)
config-pin P2_01 pwm

echo "Pins configured:"
for p in P1_08 P2_07 P2_09 P2_11 P2_02 P2_10 P2_01; do
    config-pin -q $p
done
