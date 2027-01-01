"""The first minute: a path typed in *Open files* opens, the keyboard is on the next step (not on the page's body), an example's
report is read and not shown as its source, and no notice says what is on screen."""
import os
import shutil

from test_features import ROOT, S, env, pg  # noqa: F401
from test_welcome_cards import open_example

FOCUS = "(() => { const a = document.activeElement; return a ? a.className + ' | ' + a.innerText : ''; })()"


def homework(pg):  # noqa: F811
    """The homework example's recording and its checks file, in a folder of their own."""
    d = os.path.join(pg.env["data"], "first_minute")
    os.makedirs(d, exist_ok=True)
    for f in ("step_measured.csv", "checks.json"):
        shutil.copy(os.path.join(ROOT, "examples", "homework", f), d)
    return d


def open_dialog(pg):  # noqa: F811
    pg.keyboard.press("Control+o")
    pg.wait_for_function("document.querySelector('.fs-path input')?.value")          # listed, and the keys go to the dialog
    assert pg.evaluate("document.activeElement.classList.contains('fs-dialog')")


def command(pg, words):  # noqa: F811
    pg.keyboard.press("Control+k")
    pg.keyboard.type(words)
    pg.wait_for_function(f"document.querySelector('[role=option][aria-selected=true]')?.innerText.toLowerCase().includes({words!r})")
    pg.keyboard.press("Enter")


def test_by_keyboard_from_an_empty_app_to_the_answer_to_the_report_and_back(pg):  # noqa: F811
    """One story, no mouse: the path typed on the list (not pasted) goes to the path box and Enter opens the file; Enter
    again draws the answer on the signal; the automatic report opens read; Write finds the editor, and so does the next visit."""
    path = os.path.join(homework(pg), "step_measured.csv")
    open_dialog(pg)
    pg.keyboard.type(path)
    assert pg.locator(".fs-path input").input_value() == path
    assert pg.locator(".fs-filter").count() == 0
    pg.keyboard.press("Enter")
    pg.wait_for_function("document.activeElement?.closest('.empty-answer') && document.activeElement.innerText === 'Show it on the signal'", timeout=30000)
    pg.keyboard.press("Enter")
    pg.wait_for_selector("canvas[data-answer]", state="attached", timeout=30000)
    pg.wait_for_function("document.activeElement?.matches('.stage .plot')")
    command(pg, "automatic report")
    pg.wait_for_selector(".rd-body.rd-show .rd-frame", timeout=30000)
    assert pg.locator(".rd-text").count() == 0
    # back to the signal (the top row's Recordings, by its key), and the answer is still on it
    pg.locator(".area-btn", has_text="Recordings").focus()
    pg.keyboard.press("Enter")
    pg.wait_for_selector("canvas[data-answer]", state="attached")
    # whoever writes finds the editor: Write, away, back
    pg.locator(".area-report").focus()
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".rd-body.rd-show")
    pg.locator(".rd-head .seg button", has_text="Both").focus()
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".rd-text")
    pg.keyboard.press("Enter")                                   # still on the button: nothing takes the keyboard
    pg.locator(".area-report").focus()
    pg.keyboard.press("Enter")                                   # closes the report
    pg.wait_for_selector(".rd", state="detached")
    pg.keyboard.press("Enter")                                   # and opens it again: the editor as left
    pg.wait_for_selector(".rd-body.rd-both .rd-text")


def test_typed_letters_filter_a_typed_folder_lists_and_a_name_goes_from_the_folder_listed(pg):  # noqa: F811
    d = homework(pg)
    open_dialog(pg)
    pg.keyboard.type(d + os.sep)
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".fs-row:has-text('step_measured.csv')")
    pg.locator(".fs-dialog").focus()
    pg.keyboard.type("step")
    assert pg.locator(".fs-filter").count() == 1
    assert pg.locator(".fs-path input").input_value().rstrip(os.sep) == d
    for _ in "step":
        pg.keyboard.press("Backspace")
    # a path that does not start somewhere: from the folder listed
    pg.locator(".fs-path input").fill("step_measured.csv")
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().runs.length === 1", timeout=30000)


def test_a_view_opened_takes_the_keyboard_to_its_plot(pg):  # noqa: F811
    open_dialog(pg)
    pg.keyboard.type(os.path.join(homework(pg), "step_measured.csv"))
    pg.keyboard.press("Enter")
    pg.locator(".plot-empty-start .chipbtn", has_text="Quick look").focus()
    pg.keyboard.press("Enter")
    pg.wait_for_function("document.activeElement?.matches('.stage .plot')", timeout=30000)


def test_show_the_result_of_an_example_reads_the_report_in_the_whole_width(pg):  # noqa: F811
    open_example(pg, "bench")
    pg.wait_for_selector(".demo-guide[data-demo='bench'] .demo-finish", timeout=30000)
    assert S(pg, "s.toasts.filter((t) => (t.text || '').includes('opened')).length") == 0      # its tabs and plots are on screen
    pg.click(".demo-guide .demo-finish")
    pg.wait_for_selector(".rd-body.rd-show .rd-frame", timeout=60000)
    assert pg.locator(".rd-text").count() == 0
    pg.frame_locator(".rd-frame").locator("h1").wait_for()
    pg.set_viewport_size({"width": 900, "height": 620})          # a small window: the page still has the height
    pg.wait_for_function("document.querySelector('.rd-frame').getBoundingClientRect().height > 350")


def test_enter_on_the_automatic_report_card_takes_the_keyboard_to_the_views(pg):  # noqa: F811
    open_dialog(pg)
    pg.keyboard.type(os.path.join(homework(pg), "step_measured.csv"))
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().runs.length === 1", timeout=30000)
    command(pg, "report")
    pg.locator(".rd-start-auto-go").focus()
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".rd-start-auto", state="detached", timeout=30000)
    pg.wait_for_function("document.activeElement?.closest('.rd-head .seg') && document.activeElement.innerText === 'Preview'")
