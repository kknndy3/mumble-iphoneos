#!/usr/bin/env python3
"""One-off: register a user with a given client cert, then (as SuperUser) add it
to the root channel's `admin` group.

  uv run --python 3.11 --with pymumble admin_setup.py register --name kyleadmin --cert C --key K
  uv run --python 3.11 --with pymumble admin_setup.py grant --user-id N
  (both take --host/--port; e.g. --host family.kernfama.com --port 64739)

Needs MUMBLE_PASSWORD (join) for `register`, MUMBLE_SUPERUSER_PASSWORD for `grant`.
"""
import argparse
import os
import sys
import time

import pymumble_py3 as pymumble

HOST, PORT = "mumble.kernfama.com", 64738  # overridden by --host/--port


def connect(name, password, cert=None, key=None):
    m = pymumble.Mumble(HOST, name, port=PORT, password=password, certfile=cert, keyfile=key)
    m.set_application_string("admin_setup")
    m.start()
    m.is_ready()
    time.sleep(1)
    return m


def main():
    global HOST, PORT
    p = argparse.ArgumentParser()
    p.add_argument("--host", default=HOST)
    p.add_argument("--port", type=int, default=PORT)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("register")
    r.add_argument("--name", required=True)
    r.add_argument("--cert", required=True)
    r.add_argument("--key", required=True)
    g = sub.add_parser("grant")
    g.add_argument("--user-id", type=int, required=True)
    g.add_argument("--group", default="admin")
    a = p.parse_args()
    HOST, PORT = a.host, a.port

    if a.cmd == "register":
        m = connect(a.name, os.environ["MUMBLE_PASSWORD"], a.cert, a.key)
        me = m.users.myself
        print(f"connected as {me['name']} session {me['session']}, user_id={me.get('user_id')}")
        if me.get("user_id") is not None:
            print("already registered")
        else:
            me.register()
            time.sleep(2)
            print("registration sent")
        m.stop()
    else:
        m = connect("SuperUser", os.environ["MUMBLE_SUPERUSER_PASSWORD"])
        root = m.channels[0]
        root.acl.add_user(a.group, a.user_id)  # fetches the ACL, appends, sends it back
        time.sleep(2)
        root.acl.groups.clear()
        root.request_acl()
        time.sleep(2)
        grp = root.acl.groups.get(a.group)
        print(f"{a.group} add-list now: {grp.add if grp else 'MISSING'}")
        m.stop()
        if not grp or a.user_id not in grp.add:
            sys.exit(1)


if __name__ == "__main__":
    main()
