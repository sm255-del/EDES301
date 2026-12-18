#!/bin/bash
# Starts the Morning Routine Lamp: pins, LED server, then the alarm program.
DIR=/var/lib/cloud9/EDES301/project_01/sunrise_alarm_clock

# 1. Set up the pins
$DIR/configure_pins_alarm.sh

# 2. Start the LED server in the background
cd $DIR/LED_strip
./opc-server --config config.json > /dev/null 2>&1 &
sleep 5

# 3. Start the alarm program (webpage, sunrise, reminders)
cd $DIR
python3 sunrise_alarm.py
