from __future__ import annotations

import socket
import threading
from typing import Callable, Optional

import paramiko

from .host_keys import default_known_hosts_path


class SSHSession:
    """Small wrapper around a Paramiko SSH client + interactive shell channel."""

    def __init__(
        self,
        on_data: Callable[[bytes], None],
        on_disconnect: Callable[[str], None],
    ) -> None:
        self.on_data = on_data
        self.on_disconnect = on_disconnect
        self.client: Optional[paramiko.SSHClient] = None
        self.channel: Optional[paramiko.Channel] = None
        self.sftp: Optional[paramiko.SFTPClient] = None
        self._reader: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._running = False

    def connect(
        self,
        host: str,
        port: int,
        username: str,
        password: str = "",
        key_filename: str = "",
        term: str = "xterm-256color",
        cols: int = 120,
        rows: int = 32,
        host_keys_path: str = "",
    ) -> None:
        self.close()
        client = paramiko.SSHClient()
        keys_path = host_keys_path or default_known_hosts_path()
        try:
            client.load_host_keys(keys_path)
        except Exception as exc:
            client.close()
            raise RuntimeError(
                f"Impossible de lire les clés d'hôte connues ({keys_path}) : {exc}"
            ) from exc
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        connect_kwargs = {
            "hostname": host,
            "port": int(port),
            "username": username,
            "look_for_keys": False,
            "allow_agent": False,
            "timeout": 10,
            "banner_timeout": 15,
            "auth_timeout": 15,
        }
        if key_filename:
            connect_kwargs["key_filename"] = key_filename
        if password:
            connect_kwargs["password"] = password
        if not key_filename and not password:
            # allow agent/keys as fallback when nothing explicit provided
            connect_kwargs["look_for_keys"] = True
            connect_kwargs["allow_agent"] = True

        client.connect(**connect_kwargs)
        transport = client.get_transport()
        if transport is not None:
            transport.set_keepalive(30)
        try:
            channel = client.invoke_shell(term=term, width=cols, height=rows)
        except Exception:
            channel = None
        if channel is not None:
            channel.settimeout(0.0)

        self.client = client
        # Some servers accept auth but fail to open an interactive shell (PTY/channel).
        # Fall back to a plain session channel so the terminal still works.
        if channel is None or channel.closed:
            transport = client.get_transport()
            if transport is None:
                raise RuntimeError("Transport SSH indisponible après authentification.")
            channel = transport.open_session()
            try:
                channel.get_pty(term=term, width=cols, height=rows)
            except Exception:
                pass
            try:
                channel.invoke_shell()
            except Exception:
                # last resort: no shell, keep channel for resize/send where possible
                pass
            channel.settimeout(0.0)

        self.channel = channel
        self.sftp = None
        try:
            self.sftp = client.open_sftp()
        except Exception:
            # SFTP may be disabled on the server; keep SSH terminal working.
            self.sftp = None
        self._running = True
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def _read_loop(self) -> None:
        try:
            while self._running:
                ch = self.channel
                if ch is None:
                    break
                try:
                    if ch.recv_ready():
                        data = ch.recv(65536)
                        if not data:
                            break
                        self.on_data(data)
                    else:
                        # also detect closed channel
                        if ch.closed or ch.exit_status_ready():
                            # drain remaining
                            while ch.recv_ready():
                                data = ch.recv(65536)
                                if not data:
                                    break
                                self.on_data(data)
                            break
                        # small sleep via timeout-like wait
                        threading.Event().wait(0.02)
                except socket.timeout:
                    continue
                except Exception:
                    if self._running:
                        raise
                    break
        except Exception as exc:
            if self._running:
                self.on_disconnect(f"Déconnecté: {exc}")
                return
        if self._running:
            self.on_disconnect("Déconnecté.")

    def send(self, data: bytes) -> None:
        with self._lock:
            ch = self.channel
            if ch is None or ch.closed:
                return
            try:
                ch.send(data)
            except Exception:
                pass

    def resize(self, cols: int, rows: int) -> None:
        with self._lock:
            ch = self.channel
            if ch is None or ch.closed:
                return
            try:
                ch.resize_pty(width=max(2, cols), height=max(2, rows))
            except Exception:
                pass

    @property
    def connected(self) -> bool:
        ch = self.channel
        return bool(self._running and ch is not None and not ch.closed)

    def close(self) -> None:
        self._running = False
        with self._lock:
            ch = self.channel
            sftp = self.sftp
            client = self.client
            self.channel = None
            self.sftp = None
            self.client = None
        for obj, method in ((sftp, "close"), (ch, "close"), (client, "close")):
            if obj is None:
                continue
            try:
                getattr(obj, method)()
            except Exception:
                pass


