"""SF-2: every code the shared readers, the checks and the help say has words in the page, in both languages, and its
English there is the server's own (helpText.ts reads the example of a field by it)."""
import json
import os
import re

from svcore import command_reader, field_help, loop, study_advice, study_edit, values_reader

SRC = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "i18n")


def _words(*path):
    with open(os.path.join(SRC, *path), encoding="utf-8") as f:
        return {k: json.loads(v) for k, v in re.findall(r'^  (\w+): (".*"),$', f.read(), re.M)}


def test_every_code_has_words_in_the_page():
    en, he = _words("sweepsHelp.ts"), _words("he", "sweepsHelp.ts")
    server = {f"hx_{area}_{code}": text for area, codes in {
        "values": {**values_reader.ERRORS, **values_reader.ASKS}, "command": {**command_reader.UNSURE, **command_reader.ERRORS},
        "check": study_advice.TEXTS, "table": loop.TABLE_TEXTS, "edit": study_edit.TEXTS, "changes": command_reader.CHANGES,
        "means": {k: v[1] for k, v in command_reader.MEANINGS.items()},
        "help": {k: v[0] for k, v in field_help.WORDS.items()}, "wrong": {k: v[1] for k, v in field_help.WORDS.items()}}.items() for code, text in codes.items()}
    assert {k: en.get(k) for k in server} == {k: v.replace("{{", "{").replace("}}", "}") for k, v in server.items()}
    assert set(he) == set(en)


def test_an_example_with_words_is_the_page_s_form():
    """Each hx_ex_ form fits the example the server writes (else a Hebrew page would show it in English)."""
    en = _words("sweepsHelp.ts")
    study = study_edit.apply(study_edit.new_study("s"), [{"do": "add", "name": "azimuth", "values": "20:10:80"}, {"do": "add", "name": "miss", "role": "output"}])
    for key, form in en.items():
        if not key.startswith("hx_ex_"):
            continue
        field = key[len("hx_ex_"):]
        got = field_help.help_for(study, field, "azimuth" if field == "values" else "miss")["example"]
        assert re.fullmatch(re.sub(r"\\\{\w+\\\}", "(.+?)", re.escape(form)), got), (key, got)
