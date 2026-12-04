// framebudget.hpp — Single-header zero-allocation C++17 game frame profiler.
// Made by Rishon — free to use with credit.

#pragma once

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <thread>
#include <vector>

namespace fb {

struct Event {
    const char* name = nullptr;
    const char* category = "Default";
    uint64_t    start_us = 0;
    uint64_t    duration_us = 0;
    uint32_t    thread_id = 0;
    uint8_t     phase = 'X'; // 'X' = complete event, 'i' = instant frame mark
};

class Profiler {
public:
    static Profiler& Instance() {
        static Profiler instance;
        return instance;
    }

    void Init(size_t capacity = 65536) {
        if (capacity < 1024) capacity = 1024;
        events_.assign(capacity, Event{});
        capacity_ = capacity;
        write_index_.store(0, std::memory_order_relaxed);
        epoch_ = Clock::now();
        enabled_.store(true, std::memory_order_release);
    }

    void SetEnabled(bool enabled) {
        enabled_.store(enabled, std::memory_order_release);
    }

    bool IsEnabled() const {
        return enabled_.load(std::memory_order_acquire) && capacity_ > 0;
    }

    uint64_t NowMicros() const {
        auto delta = Clock::now() - epoch_;
        return static_cast<uint64_t>(
            std::chrono::duration_cast<std::chrono::microseconds>(delta).count());
    }

    static uint32_t CurrentThreadHash() {
        thread_local uint32_t cached = static_cast<uint32_t>(
            std::hash<std::thread::id>{}(std::this_thread::get_id()));
        return cached;
    }

    void RecordComplete(const char* name, const char* category, uint64_t start_us, uint64_t end_us) {
        if (!IsEnabled()) return;
        const uint64_t slot = write_index_.fetch_add(1, std::memory_order_relaxed) % capacity_;
        Event& ev = events_[slot];
        ev.name = name;
        ev.category = category ? category : "Default";
        ev.start_us = start_us;
        ev.duration_us = (end_us >= start_us) ? (end_us - start_us) : 0;
        ev.thread_id = CurrentThreadHash();
        ev.phase = 'X';
    }

    void RecordFrameMark(const char* name = "Frame") {
        if (!IsEnabled()) return;
        const uint64_t slot = write_index_.fetch_add(1, std::memory_order_relaxed) % capacity_;
        Event& ev = events_[slot];
        ev.name = name;
        ev.category = "FrameMark";
        ev.start_us = NowMicros();
        ev.duration_us = 0;
        ev.thread_id = CurrentThreadHash();
        ev.phase = 'i';
    }

    bool ExportChromeTrace(const char* filepath) const {
        if (!filepath || capacity_ == 0) return false;
        FILE* fp = std::fopen(filepath, "wb");
        if (!fp) return false;

        const uint64_t total_written = write_index_.load(std::memory_order_acquire);
        const size_t count = static_cast<size_t>(
            total_written < capacity_ ? total_written : capacity_);
        const size_t start_idx = total_written < capacity_
            ? 0
            : static_cast<size_t>(total_written % capacity_);

        std::fprintf(fp, "{\n  \"traceEvents\": [\n");
        bool first = true;
        for (size_t i = 0; i < count; ++i) {
            const Event& ev = events_[(start_idx + i) % capacity_];
            if (!ev.name) continue;
            if (!first) std::fprintf(fp, ",\n");
            first = false;

            if (ev.phase == 'i') {
                std::fprintf(
                    fp,
                    "    {\"name\":\"%s\",\"cat\":\"%s\",\"ph\":\"i\",\"s\":\"g\",\"ts\":%llu,\"pid\":1,\"tid\":%u}",
                    ev.name, ev.category,
                    static_cast<unsigned long long>(ev.start_us),
                    ev.thread_id);
            } else {
                std::fprintf(
                    fp,
                    "    {\"name\":\"%s\",\"cat\":\"%s\",\"ph\":\"X\",\"ts\":%llu,\"dur\":%llu,\"pid\":1,\"tid\":%u}",
                    ev.name, ev.category,
                    static_cast<unsigned long long>(ev.start_us),
                    static_cast<unsigned long long>(ev.duration_us),
                    ev.thread_id);
            }
        }
        std::fprintf(fp, "\n  ]\n}\n");
        std::fclose(fp);
        return true;
    }

private:
    using Clock = std::chrono::steady_clock;

    Profiler() = default;
    std::vector<Event> events_;
    size_t capacity_ = 0;
    std::atomic<uint64_t> write_index_{0};
    std::atomic<bool> enabled_{false};
    Clock::time_point epoch_{Clock::now()};
};

class ScopedZone {
public:
    ScopedZone(const char* name, const char* category = "Default")
        : name_(name), category_(category), start_us_(Profiler::Instance().NowMicros()) {}

    ~ScopedZone() {
        Profiler::Instance().RecordComplete(name_, category_, start_us_, Profiler::Instance().NowMicros());
    }

    ScopedZone(const ScopedZone&) = delete;
    ScopedZone& operator=(const ScopedZone&) = delete;

private:
    const char* name_;
    const char* category_;
    uint64_t start_us_;
};

} // namespace fb

#define FB_CONCAT_IMPL(a, b) a##b
#define FB_CONCAT(a, b) FB_CONCAT_IMPL(a, b)
#define FB_SCOPE(name, category) fb::ScopedZone FB_CONCAT(_fb_zone_, __LINE__)(name, category)
#define FB_FRAME_MARK() fb::Profiler::Instance().RecordFrameMark("Frame")
