# Plan: firmware for the talking bear

Background: [docs/bear.md](docs/bear.md). The server has its own repository and plan: [juhgiyo/xiaozhi-esp32-server](https://github.com/juhgiyo/xiaozhi-esp32-server).

One PR per task, against the `main` branch. Confirm that a task has landed before starting the next.

## Tasks

- [x] **1. Build the firmware for our own device** (#1)
  - Waveshare ESP32-S3-CAM (OV3660) with the 1.83-inch touch screen, as its own board variant. The firmware only displays on the screen and does not use touch
  - A script builds it with the address of our own server, so the device never contacts `api.tenclass.net`. The address is a setting and is not stored in the repository
  - Wake word "Hey, Buddy" with the speech library `esp-sr` 3.0.0, because version 2.4.7 does not have it, English device language, and the camera on
  - Check the libraries for other built-in addresses
  - For the bear case: turn the camera picture by 180 degrees, because the camera hangs upside down, and limit the maximum volume, so that neither the voice command nor the server can set it too loud for a child
- [x] **2. Animated bear faces on the screen** (#2)
  - One looping animation for each of the 21 emotions that the server sends, in the style of the bear case: a background that matches the sunflower yellow filament, dark brown eyes and nose, coral cheeks.
  - The build adds the faces and the matching colors of the status line and caption
- **3. Dropped: tap-to-talk on the touch screen** (#3). `BOOT` and the phrases interrupt the bear well enough
- [ ] **4. Test the firmware on the device** (#7)
  - Tasks 1, 2, and 6 are implemented, but nothing has run on the device yet
  - Installation, Wi-Fi setup, wake word, conversation, camera direction, and loudness
  - Smooth faces without stuttering sound, and the colors next to the printed cases
  - For the cat also: the whiskers next to the grooves in the case, and the loudness in its own case
- [ ] **5. Install the firmware from a web page** (#9). Publishing is blocked by: 4
  - A page for Chrome and Edge that installs the firmware over USB, writes the address of the server and optionally the Wi-Fi to the settings of the board, and shows its log
  - The public firmware has a dummy server address. The typed values stay in the browser
  - A GitHub Action, started by hand, builds the firmware and publishes the page
- [x] **6. Support the cat case** (#11)
  - A second case for the same hardware: a pumpkin orange cat. It has the 21 faces of the bear on the color of the cat, with soft whiskers in place of the cheeks, in line with the grooves in the case
  - `bear.sh build <address> cat` builds it, and the web installer asks for the case
- [x] **7. Add the wake words "Hey JP" and "Stop talking"** (#14)
  - A second speech model listens for these phrases, next to the model of "Hey, Buddy". One model for all of them missed "Hey, Buddy"
  - While the bear talks, "Stop talking" makes it listen, like the wake words. The server does not hear the microphone then. While the bear listens, the server ends the conversation
  - The bear hears about every second phrase over its own voice, with an echo cancellation that keeps more of the speech (`CONFIG_AEC_KEEP_SPEECH`)
  - "Hey, listen" and "Hey, stop" also interrupt the bear, and do nothing else
  - `bear.sh` builds the phrases into the bear and the cat, and `WAKE_WORD` replaces them
- [x] **8. Ignore a repeated click of `BOOT`** (#19)
  - A click within one second of the previous one does nothing, because a printed button can register twice. While the bear listens, that ended the conversation and started a new one
- [x] **9. Run on the battery** (#21)
  - The board stays on without USB. Holding `PWR` turns it off while the button is still held, and a press turns it on
  - The firmware reads the charge of the battery and whether it charges
- [x] **10. Confirm every interruption with a sound** (#23)
  - When `BOOT` or a phrase interrupts the bear, a short pop plays as it starts to listen. The rest of the speech is dropped, so the pop is not delayed
- [x] **11. Hear "Hey JP" better** (#26)
  - The phrase needs a score of 7 percent instead of 10, because accented voices often got a little less than 10. The limit of the phrases that only interrupt the bear stays at 5
- [x] **12. Take larger and up-to-date photos** (#28)
  - The bear and the cat take photos of 640x480 instead of 320x240. The camera compresses them, so they need less memory than before
  - The first photo after startup was taken at startup. The camera code now skips every picture from before the request
- [ ] **13. Ask for reminders and start the conversation** (#30). Blocked by: juhgiyo/xiaozhi-esp32-server#43
  - The server stores chores, events, and alarms. The bear asks it every minute what comes next, and starts the conversation at that time. The whole plan is in `docs/reminders.md` of the server repository
  - Alarms also ring without the server, and never above the volume limit
  - Only the bear and the cat have it, so other boards do not get larger
  - Still to do: test it on the device, and try "Alarm off" as another built-in phrase
