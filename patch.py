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

# 6. Своя верхняя полоса в режиме холста вместо стандартных панелей.
replace(ui,
    "KisView* KisMainWindow::addViewAndNotifyLoadingCompleted(",
    r'''#ifdef Q_OS_ANDROID
static QString chistySmudgePreset() { return QStringLiteral("k)_Blender_Basic"); }

static void setupTopBar(KisMainWindow *window)
{
    if (window->findChild<QToolBar*>("chistyTopBar")) return;

    KisViewManager *viewManager = window->viewManager();
    QAction *canvasOnly = viewManager->actionCollection()->action("view_show_canvas_only");
    if (!canvasOnly) return;

    QToolBar *bar = new QToolBar(window);
    bar->setObjectName("chistyTopBar");
    bar->setMovable(false);
    bar->setFloatable(false);
    bar->setIconSize(QSize(28, 28));
    bar->setStyleSheet("QToolButton { min-width: 40px; min-height: 40px; border-radius: 6px; }"
                       "QToolButton:checked { background: #0a7aff; }"
                       "QToolButton::menu-indicator { image: none; }");

    auto named = [viewManager](const char *id) {
        return viewManager->actionCollection()->action(QString::fromLatin1(id));
    };
    auto button = [bar](const QString &icon, const QString &title) {
        QAction *action = bar->addAction(KisIconUtils::loadIcon(icon), title);
        action->setObjectName(icon);
        return action;
    };
    auto menuButton = [bar, named, button](const QString &icon, const QString &title,
                                           const QStringList &ids) {
        QAction *action = button(icon, title);
        QMenu *menu = new QMenu(bar);
        for (const QString &id : ids) {
            QAction *item = named(id.toLatin1().constData());
            if (item) menu->addAction(item);
        }
        action->setMenu(menu);
        QToolButton *widget = qobject_cast<QToolButton*>(bar->widgetForAction(action));
        if (widget) widget->setPopupMode(QToolButton::InstantPopup);
    };

    // Слева: файл и отмена, как было.
    for (const char *id : {"file_new", "file_open", "file_save", "edit_undo", "edit_redo"}) {
        if (named(id)) bar->addAction(named(id));
    }
    bar->addSeparator();

    menuButton("configure", QString::fromUtf8("Действия"),
               {"file_save_as", "file_export_file", "canvassize", "imagesize",
                "mirror_canvas", "view_show_canvas_only"});
    menuButton("view-filter", QString::fromUtf8("Коррекция"),
               {"krita_filter_hsvadjustment", "krita_filter_levels", "krita_filter_perchannel",
                "krita_filter_colorbalance", "krita_filter_gaussian blur", "krita_filter_sharpen"});
    QAction *select = button("tool_outline_selection", QString::fromUtf8("Выделение"));
    QAction *transform = button("krita_tool_transform", QString::fromUtf8("Трансформация"));

    QWidget *spacer = new QWidget(bar);
    spacer->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Preferred);
    bar->addWidget(spacer);

    QAction *brush = button("krita_tool_freehand", QString::fromUtf8("Кисть"));
    QAction *smudge = bar->addAction(QString::fromUtf8("Смазать"));
    QAction *eraser = button("draw-eraser", QString::fromUtf8("Ластик"));
    QAction *layers = button("paintLayer", QString::fromUtf8("Слои"));
    QAction *color = bar->addAction(QString::fromUtf8("Цвет"));

    QAction *reference = bar->addAction(KisIconUtils::loadIcon("krita_tool_reference_images"),
                                        QString::fromUtf8("Референсы"));
    QAction *options = bar->addAction(QString::fromUtf8("Свойства"));
    // Рядом с выделением и трансформацией, а не в правой группе.
    bar->removeAction(reference);
    bar->removeAction(options);
    const QList<QAction*> order = bar->actions();
    QAction *after = order.value(order.indexOf(transform) + 1);
    bar->insertAction(after, reference);
    bar->insertAction(after, options);
    QToolButton *optionsButton = qobject_cast<QToolButton*>(bar->widgetForAction(options));
    if (optionsButton) optionsButton->setToolButtonStyle(Qt::ToolButtonTextOnly);
    for (QAction *a : {select, transform, reference, options, brush, smudge, eraser, layers}) a->setCheckable(true);

    // Плавающее окно свойств инструмента справа.
    auto showOptions = [window, named](bool show) {
        QDockWidget *dock = window->dockWidget("sharedtooldocker");
        if (!dock) {
            if (show && named("show_tool_options")) named("show_tool_options")->trigger();
            return;
        }
        if (!show) {
            dock->hide();
            return;
        }
        dock->setFloating(true);
        const QPoint corner = window->mapToGlobal(QPoint(window->width(), 0));
        dock->setGeometry(corner.x() - 790, corner.y() + 60, 390, 520);
        dock->show();
        dock->raise();
    };

    auto tool = [](const char *id) {
        KoToolManager::instance()->switchToolRequested(QString::fromLatin1(id));
    };
    auto preset = [viewManager]() { return viewManager->canvasResourceProvider()->currentPreset(); };
    auto isSmudge = [preset]() { return preset() && preset()->name() == chistySmudgePreset(); };
    auto choose = [viewManager](const QString &name) {
        KisResourceModel model(ResourceType::PaintOpPresets);
        const QVector<KoResourceSP> found = model.resourcesForName(name);
        if (!found.isEmpty()) viewManager->paintOpBox()->resourceSelected(found.first());
    };
    auto setEraser = [named](bool on) {
        QAction *erase = named("erase_action");
        if (erase && erase->isChecked() != on) erase->trigger();
    };
    // Кисть, которая была до размазывания.
    auto leaveSmudge = [bar, isSmudge, choose]() {
        const QString last = bar->property("lastBrush").toString();
        if (isSmudge() && !last.isEmpty()) choose(last);
    };

    QObject::connect(select, &QAction::triggered, bar, [tool]() { tool("KisToolSelectOutline"); });
    QObject::connect(transform, &QAction::triggered, bar, [tool]() { tool("KisToolTransform"); });
    QObject::connect(reference, &QAction::triggered, bar, [tool, showOptions]() {
        tool("ToolReferenceImages");
        showOptions(true);
    });
    QObject::connect(options, &QAction::triggered, bar, [window, showOptions]() {
        QDockWidget *dock = window->dockWidget("sharedtooldocker");
        showOptions(!(dock && dock->isVisible() && dock->isFloating()));
    });
    QObject::connect(brush, &QAction::triggered, bar, [=]() {
        const bool active = KoToolManager::instance()->activeToolId() == "KritaShape/KisToolBrush"
            && !isSmudge() && !(named("erase_action") && named("erase_action")->isChecked());
        tool("KritaShape/KisToolBrush");
        setEraser(false);
        leaveSmudge();
        // Повторное нажатие открывает список кистей.
        if (active && named("show_brush_presets")) named("show_brush_presets")->trigger();
    });
    QObject::connect(smudge, &QAction::triggered, bar, [=]() {
        tool("KritaShape/KisToolBrush");
        setEraser(false);
        if (!isSmudge() && preset()) bar->setProperty("lastBrush", preset()->name());
        choose(chistySmudgePreset());
    });
    QObject::connect(eraser, &QAction::triggered, bar, [=]() {
        tool("KritaShape/KisToolBrush");
        leaveSmudge();
        setEraser(true);
    });
    QObject::connect(layers, &QAction::triggered, bar, [window]() {
        QDockWidget *dock = window->dockWidget("KisLayerBox");
        if (!dock) return;
        if (dock->isVisible() && dock->isFloating()) {
            dock->hide();
            return;
        }
        dock->setFloating(true);
        const QPoint corner = window->mapToGlobal(QPoint(window->width(), 0));
        dock->setGeometry(corner.x() - 380, corner.y() + 60, 370, 480);
        dock->show();
        dock->raise();
    });
    QObject::connect(color, &QAction::triggered, bar, [named]() {
        if (named("chooseForegroundColor")) named("chooseForegroundColor")->trigger();
    });

    // Подсветка выбранного и кружок текущего цвета.
    QTimer *sync = new QTimer(bar);
    QObject::connect(sync, &QTimer::timeout, bar, [=]() {
        if (!bar->isVisible()) return;
        const QString id = KoToolManager::instance()->activeToolId();
        const bool painting = id == "KritaShape/KisToolBrush";
        const bool erasing = named("erase_action") && named("erase_action")->isChecked();
        select->setChecked(id == "KisToolSelectOutline");
        transform->setChecked(id == "KisToolTransform");
        eraser->setChecked(painting && erasing);
        smudge->setChecked(painting && !erasing && isSmudge());
        brush->setChecked(painting && !erasing && !isSmudge());
        QDockWidget *dock = window->dockWidget("KisLayerBox");
        layers->setChecked(dock && dock->isVisible());
        reference->setChecked(id == "ToolReferenceImages");
        QDockWidget *optionsDock = window->dockWidget("sharedtooldocker");
        options->setChecked(optionsDock && optionsDock->isVisible());

        QPixmap dot(56, 56);
        dot.fill(Qt::transparent);
        QPainter painter(&dot);
        painter.setRenderHint(QPainter::Antialiasing);
        painter.setPen(QPen(Qt::white, 3));
        painter.setBrush(viewManager->canvasResourceProvider()->fgColor().toQColor());
        painter.drawEllipse(4, 4, 48, 48);
        painter.end();
        color->setIcon(QIcon(dot));
    });
    sync->start(250);

    window->addToolBar(Qt::TopToolBarArea, bar);
    // Полоса идёт во всю ширину, ползунки начинаются под ней.
    window->setCorner(Qt::TopLeftCorner, Qt::TopDockWidgetArea);
    bar->hide();

    QObject::connect(canvasOnly, &QAction::toggled, bar, [window, bar](bool on) {
        auto apply = [window, bar, on]() {
            const auto toolbars = window->findChildren<QToolBar*>(QString(), Qt::FindDirectChildrenOnly);
            for (QToolBar *other : toolbars) {
                if (other == bar || other->objectName() == "chistyBrushSliders") continue;
                if (on && !other->isHidden()) {
                    other->setProperty("chistyHidden", true);
                    other->hide();
                } else if (!on && other->property("chistyHidden").toBool()) {
                    other->setProperty("chistyHidden", false);
                    other->show();
                }
            }
            // Заголовок документа прячем: режим вкладок, а полосу вкладок убираем.
            QMdiArea *area = window->findChild<QMdiArea*>();
            if (area) {
                if (on) {
                    area->setProperty("chistyViewMode", int(area->viewMode()));
                    area->setViewMode(QMdiArea::TabbedView);
                } else if (area->property("chistyViewMode").isValid()) {
                    area->setViewMode(QMdiArea::ViewMode(area->property("chistyViewMode").toInt()));
                }
                QTabBar *tabs = area->findChild<QTabBar*>(QString(), Qt::FindDirectChildrenOnly);
                if (tabs) {
                    // Скрытые вкладки имеют нулевую высоту, и под них не остаётся пустой полосы.
                    for (int i = 0; i < tabs->count(); ++i) tabs->setTabVisible(i, !on);
                    tabs->setVisible(!on);
                    QResizeEvent relayout(area->size(), area->size());
                    QCoreApplication::sendEvent(area, &relayout);
                }
                if (area->currentSubWindow()) area->currentSubWindow()->showMaximized();
            }
            if (!on) {
                for (const char *name : {"KisLayerBox", "sharedtooldocker"}) {
                    QDockWidget *dock = window->dockWidget(name);
                    if (dock && dock->isFloating()) dock->setFloating(false);
                }
            }
            bar->setVisible(on);
        };
        // Выключаем сразу, чтобы Krita не сохранила спрятанные панели.
        if (on) QTimer::singleShot(0, bar, apply);
        else apply();
    });
}
#endif

KisView* KisMainWindow::addViewAndNotifyLoadingCompleted(''')

replace(ui, "        setupBrushSliders(this);\n", "        setupBrushSliders(this);\n        setupTopBar(this);\n")

for header in ["QToolButton", "QMenu", "QDockWidget", "QPainter", "QMdiArea", "QMdiSubWindow", "QTabBar",
               "KoToolManager.h", "KisResourceModel.h", "KisResourceTypes.h", "KoColor.h", "kis_icon_utils.h", "brushengine/kis_paintop_preset.h"]:
    if f'#include <{header}>' not in (root / ui).read_text(encoding="utf-8"):
        replace(ui, '#include "KisMainWindow.h"', f'#include "KisMainWindow.h"\n#include <{header}>')

print("Все правки применены")
