# PyInstaller build of the engine. Set MEYZRA_ENGINE_LAYOUT to "onefile" or "folder".
# docs/adr/ records why the shipped layout was chosen.
import os

layout = os.environ.get("MEYZRA_ENGINE_LAYOUT", "onefile")
if layout not in ("onefile", "folder"):
    raise SystemExit(f"MEYZRA_ENGINE_LAYOUT must be 'onefile' or 'folder', not {layout!r}")
single_file = layout == "onefile"

analysis = Analysis(["src/meyzra_engine/__main__.py"], pathex=["src"])
archive = PYZ(analysis.pure)
engine = EXE(
    archive,
    analysis.scripts,
    *([analysis.binaries, analysis.datas] if single_file else []),
    exclude_binaries=not single_file,
    name="meyzra-engine",
    # The shell hides the console window. A windowed build would have no stderr to report errors on.
    console=True,
    upx=False,
)
if not single_file:
    COLLECT(engine, analysis.binaries, analysis.datas, name="meyzra-engine", upx=False)
