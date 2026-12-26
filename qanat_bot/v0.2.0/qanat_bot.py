"""Bale command demo. No sensor backend is connected in this version."""
import json
import os
import re
import sys
import time
from http.client import HTTPException
from itertools import groupby
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

COMMANDS = ("/arvaneh", "/sohrab", "/pamileh", "/khosro")
UNKNOWN = "این نسخهٔ آزمایشی به حسگر وصل نشده است. وضعیت حسگر مشخص نیست."
HELP = "برای انتخاب قنات یکی از این فرمان‌ها را بفرستید.\n" + "\n".join(COMMANDS)


def reply_for(update):
    if not isinstance(update, dict):
        return None
    msg = update.get("message")
    if not isinstance(msg, dict) or not isinstance(msg.get("chat"), dict):
        return None
    chat_id, text = msg["chat"].get("id"), msg.get("text")
    if type(chat_id) not in (int, str) or not chat_id or not isinstance(text, str):
        return None
    if not text.strip():
        return None
    return {"chat_id": chat_id, "text": UNKNOWN if text.strip() in COMMANDS else HELP}


class ApiError(Exception):
    """Keep the request URL, bot token and response body out of logs."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(token, method, data):
    if method not in ("getUpdates", "sendMessage"):
        raise ValueError("Unsupported method")
    if not re.fullmatch(r"[a-zA-Z0-9_:\-]+", token):
        raise ValueError("Check TOKEN")
    url = f"https://tapi.bale.ai/bot{token}/{method}"
    if method == "getUpdates":
        req = Request(url + "?" + urlencode(data))
    else:
        req = Request(url, data=json.dumps(data).encode("utf-8"),
                      headers={"Content-Type": "application/json"})
    try:
        with build_opener(NoRedirect()).open(req, timeout=35) as response:
            result = json.load(response)
    except (OSError, HTTPException, HTTPError, URLError, ValueError):
        raise ApiError("Bale request failed") from None
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise ApiError("Bale did not confirm the request")
    return result.get("result")


def poll_once(call, offset=None):
    query = {"timeout": 25}
    if offset is not None:
        query["offset"] = offset
    updates = call("getUpdates", query)
    if not isinstance(updates, list):
        raise ApiError("Invalid response")
    # Advance the cursor only in ascending order, even for unordered batches.
    valid = (item for item in updates if isinstance(item, dict)
             and type(item.get("update_id")) is int and item["update_id"] >= 0)
    ordered = sorted(valid, key=lambda item: item["update_id"])
    for uid, copies in groupby(ordered, key=lambda item: item["update_id"]):
        if offset is not None and uid < offset:
            continue
        # A partial copy must not consume the ID before a usable message.
        reply = next(filter(None, map(reply_for, copies)), None)
        if reply:
            try:
                call("sendMessage", reply)
            except ApiError:
                # A lost acknowledgement could mean delivery. Avoid duplicate replies.
                print("Reply unconfirmed. Skipping this update.", file=sys.stderr)
        offset = uid + 1
    return offset


def main():
    token = os.environ.get("TOKEN", "").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_:\-]+", token):
        sys.exit("Set the TOKEN environment variable for a test bot.")

    def call(method, data):
        return request(token, method, data)

    offset = None
    while True:
        try:
            offset = poll_once(call, offset)
        except ApiError:
            print("Polling failed. Retrying in 5 seconds.", file=sys.stderr)
            time.sleep(5)  # backoff for the messaging service, unrelated to sensors


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception:
        sys.exit("Bot stopped. Check local configuration and network access.")
