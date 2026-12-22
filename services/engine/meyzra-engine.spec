# PyInstaller build of the engine, as a folder. docs/adr/0001 explains why it isn't a single file.
analysis = Analysis(["src/meyzra_engine/__main__.py"], pathex=["src"])
engine = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="meyzra-engine",
    # The shell hides the console window. A windowed build would have no stderr to report errors on.
    console=True,
    upx=False,
)
COLLECT(engine, analysis.binaries, analysis.datas, name="meyzra-engine", upx=False)
