# Plan: firmware for the talking bear

Background: [docs/bear.md](docs/bear.md). The server has its own repository and plan: [juhgiyo/xiaozhi-esp32-server](https://github.com/juhgiyo/xiaozhi-esp32-server).

One PR per task, against the `main` branch. Confirm that a task has landed before starting the next.

## Tasks

- [ ] **1. Build the firmware for our own device** (#1)
  - Waveshare ESP32-S3-CAM (OV3660) with the 1.83-inch touch screen, as its own board variant. The firmware only displays on the screen and does not use touch
  - A script builds it with the address of our own server, so the device never contacts `api.tenclass.net`. The address is a setting and is not stored in the repository
  - Wake word "Hey, Buddy" with the speech library `esp-sr` 3.0.0, because version 2.4.7 does not have it, English device language, and the camera on
  - Check the libraries for other built-in addresses
  - For the bear case: turn the camera picture by 180 degrees, because the camera hangs upside down, and limit the maximum volume, so that neither the voice command nor the server can set it too loud for a child
  - Test on the device
- [ ] **2. Animated bear faces on the screen** (#2). Blocked by: 1
  - One looping animation for each of the 21 emotions that the server sends, in the style of the bear case: a background that matches the sunflower yellow filament, dark brown eyes and nose, coral cheeks. Adjust the yellow on the real screen, next to the printed case
  - The build adds the faces and the matching colors of the status line and caption
  - Started: the script that draws the faces is on the branch `feat/bear-faces`
- [ ] **3. Future: tap-to-talk on the touch screen** (#3). Blocked by: 1
  - A tap starts listening, or stops the bear while it talks. Reuse the CST816 touch driver of the sister board `esp32-s3-touch-lcd-1.83`
