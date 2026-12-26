"""Throwaway probe for PL-X54B: runs the scroll-bar check after every test in each worker."""
import json, os, sys, time
from pathlib import Path

OUT = Path(os.environ.get("X54B_OUT", "/tmp/x54b-out"))
history = []
seen = {"checks": 0, "bad": 0}


def rows_of(im):
    w, h = im.width(), im.height()
    rows = [[im.pixelColor(x, y).lightness() < 128 for x in range(w)] for y in range(h)]
    return rows


def packed(rows):
    out, s = [], 0
    text = ["".join("#" if v else "." for v in r) for r in rows]
    for y in range(1, len(text) + 1):
        if y == len(text) or text[y] != text[s]:
            out.append(f"{s}-{y-1}:{text[s]}")
            s = y
    return out


def check(where):
    qw = sys.modules.get("PySide6.QtWidgets")
    app = qw.QApplication.instance() if qw else None
    if app is None:
        return
    from PySide6.QtCore import QObject, Qt
    from PySide6.QtGui import QColor, QCursor, QPalette, QPixmapCache
    from tests.integration import test_dark_appearance as T
    from anesthesia_sim.app.qt_widgets import declare_application_colours

    original = QPalette(app.palette())
    dark = QPalette(original)
    for role, value in T._HOST_DARK.items():
        dark.setColor(QPalette.ColorGroup.All, role, QColor(value))
    app.setPalette(dark)
    try:
        area = T._shown(T._page_scroll_area(), app)
        bar = area.verticalScrollBar()
        app.processEvents()
        before = bar.grab().toImage()
        declare_application_colours(app)
        app.processEvents()
        app.processEvents()
        after = bar.grab().toImage()
        seen["checks"] += 1
        rows = rows_of(after)
        dark_n = sum(map(sum, rows))
        if dark_n:
            seen["bad"] += 1
            OUT.mkdir(parents=True, exist_ok=True)
            tag = f"{os.environ.get('PYTEST_XDIST_WORKER','main')}-{seen['bad']}"
            before.save(str(OUT / f"{tag}-before.png"))
            after.save(str(OUT / f"{tag}-after.png"))
            again = sum(map(sum, rows_of(bar.grab().toImage())))
            QPixmapCache.clear()
            cleared = sum(map(sum, rows_of(bar.grab().toImage())))
            time.sleep(0.3); app.processEvents()
            later = sum(map(sum, rows_of(bar.grab().toImage())))
            colours = {}
            for y in range(after.height()):
                for x in range(after.width()):
                    c = after.pixelColor(x, y)
                    if c.lightness() < 128:
                        colours[c.name()] = colours.get(c.name(), 0) + 1
            info = dict(where=where, dark=dark_n, again=again, cache_cleared=cleared, later=later,
                size=[after.width(), after.height()], dpr=after.devicePixelRatio(), rows=packed(rows), colours=colours,
                before=packed(rows_of(before)), style=app.style().name(), cls=app.style().metaObject().className(),
                sheet=app.styleSheet()[:80], under=bar.underMouse(), down=bar.isSliderDown(), enabled=bar.isEnabled(),
                cursor=[QCursor.pos().x(), QCursor.pos().y()], page=str(area.window().geometry()),
                active=bar.isActiveWindow(), value=bar.value(), max=bar.maximum(), pagestep=bar.pageStep(),
                scheme=str(app.styleHints().colorScheme()),
                pal={f"{g.name}.{r.name}": bar.palette().color(g, r).name() for g in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled) for r in (QPalette.ColorRole.Button, QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.WindowText)},
                area_base=area.palette().color(QPalette.ColorRole.Base).name(), history=history[-40:], n_history=len(history))
            (OUT / f"{tag}.json").write_text(json.dumps(info, indent=1))
            print("X54B-BAD", json.dumps(info), file=sys.__stderr__, flush=True)
    finally:
        app.setPalette(original)
        for page in T._PAGES:
            page.close()
        T._PAGES.clear()
        app.processEvents()


def pytest_runtest_logfinish(nodeid, location):
    pass


def pytest_runtest_teardown(item, nextitem):
    history.append(item.nodeid)
    item._x54b = True


import pytest


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    result = yield
    if os.environ.get("PYTEST_XDIST_WORKER") or not hasattr(item.config, "workerinput"):
        try:
            for _ in range(int(os.environ.get("X54B_REPS", "1"))):
                check(item.nodeid)
        except Exception as error:  # noqa: BLE001
            print("X54B-ERR", item.nodeid, repr(error), file=sys.__stderr__, flush=True)
    return result


def pytest_collection_finish(session):
    """Dump the picture when the real test itself measures a partly dark bar."""
    from tests.integration import test_dark_appearance as T

    real = T._dark_share

    def share(widget, application):
        value = real(widget, application)
        if 0 < value < 0.5:
            OUT.mkdir(parents=True, exist_ok=True)
            image = widget.grab().toImage()
            tag = f"REAL-{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"
            image.save(str(OUT / f"{tag}.png"))
            info = dict(value=value, second=real(widget, application), rows=packed(rows_of(image)), history=history[-60:])
            (OUT / f"{tag}.json").write_text(json.dumps(info, indent=1))
        return value

    T._dark_share = share


def pytest_sessionfinish(session):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"count-{os.environ.get('PYTEST_XDIST_WORKER','main')}-{os.getpid()}.json").write_text(json.dumps({**seen, "tests": len(history)}))
