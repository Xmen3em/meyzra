// Packages the Python engine and puts it where the Tauri bundler looks for it.
import { execFileSync } from "node:child_process";
import { copyFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

const engineFolder = fileURLToPath(new URL("../../../services/engine/", import.meta.url));
const binariesFolder = fileURLToPath(new URL("../src-tauri/binaries/", import.meta.url));
const suffix = process.platform === "win32" ? ".exe" : "";
// Tauri expects the target in the file name, and removes it when it installs the file.
const target = execFileSync("rustc", ["--print", "host-tuple"], { encoding: "utf8" }).trim();

execFileSync(
  "uv",
  ["run", "--locked", "python", "-m", "PyInstaller", "--noconfirm", "--clean", "meyzra-engine.spec"],
  { cwd: engineFolder, stdio: "inherit", env: { ...process.env, MEYZRA_ENGINE_LAYOUT: "onefile" } },
);
mkdirSync(binariesFolder, { recursive: true });
copyFileSync(
  `${engineFolder}dist/meyzra-engine${suffix}`,
  `${binariesFolder}meyzra-engine-${target}${suffix}`,
);
