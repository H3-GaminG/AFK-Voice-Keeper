#!/usr/bin/env python3
"""Discord AFK Voice Keeper (CLI only).

Created by H3GAMING
  Discord : https://discord.com/users/1107939269957406821
  GitHub  : https://github.com/H3-GaminG

- No .env / JSON / YAML / token files / databases. Nothing is written to disk.
- Credentials are requested on every start and live only in memory.
- Only dependency: aiohttp   (pip install aiohttp)   Python 3.11+
"""

import asyncio
import json
import os
import random
import shutil
import sys
import threading
import time
from getpass import getpass

import aiohttp

VERSION = "1.0.0"
AUTHOR = "H3GAMING"
DISCORD_URL = "https://discord.com/users/1107939269957406821"
GITHUB_URL = "https://github.com/H3-GaminG"

GATEWAY_URL = "wss://gateway.discord.gg/?v=9&encoding=json"
FATAL_CLOSE_CODES = {
    4004: "Authentication failed (the token was rejected by Discord).",
    4013: "Invalid gateway intents.",
    4014: "Disallowed gateway intents.",
}

# ------------------------------------------------------------------- terminal UI
os.system("")  # enables ANSI colors in Windows cmd / PowerShell
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RESET = "\033[0m"
BOLD = "\033[1m"
PURPLE = "\033[38;5;129m"
MAGENTA = "\033[38;5;164m"
GREEN = "\033[38;5;40m"
CYAN = "\033[38;5;80m"
MAUVE = "\033[38;5;96m"
BLUE = "\033[38;5;39m"
YELLOW = "\033[38;5;220m"
RED = "\033[38;5;196m"
GRAY = "\033[38;5;245m"

ART = r"""
   _   ___ _  __ __   _____ ___ ___ ___
  /_\ | __| |/ / \ \ / / _ \_ _/ __| __|
 / _ \| _|| ' <   \ V / (_) | | (__| _|
/_/ \_\_| |_|\_\   \_/ \___/___\___|___|
 _  _____ ___ ___ ___ ___
| |/ / __| __| _ \ __| _ \
| ' <| _|| _||  _/ _||   /
|_|\_\___|___|_| |___|_|_\
""".strip("\n").splitlines()


def term_width():
    cols = shutil.get_terminal_size((100, 30)).columns
    return max(60, min(cols - 2, 100))


def panel(lines, color, align="center"):
    inner = term_width() - 2
    print(f"{color}╭{'─' * inner}╮")
    for line in lines:
        text = line.center(inner) if align == "center" else ("  " + line).ljust(inner)
        print(f"│{text}│")
    print(f"╰{'─' * inner}╯{RESET}", flush=True)


def clear_screen():
    # ANSI: clear scrollback (3J), clear screen (2J), cursor home (H)
    sys.stdout.write("\033[3J\033[2J\033[H")
    sys.stdout.flush()
    if os.name == "nt":
        os.system("cls")


def banner():
    def block(rows):
        w = max(len(r) for r in rows)
        return [r.ljust(w) for r in rows]

    art = block(ART[:4]) + [""] + block(ART[4:])
    panel(["", *art, "", "DISCORD AFK VOICE KEEPER", ""], PURPLE)
    print(f"{GRAY}{'-' * term_width()}{RESET}")
    panel([f"-Made by {AUTHOR}"], GREEN)
    panel([f"-Current Version:- {VERSION}"], CYAN)
    panel([f"-Discord:- {DISCORD_URL}"], MAUVE)
    panel([f"-GitHub:- {GITHUB_URL}"], MAGENTA)
    panel(["-Credentials stay in memory only. Nothing is saved to disk."], BLUE)
    print(f"{BOLD}Star the repo on GitHub if you want us to keep maintaining this project :>{RESET}\n")


LEVELS = {
    "ok": ("+", MAGENTA),
    "info": ("~", GRAY),
    "warn": ("!", YELLOW),
    "err": ("x", RED),
}


def log(msg, lvl="info"):
    tag, color = LEVELS[lvl]
    plain = f"[{time.strftime('%H:%M:%S')}] -keeper[{tag}] {msg}"
    print(f"{color}{plain.center(term_width())}{RESET}", flush=True)


async def internet_ok():
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection("discord.com", 443), 5)
        writer.close()
        return True
    except (OSError, asyncio.TimeoutError):
        return False


# --------------------------------------------------------------------- the app
class Keeper:
    def __init__(self, token, guild_id, channel_id):
        self._token = token            # memory only, never printed or logged
        self.guild_id = guild_id
        self.channel_id = channel_id

        self.stop_event = asyncio.Event()
        self.stopping = False
        self.manual_reconnect = False
        self.internet = True
        self.reconnects = 0
        self.started = time.monotonic()
        self.state = "Starting"
        self.fatal = None

        self.ws = None
        self._reset_session()

    def _reset_session(self):
        self.seq = None
        self.acked = True
        self.me = None
        self.others = set()
        self.deaf = False
        self.in_channel = False
        self.guild_seen = False
        self.ready_ok = False
        self._rejoin_pending = False

    # ------------------------------------------------------------------ gateway
    async def send(self, op, data):
        await self.ws.send_str(json.dumps({"op": op, "d": data}))

    async def join(self):
        await self.send(4, {
            "guild_id": self.guild_id,
            "channel_id": self.channel_id,
            "self_mute": True,
            "self_deaf": self.deaf,
        })

    async def heartbeat(self, interval):
        await asyncio.sleep(interval * random.random())
        while True:
            if not self.acked:            # zombie connection
                await self.ws.close(code=4000)
                return
            self.acked = False
            await self.send(1, self.seq)
            await asyncio.sleep(interval)

    async def guild_guard(self):
        await asyncio.sleep(10)
        if not self.guild_seen and not self.fatal:
            log("No guild data received; trying a direct join...", "warn")
            self.guild_seen = True
            await self.join()
        await asyncio.sleep(15)
        if not self.in_channel and not self.fatal:
            self.fatal = ("Could not join the voice channel. Check that the Guild ID and "
                          "Voice Channel ID are correct, you're a member, and you can "
                          "connect to that channel.")
            await self.ws.close()

    async def rejoin_later(self):
        if self._rejoin_pending:
            return
        self._rejoin_pending = True
        try:
            await asyncio.sleep(3)
            if self.ws is not None and not self.ws.closed and not self.in_channel and not self.stopping:
                log("Not in the voice channel; rejoining...", "warn")
                await self.join()
        except Exception:
            pass
        finally:
            self._rejoin_pending = False

    async def sync_deaf(self):
        want = bool(self.others)
        if want != self.deaf:
            self.deaf = want
            if want:
                log("Another member joined: deafened.", "ok")
            else:
                log("Channel is empty again: undeafened.", "ok")
            await self.join()

    async def handle_guild(self, d):
        if self.guild_seen:
            return
        self.guild_seen = True
        log("Guild found.", "ok")
        channels = d.get("channels") or []
        if channels and not any(c.get("id") == self.channel_id for c in channels):
            self.fatal = "Voice Channel ID not found in that guild."
            await self.ws.close()
            return
        self.others = {
            v["user_id"] for v in d.get("voice_states", [])
            if v.get("channel_id") == self.channel_id and v["user_id"] != self.me
        }
        self.deaf = bool(self.others)
        log("Joining voice channel (self-muted, "
            + ("deafened" if self.deaf else "undeafened") + ")...", "info")
        await self.join()

    async def dispatch(self, event, d):
        if event == "READY":
            self.me = d["user"]["id"]
            self.ready_ok = True
            guilds = d.get("guilds") or []
            log(f"Logged in. Account is in {len(guilds)} guild(s).", "ok")
            self._guard = asyncio.create_task(self.guild_guard())
            for g in guilds:
                if g.get("id") == self.guild_id:
                    await self.handle_guild(g)

        elif event == "GUILD_CREATE":
            if d.get("id") == self.guild_id:
                await self.handle_guild(d)

        elif event == "VOICE_STATE_UPDATE":
            if d.get("guild_id") != self.guild_id:
                return
            uid, cid = d.get("user_id"), d.get("channel_id")
            if uid == self.me:
                was = self.in_channel
                self.in_channel = (cid == self.channel_id)
                if self.in_channel and not was:
                    self.state = "Connected"
                    log("Connected to voice channel.", "ok")
                elif not self.in_channel and self.guild_seen and not self.stopping:
                    self.state = "Not in channel"
                    asyncio.create_task(self.rejoin_later())
            else:
                if cid == self.channel_id:
                    self.others.add(uid)
                else:
                    self.others.discard(uid)
                await self.sync_deaf()

    async def session_once(self):
        self._reset_session()
        hb = None
        self._guard = None
        async with aiohttp.ClientSession() as http:
            async with http.ws_connect(GATEWAY_URL, max_msg_size=0, heartbeat=None) as ws:
                self.ws = ws
                try:
                    async for msg in ws:
                        if msg.type != aiohttp.WSMsgType.TEXT:
                            continue
                        p = json.loads(msg.data)
                        if p.get("s") is not None:
                            self.seq = p["s"]
                        op = p["op"]
                        if op == 0:
                            await self.dispatch(p["t"], p["d"])
                        elif op == 10:
                            hb = asyncio.create_task(self.heartbeat(p["d"]["heartbeat_interval"] / 1000))
                            await self.send(2, {
                                "token": self._token,
                                "properties": {"os": "Windows", "browser": "Chrome", "device": ""},
                            })
                        elif op == 11:
                            self.acked = True
                        elif op == 1:
                            await self.send(1, self.seq)
                        elif op in (7, 9):
                            await ws.close()
                finally:
                    for t in (hb, self._guard):
                        if t:
                            t.cancel()
                    self.ws = None
                    self.in_channel = False
                code = ws.close_code
        log(f"Gateway closed (code {code}).", "warn")
        if code in FATAL_CLOSE_CODES and not self.fatal:
            self.fatal = FATAL_CLOSE_CODES[code]

    async def run(self):
        backoff = 1
        while not self.stop_event.is_set():
            if not self.internet:
                self.state = "Waiting for internet"
                await asyncio.sleep(3)
                continue
            self.state = "Connecting"
            try:
                await self.session_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:            # class name only: never leak details
                log(f"Connection error: {type(e).__name__}", "err")
            if self.fatal:
                log(f"Fatal: {self.fatal}", "err")
                self.stop_event.set()
                return
            if self.stopping:
                return
            self.state = "Reconnecting"
            if self.ready_ok or self.manual_reconnect:
                backoff = 1
            self.manual_reconnect = False
            self.reconnects += 1
            log(f"Disconnected. Reconnecting in {backoff}s...", "warn")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)

    # --------------------------------------------------------------- monitoring
    async def monitor(self):
        while True:
            ok = await internet_ok()
            if ok != self.internet:
                self.internet = ok
                if ok:
                    log("Internet connection restored.", "ok")
                else:
                    log("Internet connection lost.", "err")
            await asyncio.sleep(10 if ok else 3)

    # ----------------------------------------------------------------- commands
    def status(self):
        up = int(time.monotonic() - self.started)
        h, rem = divmod(up, 3600)
        m, s = divmod(rem, 60)
        panel([
            f"State         : {self.state}",
            f"Internet      : {'online' if self.internet else 'offline'}",
            f"In channel    : {'yes' if self.in_channel else 'no'}",
            "Self-mute     : on",
            f"Self-deafen   : {'on' if self.deaf else 'off'}",
            f"Other members : {len(self.others)}",
            f"Reconnects    : {self.reconnects}",
            f"Uptime        : {h:02d}:{m:02d}:{s:02d}",
        ], CYAN, align="left")

    async def commands(self, queue):
        log("Commands: status | reconnect | help | quit", "info")
        while True:
            line = await queue.get()
            if line is None:
                return
            cmd = line.strip().lower()
            if cmd == "status":
                self.status()
            elif cmd == "reconnect":
                self.manual_reconnect = True
                if self.ws is not None and not self.ws.closed:
                    log("Manual reconnect requested.", "warn")
                    await self.ws.close()
                else:
                    log("Not connected right now; a reconnect is already in progress.", "warn")
            elif cmd in ("quit", "exit"):
                self.stop_event.set()
                return
            elif cmd == "help":
                panel(["status    - show connection info",
                       "reconnect - force a fresh connection",
                       "quit      - leave voice and exit (or press Ctrl+C)"], BLUE, align="left")
            elif cmd:
                log("Unknown command. Type 'help'.", "warn")

    # ----------------------------------------------------------------- shutdown
    async def shutdown(self, tasks):
        self.stopping = True
        log("Shutting down...", "warn")
        try:
            if self.ws is not None and not self.ws.closed:
                await asyncio.wait_for(self.send(4, {
                    "guild_id": self.guild_id, "channel_id": None,
                    "self_mute": False, "self_deaf": False,
                }), 3)
                await asyncio.wait_for(self.ws.close(), 3)
        except Exception:
            pass
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._token = None
        self.guild_id = None
        self.channel_id = None
        self.me = None
        self.others = set()
        log("Credentials cleared from memory. Goodbye.", "ok")


async def amain(keeper):
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()

    def reader():
        try:
            for line in sys.stdin:
                loop.call_soon_threadsafe(queue.put_nowait, line)
            loop.call_soon_threadsafe(queue.put_nowait, None)
        except RuntimeError:
            pass

    threading.Thread(target=reader, daemon=True).start()

    tasks = [
        asyncio.create_task(keeper.run()),
        asyncio.create_task(keeper.monitor()),
        asyncio.create_task(keeper.commands(queue)),
    ]
    try:
        await keeper.stop_event.wait()
    finally:
        await keeper.shutdown(tasks)


def read_token():
    while True:
        t = getpass(f"{BOLD}Enter Discord user Token: {RESET}").strip().strip("\"'")
        if t and not any(c.isspace() for c in t):
            return t
        print(f"{RED}Token cannot be empty or contain spaces.{RESET}")


def read_id(prompt):
    while True:
        v = input(f"{BOLD}{prompt}{RESET}").strip()
        if v.isdigit() and 15 <= len(v) <= 21:
            return v
        print(f"{RED}Invalid ID: it must be a numeric Discord ID.{RESET}")


def main():
    banner()
    try:
        token = read_token()
        guild_id = read_id("Enter Guild ID: ")
        channel_id = read_id("Enter Voice Channel ID: ")
    except (KeyboardInterrupt, EOFError):
        print(f"\n{GRAY}Cancelled.{RESET}")
        return

    keeper = Keeper(token, guild_id, channel_id)
    del token, guild_id, channel_id

    # Wipe the input prompts (and scrollback) so the entered details disappear,
    # then open the main CLI view.
    clear_screen()
    banner()
    panel(["-Loaded keeper[*]. Credentials accepted and cleared from the screen."], PURPLE)
    try:
        asyncio.run(amain(keeper))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()