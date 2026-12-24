"""The page for the boss (rule T; J16): made by svcore/sweep/boss_page.py for the screen, its file and the command line alike."""
import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter

from app import boss_file
from app.common import fail
from app.routes.sweep import _get, _jsonable
from app.routes.sweep_conclusion import ConclusionReq, concluded
from svcore import sweep
from svcore.sweep import boss_page

router = APIRouter()


class BossReq(ConclusionReq):
    lang: str = "en"
    title: str = ""                      # what this is called on the page (missing: the study's name, else the table's file)
    name: str = ""                       # who sends it
    mine: Optional[str] = None           # *my conclusion*, as it was written (missing: the study's own)
    how: bool = False                    # with *How it was done*
    when: Optional[str] = None           # the day on it (ISO); missing: today
    path: str = ""                       # /save: .html, .pdf or .docx


def _page(req: BossReq) -> boss_page.Page:
    from svcore.sweep.boss_page import stem
    try:
        when = datetime.datetime.fromisoformat(req.when) if req.when else None
    except ValueError:
        fail(400, "when: a date, 2026-12-24.")
    p, a, q, s, t, c = concluded(req)
    lang = req.lang if req.lang in ("en", "he") else "en"
    path = _get(req.id).get("path") or ""
    try:
        return boss_page.page(p, a, q, c, boss_file.words(lang), lang, s, t, req.title or boss_page.called(s, stem(path.replace("\\", "/").rsplit("/", 1)[-1]), p, q), req.name, req.mine, req.how, when)
    except (sweep.QuestionError, sweep.DerivedError) as e:
        fail(400, str(e))


@router.post("/api/sweep/boss")
def sweep_boss(req: BossReq) -> Dict[str, Any]:
    """The page as HTML - one self-contained file, no script - with its title and the name its file begins with."""
    g = _page(req)
    return _jsonable({"html": g.html(), "title": g.title, "file": g.name, "decided": g.decided})


@router.post("/api/sweep/boss/save")
def sweep_boss_save(req: BossReq) -> Dict[str, Any]:
    """The same page as a file. made: page (HTML) | browser (the PDF is this page, printed) | report (the report's engine)."""
    import os
    path = os.path.abspath(os.path.expanduser(req.path))
    if os.path.splitext(path)[1].lower() not in boss_file.EXTS:
        fail(400, "The page is written as .html, .pdf or .docx.")
    g = _page(req)
    try:
        return {"path": path, "made": boss_file.write(g, path)}
    except OSError as e:
        fail(400, f"Could not write {path}: {e.strerror or e}")
