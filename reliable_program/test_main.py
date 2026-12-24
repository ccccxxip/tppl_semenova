import csv
import os
import socket
import struct
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import main as app


def make_packet(fmt, *values):
    body = struct.pack(fmt, *values)
    return body + bytes([sum(body) % 256])


class TestReliableCollector(unittest.TestCase):
    def test_recv_granted_fragmented_and_rejected(self):
        client, server = socket.socketpair()
        with client, server:
            server.sendall(b"gran")
            threading.Timer(0.01, lambda: server.sendall(b"ted")).start()
            self.assertTrue(app.recv_granted(client, time.monotonic() + 1.0))

        client, server = socket.socketpair()
        with client, server:
            server.sendall(b"denied")
            self.assertFalse(app.recv_granted(client, time.monotonic() + 1.0))

    def test_read_packet_fragmented(self):
        pkt = make_packet(">Qfh", 1765358400123456, 21.37, 1043)
        client, server = socket.socketpair()
        with client, server:
            server.sendall(pkt[:6])
            threading.Timer(0.01, lambda: server.sendall(pkt[6:])).start()
            self.assertEqual(app.read_packet(client, 15, time.monotonic() + 1.0), pkt)

    def test_connect_server_failover(self):
        preferred = [0]
        stop_event = threading.Event()
        sockets_to_close = []

        def fake_connect(address, timeout=None):
            host, _ = address
            client, server = socket.socketpair()
            sockets_to_close.append(server)
            if host == "dead":
                server.close()
            else:
                def auth():
                    if server.recv(64) == b"isu_pt":
                        server.sendall(b"granted")
                threading.Thread(target=auth, daemon=True).start()
            return client

        with patch.object(app.socket, "create_connection", side_effect=fake_connect), \
             patch.object(socket.socket, "setsockopt", return_value=None):
            sock = app.connect_server(("dead", "alive"), preferred, 5123, time.monotonic() + 2.0, stop_event)
            self.assertIsNotNone(sock)
            self.assertEqual(preferred[0], 1)
            sock.close()

        for s in sockets_to_close:
            try:
                s.close()
            except OSError:
                pass

    def test_collect_server_deduplicates_and_filters_bad_packets(self):
        stop_srv = threading.Event()
        good_pkt = make_packet(">Qfh", 1765358400123456, 21.37, 1043)
        bad_pkt = bytearray(make_packet(">Qfh", 1765358400123457, 25.0, 1010))
        bad_pkt[-1] = (bad_pkt[-1] + 1) % 256

        def handle(server):
            with server:
                server.settimeout(0.5)
                try:
                    if server.recv(64) != b"isu_pt":
                        return
                    server.sendall(b"granted")
                    step = 0
                    while not stop_srv.is_set():
                        if server.recv(64) != b"get":
                            return
                        step += 1
                        server.sendall(bytes(bad_pkt) if step == 2 else good_pkt)
                        time.sleep(0.02)
                except OSError:
                    return

        def fake_connect(address, timeout=None):
            client, server = socket.socketpair()
            threading.Thread(target=handle, args=(server,), daemon=True).start()
            return client

        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            os.chdir(tmp)
            try:
                stats = [0, 0, 0]
                with patch.object(app.socket, "create_connection", side_effect=fake_connect), \
                     patch.object(socket.socket, "setsockopt", return_value=None), \
                     patch.object(app, "CONNECTIONS", 2):
                    app.collect_server(
                        5123,
                        ">Qfh",
                        15,
                        "temp_pressure.csv",
                        ("timestamp_us", "temperature", "pressure"),
                        lambda d: (d[0], f"{d[1]:.2f}", d[2]),
                        time.monotonic() + 0.35,
                        threading.Event(),
                        stats,
                        hosts=("mock",),
                    )
                stop_srv.set()

                with open("temp_pressure.csv", encoding="utf-8") as f:
                    rows = list(csv.reader(f))

                self.assertEqual(rows, [
                    ["timestamp_us", "temperature", "pressure"],
                    ["1765358400123456", "21.37", "1043"],
                ])
                received, valid, saved = stats
                self.assertGreater(received, valid)
                self.assertGreater(valid, saved)
                self.assertEqual(saved, 1)
            finally:
                os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
