#!/usr/bin/env python3
"""Чистый холст: правки поверх официальной Krita v6.0.5.1 (GPL-3.0)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def replace(name, old, new):
    path = root / name
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        sys.exit(f"{name}: ожидалось 1 совпадение, найдено {text.count(old)}: {old!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")


ui = "libs/ui/KisMainWindow.cpp"

# 1. Открытый документ сразу переходит в режим «Только холст».
replace(ui,
    """    KisView *view = KisPart::instance()->createView(document, d->viewManager, this);
    addView(view, subWindow);
""",
    """    KisView *view = KisPart::instance()->createView(document, d->viewManager, this);
    addView(view, subWindow);

#ifdef Q_OS_ANDROID
    // Задержка, чтобы панели успели загрузиться до того, как их прятать.
    QTimer::singleShot(700, this, [this]() {
        QAction *canvasOnly = d->viewManager->actionCollection()->action("view_show_canvas_only");
        if (canvasOnly && d->widgetStack->currentIndex() != 0) {
            canvasOnly->setChecked(true);
        }
    });
#endif
""")

# 2. При возврате на стартовый экран режим холста выключается.
replace(ui,
    """void KisMainWindow::showWelcomeScreen(bool show)
{
""",
    """void KisMainWindow::showWelcomeScreen(bool show)
{
#ifdef Q_OS_ANDROID
    if (show) {
        QAction *canvasOnly = d->viewManager->actionCollection()->action("view_show_canvas_only");
        if (canvasOnly && canvasOnly->isChecked()) {
            canvasOnly->setChecked(false);
        }
    }
#endif
""")

if "#include <QTimer>" not in (root / ui).read_text(encoding="utf-8"):
    replace(ui, '#include "KisMainWindow.h"', '#include "KisMainWindow.h"\n#include <QTimer>')

# 3. В режиме холста остаётся верхняя панель инструментов (меню и докеры скрыты).
replace("libs/ui/kis_config.cc",
    'm_cfg.readEntry("hideToolbarFullscreen", true)',
    'm_cfg.readEntry("hideToolbarFullscreen", false)')

# 4. Стартовый экран: только «Создать», «Открыть» и недавние рисунки.
welcome = "libs/ui/KisWelcomePageWidget.cpp"
hidden = ["widgetRight", "helpTitleLabel",
          "userManualIcon", "manualLink", "gettingStartedIcon", "gettingStartedLink",
          "supportKritaIcon", "supportKritaLink", "userCommunityIcon", "userCommunityLink",
          "kritaWebsiteIcon", "kritaWebsiteLink", "sourceCodeIcon", "sourceCodeLink",
          "kdeIcon", "poweredByKDELink"]
code = "".join(f"    {name}->hide();\n" for name in hidden)
replace(welcome,
    """    // configure the News area
    KisConfig cfg(true);""",
    "    // Чистый стартовый экран\n" + code + """
    // configure the News area
    KisConfig cfg(true);""")

print("Все правки применены")

