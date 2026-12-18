# Morning Routine Lamp

All the code to run this program is in the folder `sunrise_alarm_clock`, plus `3buttons.py` and `led.py` in this folder. The code should be downloaded to `/var/lib/cloud9/EDES301/project_01/` on the PocketBeagle and run from Cloud9. If you put it somewhere else, change the folder path in run_alarm.sh and in the crontab line. All the hardware and wiring can be found on the Hackster.io page: [Morning Routine Lamp](https://www.hackster.io/sm255/edes-301-morning-routine-sunrise-lamp-1715b7)

## Steps to Run

1. Wire up all the components according to the Hackster page.
2. Connect the PocketBeagle to the internet.
3. Set up the PocketBeagle to run Python by running `sudo apt-get update`, `sudo apt-get install build-essential python3-dev python3-pip -y`, and `sudo pip3 install --upgrade Adafruit_BBIO`. Set your time zone with `sudo timedatectl set-timezone America/Chicago`.
4. Check that the PocketBeagle can control the LED strip: run `ls /sys/class/uio`. If it lists `uio0` to `uio7`, go to the next step. If not, open `/boot/uEnv.txt`, put a `#` in front of the line that says `RPROC`, remove the `#` from the line that says `UIO`, and run `sudo reboot`.
5. Run `sudo ./run_alarm.sh` within the `sunrise_alarm_clock` folder. This sets up the pins, starts the LED strip and starts the alarm. (If it says "Permission denied", run `chmod +x *.sh LED_strip/opc-server` first.)
6. To make it start by itself when the PocketBeagle turns on, run `sudo crontab -e` and add this line at the bottom:
   ```
   @reboot sleep 30 && bash /var/lib/cloud9/EDES301/project_01/sunrise_alarm_clock/run_alarm.sh > /var/lib/cloud9/logs/cronlog 2>&1
   ```
   (Run `sudo mkdir -p /var/lib/cloud9/logs` once first.)

## Using the Webpage

1. With the PocketBeagle plugged into your laptop, open `http://192.168.7.2:8081` in your browser.
2. Press **Save** once. This copies your laptop's time to the PocketBeagle, which has no clock of its own.
3. Check **Wake-up alarm on** and/or **Medication reminder on**, then set:
   - **Wake-up time**: when the sunrise ends and the alarm plays
   - **Sunrise length**: how many minutes the sunrise takes
   - **Lights stay on**: how many minutes the strip stays on after you wake up
   - **Medication time**: when the medication reminder plays
4. Press **Save**. Your settings are kept even if the PocketBeagle restarts.

Use the test buttons on the webpage to try the sunrise, the wake-up alarm or the medication reminder right away, and **Lights off / stop all sounds** to stop everything.

## Explaining each file

The main file is `sunrise_alarm.py`. The other files set up the pins, start everything, and control each part.

1. `sunrise_alarm.py`: the main program. It runs the webpage, the sunrise, the wake-up alarm and the medication reminder. You can change the brightness, number of LEDs and snooze time at the top of the file.
2. `configure_pins_alarm.sh`: sets up all the pins (LED strip, buttons, indicator LEDs and buzzer).
3. `run_alarm.sh`: starts everything. This is what runs when the PocketBeagle turns on.
4. `3buttons.py`: reads the Snooze, Stop and Medication Taken buttons.
5. `led.py`: turns the indicator LEDs on and off.
6. `buzzer_template.py`: plays the songs on the buzzer.
7. `LED_strip`: the files that control the LED strip. Don't change these.
8. `LED_strip/sunrise_shift_test.py` and `LED_strip/quick_test.py`: test files for the LED strip. Start the LED strip with `sudo ./run-opc-server`, then run `sudo python3 sunrise_shift_test.py` to see a 1-minute sunrise, or `sudo python3 quick_test.py` to light the first 5 LEDs.

If something isn't working, stop everything with `sudo pkill -f sunrise_alarm.py` and `sudo pkill opc-server`, then run `sudo ./run_alarm.sh` again.

This project builds on the ENGI 301 [Sunrise Alarm Clock](https://www.hackster.io/sp94/engi-301-sunrise-alarm-clock-e4a65d) by Sahana Prasanna and the EDES 301 course templates by Erik Welsh. Parts of `sunrise_alarm.py` were written with help from Claude, an AI assistant.
