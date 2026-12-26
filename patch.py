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

# 5. Ползунки размера и непрозрачности слева, только в режиме «Только холст».
replace(ui,
    "KisView* KisMainWindow::addViewAndNotifyLoadingCompleted(",
    """#ifdef Q_OS_ANDROID
static void setupBrushSliders(KisMainWindow *window)
{
    if (window->findChild<QToolBar*>("chistyBrushSliders")) return;

    KisViewManager *viewManager = window->viewManager();
    QAction *canvasOnly = viewManager->actionCollection()->action("view_show_canvas_only");
    if (!canvasOnly) return;

    QToolBar *bar = new QToolBar(window);
    bar->setObjectName("chistyBrushSliders");
    bar->setMovable(false);
    bar->setFloatable(false);

    auto makeSlider = [bar](const QString &title) {
        QLabel *label = new QLabel(title, bar);
        label->setAlignment(Qt::AlignCenter);
        bar->addWidget(label);
        QSlider *slider = new QSlider(Qt::Vertical, bar);
        slider->setRange(0, 1000);
        slider->setMinimumSize(56, 260);
        slider->setStyleSheet(
            "QSlider::groove:vertical { width: 8px; background: #555; border-radius: 4px; }"
            "QSlider::handle:vertical { height: 28px; margin: 0 -16px; background: #ddd; border-radius: 8px; }");
        bar->addWidget(slider);
        return slider;
    };
    QSlider *size = makeSlider(QString::fromUtf8("Размер"));
    QSlider *opacity = makeSlider(QString::fromUtf8("Непрозр."));

    // Шкала размера логарифмическая (1..1000 пикселей): мелкие кисти настраивать точнее.
    QObject::connect(size, &QSlider::valueChanged, bar, [viewManager](int value) {
        viewManager->canvasResourceProvider()->setSize(std::pow(1000.0, value / 1000.0));
    });
    QObject::connect(opacity, &QSlider::valueChanged, bar, [viewManager](int value) {
        viewManager->canvasResourceProvider()->setOpacity(value / 1000.0);
    });

    // Подхватываем изменения от смены кисти, пока палец не на ползунке.
    QTimer *sync = new QTimer(bar);
    QObject::connect(sync, &QTimer::timeout, bar, [bar, viewManager, size, opacity]() {
        if (!bar->isVisible()) return;
        KisCanvasResourceProvider *provider = viewManager->canvasResourceProvider();
        if (!size->isSliderDown()) {
            const QSignalBlocker blocker(size);
            const double px = qBound(1.0, double(provider->size()), 1000.0);
            size->setValue(qRound(std::log(px) / std::log(1000.0) * 1000.0));
        }
        if (!opacity->isSliderDown()) {
            const QSignalBlocker blocker(opacity);
            opacity->setValue(qRound(provider->opacity() * 1000.0));
        }
    });
    sync->start(250);

    window->addToolBar(Qt::LeftToolBarArea, bar);
    bar->hide();
    QObject::connect(canvasOnly, &QAction::toggled, bar, [bar](bool on) {
        QTimer::singleShot(0, bar, [bar, on]() { bar->setVisible(on); });
    });
}
#endif

KisView* KisMainWindow::addViewAndNotifyLoadingCompleted(""")

replace(ui,
    """        if (canvasOnly && d->widgetStack->currentIndex() != 0) {""",
    """        setupBrushSliders(this);
        if (canvasOnly && d->widgetStack->currentIndex() != 0) {""")

for header in ["QToolBar", "QSlider", "QLabel", "QSignalBlocker"]:
    replace(ui, '#include "KisMainWindow.h"', f'#include "KisMainWindow.h"\n#include <{header}>')
replace(ui, '#include "KisMainWindow.h"', '#include "KisMainWindow.h"\n#include <cmath>')

print("Все правки применены")
