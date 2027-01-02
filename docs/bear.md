# The bear and the cat

This fork builds the firmware for a small 3D-printed talking toy. There are two cases for the same hardware: a yellow bear and an orange cat. The firmware of the two differs only in the faces and colors of the screen. This guide says "bear" for both. The firmware contacts only your own [xiaozhi-esp32-server](https://github.com/juhgiyo/xiaozhi-esp32-server). The original firmware contacts `api.tenclass.net`, a server of the company behind Xiaozhi, until you change its address.

## Build and install

You need a Mac or Linux computer. The build is tested on macOS only.

### 1. Find the OTA address of your server

The device asks this address where your server is.

- **All modules** (`docker-setup.sh`): open `Params Management` in the console and copy `server.ota`, for example `http://192.168.1.20:8002/xiaozhi/ota/`.
- **Server only**: `http://192.168.1.20:8003/xiaozhi/ota/`, with the address of your computer.

Open it in a browser. It should show `OTA endpoint is running normally`.

The address is built into the firmware, so reserve the IP address of your computer in the settings of your router. If the address changes later, build and install again, or change it in the Wi-Fi setup of the device ([guide](https://github.com/juhgiyo/xiaozhi-esp32-server/blob/main/docs/firmware-setting.md)).

### 2. Install ESP-IDF

ESP-IDF is Espressif's set of build tools. You need version 6.0.1 or later. This installs the recommended version, which takes several GB:

```
mkdir -p ~/esp && cd ~/esp
git clone --depth 1 --shallow-submodules --recursive -b release/v6.1 https://github.com/espressif/esp-idf.git
cd esp-idf
./install.sh esp32s3
python3 tools/idf_tools.py install cmake ninja
```

On Linux, first install the [packages that ESP-IDF needs](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/get-started/linux-macos-setup.html).

### 3. Build

In the folder of this repository, with your own address:

```
./scripts/bear.sh build http://192.168.1.20:8002/xiaozhi/ota/
```

For the cat, add `cat`:

```
./scripts/bear.sh build http://192.168.1.20:8002/xiaozhi/ota/ cat
```

At the end, the script checks that the firmware contains your address and not `api.tenclass.net`.

### 4. Install

Connect the board with a USB cable that carries data (some only charge), and run:

```
./scripts/bear.sh install
```

This replaces everything on the board, including its Wi-Fi settings. If the board is not found, hold `BOOT`, briefly press `RESET`, release `BOOT`, and try again. With several serial devices, add the port, such as `/dev/cu.usbmodem101`.

### 5. Connect

1. Restart the board. It opens a Wi-Fi network whose name starts with `Xiaozhi`.
2. Join that network with your phone, choose your home Wi-Fi (2.4 GHz), and enter its password.
3. The device shows and says a 6-digit code. Add it to your agent in the console.
4. Say "Hey, Buddy" or "Hey JP", or press `BOOT`, and start talking.

So that the server answers the wake word with a quick greeting, add `;Hey Buddy;Hey JP` to `wakeup_words` in `Params Management`, and restart the server.

### Interrupt the bear

While the bear talks, "Hey, Buddy", "Hey JP", "Stop talking", "Hey, listen", or "Hey, stop" makes it stop and listen. The bear has to hear these over its own voice: at volume 85, about every second try worked. Pressing `BOOT` is the dependable way. A short pop confirms each interruption, and then the bear listens.

While the bear listens, `BOOT` ends the conversation. A second click within one second is ignored, because a printed button can register twice. If the bear does not start and its log says `waiting for download`, something holds `BOOT` down, such as a printed button that sticks.

While the bear listens, "Stop talking" ends the conversation with a goodbye, if `exit_commands` in `Params Management` contains `stop talking`. So to end a conversation while the bear talks, say it twice: once to interrupt, and again when the bear listens. "Stop talking", "Hey, listen", and "Hey, stop" do not wake the bear. If the server uses the speech recognition of OpenAI, also add `stop talking` to its words to expect. Without that, it missed the quiet phrase in 3 of 5 tries.

### Reminders

Add chores, events, and alarms on the Reminders page of the console. The bear and the cat ask the server every minute what comes next, so a change arrives within about a minute. They need a server with the `reminders` address in its OTA answer, and the option `USE_REMINDERS` in the firmware, which `bear.sh` turns on.

- **Chores and events** start with a short chime at the current volume. Then the bear speaks and listens.
- **Alarms** ring for about 10 seconds first, at volume 70 or louder, but never above the limit of the build. Then the bear speaks.
- **Turn off a ringing alarm:** press `BOOT`, or say "Stop talking". "Hey, Buddy" turns it off and starts a conversation.
- **Without the server**, an alarm of the next 24 hours still rings, for about 30 seconds and without speech. The bear must have stayed on, because it forgets the alarms when it turns off.

The bear cannot ring while it is turned off with `PWR`.

## Use a battery

Connect a lithium battery with a single 3.7 V cell to the battery connector of the board. Check its polarity first: plus and minus are not in the same order on all batteries. The board charges it over USB.

- **Turn on:** press `PWR`.
- **Turn off:** hold `PWR` for about 1.5 seconds. The sound and the screen go off while you still hold the button, and the power goes off when you release it. With USB connected, the board sleeps instead, until the next press. Small lights on the board can stay on then: the charging light belongs to the charger, and the firmware can only dim the power light. To check that the bear is off, say "Hey, Buddy".

If you hold `PWR` to turn the bear on, that same press does not turn it off again.

**Check the charging current before you choose a battery.** It is set by the resistor R44, and the documents of Waveshare disagree about its value: 820K since V1.1, but 160K in the schematic. By an estimate from the datasheet of a similar charger, that is about 0.2 A or 1 A. So use a battery that accepts at least 1 A, or measure the current. For most batteries, that means 2000 mAh or more. Stay close during the first full charge, and stop if the battery gets more than slightly warm or swells.

## Change the wake words

`WAKE_WORD` replaces all the phrases for one build. For example, with "Hey, Buddy" only:

```
WAKE_WORD=wn10_en_heybuddy ./scripts/bear.sh build http://192.168.1.20:8002/xiaozhi/ota/
```

The default in `scripts/bear.sh` shows how to add phrases. Each one is written as phonemes of the speech model MultiNet7, followed by `=` and its text. A text that starts with `stop:` interrupts the bear while it talks, but does not wake it, so the bear accepts it with half of the threshold. The number after `@` is the threshold: a lower one hears the phrase more often, but also wakes the bear by mistake more often.

Test every new phrase on the device, and also check that the others still work. With the two phrases that start with "Hey" added, "Hey JP" still woke the bear as often, but the model was a little less sure of it. So keep the list short.

The number after `@` is the score in percent that a phrase needs to wake the bear. With 7, "Hey JP" was heard in 48 of 56 recordings by American, British, Indian, and Korean voices, and with 10 in 41. With 5, similar words such as "Hey, JB" woke it more often. The log shows the score of each phrase as `prob`.

## Install from a web page

The folder `web-installer` is a page that installs the firmware over USB, without ESP-IDF. It needs Chrome or Edge on a computer.

You type the address of your server, and optionally your Wi-Fi, into the page. It writes them only to the settings of the board. The public firmware itself has a dummy address, so it contacts no server until the board has yours.

- First choose the case, bear or cat. The page then installs the firmware with the matching faces. To change the case later, choose the other one and **Update**.
- **Install** erases everything on the board. **Update** replaces the firmware and keeps the settings.
- **Log** shows what the board reports. This helps to find problems.

### Try it on your computer

You need ESP-IDF, as above, and [Node.js](https://nodejs.org):

```
./scripts/bear.sh site
python3 -m http.server -b 127.0.0.1 -d build/bear-site 8080
```

Open `http://localhost:8080`. Afterwards, `bear.sh install` needs a new build with your own address.

### Publish it

1. Once: in the settings of the repository on GitHub, open `Pages` and choose `GitHub Actions` as the source.
2. In the tab `Actions`, start `Publish the web installer` on the branch `main`. It builds the firmware and publishes the page. Nothing is published without this step.

## Set the maximum volume

`CONFIG_MAX_OUTPUT_VOLUME` limits how loud the bear can get, also by voice. The device still shows and accepts 0 to 100, where 100 means the limit.

- **Bear:** 100, the full volume of the board. 60 was too quiet on the first device, tested without the case. So the bear has no limit until you lower it. Measure it in the case before a child uses it
- **Cat:** 60, which is 20 dB below the full volume. Not tested on a device yet

How loud that is depends on the speaker and the case, so measure it once:

1. Ask the bear to set the volume to 100 and to tell a long story.
2. Hold a sound level meter, or a phone with a sound meter app, 50 cm away. Phone apps are less accurate.
3. If it shows more than about 65 dB(A), lower the number for `esp32-s3-cam-1.83-bear` or `esp32-s3-cam-1.83-cat` in `main/boards/waveshare/esp32-s3-cam/config.json`, then build and install again. If the bear is too quiet, raise it. 10 steps change the sound by 5 dB.

## Change the faces or the color

The color of the screen should match the printed case. Compare them side by side, with the lights on. To change it, set `BG` of `Bear` or `Cat` in `scripts/draw_faces.py`, and draw the faces again. This needs [Pillow](https://pypi.org/project/pillow/) (`python3 -m pip install pillow`):

```
python3 scripts/draw_faces.py
```

Then build and install again. The status line and caption use the same color.

## Check the camera

When someone asks the bear to look at something, it sends a photo to your server, and the server sends it to the vision model of the agent. That model needs an API key.

The photos have 640x480 pixels (`CONFIG_CAMERA_LARGE_PHOTOS`). The camera compresses them itself, because raw photos of this size leave no memory for the wake words. Hold things still, in good light, and large in the picture.

The direction of the picture depends on how the camera sits in the case:

- **Bear:** the picture is upright with the camera the normal way up, as tested on the first device without the case. If you hang the camera upside down in the case, set `camera_hmirror` to `true` and `camera_vflip` to `false`
- **Cat:** the firmware turns the picture by 180 degrees, for a camera that hangs upside down. Not tested on a device yet

To check it, hold up something with text and ask "What does this say, and is it upside down?" If it is wrong, change `camera_hmirror` and `camera_vflip` of the variant in the same file.

## If the bear does not hear well

"Hey, Buddy" needs version 3.0.0 of the speech library `esp-sr`. The original firmware uses 2.4.7. To compare, set `espressif/esp-sr` in `main/idf_component.yml` back to `==2.4.7`, and build with `WAKE_WORD=wn9_jarvis_tts` ("Jarvis").

## Background for developers

### Hardware

- Waveshare ESP32-S3-CAM with an OV3660 camera, 16 MB flash, and 8 MB PSRAM
- Waveshare 1.83-inch Touch LCD Module, 240×284, screen chip ST7789P, touch chip CST816D
- Board folder `main/boards/waveshare/esp32-s3-cam`, variants `esp32-s3-cam-1.83-bear` and `esp32-s3-cam-1.83-cat`
- The sound goes through `BoxAudioCodec` (ES8311 for the speaker, ES7210 for the microphones)

### Battery

- The IO expander (CH32V003) controls the power. Its pin 5 keeps the battery switched on, pin 7 is low while charging, and its ADC reads a third of the battery voltage
- `PWR` is on GPIO 15. While it is held, it feeds the board from the battery directly, so the power can only go off at the release
- The charge in percent is estimated from the voltage, so it is only approximate, and too high while charging
- A reset within a window of about 10 ms, 0.2 s after the start, can leave the I2C bus blocked, and the firmware then crashes at the start. Once, the restart after the crash was enough. In other tests, the bus stayed blocked over several restarts. This was seen only with resets over USB. Releasing the bus with clock pulses did not help. `esptool --after watchdog-reset chip-id` got the board running again

### Case

- The screen is the face of the toy. Its lit area is 29.5×34.9 mm, behind a window of 31.4×36.8 mm with rounded corners, so the corners of the picture are hidden and a thin dark ring stays visible
- Colors of the bear: body sunflower yellow `#fec600`, camera pendant and buttons coral `#e0604c`
- Colors of the cat: body pumpkin orange `#ff9016`, camera pendant (a bell) sunflower yellow `#fec600`, buttons black
- In the design, the camera hangs upside down in the pendant below the screen. See [Check the camera](#check-the-camera). Two buttons of the board are reachable at the back

### Faces

- `scripts/draw_faces.py` draws the faces and writes the matching screen colors. The results are in `bear-faces` and `cat-faces` in the board folder, and `CONFIG_USE_BEAR_FACES` or `CONFIG_USE_CAT_FACES` of the variant adds them to the build
- The cat has the face of the bear, with whiskers in place of the cheeks. Its case has two whisker grooves on each side of the screen. The outer ends of the whiskers on the screen stay in line with them
- The server sends one of 21 emotions with a reply: neutral, happy, laughing, funny, sad, angry, crying, loving, embarrassed, surprised, shocked, thinking, winking, cool, relaxed, delicious, kissy, confident, sleepy, silly, confused
- The firmware itself shows `neutral` while idle, connecting, and listening, and `sleepy` in power save. So the other faces show mostly while the bear talks
- `LcdDisplay::SetEmotion` looks the name up in `emoji_collection` of the assets and plays GIFs in a loop, centered on the screen. The faces are 240×220 pixels, to fit between the status line and the caption
- The assets partition has 8 MB, and about 1.4 MB are used without the faces. The faces add about 1.4 MB

### Server

- The device asks the OTA address first. The answer contains the WebSocket address for the conversation, and the server then tells it where to send photos
- The OTA answer also contains the address for reminders. `main/reminders` asks it every minute, and the message `reminder` starts the announcement. The message is described in `docs/reminders.md` of the server repository
- Web addresses in the firmware besides the server: two search services that are off without a key (Tavily, Firecrawl), and a Feishu link that is only printed in an error message

### Known limits

- The firmware does not use touch on this board
- Echo cancellation is off, because `USE_DEVICE_AEC` in `main/Kconfig.projbuild` does not list this board. The bear cannot be interrupted by voice while it speaks
