# Contributing to Meyzra

Thanks for helping. This page takes you from a fresh clone to a pull request.

## Before you start

- For anything larger than a small fix, comment on the [issue](https://github.com/Xmen3em/meyzra/issues) first, or open one, so that two people don't do the same work.
- **Never commit a real person's CV, job application or other personal data.** Every sample must be made up, and must say where it came from.
- The shipped app can't include GPL or AGPL libraries. Check the license before you add a dependency.
- By contributing, you agree that your work is released under the [Apache License 2.0](LICENSE).
- Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md). Report security problems [privately](SECURITY.md), not in an issue.

## Set up your computer

The app has two parts: `apps/desktop` is the Tauri shell and React interface, and `services/engine` is the Python engine.

You need [Git](https://git-scm.com/), [Node 24](https://nodejs.org/), [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Rust](https://rustup.rs/). uv downloads the right Python for you. You also need your system's build tools:

- **Windows:** the [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with "Desktop development with C++".
- **macOS:** run `xcode-select --install`.
- **Ubuntu 22.04 or later, or Debian 12 or later:**

  ```shell
  sudo apt-get update
  sudo apt-get install build-essential pkg-config libwebkit2gtk-4.1-dev librsvg2-dev
  ```

  For other distributions, see [Tauri's list](https://v2.tauri.app/start/prerequisites/#linux).

> [!IMPORTANT]
> **Windows' Smart App Control blocks this setup**, because freshly built programs are unsigned. It stops `uv run`, parts of the Rust build and the packaged engine. If it is on, work inside [Windows Sandbox](https://learn.microsoft.com/windows/security/application-security/application-isolation/windows-sandbox/) or on another computer.

## Run the app

```shell
git clone https://github.com/Xmen3em/meyzra.git
cd meyzra/apps/desktop
npm ci
npm run build:engine
npm run tauri dev
```

The first start takes several minutes, because Rust compiles everything once. The window should say "Engine connected".

The app runs a packaged copy of the engine. After you change the engine, run `npm run build:engine` again and restart the app.

## Check your change

Every pull request runs these checks. The engine and shell checks run on Windows, macOS and Linux. Run the ones for the part you changed.

The engine, from `services/engine`:

```shell
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest
```

The first run of the tests downloads the real embedding model, 31 MB, to `services/engine/.embedding-model`.

The interface, from `apps/desktop`:

```shell
npm ci
npm run typecheck
npm test
```

The shell only compiles once the interface and the packaged engine are in place. From `apps/desktop`:

```shell
npm run build
npm run build:engine
cd src-tauri
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
```

To build the installers for your system, run `npm run tauri build` in `apps/desktop` after `npm run build:engine`. They are written to `apps/desktop/src-tauri/target/release/bundle`.

To run the engine tests against a packaged engine, set `MEYZRA_ENGINE_COMMAND` to its path.

Tests check what a user or the interface can observe, through the engine's HTTP API or the screens, not prompts or internal functions. New behavior needs a test.

## Open a pull request

Work on a branch, keep each pull request to one change, and say how you tested it. Every pull request also builds the installers, which you can download from the "Artifacts" section of its Checks run.

If you make a decision that would be hard to reverse, record it in `docs/adr`.

## Make a release (maintainers)

1. In a pull request, set the new version in `apps/desktop/package.json` (`npm version <version> --no-git-tag-version` also updates its lockfile), `apps/desktop/src-tauri/Cargo.toml` (then run `cargo check` to update `Cargo.lock`) and `services/engine/src/meyzra_engine/__init__.py`. Merge it.
2. Tag the merged commit and push the tag:

   ```shell
   git tag v<version>
   git push origin v<version>
   ```

3. The Release workflow stops if the tag and the three versions differ. Otherwise it creates a **draft** release with every installer and `SHA256SUMS.txt`.
4. Download the Windows installer from the draft and check it in a clean Windows Sandbox: it installs, the window says "Engine connected", no `meyzra-engine` process is left 3 seconds after you close or force-close the app, and it uninstalls.
5. Read through the draft's notes, then publish it. If something is wrong, delete the draft and release the fix as a new version.
