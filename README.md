# gjaekz1

Windows utility to find the server IP/port that a game process is connected to.

## What it does
- Reads active connections from `netstat -ano`.
- Maps those connections to process names with `tasklist`.
- Shows remote endpoints (server IP:port) for the game process you specify.
- Optional: attempts a TCP connection test to each discovered endpoint.

## Run from Python
```bash
python game_server_ip_tool.py <game_process.exe>
```

Example:
```bash
python game_server_ip_tool.py cs2.exe --watch 2 --connect
```

## Build an `.exe`
Install PyInstaller:
```bash
pip install pyinstaller
```

Build:
```bash
pyinstaller --onefile game_server_ip_tool.py
```

The executable will be created at:
- `dist/game_server_ip_tool.exe`

## Where to download the EXE
Right now there is no hosted release download link in this repo.

To get the `.exe`, either:
1. Build it yourself using the steps above, or
2. Ask the repo owner to publish a GitHub Release and attach `game_server_ip_tool.exe`.

## How to test the EXE on your PC
1. Open **Command Prompt** as Administrator.
2. Go to the EXE folder:
   ```bat
   cd path\to\repo\dist
   ```
3. Start your game and join a server.
4. Run:
   ```bat
   game_server_ip_tool.exe yourgame.exe --watch 2
   ```
   Example:
   ```bat
   game_server_ip_tool.exe cs2.exe --watch 2 --connect
   ```
5. Check the printed remote IP:port endpoints.

## Notes
- Designed for **Windows** (uses `tasklist` and Windows netstat output format).
- Run from a terminal with enough permissions to inspect process network state.
