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

The app has two parts: `apps/desktop` (the Tauri shell and React interface) and `services/engine` (the Python engine). [CONTRIBUTING.md](CONTRIBUTING.md) explains how to set up your computer, run the app, test a change and build the installers.

Please report security problems [privately](SECURITY.md). Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).

## License

[Apache License 2.0](LICENSE)
