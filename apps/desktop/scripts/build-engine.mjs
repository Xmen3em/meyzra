// Packages the Python engine and puts it where the Tauri bundler looks for it.
import { execFileSync } from "node:child_process";
import { cpSync, rmSync } from "node:fs";
import { fileURLToPath } from "node:url";

const engineFolder = fileURLToPath(new URL("../../../services/engine/", import.meta.url));
const bundledFolder = fileURLToPath(new URL("../src-tauri/binaries/engine/", import.meta.url));

execFileSync(
  "uv",
  ["run", "--locked", "python", "-m", "PyInstaller", "--noconfirm", "--clean", "meyzra-engine.spec"],
  { cwd: engineFolder, stdio: "inherit" },
);
rmSync(bundledFolder, { recursive: true, force: true });
cpSync(`${engineFolder}dist/meyzra-engine`, bundledFolder, { recursive: true });
