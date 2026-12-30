"""T2: the ways of the Columns screen - *Good when* is a cell opened by a press, the other parts are cards under the table, what is
set once for a column is in its row's menu. The tests go through these, so a change of the way is a change here."""
def set_kind(pg, col, kind):
    """What the column is: its row's circle - in a table too narrow for them, the list."""
    row = f".sw-goal-table tr[data-col='{col}']"
    pg.wait_for_selector(f"{row} input[type=radio], {row} select.sw-role")
    circle = pg.locator(f"{row} input[type=radio][data-k='{kind}']")
    if circle.count():
        circle.check()
    else:
        pg.locator(f"{row} select.sw-role").select_option(kind)


def row_of(pg, col):
    """The column's row: its `data-role` is what the column is."""
    return pg.locator(f".sw-goal-table tr[data-col='{col}']")


def row_menu(pg, col, item):
    """An item of the column's own menu."""
    pg.locator(f".sw-goal-table tr[data-col='{col}'] .pl-row-menu").click()
    pg.locator(".menu.ctx button", has_text=item).first.click()


def good(pg, col):
    """The column's *Good when*: a result's fields in its row; an input's two limits, opened."""
    row = f".sw-goal-table tr[data-col='{col}']"
    if pg.locator(f"{row} .gw-inline").count():
        return pg.locator(f"{row} .gw-inline")
    if not pg.locator(f"{row} .gw-box").count():
        if pg.locator(f"{row} .gw-open").count():
            pg.locator(f"{row} .gw-open").click()
        else:
            row_menu(pg, col, "Limit or goal")
        pg.wait_for_selector(f"{row} .gw-box")
    return pg.locator(f"{row} .gw-box")


def limit(pg, col, op, value):
    """At least (">=") / at most ("<=") typed; "" clears it."""
    box = good(pg, col).locator(f"input[aria-label='{col} {'at most' if op == '<=' else 'at least'}']")
    box.fill(str(value))
    box.press("Enter")


def optimize(pg, col, direction):
    good(pg, col).locator("select.pg-opt").select_option(direction)


def weight(pg, col, value):
    box = good(pg, col).locator("input[aria-label^='Weight of']")
    box.fill(str(value))
    box.press("Enter")


def new_column(pg, name):
    """A column named: in the box of *How do you want to begin?* on a study with none, else in the table's empty row."""
    pg.wait_for_selector(".bg-names, .pl-new")
    box = pg.locator(".bg-names") if pg.locator(".bg-names").count() else pg.locator(".pl-new")
    box.click()
    box.fill(name)
    box.press("Enter")


def part(pg, name):
    """A part of the step: its card under the table, opened by its button when it is not in use."""
    card = pg.locator(f".ec-part[data-part={name}]")
    card.wait_for()
    if card.get_attribute("data-open") == "0":
        card.locator(".ec-part-btn").click()
        pg.wait_for_selector(f".ec-part[data-part={name}][data-open='1']")
    return card


def give(pg, col, values=None, kind=None):
    """An input's values typed in its row, and what it is - the one place for both (ONE-1). A second value makes the row ask what the input is: answered."""
    row = f".sw-goal-table tr[data-col='{col}']"
    pg.wait_for_selector(row)
    if values is not None:
        box = pg.locator(f"{row} input.pl-text")
        box.fill(values)
        box.press("Enter")
    if kind:
        asked = pg.locator(f"{row} [data-ask=kind] [data-k='{kind}'], {row} [data-ask=kind] [data-kind='{kind}']")
        pg.wait_for_timeout(500)
        if asked.count():
            asked.first.click()
        else:
            set_kind(pg, col, kind)
