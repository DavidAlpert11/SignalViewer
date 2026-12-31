"""T49 items 9 + 12, F25: the plot type is one button (a menu of types); the plot's options and a
right-click in the plot open the app's menu, drawn above everything (a short plot cut it off)."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, set_layout, sig  # noqa: E402,F401


def test_plot_type_button_options_and_right_click(pg):
    pg.set_viewport_size({"width": 1024, "height": 700})
    open_files(pg, "run_a.csv")
    set_layout(pg, 3, 1)
    pg.keyboard.press("1"); sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")

    # one type button per plot instead of nine; its menu marks the current type
    assert pg.locator(".plot").first.locator(".mode-btn").inner_text().strip() == "Time"
    pg.locator(".plot").first.locator(".mode-btn").click()
    assert pg.locator(".menu.ctx button[aria-checked=true]").inner_text().strip().endswith("Time")
    pg.keyboard.press("Escape")

    # ⋯ in a short plot: every item is visible and on top (the plot card clipped Axis limits / Clear plot) - its last
    # row, Remove this plot (DS2: the rest are groups of a dozen rows)
    pg.locator(".plot").first.locator(".plot-more").click()
    item = pg.locator(".menu.ctx button", has_text="Remove this plot")
    # (T2) the menu is placed after it is measured: judge it where it ends up, on top of everything
    pg.wait_for_function("""() => { const b = [...document.querySelectorAll('.menu.ctx button')].find((x) => x.textContent.includes('Remove this plot'));
        if (!b) return false; const r = b.getBoundingClientRect();
        const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!at && !!at.closest('.menu.ctx'); }""")
    b = item.bounding_box()
    assert b["y"] + b["height"] <= 700
    pg.keyboard.press("Escape")

    # right-click in the plot: the moment under the pointer first
    ov = pg.locator(".plot").first.locator(".u-over").bounding_box()
    x, y = ov["x"] + ov["width"] * 0.5, ov["y"] + ov["height"] * 0.5
    pg.mouse.click(x, y, button="right")
    labels = pg.locator(".menu.ctx button").all_inner_texts()
    assert labels[0] == "Cursor here" and any(x.startswith("View") for x in labels) and any(x.startswith("Its lines") for x in labels), labels
    pg.get_by_role("menuitem", name="Cursor here", exact=True).click()
    on, t1 = S(pg, "[s.cursor.on, s.cursor.t1]")
    assert on and 10 < t1 < 20, t1                         # run_a: 0-30 s, the middle of the plot
    pg.mouse.click(ov["x"] + ov["width"] * 0.75, y, button="right")
    pg.locator(".menu.ctx button", has_text="Second cursor here").click()
    dual, t2 = S(pg, "[s.cursor.dual, s.cursor.t2]")
    assert dual and 20 < t2 < 26 and S(pg, "s.cursor.t1") == t1

    # the type menu switches the plot
    pg.locator(".plot").first.locator(".mode-btn").click()
    pg.locator(".menu.ctx button", has_text="FFT").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].mode === 'fft'")


def test_a_heading_is_a_title_not_an_item(pg):
    """DS1: a menu's group title is drawn as a title at the top level too - "With the 2 selected" above the quick
    operations of two Ctrl+clicked chips was an ordinary item that did nothing when clicked."""
    open_files(pg, "run_a.csv")
    pg.keyboard.press("1"); sig(pg, "Speed").click(); sig(pg, "RPM").click()
    chips = pg.locator(".plot").first.locator(".chip")
    chips.nth(1).wait_for()
    chips.nth(0).click()
    chips.nth(1).click(modifiers=["Control"])
    pg.wait_for_function("new Set(window.__sv.state().multi.map(m => m.sig)).size === 2")
    chips.nth(0).click(button="right")
    head = pg.locator(".menu.ctx > .menu-group > .menu-head").first
    head.wait_for()
    assert head.inner_text().strip() == "With the 2 selected"
    assert pg.locator(".menu.ctx [role^=menuitem]", has_text="With the 2 selected").count() == 0
    # the group's items are under it, named by it (a screen reader says the group's name)
    group = pg.locator(".menu.ctx > .menu-group").first
    assert group.get_attribute("role") == "group"
    assert group.locator("[role=menuitem]").first.inner_text().strip() == "Speed − RPM"
    pg.keyboard.press("Escape")


def test_a_submenu_after_a_flipped_one_stays_on_screen(pg):
    """WC (Hebrew walk): a submenu opened after one that had flipped to the other side was measured where it was drawn
    (flipped), so it flipped back - off the window. Each one now opens where its item leaves room."""
    pg.set_viewport_size({"width": 1024, "height": 700})
    open_files(pg, "run_a.csv")
    set_layout(pg, 3, 1)
    pg.keyboard.press("1"); sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.locator(".plot").first.locator(".plot-more").click()
    for cmd in ("plot-lines", "plot-this", "plot-lines", "plot-this"):
        pg.locator(f".menu.ctx button[data-cmd='{cmd}']").hover()
        pg.wait_for_function("""() => { const s = document.querySelector('.menu.ctx.sub'); if (!s) return false;
            const r = s.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; }""", timeout=3000)


def test_two_cursors_in_a_narrow_plot_keep_the_names_and_the_selection_bar_fits(pg):
    """WC: with two cursors a chip's delta gives way before its name (the name was squeezed to "…"), and at 1024 px the
    selection bar's × stays inside the stage (it reached past its edge)."""
    pg.set_viewport_size({"width": 1024, "height": 700})
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 3, 1)
    pg.keyboard.press("1"); sig(pg, "Speed", 0).click(); sig(pg, "Speed", 1).click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    chips = pg.locator(".plot").first.locator(".chip, .legend-rows [role=listitem]")      # above the plot, or beside a low one
    chips.nth(0).click(modifiers=["Control"]); chips.nth(1).click(modifiers=["Control"])
    pg.wait_for_selector(".stage-sel-clear")
    box = pg.locator(".plot").first.locator(".u-over").bounding_box()
    pg.mouse.click(box["x"] + box["width"] * 0.3, box["y"] + box["height"] / 2)
    if not pg.evaluate("window.__sv.state().cursor.dual"):
        pg.keyboard.press("d")                                                     # D: two cursors
    pg.wait_for_function("window.__sv.state().cursor.dual")
    pg.wait_for_selector(".plot .dlt")
    names = chips.locator(".nm").evaluate_all("els => els.map((e) => e.getBoundingClientRect().width)")
    assert min(names) >= 24, names
    edge = pg.evaluate("""() => { const x = document.querySelector('.stage-sel-clear').getBoundingClientRect(),
        s = document.querySelector('.stage-sel').getBoundingClientRect(), st = document.querySelector('.stage').getBoundingClientRect();
        return [x.right <= s.right, s.right <= st.right]; }""")
    assert edge == [True, True], edge


def test_a_menu_is_drawn_where_it_stays(pg):
    """It was drawn in the corner (or where the last menu was) and then jumped to its place: what was pressed at once was not there any more
    (GitHub, a slow computer). Its place, and its submenu's, is read in the very task that draws it."""
    open_files(pg, "run_a.csv")
    pg.evaluate("""() => { window.__at = []; new MutationObserver((ms) => { for (const m of ms) for (const x of m.addedNodes)
      if (x.classList?.contains('menu')) { const r = x.getBoundingClientRect(); window.__at.push([Math.round(r.left), Math.round(r.top)]); } })
      .observe(document.body, { childList: true, subtree: true }); }""")
    for place in ({"x": 12, "y": 8}, {"x": 90, "y": 8}):
        pg.evaluate("window.__at.length = 0")
        pg.locator(".run-head").first.click(button="right", position=place)
        pg.locator(".menu.ctx [aria-haspopup=menu]").first.hover()
        pg.locator(".menu.ctx.sub").wait_for()
        pg.wait_for_timeout(200)
        stays = [[round(b["x"]), round(b["y"])] for b in (pg.locator(".menu.ctx:not(.sub)").bounding_box(), pg.locator(".menu.ctx.sub").bounding_box())]
        assert pg.evaluate("window.__at") == stays
        pg.keyboard.press("Escape")
        pg.wait_for_function("!document.querySelector('.menu.ctx')")
