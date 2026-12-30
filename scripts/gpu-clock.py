#!/usr/bin/env python3
"""Lets the engine say how long each picture waited for the graphics: gpu-clock.py blood-ui/win/d3d12_win.c. It is not in the program."""
import sys

p = sys.argv[1]
t = open(p, encoding="utf8").read()
for a, b in [
    ("static void wait_fence_value(UiGpu *g, uint64_t val) {\n", "static uint64_t clock_fence, clock_latency, clock_present;\nstatic void wait_fence_value_(UiGpu *g, uint64_t val);\nstatic void wait_fence_value(UiGpu *g, uint64_t val) {\n    uint64_t from = now_us();\n    wait_fence_value_(g, val);\n    clock_fence += now_us() - from;\n}\nstatic void wait_fence_value_(UiGpu *g, uint64_t val) {\n"),
    ("        wait_frame_latency(g, FRAME_LATENCY_WAIT_MS);\n", "        { uint64_t from = now_us(); wait_frame_latency(g, FRAME_LATENCY_WAIT_MS); clock_latency += now_us() - from; }\n"),
    ("        HRESULT phr = IDXGISwapChain3_Present(g->swapchain, 1u, 0u);\n", "        uint64_t from = now_us();\n        HRESULT phr = IDXGISwapChain3_Present(g->swapchain, 1u, 0u);\n        clock_present += now_us() - from;\n"),
    ("    uint64_t t1 = now_us();\n", "    uint64_t t1 = now_us();\n    fprintf(stderr, \"gpu fence %llu latency %llu present %llu whole %llu new letters %d\\n\", (unsigned long long)clock_fence, (unsigned long long)clock_latency, (unsigned long long)clock_present, (unsigned long long)(t1 - t0), atlas_dirty ? 1 : 0);\n    clock_fence = clock_latency = clock_present = 0uLL;\n"),
]:
    assert t.count(a) == 1, (t.count(a), a)
    t = t.replace(a, b)
open(p, "w", encoding="utf8").write(t)
