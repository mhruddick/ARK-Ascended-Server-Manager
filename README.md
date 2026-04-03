# ARK ASA Server Manager (Windows)

[![Wiki](https://img.shields.io/badge/Wiki-Server%20Configuration-0078D6?logo=gitbook&logoColor=white)](https://ark.wiki.gg/wiki/Server_configuration)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/github/license/Ch4r0ne/ARK-Ascended-Server-Manager)
![Issues](https://img.shields.io/github/issues/Ch4r0ne/ARK-Ascended-Server-Manager)
[![Downloads](https://img.shields.io/github/downloads/Ch4r0ne/ARK-Ascended-Server-Manager/total)](https://github.com/Ch4r0ne/ARK-Ascended-Server-Manager/releases/latest)
[![Donate with PayPal](https://img.shields.io/badge/Donate-PayPal-blue.svg?logo=paypal)](https://www.paypal.com/donate/?business=leinich%40me.com&currency_code=EUR)

**ARK ASA Server Manager for Windows** manages **ARK: Survival Ascended (ASA) dedicated servers** with **safe start/stop**, **reliable RCON**, and a clean **staging-based INI workflow**.

> **Disclaimer:** Not affiliated with Studio Wildcard / Snail Games.

---

## Quickstart (recommended)

1. Download the latest EXE: [Releases (latest)](https://github.com/Ch4r0ne/ARK-Ascended-Server-Manager/releases/latest)
2. Start `AsaServerManager.exe`
3. Run **First Install** once (**Administrator recommended**)
4. Configure **Paths**, **Server Settings**, **Operations**
5. Click **Start Server**
6. Use **Stop Server (Safe)** for controlled shutdown (optional backup + baseline restore)

> The tool is designed to do the safe thing by default: deterministic start lines, safe stop sequencing, and config handling that prevents half-applied changes.

---

## Preview

![Server Tab](docs/img/ASA_Server_Manager_Preview_6.png)

---

## Core concept: Staging + Baseline

This manager separates *edit time* and *runtime*.

### Staging

- Your edits live here.
- Staged changes are applied to the server folder on **Start**.

### Baseline

- Created once from the server's original INIs.
- Restored into the server folder on **Stop (Safe)**.

> Result: no half-edited live INIs, fewer drift issues, and safe rollback without losing your intended changes.

---

## What you get

### First install automation (Admin recommended)

Installs prerequisites:

- Visual C++ 2015-2022 Redistributable (x64)
- DirectX Legacy Runtime (web installer)

Installs **SteamCMD** automatically.

Downloads and updates the ASA dedicated server via SteamCMD.

### Safe operations

- **Deterministic start-line generation**: map, ports, session, mods, BattleEye, RCON, cluster, and advanced flags are generated consistently.
- **Safe stop sequence**: `SaveWorld` -> `DoExit`

### Reliable RCON

- Uses Python **`rcon` (Source RCON)**
- Saved commands plus fast execution
- Output written into the **Console** tab

### INI Editor (staging workflow)

- Booleans via `True/False` selector
- Numeric values via slider plus tick marks
- Staged writes are debounced to avoid noisy updates

![INI Editor](docs/img/ASA_Server_Manager_Preview_5.png)

### Advanced start arguments (grouped)

- Cluster configuration
- Dino modes (mutually exclusive)
- Logs
- Mechanics and performance flags

### Backups + retention

- Optional backup on stop
- Zip retention policy
- Optional include-configs mode

### Auto update & restart

- Time-based update or validate plus safe restart
- Skips triggers while the app is busy
- Adds the `Auto Start` option to the last profile on startup

### CLI flags

- `--no-admin-prompt` (alias: `-no-admin`): skips the administrator recommendation dialog and starts directly in limited mode.
- `--install-certs`: downloads `AmazonRootCA1` and `r2m02`, imports them into `LocalMachine` when elevated or `CurrentUser` otherwise, logs to the terminal, and exits without starting the GUI.

### Storage layout

Manager state/configuration is stored under `Data\` in the same folder as the EXE.

- `Data\`

  - `global.json`
  - `logs\app.log`
  - `locks\...`
  - `backups\...`
  - `servers\<server-id>\server.json`
  - `servers\<server-id>\baseline\...`
  - `servers\<server-id>\staging\...`
  - `servers\<server-id>\locks\...`
  - `servers\<server-id>\discord_state.json`

SteamCMD and the ARK server installation folders are also in the same folder as the EXE. Both are user-configurable.

- `SteamCMD\`
- `Server\`

### Windows autostart

Startup folder runs **at user logon**. For a reliable autostart, prefer **Task Scheduler**.

Shortcut (Startup folder):

```text
"C:\Path\AsaServerManager.exe" --no-admin-prompt
```

Task Scheduler (recommended, GUI visible):

- Trigger: **At log on**
- General: **Run only when user is logged on**
- Action:
  - Program/script:

    ```text
    C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe
    ```

  - Add arguments (replace the paths):

    ```text
    -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "Start-Process -FilePath '<EXE_FULL_PATH>' -ArgumentList '--no-admin-prompt'"
    ```

---

## Local build (PyInstaller)

This repo uses a checked-in PyInstaller spec as the build source of truth.

### Project layout

- `tools\pyinstaller\asa-server-manager.spec`: checked-in PyInstaller configuration
- `assets\`: source assets bundled into the EXE
- `build\`: temporary PyInstaller work files (generated, ignore in git)
- `dist\`: generated build outputs (generated, ignore in git)
- `scripts\build.ps1`: local wrapper for repeatable builds

Build configuration is located in `tools\pyinstaller\` so the root stays focused on primary source and project files.

### Build

Install dependencies:

```powershell
python -m pip install -r .\requirements.txt
python -m pip install pyinstaller
```

Build the EXE from the checked-in spec:

```powershell
.\scripts\build.ps1
```

The built executable is written to `dist\AsaServerManager.exe`.

Manual equivalent:

```powershell
python -m PyInstaller --noconfirm --clean --distpath .\dist --workpath .\build .\tools\pyinstaller\asa-server-manager.spec
```

`build\` and `dist\` are disposable and can be deleted at any time.

---

## Trust & integrity (recommended)

Unsigned Windows executables, especially Python GUI apps with networking features, can trigger SmartScreen or Defender heuristics.

### Verify SHA256 locally (PowerShell)

```powershell
Get-FileHash -Algorithm SHA256 ".\dist\AsaServerManager.exe"
```

> Best practice: compare the SHA256 from the release notes or assets with your local hash before running the binary.

---

## Usage notes

### Multi-instance hosting

- Use **unique ports per instance** (game, query, and RCON).
- Use `AltSaveDirectoryName` per instance to keep saves separated.
- For clusters, keep **cluster IDs consistent** across instances that should transfer.

> Rule of thumb: treat each instance as a separate service unit with its own ports, save path, and config, even if instances share the same host.

---

## Networking

### Typical defaults (depends on your config)

- **Game Port (UDP):** `7777`
- **RCON Port (TCP):** `27020` *(only if RCON is enabled)*

### Router / NAT (port forwarding)

Forward these ports to the server host:

- `7777/UDP`
- `27020/TCP` *(only if RCON is enabled)*

### Windows Firewall (PowerShell)

Allow inbound ports:

```powershell
New-NetFirewallRule -DisplayName "ARK ASA Game Port (UDP 7777)"   -Direction Inbound -Action Allow -Protocol UDP -LocalPort 7777

# Only if RCON is enabled:
New-NetFirewallRule -DisplayName "ARK ASA RCON Port (TCP 27020)"  -Direction Inbound -Action Allow -Protocol TCP -LocalPort 27020
```

### Validate listening ports

```powershell
netstat -aon | findstr :7777

# Only if RCON is enabled:
netstat -aon | findstr :27020
```

---

## Security

### RCON

Do **not** expose RCON to the public internet.

### Credentials

- Keep your admin and join passwords private.
- Avoid committing `global.json` or secrets to public repos.

---

## Troubleshooting

### First Install fails

Run the EXE **as Administrator**. Installers and server file writes may fail without elevation.

> Hardened Windows builds often enforce stricter installer restrictions.

---

## Dependencies (Official Download Sources)

| Category | Component | Purpose | Source |
| --- | --- | --- | --- |
| Runtime | SteamCMD | Install or update the ASA dedicated server | [steamcmd.zip](https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip) |
| Runtime | VC++ 2015-2022 (x64) | Microsoft runtime libraries | [vc_redist.x64.exe](https://aka.ms/vs/17/release/vc_redist.x64.exe) |
| Runtime | DirectX Web Setup | Legacy DirectX components | [dxwebsetup.exe](https://download.microsoft.com/download/1/7/1/1718CCC4-6315-4D8E-9543-8E28A4E18C4C/dxwebsetup.exe) |
| Trust | AmazonRootCA1 | TLS trust chain for optional certificate installation | [AmazonRootCA1.cer](https://www.amazontrust.com/repository/AmazonRootCA1.cer) |
| Trust | Amazon R2M02 | TLS trust chain for optional certificate installation | [r2m02.cer](https://crt.r2m02.amazontrust.com/r2m02.cer) |

> **Note:** The manager may download these components from the official vendor endpoints above when you choose the related action.

<!-- markdownlint-disable MD033 -->
<details>
<summary><b>Star History</b></summary>
<br>

[![Star History Chart](https://api.star-history.com/svg?repos=Ch4r0ne/ARK-Ascended-Server-Manager&type=date&legend=bottom-right)](https://www.star-history.com/#Ch4r0ne/ARK-Ascended-Server-Manager&type=date&legend=bottom-right)

</details>
<!-- markdownlint-enable MD033 -->