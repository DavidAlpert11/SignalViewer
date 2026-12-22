import { useApp } from "./store";

/* One set of template actions for every place that offers them (the views menu beside the tabs, the file panel, a tab's right-click, the library's New, the palette - RW-1: no
   Templates ▾ button in the top bar, it only saved and a user looked there to open),
   so opening / saving a template or a collection works the same for any kind of file. */

export const openTemplates = (select?: string | null) =>
  useApp.setState({ templatesOpen: true, templatesSelect: select ?? null });
export const saveAsTemplate = () => useApp.setState({ templatesOpen: true, templatesNew: "tab" });
export const newCollection = () => useApp.setState({ templatesOpen: true, templatesNew: "collection" });
