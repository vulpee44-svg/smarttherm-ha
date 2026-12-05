"""Synthetic cases for account enumeration and the supported frame envelope."""
import unittest
from unittest.mock import AsyncMock, patch

from custom_components.smarttherm.api import Account, CloudClient, CloudTransportError, PAGE_SIZE
from custom_components.smarttherm.model import ProtocolError
from custom_components.smarttherm.protocol import FrameReader, inspect_frame, response_format


def page(start, count):
    return {"devices": [
        {"device_id": f"fixture-{i}", "device_name": "Example thermostat", "device_type": "02",
         "inside_temparature": "217"}
        for i in range(start, start + count)
    ]}


class DeviceEnumerationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = CloudClient(None)
        self.account = Account("synthetic-account", "synthetic-token")

    def pages(self, *pages):
        self.client._post = AsyncMock(side_effect=pages)

    async def test_device_on_later_page(self):
        self.pages(page(0, PAGE_SIZE), page(PAGE_SIZE, 1))
        value = await self.client.list_room(self.account, f"fixture-{PAGE_SIZE}", "02")
        self.assertEqual(value.room, 21.7)
        calls = self.client._post.await_args_list
        self.assertEqual([call.args[1]["pageNum"] for call in calls], ["1", "2"])
        for call in calls:
            endpoint, fields = call.args
            self.assertEqual(endpoint, "getDeviceListNew")
            self.assertEqual(fields["online"], "1")
            self.assertEqual(fields["pageSize"], str(PAGE_SIZE))
            self.assertNotIn("password", fields)

    async def test_full_pages_finish_on_empty_page(self):
        self.pages(page(0, PAGE_SIZE), page(PAGE_SIZE, PAGE_SIZE), page(0, 0))
        devices = await self.client.devices(self.account)
        self.assertEqual(len(devices), 2 * PAGE_SIZE)
        self.assertEqual(self.client._post.await_count, 3)

    async def test_repeated_boundary_identifier_fails_atomically(self):
        first = page(0, PAGE_SIZE)
        self.pages(first, {"devices": [first["devices"][-1]]})
        with self.assertRaisesRegex(ProtocolError, "^duplicate_device_id$"):
            await self.client.device(self.account, "fixture-0")

    async def test_later_transport_failure_preserves_failure(self):
        self.pages(page(0, PAGE_SIZE), CloudTransportError("secure_connection_failed"))
        with self.assertRaises(CloudTransportError):
            await self.client.device(self.account, "fixture-0")

    async def test_malformed_page_is_rejected(self):
        for bad in (None, {}, {"devices": {}}, {"devices": [None]}, {"devices": [{"device_id": " "}]},
                    page(0, PAGE_SIZE + 1)):
            with self.subTest(bad=bad), self.assertRaises(ProtocolError):
                self.pages(page(0, PAGE_SIZE), bad)
                await self.client.devices(self.account)

    async def test_page_limit_fails_closed(self):
        self.pages(page(0, PAGE_SIZE))
        with patch("custom_components.smarttherm.api.MAX_DEVICE_PAGES", 1):
            with self.assertRaisesRegex(ProtocolError, "^device_list_limit$"):
                await self.client.devices(self.account)

    async def test_empty_list_is_distinct_from_selected_device_missing(self):
        self.pages(page(0, 0), page(0, 0))
        self.assertEqual(await self.client.devices(self.account), [])
        with self.assertRaisesRegex(ProtocolError, "^missing_from_online_list$"):
            await self.client.device(self.account, "fixture-0")

    async def test_credentials_and_identifiers_excluded_from_repr(self):
        self.pages(page(0, 1))
        device, = await self.client.devices(self.account)
        self.assertNotIn("synthetic", repr(self.account))
        self.assertNotIn("fixture", repr(device))
        self.assertNotIn("Example thermostat", repr(device))


class FrameReaderTests(unittest.TestCase):
    frames = [b"##05?", b"##087abc", b"##0aZhello"]

    def test_every_possible_split_between_two_chunks(self):
        wire = b"".join(self.frames)
        for split in range(len(wire) + 1):
            with self.subTest(split=split):
                reader = FrameReader()
                frames = reader.feed(wire[:split]) + reader.feed(wire[split:])
                reader.finish()
                self.assertEqual(frames, [frame.decode() for frame in self.frames])

    def test_byte_at_a_time_and_partial_tail(self):
        reader = FrameReader()
        observed = []
        for byte in b"".join(self.frames):
            observed.extend(reader.feed(bytes([byte])))
        self.assertEqual(len(observed), 3)
        self.assertEqual(reader.feed(b"##"), [])
        with self.assertRaisesRegex(ProtocolError, "^incomplete_frame$"):
            reader.finish()
        self.assertEqual(reader.feed(self.frames[0]), ["##05?"])
        reader.finish()

    def test_malformed_input_clears_buffer(self):
        for invalid in (b"bad", b"## 5?", b"##+5?", b"##-5?", b"##00?", b"##04?",
                        b"##G5?", b"##05\x01", b"##06?\xff", b"?" * 65537, "##05?"):
            with self.subTest(invalid=repr(invalid)[:20]):
                reader = FrameReader()
                with self.assertRaises(ProtocolError):
                    reader.feed(invalid)
                self.assertEqual(reader.feed(self.frames[0]), ["##05?"])

    def test_boundary_lengths(self):
        reader = FrameReader()
        largest = b"##FF?" + b"x" * 250
        self.assertEqual(len(reader.feed(largest)[0]), 255)
        self.assertEqual(inspect_frame("##05?"), {"length": 5, "message_type": "?"})
        for incomplete in (b"#", b"##0", b"##20?short", largest[:-1]):
            with self.subTest(incomplete=incomplete):
                reader.feed(incomplete)
                with self.assertRaises(ProtocolError):
                    reader.finish()

    def test_shape_does_not_expose_unknown_type_or_payload(self):
        self.assertEqual(response_format("##0aZhello"), "## frame (10 chars)")
        self.assertEqual(response_format("##0aZhello##05?"), "## frames (2 envelopes)")
        self.assertEqual(response_format("##0aZhello#"), "## text (11 chars)")
        self.assertEqual(response_format("##05é"), "## text (5 chars)")
        self.assertTrue(response_format("##" + "x" * 70000).startswith("## text"))
