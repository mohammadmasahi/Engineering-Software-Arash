# Rahnama / Guide: configure credentials before running.
# راهنما: پیش از اجرا، اطلاعات اختصاصی خود را تنظیم کنید.
import time
import requests

# Enter your own token / ID using the environment variable below.
# توکن یا شناسه اختصاصی خود را در متغیر محیطی زیر وارد کنید.
TOKEN = __import__("os").environ.get('TOKEN', '')
BASE_URL = f"https://tapi.bale.ai/bot{TOKEN}"

VALID_COMMANDS = {"/arvaneh", "/sohrab", "/pamileh", "/khosro"}


def send_message(chat_id, text):
    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text
    }
    try:
        response = requests.post(url, json=payload, timeout=15)
        return response.json()
    except Exception as e:
        print("Send message error:", e)
        return None


def get_updates(offset=None, timeout=30):
    url = f"{BASE_URL}/getUpdates"
    payload = {
        "timeout": timeout
    }
    if offset is not None:
        payload["offset"] = offset

    try:
        response = requests.get(url, params=payload, timeout=timeout + 5)
        return response.json()
    except Exception as e:
        print("Get updates error:", e)
        return None


def handle_update(update):
    if "message" not in update:
        return

    message = update["message"]
    chat = message.get("chat", {})
    # Enter your own token / ID using the environment variable below.
    # توکن یا شناسه اختصاصی خود را در متغیر محیطی زیر وارد کنید.
    chat_id = chat.get("id")
    text = message.get("text", "")

    if not chat_id:
        return

    if text in VALID_COMMANDS:
        send_message(chat_id, "در حال ارسال درخواست به سنسور")
        time.sleep(1)
        send_message(chat_id, "سنسور به اینترنت متصل نیست")
    else:
        send_message(chat_id, "با استفاده از گذینه های پایین صفحه سنسور قنات مورد نظر را انتخاب کنید")


def main():
    print("Bot is running with polling...")
    last_update_id = None

    while True:
        updates = get_updates(offset=last_update_id, timeout=30)

        if updates and updates.get("ok"):
            for update in updates.get("result", []):
                update_id = update["update_id"]
                last_update_id = update_id + 1
                handle_update(update)
        else:
            time.sleep(2)


if __name__ == "__main__":
    main()
