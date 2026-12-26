import os, sys, pytest
from pathlib import Path
OUT=Path(os.environ["X54B_OUT"]); hist=[]; state={"last":None}
def cls():
    qw=sys.modules.get("PySide6.QtWidgets"); app=qw.QApplication.instance() if qw else None
    return None if app is None else f"{type(app.style()).__name__}:{app.style().name()}"
@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    before=cls(); r=yield; after=cls(); hist.append(item.nodeid)
    if after!=before or (after and "Interface" in after):
        OUT.mkdir(parents=True, exist_ok=True)
        with open(OUT/f"leak-{os.environ.get('PYTEST_XDIST_WORKER','m')}.txt","a") as f: f.write(f"{item.nodeid}\t{before}\t{after}\t{len(hist)}\n")
    return r

def pytest_collection_finish(session):
    from tests.integration import test_dark_appearance as T
    real=T._dark_share
    def share(widget, application):
        v=real(widget, application)
        if 0<v<0.5:
            import json
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT/f"REAL-{os.environ.get('PYTEST_XDIST_WORKER','m')}.json").write_text(json.dumps(dict(v=v, app=cls(), bar=f"{type(widget.style()).__name__}:{widget.style().name()}", n=len(hist), qt=[h for h in hist if "/integration/" in h or "bootstrap" in h], last=hist[-80:]), indent=1))
        return v
    T._dark_share=share
