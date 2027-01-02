#include "reminders.h"

#include <esp_heap_caps.h>
#include <esp_log.h>
#include <esp_timer.h>
#include <freertos/idf_additions.h>

#include <vector>

#include "board.h"
#include "cjson_utils.h"
#include "settings.h"
#include "system_info.h"

#define TAG "Reminders"

extern const char reminder_chime_start[] asm("_binary_reminder_chime_ogg_start");
extern const char reminder_chime_end[] asm("_binary_reminder_chime_ogg_end");
extern const char reminder_ring_start[] asm("_binary_reminder_ring_ogg_start");
extern const char reminder_ring_end[] asm("_binary_reminder_ring_ogg_end");

namespace {

constexpr int kHttpTimeoutMs = 5000;
constexpr size_t kMaxAlarms = 32;
constexpr int kMaxSeconds = 7 * 24 * 60 * 60;

int64_t NowMs() { return esp_timer_get_time() / 1000; }

int ToSeconds(const cJSON* value) {
    return static_cast<int>(std::clamp<double>(value->valuedouble, 0, kMaxSeconds));
}

}  // namespace

Reminders::Reminders(std::string url, std::function<void(ReminderAction)> on_due)
    : url_(std::move(url)), on_due_(std::move(on_due)) {
    // The same token as for the conversation. It is read here, because the task must not use the
    // flash: its stack is in the PSRAM
    Settings settings("websocket", false);
    authorization_ = settings.GetString("token");
    if (!authorization_.empty() && authorization_.find(' ') == std::string::npos) {
        authorization_ = "Bearer " + authorization_;
    }
}

void Reminders::Start() {
    const auto created =
        xTaskCreateWithCaps([](void* arg) { static_cast<Reminders*>(arg)->Task(); }, "reminders",
                            6 * 1024, this, 1, nullptr, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (created != pdPASS) {
        ESP_LOGE(TAG, "Failed to create the task");
    }
}

void Reminders::OnConversationFailed() { schedule_.Delay(NowMs()); }

void Reminders::Task() {
    bool online = true;
    while (true) {
        ReminderAction action = ReminderAction::kNone;
        if (!online) {
            // Ring on time. Asking a server that is off can take long
            action = schedule_.Check(NowMs(), false);
        }
        if (action == ReminderAction::kNone) {
            online = Ask();
            action = schedule_.Check(NowMs(), online);
        }
        if (action != ReminderAction::kNone) {
            ESP_LOGI(TAG, "A reminder is due (action: %d)", static_cast<int>(action));
            on_due_(action);
        }
        vTaskDelay(pdMS_TO_TICKS(schedule_.WaitMs(NowMs())));
    }
}

bool Reminders::Ask() {
    auto& board = Board::GetInstance();
    auto http = board.GetNetwork()->CreateHttp(0);
    if (http == nullptr) {
        return false;
    }
    http->SetTimeout(kHttpTimeoutMs);
    http->SetHeader("Device-Id", SystemInfo::GetMacAddress());
    http->SetHeader("Client-Id", board.GetUuid());
    http->SetHeader("Authorization", authorization_);
    if (auto opened = http->Open("GET", url_); !opened) {
        ESP_LOGW(TAG, "The server does not answer: %s", opened.error().ToString().c_str());
        return false;
    }
    const auto status = http->GetStatusCode();
    if (!status || *status != 200) {
        ESP_LOGW(TAG, "Unexpected status %d", status ? *status : 0);
        return false;
    }
    const std::string body = http->ReadAll();
    http->Close();

    CJsonUniquePtr root(cJSON_Parse(body.c_str()));
    if (!cJSON_IsObject(root.get())) {
        ESP_LOGW(TAG, "Invalid answer");
        return false;
    }
    int next_in_s = -1;
    bool ring = false;
    const cJSON* next = cJSON_GetObjectItem(root.get(), "next");
    const cJSON* in_seconds = cJSON_GetObjectItem(next, "in_seconds");
    if (cJSON_IsNumber(in_seconds)) {
        next_in_s = ToSeconds(in_seconds);
        ring = cJSON_IsTrue(cJSON_GetObjectItem(next, "ring"));
    }
    std::vector<int> alarms;
    const cJSON* alarm = nullptr;
    cJSON_ArrayForEach (alarm, cJSON_GetObjectItem(root.get(), "alarms")) {
        if (cJSON_IsNumber(alarm) && alarms.size() < kMaxAlarms) {
            alarms.push_back(ToSeconds(alarm));
        }
    }
    schedule_.SetAnswer(NowMs(), next_in_s, ring, alarms);
    return true;
}

std::string_view Reminders::ChimeSound() {
    return {reminder_chime_start, static_cast<size_t>(reminder_chime_end - reminder_chime_start)};
}

std::string_view Reminders::RingSound() {
    return {reminder_ring_start, static_cast<size_t>(reminder_ring_end - reminder_ring_start)};
}
