"""Read one pending Telegram batch without confirming, replying or following redirects."""
import argparse
from getpass import getpass
from http.client import HTTPSConnection, HTTPException
import json
import re

if __package__:
    from .staging import private_folder, stage
else:
    from staging import private_folder, stage


def collect(updates, user, inbox):
    if type(user) is not int or user <= 0:
        raise ValueError("Use a positive numeric user ID.")
    count = 0
    for update in updates:
        msg = update.get("message", {})
        sender = msg.get("from", {})
        chat = msg.get("chat", {})
        if (chat.get("type") == "private" and sender.get("is_bot") is False and
                type(sender.get("id")) is int and type(chat.get("id")) is int and
                sender["id"] == chat["id"] == user and "forward_origin" not in msg
                and isinstance(msg.get("text"), str) and not msg["text"].startswith("/")):
            count += stage(inbox, "Telegram", msg["text"])
    return count


def fetch(token):
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]{20,}", token):
        raise ValueError("Invalid token.")
    client = HTTPSConnection("api.telegram.org", timeout=12)
    try:
        client.request("POST", "/bot" + token + "/getUpdates", b'{"limit":50,"timeout":0}',
                       {"Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise ValueError("Request failed.")
        raw = response.read(1048577)
        if len(raw) > 1048576:
            raise ValueError("Batch too large.")
        data = json.loads(raw)
        if data["ok"] is not True or not isinstance(data["result"], list):
            raise ValueError("Invalid batch.")
        return data["result"]
    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inbox", required=True)
    parser.add_argument("--user-id", required=True, type=int)
    args = parser.parse_args()
    try:
        if args.user_id <= 0:
            parser.error("Use a positive ID.")
        folder = private_folder(args.inbox)
        print("New captures:", collect(fetch(getpass("Dedicated bot token: ")), args.user_id, folder))
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, EOFError, RecursionError):
        parser.error("Could not finish. Check the inbox, bot configuration and batch size.")
