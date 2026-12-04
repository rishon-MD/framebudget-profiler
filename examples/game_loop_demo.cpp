#include "framebudget.hpp"
#include <chrono>
#include <cstdio>
#include <thread>

static void BusySleepMicros(int us) {
    std::this_thread::sleep_for(std::chrono::microseconds(us));
}

int main() {
    fb::Profiler::Instance().Init(16384);

    for (int frame = 0; frame < 120; ++frame) {
        FB_FRAME_MARK();

        {
            FB_SCOPE("InputAndNetwork", "Engine");
            BusySleepMicros(800);
        }
        {
            FB_SCOPE("PhysicsStep", "Simulation");
            BusySleepMicros(frame == 47 ? 14500 : 2500); // Simulated physics spike on frame 47
        }
        {
            FB_SCOPE("AssetStreaming", "IO");
            BusySleepMicros(frame == 91 ? 21000 : 400); // Simulated hitch on frame 91
        }
        {
            FB_SCOPE("RenderScene", "Render");
            BusySleepMicros(5500);
        }
    }

    if (fb::Profiler::Instance().ExportChromeTrace("capture.json")) {
        std::printf("Wrote capture.json (120 frames). Run tools/analyze_trace.py capture.json\n");
    }
    return 0;
}
