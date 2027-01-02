"""Run the reminder schedule, and the alarm handling of the application, on the host."""

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPILER = shlex.split(os.environ.get("CXX", "c++"))


def definition(source, signature):
    start = source.index(signature)
    brace = source.index("{", start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


SCHEDULE_TEST = r'''
#undef NDEBUG
#include <cassert>
#include "reminder_schedule.h"
using enum ReminderAction;
int main() {
    {   // Nothing planned
        ReminderSchedule s;
        assert(s.Check(0, true) == kNone && s.WaitMs(0) == 60000);
        s.SetAnswer(0, -1, false, {});
        assert(s.Check(1000000, true) == kNone && s.Check(1000000, false) == kNone);
    }
    {   // Waits exactly until the reminder, and returns it once
        ReminderSchedule s;
        s.SetAnswer(1000, 42, false, {});
        assert(s.WaitMs(1000) == 42000);
        assert(s.Check(42999, true) == kNone);
        assert(s.Check(43000, true) == kAnnounce);
        assert(s.Check(43000, true) == kNone && s.WaitMs(43000) == 60000);
        s.SetAnswer(50000, 0, true, {});
        assert(s.Check(50000, true) == kRing);
    }
    {   // A new answer replaces the old one: the chore is done or was deleted
        ReminderSchedule s;
        s.SetAnswer(0, 30, false, {});
        s.SetAnswer(29000, -1, false, {});
        assert(s.Check(31000, true) == kNone);
    }
    {   // Without the server, only alarms ring, also later ones, and only once
        ReminderSchedule s;
        s.SetAnswer(0, 30, false, {100, 200});
        assert(s.Check(30000, false) == kNone);
        assert(s.Check(99999, false) == kNone && s.WaitMs(99000) == 1000);
        assert(s.Check(100000, false) == kRingOffline);
        assert(s.Check(100001, false) == kNone);
        assert(s.Check(200000, false) == kRingOffline);
    }
    {   // An alarm that was moved to later is not in the list of the server
        ReminderSchedule s;
        s.SetAnswer(0, 300, true, {});
        assert(s.Check(300000, false) == kRingOffline);
    }
    {   // After a failed conversation, the next try waits 5 minutes. Without the server, alarms do not wait
        ReminderSchedule s;
        s.Delay(0);
        s.SetAnswer(0, 0, false, {60});
        assert(s.Check(0, true) == kNone && s.WaitMs(0) == 60000);
        assert(s.Check(60000, false) == kRingOffline);
        s.SetAnswer(300000, 0, false, {});
        assert(s.Check(300000, true) == kAnnounce);
    }
}
'''

APPLICATION_TEST = r'''
#undef NDEBUG
#include <cassert>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#include "reminder_schedule.h"
#define CONFIG_USE_REMINDERS 1
#define TAG "Test"
#define ESP_LOGI(...) ((void)0)
#define ESP_LOGW(...) ((void)0)
@constants
int64_t now_ms = 1000;
int64_t esp_timer_get_time() { return now_ms * 1000; }
std::vector<std::string> log_;
enum DeviceState { kDeviceStateIdle, kDeviceStateConnecting, kDeviceStateListening,
                   kDeviceStateSpeaking, kDeviceStateNotifying, kDeviceStateUpgrading };
enum class PowerSaveLevel { LOW_POWER, PERFORMANCE };
struct Codec {
    int volume = 30;
    int output_volume() { return volume; }
    void SetOutputVolume(int v) { volume = v; }
};
struct Display { void SetChatMessage(const char*, const char*) {} };
struct Board {
    Codec codec; Display display;
    static Board& GetInstance() { static Board b; return b; }
    Codec* GetAudioCodec() { return &codec; }
    Display* GetDisplay() { return &display; }
    void SetPowerSaveLevel(PowerSaveLevel) {}
};
struct AudioService {
    void ResetDecoder() {}
    void PlaySound(const std::string& s) { log_.push_back(s); }
};
struct NotifyPlayer { void Stop() {} };
struct Reminders {
    int failed = 0;
    void OnConversationFailed() { failed++; }
    static std::string ChimeSound() { return "chime"; }
    static std::string RingSound() { return "ring"; }
};
struct Protocol {
    bool opened = false, works = true;
    bool IsAudioChannelOpened() { return opened; }
    bool OpenAudioChannel() { return opened = works; }
    void SendReminder(bool is_new, bool stopped) {
        log_.push_back(std::string("send") + (is_new ? " new" : "") + (stopped ? " stopped" : ""));
    }
};
struct Application {
    DeviceState state = kDeviceStateIdle;
    std::unique_ptr<Protocol> protocol_ = std::make_unique<Protocol>();
    std::unique_ptr<Reminders> reminders_ = std::make_unique<Reminders>();
    AudioService audio_service_;
    NotifyPlayer notify_player_;
    int ring_rounds_ = 0, volume_before_ring_ = -1;
    bool ring_offline_ = false;
    int64_t alarm_stopped_ms_ = 0;
    std::vector<std::function<void()>> tasks;
    DeviceState GetDeviceState() { return state; }
    bool SetDeviceState(DeviceState s) {
        // Like the state machine: a notification can only end in idle
        if (state == kDeviceStateNotifying && s != kDeviceStateIdle) return false;
        state = s; return true;
    }
    void Schedule(std::function<void()>&& f) { tasks.push_back(std::move(f)); }
    void RunTasks() { auto t = std::move(tasks); tasks.clear(); for (auto& f : t) f(); }
    int GetDefaultListeningMode() { return 0; }
    void SetListeningMode(int) { SetDeviceState(kDeviceStateListening); }
    void HandleReminder(ReminderAction); void StartRinging(bool); void ContinueRinging();
    bool StopAlarm(bool); bool HasStoppedAlarm() const; void StopNotification();
    void OpenReminderConversation(bool, bool = false); void ContinueReminderConversation(bool, bool);
};
@functions
using Log = std::vector<std::string>;
int main() {
    auto& volume = Board::GetInstance().codec.volume;
    {   // A chore chimes and opens a conversation
        Application app; log_.clear();
        app.HandleReminder(ReminderAction::kAnnounce); app.RunTasks();
        assert((log_ == Log{"chime", "send new"}) && app.state == kDeviceStateListening);
        // The next one during the conversation is only reported, without a sound
        log_.clear(); app.HandleReminder(ReminderAction::kRing);
        assert(log_ == Log{"send"});
        log_.clear(); app.HandleReminder(ReminderAction::kRingOffline);
        assert(log_.empty());
    }
    {   // An alarm rings at 70 or louder, then the normal volume comes back
        Application app; log_.clear(); volume = 30;
        app.HandleReminder(ReminderAction::kRing);
        assert(app.state == kDeviceStateNotifying && volume == 70);
        for (int i = 0; i < 7; i++) app.ContinueRinging();
        assert(log_.size() == 8 && app.state == kDeviceStateNotifying);
        app.ContinueRinging(); assert(volume == 30);
        app.RunTasks();
        assert(log_.size() == 9 && log_.back() == "send new" && app.state == kDeviceStateListening);
    }
    {   // A louder volume stays
        Application app; volume = 85;
        app.HandleReminder(ReminderAction::kRing); assert(volume == 85);
        app.StopAlarm(true); assert(volume == 85);
    }
    {   // Stopping the alarm tells the server
        Application app; log_.clear(); volume = 30;
        assert(!app.StopAlarm(true));
        app.HandleReminder(ReminderAction::kRing);
        assert(app.StopAlarm(true) && volume == 30); app.RunTasks();
        assert((log_ == Log{"ring", "send new stopped"}) && !app.HasStoppedAlarm());
    }
    {   // If that fails, the alarm does not ring again, and the server hears it later
        Application app; log_.clear(); app.protocol_->works = false;
        app.HandleReminder(ReminderAction::kRing); app.StopAlarm(true); app.RunTasks();
        assert(app.reminders_->failed == 1 && app.state == kDeviceStateIdle);
        app.protocol_->works = true; log_.clear(); now_ms += 5 * 60 * 1000;
        app.HandleReminder(ReminderAction::kRing); app.RunTasks();
        assert(log_ == Log{"send new stopped"});
    }
    {   // The next day it rings again
        Application app; app.HandleReminder(ReminderAction::kRing); app.StopAlarm(false);
        now_ms += 24 * 60 * 60 * 1000; log_.clear();
        app.HandleReminder(ReminderAction::kRing);
        assert(log_ == Log{"ring"});
    }
    {   // Without the server it rings longer, and does not try to connect
        Application app; log_.clear();
        app.HandleReminder(ReminderAction::kRingOffline);
        for (int i = 0; i < 25; i++) app.ContinueRinging();
        app.RunTasks();
        assert(log_.size() == 25 && log_.back() == "ring" && app.state == kDeviceStateIdle);
    }
    {   // A busy device waits for the next answer of the server
        Application app; log_.clear(); app.state = kDeviceStateUpgrading;
        app.HandleReminder(ReminderAction::kRing); app.RunTasks();
        assert(log_.empty() && app.state == kDeviceStateUpgrading);
    }
}
'''


class ReminderTests(unittest.TestCase):
    def run_driver(self, driver):
        if not COMPILER or shutil.which(COMPILER[0]) is None:
            self.skipTest("requires a host C++23 compiler")
        with tempfile.TemporaryDirectory() as directory:
            source, binary = Path(directory) / "test.cc", Path(directory) / "test"
            source.write_text(driver, encoding="utf-8")
            compiled = subprocess.run(
                COMPILER + ["-std=c++23", f"-I{ROOT / 'main/reminders'}", str(source), "-o", str(binary)],
                capture_output=True, text=True,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_schedule(self):
        self.run_driver(SCHEDULE_TEST)

    def test_alarm_handling(self):
        source = (ROOT / "main/application.cc").read_text(encoding="utf-8")
        constants = "\n".join(line for line in source.splitlines() if line.startswith("constexpr int"))
        names = ("void Application::HandleReminder", "void Application::StartRinging",
                 "void Application::ContinueRinging", "bool Application::StopAlarm",
                 "bool Application::HasStoppedAlarm", "void Application::OpenReminderConversation",
                 "void Application::ContinueReminderConversation", "void Application::StopNotification()")
        functions = "\n".join(definition(source, name) for name in names)
        self.run_driver(APPLICATION_TEST.replace("@constants", constants).replace("@functions", functions))

    def test_only_the_bear_and_the_cat_have_reminders(self):
        enabled = []
        for path in (ROOT / "main/boards").rglob("config.json"):
            for build in json.loads(path.read_text(encoding="utf-8")).get("builds", []):
                if "CONFIG_USE_REMINDERS=y" in build.get("sdkconfig_append", []):
                    enabled.append(build["name"])
        self.assertEqual(sorted(enabled), ["esp32-s3-cam-1.83-bear", "esp32-s3-cam-1.83-cat"])


if __name__ == "__main__":
    unittest.main()
