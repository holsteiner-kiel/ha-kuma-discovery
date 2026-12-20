"""Persistent Uptime Kuma session reuse; no live Kuma required."""
import unittest
from unittest.mock import MagicMock, patch

from test_reliability import RT, app, kuma_monitor, registry  # noqa: F401
from uptime_kuma_api import UptimeKumaException

OPTS = {"kuma_url": "http://kuma", "kuma_username": "u", "kuma_password": "p", "verify_ssl": True}


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make_factory():
    apis = []

    def factory(*_args, **_kwargs):
        api = MagicMock()
        api.__enter__.return_value = api
        api.__exit__.return_value = False
        api.sio.connected = True
        handlers = {}
        api.sio.on.side_effect = lambda event, handler: handlers.__setitem__(event, handler)
        api.handlers = handlers
        api.get_monitors.return_value = []
        api.get_notifications.return_value = []
        apis.append(api)
        return api

    return factory, apis


class KumaConnectionTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.connection = kuma_monitor.KumaConnection(max_age=3600, clock=self.clock)
        self.addCleanup(self.connection.close)
        self.factory, self.apis = make_factory()

    def acquire(self, opts=OPTS):
        return self.connection.acquire(opts, api_factory=self.factory)

    def test_session_is_reused_and_logs_in_once(self):
        first = self.acquire()
        self.assertIs(self.acquire(), first)
        self.assertEqual(len(self.apis), 1)
        first.login.assert_called_once_with("u", "p")
        self.assertIs(first.sio.reconnection, False)

    def test_disconnect_event_forces_new_login(self):
        first = self.acquire()
        first.handlers[kuma_monitor.Event.DISCONNECT]()
        second = self.acquire()
        self.assertIsNot(second, first)
        first.__exit__.assert_called_once()
        second.login.assert_called_once()

    def test_stale_disconnect_of_old_session_does_not_affect_new_one(self):
        first = self.acquire()
        self.connection.invalidate()
        second = self.acquire()
        first.handlers[kuma_monitor.Event.DISCONNECT]()
        self.assertIs(self.acquire(), second)

    def test_not_connected_socket_forces_new_session(self):
        first = self.acquire()
        first.sio.connected = False
        self.assertIsNot(self.acquire(), first)

    def test_changed_options_force_new_session(self):
        first = self.acquire()
        self.assertIsNot(self.acquire(dict(OPTS, kuma_password="new")), first)

    def test_session_is_refreshed_after_max_age(self):
        first = self.acquire()
        self.clock.now += 3599
        self.assertIs(self.acquire(), first)
        self.clock.now += 1
        self.assertIsNot(self.acquire(), first)

    def test_failed_login_keeps_no_session(self):
        def factory(*a, **k):
            api = self.factory(*a, **k)
            api.login.side_effect = UptimeKumaException("bad")
            return api
        with self.assertRaises(UptimeKumaException):
            self.connection.acquire(OPTS, api_factory=factory)
        self.assertIsNone(self.connection.api)
        self.apis[0].__exit__.assert_called_once()

    def test_close_disconnects(self):
        api = self.acquire()
        self.connection.close()
        api.__exit__.assert_called_once()
        self.assertIsNone(self.connection.api)


class SyncOnceSessionTests(unittest.TestCase):
    def setUp(self):
        self.factory, self.apis = make_factory()
        self.rt = app.Runtime(kuma_connection=kuma_monitor.KumaConnection())
        self.addCleanup(self.rt.close)
        self.patches = [
            patch.object(app, "load_state", return_value={}),
            patch.object(app, "save_state"),
            patch.object(self.rt, "ha_websocket"),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def run_cycle(self, sync):
        integration = registry.Integration("sync_test", ("discover_test",), sync)
        app.sync_once(dict(OPTS, discover_test=True), self.rt,
                      integrations=[integration], api_factory=self.factory)

    def test_consecutive_cycles_share_one_login(self):
        for _ in range(3):
            self.run_cycle(lambda *args: None)
        self.assertEqual(len(self.apis), 1)
        self.apis[0].login.assert_called_once()
        self.assertEqual(self.apis[0].get_monitors.call_count, 3)

    def test_kuma_error_in_integration_reopens_session_next_cycle(self):
        def failing(*args):
            raise UptimeKumaException("socket gone")
        with self.assertLogs(app.LOG, level="ERROR"):
            self.run_cycle(failing)
        self.run_cycle(lambda *args: None)
        self.assertEqual(len(self.apis), 2)

    def test_other_integration_error_keeps_session(self):
        def failing(*args):
            raise RuntimeError("HA side")
        with self.assertLogs(app.LOG, level="ERROR"):
            self.run_cycle(failing)
        self.run_cycle(lambda *args: None)
        self.assertEqual(len(self.apis), 1)

    def test_failure_outside_integrations_reopens_session(self):
        self.run_cycle(lambda *args: None)
        self.apis[0].get_monitors.side_effect = UptimeKumaException("timeout")
        with self.assertRaises(UptimeKumaException), self.assertLogs(app.LOG, level="ERROR"):
            self.run_cycle(lambda *args: None)
        self.run_cycle(lambda *args: None)
        self.assertEqual(len(self.apis), 2)


class Utf8ValidationTests(unittest.TestCase):
    def test_kuma_websocket_skips_python_utf8_validation(self):
        with patch.object(kuma_monitor.UptimeKumaApi, "connect") as connect:
            api = kuma_monitor.KumaApi("http://kuma")
        connect.assert_called_once()
        self.assertTrue(api.sio.eio.websocket_extra_options["skip_utf8_validation"])

    def test_ha_websocket_skips_python_utf8_validation(self):
        import ha_client
        socket = MagicMock()
        socket.recv.side_effect = ['{"type": "auth_required"}', '{"type": "auth_ok"}']
        with patch.dict(ha_client.os.environ, {"SUPERVISOR_TOKEN": "t"}), \
             patch.object(ha_client.websocket, "create_connection", return_value=socket) as create:
            self.assertIs(ha_client.HAWebSocket._open_socket(), socket)
        self.assertTrue(create.call_args.kwargs["skip_utf8_validation"])


if __name__ == "__main__":
    unittest.main()
