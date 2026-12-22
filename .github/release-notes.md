Pick the file for your system under **Assets** below. You don't need Python or Node.

| System | File to download | Testing |
| --- | --- | --- |
| Windows 10 or 11 | ends in `_x64-setup.exe` | Tested on a clean copy of Windows 11 before each release |
| macOS, Apple silicon | ends in `_aarch64.dmg` | **Community-tested** |
| macOS, Intel | ends in `_x64.dmg` | **Community-tested** |
| Ubuntu or Debian | ends in `_amd64.deb` | **Community-tested** |
| Fedora | ends in `.x86_64.rpm` | **Community-tested** |

**Community-tested** means that an automated check starts the app and its engine, but the project doesn't try these versions by hand. We rely on people who use them to [report problems](https://github.com/Xmen3em/meyzra/issues).

## Your system will warn you about this app

The installers aren't signed. A signature would tell your system who made the app, and without one it can't check that for you. Only continue if you downloaded the file from this page.

### Windows

- **"Windows protected your PC".** This is SmartScreen. Select **More info**, then **Run anyway**.
- **Smart App Control can block Meyzra completely.** Some Windows 11 PCs have this feature on. It has no "Run anyway" option, and it can block the installer, the app or the app's engine. To see whether yours is on, open **Windows Security**, then **App & browser control**, then **Smart App Control**. We don't recommend turning it off for Meyzra, because it protects your whole PC. If it blocks Meyzra, this version won't run on that PC.

### macOS

macOS says that it can't verify the app. Try to open Meyzra once, then go to **System Settings**, then **Privacy & Security**, scroll down to **Security** and select **Open Anyway**.

### Linux

Your software installer may say that the package is from an unknown source or isn't signed.

## Check your download

`SHA256SUMS.txt` lists a checksum for each file. If yours matches, the file arrived complete and is the one published here.

On Windows, run this in PowerShell in the folder with your download, and compare the result with the line for your file:

```powershell
Get-FileHash *-setup.exe
```

On macOS or Linux, download `SHA256SUMS.txt` to the same folder and run one of these. Your file should be followed by `OK`:

```shell
shasum -a 256 --check --ignore-missing SHA256SUMS.txt   # macOS
sha256sum --check --ignore-missing SHA256SUMS.txt       # Linux
```
