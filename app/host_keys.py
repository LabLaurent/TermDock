from __future__ import annotations

import base64
import hashlib
import os
import socket
import threading
from dataclasses import dataclass, field

import paramiko


def default_known_hosts_path() -> str:
    override = os.environ.get("TERMDOCK_KNOWN_HOSTS")
    if override:
        return os.path.expanduser(override)
    return os.path.join(os.path.expanduser("~"), ".ssh", "known_hosts")


def host_key_entry(host: str, port: int) -> str:
    """OpenSSH notation: [host]:port for non-default ports, plain host for 22."""
    return f"[{host}]:{port}" if int(port) != 22 else host


def fingerprint(key: paramiko.PKey) -> str:
    digest = hashlib.sha256(key.asbytes()).digest()
    return "SHA256:" + base64.b64encode(digest).decode("ascii").rstrip("=")


def load_host_keys(path: str | None = None) -> paramiko.HostKeys:
    target = path or default_known_hosts_path()
    if os.path.isfile(target):
        return paramiko.HostKeys(filename=target)
    return paramiko.HostKeys()


def lookup_host_key(host: str, port: int, path: str | None = None) -> paramiko.PKey | None:
    keys = load_host_keys(path)
    for entry in dict.fromkeys((host_key_entry(host, port), host)):
        entry_keys = keys.get(entry)
        if entry_keys:
            for key in entry_keys.values():
                return key
    return None


def known_hosts_entries(path: str | None = None) -> list[tuple[str, str, str]]:
    """Return [(entry, key_type, fingerprint), ...] for the management dialog."""
    keys = load_host_keys(path)
    result = []
    for entry, by_type in keys.items():
        for key_type, key in by_type.items():
            try:
                fp = fingerprint(key)
            except Exception:
                fp = "?"
            result.append((entry, key_type, fp))
    return sorted(result, key=lambda row: row[0].lower())


def remove_host_key(entry: str, path: str | None = None) -> None:
    keys = load_host_keys(path)
    if entry in keys:
        del keys[entry]
        target = path or default_known_hosts_path()
        keys.save(target)


def fetch_remote_key(host: str, port: int, timeout: float = 10.0) -> paramiko.PKey:
    """Retrieve the server host key before authenticating."""
    sock = socket.create_connection((host, int(port)), timeout=timeout)
    try:
        sock.settimeout(timeout)
        transport = paramiko.Transport(sock)
        try:
            transport.start_client(timeout=timeout)
            key = transport.get_remote_server_key()
            if key is None:
                raise RuntimeError("Le serveur n'a pas fourni de clé d'hôte.")
            return key
        finally:
            transport.close()
    finally:
        try:
            sock.close()
        except Exception:
            pass


def save_host_key(host: str, port: int, key: paramiko.PKey, path: str | None = None) -> None:
    target = path or default_known_hosts_path()
    parent = os.path.dirname(target)
    if parent:
        os.makedirs(parent, exist_ok=True)
    keys = load_host_keys(target)
    entry = host_key_entry(host, port)
    # Drop any previous entries (including other key types) before storing the new key.
    while entry in keys:
        del keys[entry]
    keys.add(entry, key.get_name(), key)
    keys.save(target)


@dataclass
class HostKeyDecision:
    status: str  # "new" | "changed"
    host: str
    port: int
    key_type: str
    fingerprint: str
    expected_fingerprint: str = ""
    event: threading.Event = field(default_factory=threading.Event)
    accepted: bool = False
