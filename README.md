# FrameBudget

![FrameBudget Profiler Showcase](assets/preview.png)

> **Made by Rishon.** Anyone can use, modify, and ship this in indie or AAA games — just please give credit.

[![Follow on Instagram](https://img.shields.io/badge/Instagram-abricus__games-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/abricus_games/)
[![Check out CurseForge](https://img.shields.io/badge/CurseForge-abricus__games-F16436?style=for-the-badge&logo=curseforge&logoColor=white)](https://www.curseforge.com/members/abricus_games/projects)

---

### Why I wrote this

An FPS counter showing "115 FPS avg" will happily lie to your face while your game micro-stutters every time a particle spawns or an asset streams in. Players don't feel averages — they feel the `31 ms` spike right as they pull the trigger.

**FrameBudget** is a single-header C++17 profiler + zero-dependency Python trace triage script built to hunt down those exact hitches without tanking your frame times while measuring them:

- **Zero allocations in the game loop:** `Init()` pre-allocates one flat ring buffer. Recording a scope is just an atomic index increment (`fetch_add`) and writing a `48-byte` struct.
- **Direct Perfetto / `chrome://tracing` output:** Dump `capture.json` on exit (or on a debug hotkey) and drop it straight into `ui.perfetto.dev`.
- **Instant terminal hitch report:** Run `tools/analyze_trace.py` to get `avg`, `p95`, `p99`, `0.1% low`, plus every frame that blew past your `16.67 ms` (or `8.33 ms`) budget and the top 3 scopes responsible.

---

### Plug it into C++ in 5 lines

```cpp
#include "framebudget.hpp"

fb::Profiler::Instance().Init(65536);

while (running) {
    FB_FRAME_MARK();
    {
        FB_SCOPE("PhysicsStep", "Sim");
        StepPhysics(dt);
    }
    {
        FB_SCOPE("RenderWorld", "Render");
        DrawScene();
    }
}
fb::Profiler::Instance().ExportChromeTrace("capture.json");
```

Build the demo or preview the analyzer immediately with its built-in synthetic trace:

```bash
python tools/analyze_trace.py --demo --budget-ms 16.67
python -m unittest discover -s tests -v
```

---

### Support & Credits

- **Made by Rishon** — free for anyone to use. Please leave credit in your repo or game credits.
- Follow **`abricus_games`** on [Instagram](https://www.instagram.com/abricus_games/) and check out **`abricus_games`** on [CurseForge](https://www.curseforge.com/members/abricus_games/projects).
- MIT License — see [LICENSE](LICENSE).
