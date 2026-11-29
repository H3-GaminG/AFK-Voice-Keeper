# Discord AFK Voice Keeper

A lightweight, CLI-only tool that keeps a Discord account sitting in a voice channel. It asks for your credentials every time it starts, keeps them in memory only, and never writes anything to disk.

**Created by H3GAMING**

- Discord: https://discord.com/users/1107939269957406821
- GitHub: https://github.com/H3-GaminG

> Star the repo on GitHub if you want updates and continued maintenance.

---

## ⚠️ Disclaimer

This tool logs in with a **user account token**. Discord's Terms of Service prohibit automating user accounts ("self-botting"), so using it can lead to your account being **suspended or banned**. You use it entirely at your own risk. The author is not responsible for any account action taken by Discord.

Never share your token with anyone. Anyone who has it has full access to your account.

---

## Features

- Joins a chosen voice channel automatically
- Starts **self-muted** and **undeafened**
- **Auto-deafens** when another member joins the channel, and undeafens when it's empty again
- Internet connection monitoring
- Automatic reconnection after network drops (exponential backoff, max 30 s)
- Connection health monitoring (heartbeat checks) and automatic rejoin if you're moved or disconnected
- Manual `reconnect` command and live `status` command
- Graceful shutdown on `Ctrl+C` (leaves the voice channel first)
- Very low CPU and RAM usage: one WebSocket, no audio connection
- Colored CLI interface

## Privacy and security

- **No persistent configuration.** No `.env`, JSON, YAML, token files, databases, caches or backups.
- Token, Guild ID and Channel ID are requested **every time** the app starts.
- Token input is masked with `getpass`.
- The token is **never printed**, logged, or included in error messages.
- After you enter your details, the screen (including scrollback) is cleared.
- Credentials are kept in memory only while the app runs, and references are cleared on shutdown.

> Python cannot guarantee overwriting strings in RAM, so "cleared" means all references are dropped and the memory is freed by garbage collection.

## Requirements

- Python **3.11 or newer**
- `aiohttp` (the only dependency)

## Installation

```bash
git clone https://github.com/H3-GaminG/<your-repo-name>.git
cd <your-repo-name>
pip install aiohttp
```

Or just download `afk_voice_keeper.py` and run `pip install aiohttp`.

## Usage

```bash
python afk_voice_keeper.py
```

You will be asked for:

```
Enter Discord user Token:
Enter Guild ID:
Enter Voice Channel ID:
```

The token is hidden while you type or paste it. After the three values are accepted, the screen clears and the main CLI opens.

### Getting the IDs

1. In Discord, go to **User Settings → Advanced** and enable **Developer Mode**.
2. Right-click the **server icon** → **Copy Server ID** (Guild ID).
3. Right-click the **voice channel** → **Copy Channel ID**.

### Getting your token

[Guide to retrieving your Discord token from the browser (desktop + mobile).](https://gist.github.com/H3-GaminG/a39a7215b17ff1e5f377c0dbe21dd7d7)

## Commands

Type these into the running CLI and press Enter:

| Command     | Description                                        |
|-------------|----------------------------------------------------|
| `status`    | Show state, internet, channel, mute/deafen, uptime |
| `reconnect` | Force a fresh connection                           |
| `help`      | List available commands                            |
| `quit`      | Leave voice and exit (same as `Ctrl+C`)            |

## Log symbols

| Symbol | Meaning |
|--------|---------|
| `[+]`  | Success |
| `[~]`  | Info    |
| `[!]`  | Warning |
| `[x]`  | Error   |

## Troubleshooting

| Problem | What to check |
|---------|---------------|
| `Authentication failed` / close code `4004` | The token is wrong or expired. Paste it again with no quotes or spaces. |
| `Could not join the voice channel` | Verify both IDs, that your account is in the server, and that you have permission to connect to the channel. |
| `Voice Channel ID not found in that guild` | The channel ID doesn't belong to that server. |
| Stays on connecting / nothing happens | Check your internet, VPN or proxy. The app logs `Internet connection lost` when it can't reach Discord. |
| Box characters look broken | Use Windows Terminal, or run `chcp 65001` before starting in classic `cmd.exe`. |
| Colors don't show | Use a modern terminal (Windows Terminal, PowerShell 7, or any Linux/macOS terminal). |

## Known limitations

- Uses **self-mute**, not a moderator-applied *server mute*. A user cannot server-mute themselves.
- It only holds the voice **presence**. It does not send or receive audio.
- If your account is in voice on another device, this tool will move the account into the target channel.
- It relies on Discord's user-account gateway, which is undocumented and may change at any time.

## License

Add the license of your choice (for example MIT) to this repository.

---

Made with ♥ by **H3GAMING**