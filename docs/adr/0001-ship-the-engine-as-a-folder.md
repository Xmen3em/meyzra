# Ship the engine as a folder, not a single file

Status: accepted, 2026-12-22

The Python engine is packaged with PyInstaller and ships inside the Tauri installer. The plan was to try a single-file engine first, and to use a folder if Windows Defender flagged the single file or a cold start took more than 5 seconds. **We ship the folder**, as app resources in `engine/`, mainly for a reason the plan didn't foresee.

## Why

A single-file engine unpacks itself to a temporary folder at every launch, before any of our code runs. During that time nothing is watching the app. If the app is killed while the engine is starting, the engine can outlive it by more than the 3 seconds the spec allows. The folder build has no unpacking step, starts faster, and runs as one process instead of two.

## Measurements

Engine 0.1.0, Python 3.12.13, PyInstaller 6.22.3, in Windows Sandbox on an i7-1185G7 laptop with 32 GB of memory.

| | Single file | Folder |
| --- | --- | --- |
| Engine size | 14.5 MB | 31.5 MB |
| Installer size | 16.8 MB | 14.6 MB |
| Size once installed | 25 MB, plus the unpacked copy while running | 42 MB |
| Cold start, first run of a fresh copy | 2.5 to 3.9 s | 1.9 to 3.0 s |
| Cold start, second run | 2.1 to 2.9 s | 1.0 to 1.7 s |
| Slowest start seen, with the laptop busy | 5.3 s | 3.9 s |
| App killed during engine start: slowest exit | 4.7 s | 2.6 s |
| Same, in the installed app | up to 3.4 s | up to 0.3 s |
| Defender on-demand scan | no threats | no threats |

- Cold start runs from launching the process to the first authorized reply from `/health`. The two cold-start rows come from 8 runs of each build, taken alternately while other work used about 30% of the laptop's processor.
- The single-file figure for the installed app is from before the engine began watching the app ahead of its slow imports. That fix helped both builds, but the 4.7 s result came after it.
- The Defender scan covered both engines and the final installer, with signatures 1.467.123.0 and 1.467.125.0. The single file scanned was the build from before that same fix.

## Not measured

Defender's real-time protection was off in Windows Sandbox, and Smart App Control stopped both engines from running outside it. Starts on a normal PC may be slower. The single file would probably be affected more, because it writes its files again at every launch.

## Consequences

- The shell starts the engine from its resource folder, and stops a single process when it restarts the engine.
- The engine must begin watching the app before it imports anything slow. A test covers this.
- Every engine file has to be signed once we sign releases, not just one.
- **Smart App Control can block unsigned builds completely.** It blocked both engines and parts of the build on the development PC, and it has no "Run anyway" option. Signing would address this. v0.1 is planned as unsigned, so the download page needs to say so.
- PyInstaller is GPL-2.0 with an exception that allows packaged apps to use any license. No other GPL or AGPL component ships in the app.
