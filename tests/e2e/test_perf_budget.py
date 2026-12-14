"""W13.9 (2026-11-13): the performance budget as a test - opening the largest bundled example (the simulation
against its flight: a 1.3 MB ArduPilot log + a .mat) from the welcome screen until its plots are drawn takes
less than BUDGET_S on the CI machine. FINAL records the measured number and the machine's CPU count here."""
import os
import time

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_example, pg  # noqa: E402,F401

# Measured in the 1.27 final round: set to about 3x the CI machine's time.
BUDGET_S = 30.0


def test_the_largest_example_opens_within_budget(pg):
    t0 = time.perf_counter()
    pg.locator(".ex-card").first.wait_for()
    open_example(pg, "simVsFlight")                                            # EX: its welcome card
    pg.wait_for_function("window.__sv.state().busy === 0 && window.__sv.state().ws.tabs.some((t) => t.plots.filter((p) => p.signals.length).length >= 2)",
                         timeout=int(BUDGET_S * 1000) + 30000)
    pg.wait_for_function("document.querySelectorAll('.grid .plot canvas').length >= 2 && !document.querySelector('.plot-loading')",
                         timeout=int(BUDGET_S * 1000) + 30000)
    took = time.perf_counter() - t0
    print(f"W13.9: the largest example opened in {took:.2f} s on {os.cpu_count()} CPUs")
    assert took < BUDGET_S, f"{took:.1f} s > {BUDGET_S} s"


# FI 4 (2026-12-10): every example that opens on a layout shows its tabs at once and its first tab drawn within
# 2 s (measured on a 4-CPU sandbox: tabs 0.4 - 1.2 s, drawn 0.5 - 1.3 s); the 3D view loads after (Cesium,
# its own chunk) and is not counted. The budget here is about 3x, for CI's slower machines.
LAYOUT_EXAMPLES = ["ardupilot", "bench", "servoStep", "simVsFlight", "gncEndToEnd", "bridgeInspection", "ballistics",
                   "investigate", "engineMap", "serialLink", "gpsNmea", "canBus", "reportDemo", "homework"]
TABS_S, DRAWN_S = 3.0, 6.0


@pytest.mark.parametrize("ex", LAYOUT_EXAMPLES)
def test_every_example_opens_within_budget(pg, ex):
    pg.locator(".ex-card").first.wait_for()
    t0 = time.perf_counter()
    pg.evaluate(f"window.__sv.openExample('{ex}')")
    pg.wait_for_function("window.__sv.state().ws.tabs.length > 1 && document.querySelectorAll('.grid .plot').length > 0",
                         timeout=30000)
    tabs = time.perf_counter() - t0
    pg.wait_for_function("window.__sv.state().busy === 0 && document.querySelectorAll('.grid .plot canvas').length > 0"
                         " && !document.querySelector('.plot-loading')", timeout=30000)
    drawn = time.perf_counter() - t0
    print(f"FI 4: {ex} - tabs in {tabs:.2f} s, the first tab drawn in {drawn:.2f} s ({os.cpu_count()} CPUs)")
    assert tabs < TABS_S and drawn < DRAWN_S, f"{ex}: tabs {tabs:.1f} s, drawn {drawn:.1f} s"
