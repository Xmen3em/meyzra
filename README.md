# Meyzra

A free, open-source desktop app that shows job seekers what their own CV proves for a specific job.

> **Status: early development.** There is nothing to download yet. This page describes what v0.1 is meant to do.

## What it will do

You add your CV and paste a job description. Small AI models running on your own device pick out the job's requirements and look for evidence in your CV.

- Each requirement is marked covered, partial, gap or unknown.
- Every piece of evidence quotes your CV exactly, and you can click it to see the line.
- You accept, edit or dismiss each item.
- There is no overall score and no hiring prediction.

## Privacy

- Models run on your device by default, through Ollama or another local server.
- You can add your own API key for a cloud provider. The app will show which steps send data off your device.
- API keys will be kept in your system's keychain.
- There will be no telemetry.

## Platforms

Windows comes first. macOS and Linux builds are planned as community-tested.

## Development

The app has two parts: `apps/desktop` (the Tauri shell and React interface) and `services/engine` (the Python engine). You need Node 24, Rust with the MSVC build tools, and [uv](https://docs.astral.sh/uv/).

Test the engine:

```shell
cd services/engine
uv run pytest
```

To run the same tests against a packaged engine, set `MEYZRA_ENGINE_COMMAND` to its path.

Test the interface and build the Windows installer:

```shell
cd apps/desktop
npm ci
npm test
npm run build:engine
npx tauri build
```

The installer is written to `apps/desktop/src-tauri/target/release/bundle/nsis`. `npx tauri dev` also uses the packaged engine, so run `npm run build:engine` again after changing engine code.

Windows' Smart App Control blocks parts of this build, because freshly built programs are unsigned. If it is on, build inside [Windows Sandbox](https://learn.microsoft.com/windows/security/application-security/application-isolation/windows-sandbox/) or on another machine.

## License

[Apache License 2.0](LICENSE)
