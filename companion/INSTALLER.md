# Windows installer

The Windows installer is built by the **Build MTA Bus RPC Installer** GitHub Actions workflow.

## Build it

1. Open the repository's **Actions** tab.
2. Select **Build MTA Bus RPC Installer**.
3. Choose **Run workflow** and run it from the branch you want to test.
4. When the run completes, open its summary and download the **MTA-Bus-RPC-Windows-Installer** artifact.
5. Run MtaBusRpc-Setup.exe.

The installer is per-user and does not require administrator access. It installs the companion under the current Windows user's Local AppData Programs folder, adds a Start Menu shortcut, and offers an optional desktop shortcut.

## First launch

The companion creates its initial configuration automatically under:

%APPDATA%\MtaBusRpc\config.json

On first launch, the companion displays a temporary pairing code. In Discord, run `/rpc-pair` with that code. Then use `/rpc-bus` to select a route or `/rpc-bus-number` to track a fleet number. `/rpc-bus-end` clears Rich Presence, and `/rpc-random-bus` controls automatic bus changes at the terminal. The Discord desktop app must be open and signed in. Python does not need to be installed on the target PC.\n\nPairings, queued commands, and RPC settings are held only in the running Render process and companion session. They are not written to a database or restored after a restart. If the companion or Render restarts, pair again and choose a new tracking session. The local config file only stores the application ID and API URL.

## Tagged releases

Pushing a tag matching rpc-v* builds the installer and attaches it to a GitHub Release. The installer is not published as a release by ordinary pushes to main.
