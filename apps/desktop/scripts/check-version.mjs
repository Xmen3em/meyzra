// Fails unless a release tag matches the version in all three places that state one.
import { readFileSync } from "node:fs";

const places = {
  "apps/desktop/package.json": /^ {2}"version": "(.+)"/m,
  "apps/desktop/src-tauri/Cargo.toml": /^version = "(.+)"/m,
  "services/engine/src/meyzra_engine/__init__.py": /^__version__ = "(.+)"/m,
};

const tag = process.argv[2];
const mismatches = Object.entries(places)
  .map(([file, pattern]) => {
    const text = readFileSync(new URL(`../../../${file}`, import.meta.url), "utf8");
    return { file, version: text.match(pattern)?.[1] };
  })
  .filter(({ version }) => `v${version}` !== tag);

for (const { file, version } of mismatches) {
  console.error(`${file} says ${version}, but the tag is ${tag}.`);
}
process.exit(mismatches.length > 0 ? 1 : 0);
