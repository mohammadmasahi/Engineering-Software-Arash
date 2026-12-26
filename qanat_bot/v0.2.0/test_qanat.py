import io
from http.client import IncompleteRead, BadStatusLine
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch
from urllib.error import URLError

import qanat_bot as bot


def update(text, uid=21):
    return {"update_id": uid, "message": {"chat": {"id": 5}, "text": text}}


class QanatTests(unittest.TestCase):
    def test_unordered_batch_with_duplicates(self):
        sent = []

        def fake(method, data):
            if method == "getUpdates":
                return [update("/start", 18), None, update("/start", 13),
                        update("/arvaneh", 15), update("/start", 15),
                        update("/start", "16")]
            sent.append(data["text"])

        self.assertEqual(19, bot.poll_once(fake, 15))
        self.assertEqual([bot.UNKNOWN, bot.HELP], sent)

    def test_invalid_ids_leave_cursor_unchanged(self):
        self.assertIsNone(bot.poll_once(lambda *_: [update("/start", -1),
                                                    update("/start", True)]))

    def test_incomplete_duplicate_does_not_hide_valid_command(self):
        sent = []

        def fake(method, data):
            if method == "getUpdates":
                return [update("/start", 12), {"update_id": 11},
                        update("  ", 11), update("/pamileh", 11), update("/start", 11)]
            sent.append(data["text"])

        self.assertEqual(13, bot.poll_once(fake, 11))
        self.assertEqual([bot.UNKNOWN, bot.HELP], sent)

    def test_unusable_group_still_advances_cursor(self):
        def fake(method, data):
            self.assertEqual("getUpdates", method)
            return [update(None, 42), {"update_id": 42}]

        self.assertEqual(43, bot.poll_once(fake))

    def test_failed_send_does_not_retry_duplicate(self):
        attempts = []

        def fake(method, data):
            if method == "getUpdates":
                return [update("/start", 8), update("/sohrab", 8)]
            attempts.append(data["text"])
            raise bot.ApiError("unconfirmed")

        with redirect_stderr(io.StringIO()):
            self.assertEqual(9, bot.poll_once(fake))
        self.assertEqual([bot.HELP], attempts)

    def test_unknown_status_for_all_four_commands(self):
        for command in ["/arvaneh", "/sohrab", "/pamileh", "/khosro"]:
            with self.subTest(command=command):
                msg = bot.reply_for(update(command))
                self.assertEqual(5, msg["chat_id"])
                self.assertIn("وضعیت حسگر مشخص نیست", msg["text"])
                self.assertNotIn("اینترنت متصل نیست", msg["text"])
                self.assertNotIn("ارسال درخواست", msg["text"])

    def test_help_has_real_commands(self):
        answer = bot.reply_for(update("/start"))["text"]
        self.assertIn("/arvaneh", answer)
        self.assertIn("/sohrab", answer)

    def test_ignore_unusable_messages(self):
        for item in (None, {}, {"message": None}, {"message": {"text": "a"}},
                     update(None), update("  ")):
            self.assertIsNone(bot.reply_for(item))

    def test_one_reply_no_sensor_request_or_wait(self):
        calls = []

        def fake(name, data):
            calls.append((name, data))
            if name == "getUpdates":
                return [update("/arvaneh", 13), update(" /sohrab ", 15),
                        {"update_id": 16, "edited_message": {}}]

        with patch("qanat_bot.time.sleep", side_effect=AssertionError):
            self.assertEqual(17, bot.poll_once(fake, 15))
        self.assertEqual(["getUpdates", "sendMessage"], [m for m, _ in calls])
        self.assertEqual(15, calls[0][1]["offset"])
        self.assertIn("مشخص نیست", calls[1][1]["text"])

    def test_send_failure_is_reported_without_request_details(self):
        def fake(name, data):
            if name == "getUpdates":
                return [update("/pamileh")]
            raise bot.ApiError("sensitive-placeholder")

        log = io.StringIO()
        with redirect_stderr(log):
            self.assertEqual(22, bot.poll_once(fake))
        self.assertIn("unconfirmed", log.getvalue())
        self.assertNotIn("sensitive-placeholder", log.getvalue())

    def test_reject_bad_update_response(self):
        with self.assertRaises(bot.ApiError):
            bot.poll_once(lambda *args: None)

    def test_truncated_poll_retries_without_losing_offset(self):
        with patch.dict("os.environ", {"TOKEN": "fake"}), patch("qanat_bot.build_opener") as opener, \
                patch("qanat_bot.time.sleep") as sleep, redirect_stderr(io.StringIO()) as log:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.side_effect = [
                b'{"ok":true,"result":[{"update_id":7}]}',
                IncompleteRead(b"private"), KeyboardInterrupt()
            ]
            with self.assertRaises(KeyboardInterrupt):
                bot.main()
            sleep.assert_called_once_with(5)
            requests = opener.return_value.open.call_args_list
            self.assertEqual(3, len(requests))
            for call in requests[1:]:
                self.assertIn("offset=8", call.args[0].full_url)
            self.assertNotIn("private", log.getvalue())

    def test_broken_send_ack_does_not_repeat_or_stop_batch(self):
        with patch("qanat_bot.build_opener") as opener, redirect_stderr(io.StringIO()) as log:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.side_effect = [IncompleteRead(b"private"), b'{"ok":true}']

            def call(method, data):
                if method == "getUpdates":
                    return [update("/start", 1), update("/sohrab", 2)]
                return bot.request("fake", method, data)

            self.assertEqual(3, bot.poll_once(call))
            self.assertEqual(2, opener.return_value.open.call_count)
            self.assertIn("unconfirmed", log.getvalue())
            self.assertNotIn("private", log.getvalue())

    def test_bad_status_does_not_expose_response(self):
        with patch("qanat_bot.build_opener") as opener:
            opener.return_value.open.side_effect = BadStatusLine("private")
            with self.assertRaises(bot.ApiError) as error:
                bot.request("fake", "getUpdates", {})
            self.assertNotIn("private", str(error.exception))

    def test_transport_error_does_not_expose_token(self):
        with patch("qanat_bot.build_opener") as opener:
            opener.return_value.open.side_effect = URLError("dummy-token")
            with self.assertRaises(bot.ApiError) as exc:
                bot.request("dummy-token", "getUpdates", {"timeout": 25})
            self.assertNotIn("dummy-token", str(exc.exception))

    def test_missing_token_stops_before_network(self):
        with patch.dict("os.environ", {}, clear=True), patch("qanat_bot.request") as request:
            with self.assertRaises(SystemExit):
                bot.main()
            request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
