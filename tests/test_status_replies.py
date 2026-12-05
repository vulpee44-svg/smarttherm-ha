"""Verify request correlation with fictional thermostats and no heating commands."""
import unittest
from unittest.mock import AsyncMock

from custom_components.smarttherm.api import Account, CloudAuthError, CloudClient, CloudTransportError
from custom_components.smarttherm.model import ProtocolError, type22_display_signature


DEVICE = "StatusUnit22"
ROW = {"device_type": "22", "device_id": DEVICE, "disOnOff": "00",
       "online": True, "inside_temparature": "218"}
SIGNATURE = type22_display_signature(ROW)
ACCOUNT = Account("fixture-user", "fixture-token")


def reply(reference, *, device=DEVICE, flags="00", mode="5", demand="0"):
    return "##3CL" + device + mode + demand + "28" + "0" * 15 + "24" + flags + "0" * 16 + reference


class StatusRepliesTests(unittest.IsolatedAsyncioTestCase):
    async def check(self, status, row=ROW):
        requests = []

        async def post(endpoint, data):
            self.assertEqual((data["user_id"], data["token"]), (ACCOUNT.user_id, ACCOUNT.token))
            if endpoint == "getDeviceListNew":
                return {"devices": [row]}
            self.assertEqual(endpoint, "getDeviceStatus")
            self.assertEqual(set(data), {"user_id", "token", "device_id", "messageId"})
            self.assertEqual(data["device_id"], DEVICE)
            reference = data["messageId"]
            self.assertRegex(reference, r"^[0-9a-f]{4}$")
            self.assertIn(int(reference, 16), range(4100, 32767))
            self.assertNotIn(reference, requests)
            requests.append(reference)
            return status(reference, len(requests))

        self.client = CloudClient(None)
        self.client._post = AsyncMock(side_effect=post)
        return await self.client.check_status_replies(ACCOUNT, DEVICE, SIGNATURE)

    async def test_same_settings_can_answer_two_distinct_requests(self):
        actual = await self.check(lambda ref, _: reply(ref.upper()))
        self.assertEqual(actual, {"requests_sent": 2, "valid_status_replies": 2,
                                  "matching_request_ids": 2, "repeated_reply_id": False, "transport_errors": 0})

    async def test_repeated_uncorrelated_status_is_reported_as_such(self):
        actual = await self.check(lambda *_: reply("0000"))
        self.assertEqual((actual["matching_request_ids"], actual["valid_status_replies"],
                          actual["repeated_reply_id"]), (0, 2, True))

    async def test_one_match_cannot_pass_as_two(self):
        actual = await self.check(lambda ref, number: reply(ref if number == 1 else "0000"))
        self.assertEqual((actual["matching_request_ids"], actual["repeated_reply_id"]), (1, False))

    async def test_reject_foreign_frames_incomplete_or_unusable_settings(self):
        for invalid in (reply("ABCD", device="OtherUnit022"), reply("ABCD", flags="08"),
                        reply("ABCD", mode="?"), reply("ABCD", demand="?"),
                        reply("zzzz"), reply("1234")[:-1], "##05?", {"work_mode": "5"}):
            with self.subTest(payload=invalid):
                actual = await self.check(lambda *_: invalid)
                self.assertEqual((actual["valid_status_replies"], actual["matching_request_ids"],
                                  actual["repeated_reply_id"]), (0, 0, None))

    async def test_one_transport_error_still_reports_the_other_read(self):
        def responder(ref, number):
            if number == 1:
                raise CloudTransportError("fixture")
            return reply(ref)
        actual = await self.check(responder)
        self.assertEqual((actual["requests_sent"], actual["valid_status_replies"], actual["transport_errors"],
                          actual["matching_request_ids"], actual["repeated_reply_id"]), (2, 1, 1, 1, None))

    async def test_offline_or_other_variant_stops_before_status(self):
        for row in ({**ROW, "online": False}, {**ROW, "device_type": "02"}):
            with self.assertRaises(ProtocolError):
                await self.check(lambda *_: self.fail("unexpected status request"), row)
            self.assertEqual(self.client._post.await_count, 1)

    async def test_auth_failure_is_not_retried(self):
        def rejected(*_):
            raise CloudAuthError("fixture")
        with self.assertRaises(CloudAuthError):
            await self.check(rejected)
        self.assertEqual(self.client._post.await_count, 2)
