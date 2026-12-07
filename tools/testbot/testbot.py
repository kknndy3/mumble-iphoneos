#!/usr/bin/env python3
"""Mumble test bot for checking iOS clients against our server.

Joins the server, follows a target user between channels and:
  - logs joins, leaves, channel moves and mute/deafen changes (bot.log)
  - records every talk burst it hears to recordings/<user>-<time>.wav and
    logs its length and loudness
  - answers chat commands (audio is whispered to the asker only, and
    nothing ever plays on the machine running the bot):
      !tone   play a quiet 2s 1kHz beep (can the phone hear us?)
      !echo   play your last recorded burst back to you (how do you sound?)
      !stats  summary of what it has heard and seen

Run: uv run --python 3.11 --with pymumble testbot.py [--follow kyle]
"""
import argparse
import array
import html
import math
import os
import re
import threading
import time
import wave
from datetime import datetime
from pathlib import Path

import pymumble_py3 as pymumble
from pymumble_py3.callbacks import (
    PYMUMBLE_CLBK_CONNECTED,
    PYMUMBLE_CLBK_DISCONNECTED,
    PYMUMBLE_CLBK_SOUNDRECEIVED,
    PYMUMBLE_CLBK_TEXTMESSAGERECEIVED,
    PYMUMBLE_CLBK_USERCREATED,
    PYMUMBLE_CLBK_USERREMOVED,
    PYMUMBLE_CLBK_USERUPDATED,
)

HERE = Path(__file__).resolve().parent
RATE = 48000
BURST_GAP = 0.4  # seconds of silence that end a talk burst

log_file = open(HERE / "bot.log", "a", buffering=1)


def log(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S.%f}"[:-3] + f"  {msg}"
    print(line, flush=True)
    log_file.write(line + "\n")


def dbfs(pcm: bytes):
    a = array.array("h", pcm)
    if not a:
        return -120.0, -120.0
    peak = max(abs(x) for x in a) or 1
    rms = math.sqrt(sum(x * x for x in a) / len(a)) or 1
    return 20 * math.log10(rms / 32768), 20 * math.log10(peak / 32768)


def tone(seconds=2.0, hz=1000, level_db=-24):
    amp = 32767 * 10 ** (level_db / 20)
    n = int(RATE * seconds)
    return array.array("h", (int(amp * math.sin(2 * math.pi * hz * i / RATE)) for i in range(n))).tobytes()


class Bot:
    def __init__(self, args):
        self.args = args
        self.bursts = {}  # session -> {"name", "start", "last", "pcm", "seqs"}
        self.last_clip = {}  # name -> pcm bytes
        self.counts = {"bursts": 0, "joins": 0, "leaves": 0}
        self.lock = threading.Lock()
        self.greeted = False  # greet once per run, not on every reconnect
        self.m = pymumble.Mumble(args.host, args.name, port=args.port,
                                 password=os.environ["MUMBLE_PASSWORD"], reconnect=True)
        self.m.set_application_string("testbot")
        self.m.set_receive_sound(True)
        cb = self.m.callbacks
        cb.set_callback(PYMUMBLE_CLBK_CONNECTED, lambda: log("BOT connected"))
        cb.set_callback(PYMUMBLE_CLBK_DISCONNECTED, lambda: log("BOT disconnected"))
        cb.set_callback(PYMUMBLE_CLBK_USERCREATED, self.on_join)
        cb.set_callback(PYMUMBLE_CLBK_USERREMOVED, self.on_leave)
        cb.set_callback(PYMUMBLE_CLBK_USERUPDATED, self.on_update)
        cb.set_callback(PYMUMBLE_CLBK_SOUNDRECEIVED, self.on_sound)
        cb.set_callback(PYMUMBLE_CLBK_TEXTMESSAGERECEIVED, self.on_text)

    # --- users -----------------------------------------------------------
    def chan(self, user):
        try:
            return self.m.channels[user["channel_id"]]["name"]
        except Exception:
            return "?"

    def on_join(self, user):
        self.counts["joins"] += 1
        log(f"JOIN  {user['name']} (session {user['session']}) in '{self.chan(user)}'")
        self.follow(user)
        if user["name"] == self.args.follow and not self.greeted:
            self.greeted = True
            threading.Timer(1.5, lambda: self.say(user, "testbot here. Say !tone, !echo or !stats.")).start()

    def on_leave(self, user, message):
        self.counts["leaves"] += 1
        reason = getattr(message, "reason", "") or ""
        log(f"LEAVE {user['name']} (session {user['session']}) {reason}".rstrip())

    def on_update(self, user, actions):
        if user["session"] == self.m.users.myself_session:
            return
        parts = [f"{k}={v}" for k, v in actions.items() if k in
                 ("channel_id", "self_mute", "self_deaf", "mute", "deaf", "suppress", "recording")]
        if parts:
            log(f"STATE {user['name']}: " + ", ".join(parts))
        if "channel_id" in actions:
            self.follow(user)

    def follow(self, user):
        if user["name"] != self.args.follow:
            return
        me = self.m.users.myself
        if me and me["channel_id"] != user["channel_id"]:
            self.m.channels[user["channel_id"]].move_in()
            log(f"BOT   followed {user['name']} into '{self.chan(user)}'")

    def say(self, user, text):
        try:
            self.m.users[user["session"]].send_text_message(text)
        except Exception as e:
            log(f"BOT   could not message {user['name']}: {e}")

    # --- audio -----------------------------------------------------------
    def on_sound(self, user, chunk):
        now = time.monotonic()
        with self.lock:
            b = self.bursts.get(user["session"])
            if b is None:
                b = self.bursts[user["session"]] = {"name": user["name"], "start": now, "pcm": bytearray(), "seqs": []}
                log(f"TALK  {user['name']} started")
            b["last"] = now
            b["pcm"] += chunk.pcm
            b["seqs"].append(chunk.sequence)

    def reaper(self):
        while True:
            time.sleep(0.1)
            done = []
            with self.lock:
                now = time.monotonic()
                for s, b in list(self.bursts.items()):
                    if now - b["last"] > BURST_GAP:
                        done.append(self.bursts.pop(s))
            for b in done:
                self.finish(b)

    def finish(self, b):
        pcm = bytes(b["pcm"])
        secs = len(pcm) / 2 / RATE
        rms, peak = dbfs(pcm)
        # Gaps in the sequence numbers mean packets lost on the way.
        seqs = b["seqs"]
        expected = (max(seqs) - min(seqs)) if len(seqs) > 1 else 0
        jumps = sum(1 for a, c in zip(seqs, seqs[1:]) if c - a > 2)
        stamp = datetime.now().strftime("%H%M%S")
        out = HERE / "recordings" / f"{b['name']}-{stamp}.wav"
        out.parent.mkdir(exist_ok=True)
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm)
        self.last_clip[b["name"]] = pcm
        self.counts["bursts"] += 1
        quiet = "  (VERY QUIET: mic muted or wrong input?)" if rms < -50 else ""
        log(f"TALK  {b['name']} stopped: {secs:.1f}s, rms {rms:.1f} dBFS, peak {peak:.1f} dBFS, "
            f"{len(seqs)} packets, {jumps} seq jumps -> {out.name}{quiet}")

    def play_to(self, user, pcm):
        # Whisper: only the person who asked hears it, not the whole channel.
        self.m.sound_output.set_whisper(user["session"], channel=False)
        self.m.sound_output.add_sound(pcm)

    # --- commands --------------------------------------------------------
    def on_text(self, msg):
        try:
            user = self.m.users[msg.actor]
        except KeyError:
            return
        # Clients send chat as HTML (e.g. "<p>!tone</p>").
        plain = html.unescape(re.sub(r"<[^>]+>", "", msg.message)).strip()
        text = plain.lower()
        log(f"CHAT  {user['name']}: {plain}")
        if text.startswith("!tone"):
            self.say(user, "Playing a 2 second beep now.")
            self.play_to(user, tone())
            log("BOT   played tone")
        elif text.startswith("!echo"):
            clip = self.last_clip.get(user["name"])
            if not clip:
                self.say(user, "I haven't heard you yet. Talk, then send !echo.")
            else:
                self.say(user, f"Playing back your last {len(clip) / 2 / RATE:.1f}s.")
                self.play_to(user, clip)
                log(f"BOT   echoed {len(clip) / 2 / RATE:.1f}s to {user['name']}")
        elif text.startswith("!stats"):
            c = self.counts
            self.say(user, f"Heard {c['bursts']} talk bursts. Saw {c['joins']} joins, {c['leaves']} leaves.")

    def cmd_watcher(self):
        # Lets the operator trigger tests from the shell:  echo tone > cmd
        f = HERE / "cmd"
        while True:
            time.sleep(0.3)
            if not f.exists():
                continue
            cmd = f.read_text().strip()
            f.unlink()
            target = next((u for u in list(self.m.users.values()) if u["name"] == self.args.follow), None)
            if target is None:
                log(f"BOT   cmd '{cmd}' ignored: {self.args.follow} not connected")
                continue
            if cmd == "tone":
                self.play_to(target, tone())
                log(f"BOT   played tone to {target['name']} (shell)")
            elif cmd == "echo" and self.last_clip.get(target["name"]):
                self.play_to(target, self.last_clip[target["name"]])
                log(f"BOT   echoed to {target['name']} (shell)")

    def run(self):
        self.m.start()
        self.m.is_ready()
        log(f"BOT   ready on {self.args.host}:{self.args.port} as '{self.args.name}', following '{self.args.follow}'")
        for u in list(self.m.users.values()):
            if u["session"] != self.m.users.myself_session:
                log(f"HERE  {u['name']} (session {u['session']}) in '{self.chan(u)}'")
                self.follow(u)
        threading.Thread(target=self.reaper, daemon=True).start()
        threading.Thread(target=self.cmd_watcher, daemon=True).start()
        while True:
            time.sleep(1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="mumble.kernfama.com")
    p.add_argument("--port", type=int, default=64738)
    p.add_argument("--name", default="testbot")
    p.add_argument("--follow", default="kyle")
    args = p.parse_args()
    for line in (HERE / ".env").read_text().splitlines():
        k, _, v = line.partition("=")
        os.environ.setdefault(k, v)
    Bot(args).run()


if __name__ == "__main__":
    main()
