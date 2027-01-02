#ifndef REMINDER_SCHEDULE_H_
#define REMINDER_SCHEDULE_H_

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <limits>
#include <vector>

enum class ReminderAction {
    kNone,
    kAnnounce,     // Open a conversation, and the server speaks
    kRing,         // The same, but ring first
    kRingOffline,  // Only ring, because the server does not answer
};

// Decides when a reminder is due. All times are milliseconds since the start of the device, so it
// needs no clock.
class ReminderSchedule {
public:
    static constexpr int64_t kPollMs = 60 * 1000;
    // Wait after a failed conversation, so that the device does not chime every minute
    static constexpr int64_t kRetryMs = 5 * 60 * 1000;

    // The answer of the server. next_in_s is negative if nothing is planned
    void SetAnswer(int64_t now, int next_in_s, bool ring, const std::vector<int>& alarms_in_s) {
        next_at_ = next_in_s < 0 ? kNever : now + next_in_s * 1000LL;
        ring_ = ring;
        alarms_.clear();
        for (int seconds : alarms_in_s) {
            alarms_.push_back(now + seconds * 1000LL);
        }
        if (next_at_ != kNever && ring) {
            alarms_.push_back(next_at_);  // Also covers an alarm that was moved to later
        }
    }

    // What to do now. Each reminder is returned once, until the server sends it again
    ReminderAction Check(int64_t now, bool online) {
        if (online && now < retry_at_) {
            return ReminderAction::kNone;
        }
        const bool alarm_due = std::erase_if(alarms_, [now](int64_t at) { return at <= now; }) > 0;
        const bool next_due = next_at_ <= now;
        if (next_due) {
            next_at_ = kNever;
        }
        if (!online) {
            return alarm_due ? ReminderAction::kRingOffline : ReminderAction::kNone;
        }
        if (!next_due) {
            return ReminderAction::kNone;
        }
        return ring_ ? ReminderAction::kRing : ReminderAction::kAnnounce;
    }

    // The conversation could not be opened. May be called from another task
    void Delay(int64_t now) { retry_at_ = now + kRetryMs; }

    // Time until the next question to the server
    int64_t WaitMs(int64_t now) const {
        int64_t at = now + kPollMs;
        if (next_at_ > now) {
            at = std::min(at, next_at_);
        }
        for (int64_t alarm : alarms_) {
            if (alarm > now) {
                at = std::min(at, alarm);
            }
        }
        return std::max<int64_t>(at - now, 1000);
    }

private:
    static constexpr int64_t kNever = std::numeric_limits<int64_t>::max();

    int64_t next_at_ = kNever;
    bool ring_ = false;
    std::vector<int64_t> alarms_;
    std::atomic<int64_t> retry_at_{0};
};

#endif  // REMINDER_SCHEDULE_H_
