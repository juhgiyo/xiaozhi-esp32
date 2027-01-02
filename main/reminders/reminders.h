#ifndef REMINDERS_H_
#define REMINDERS_H_

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#include <functional>
#include <string>
#include <string_view>

#include "reminder_schedule.h"

// Asks the server every minute for the next chore, event, or alarm. The server only tells the
// time, and speaks itself once the device opens a conversation. See docs/reminders.md of the
// server.
class Reminders {
public:
    // The callback runs in the task of this class
    Reminders(std::string url, std::function<void(ReminderAction)> on_due);

    void Start();
    // The conversation could not be opened, so wait a while before the next try
    void OnConversationFailed();

    static std::string_view ChimeSound();
    static std::string_view RingSound();

private:
    std::string url_;
    std::string authorization_;
    std::function<void(ReminderAction)> on_due_;
    ReminderSchedule schedule_;

    void Task();
    bool Ask();
};

#endif  // REMINDERS_H_
