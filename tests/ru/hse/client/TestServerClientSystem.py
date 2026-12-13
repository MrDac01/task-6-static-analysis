import os
import shutil
import socket
import time
from pathlib import Path
from subprocess import PIPE, Popen, TimeoutExpired  # nosec B404
from uuid import uuid4

import pytest
import requests

from ru.hse.client.Client import Client


def _wait_for_server(url: str, timeout_s: float = 12.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            # При пустом логине сервер возвращает ошибку, не создавая аккаунт.
            response = requests.post(f"{url}/register", json={}, timeout=1)
        except (requests.ConnectionError, requests.Timeout):
            time.sleep(0.1)
            continue
        if response.status_code == 200 and response.text.startswith("2|1|"):
            return
        time.sleep(0.1)
    raise RuntimeError(f"Registration endpoint not ready at {url} within {timeout_s}s")


@pytest.fixture(scope="module")
def server_for_tests(tmp_path_factory):
    server_url = os.getenv("SERVER_URL")
    if server_url:
        yield server_url
        return

    java = shutil.which("java")
    if not java:
        raise RuntimeError("Java is required for server tests")
    jar = Path(__file__).resolve().parents[4] / "server" / "HomeTask04Java.jar"
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]

    process = Popen(  # nosec B603
        [str(Path(java).resolve()), "-jar", str(jar), str(port)],
        cwd=tmp_path_factory.mktemp("server"),
        stdin=PIPE,
        text=True,
    )
    try:
        url = f"http://{host}:{port}"
        _wait_for_server(url)
        yield url
    finally:
        try:
            process.communicate("stop\n", timeout=5)
        except TimeoutExpired:
            process.kill()
            process.wait()


class TestServerClientSystem:
    def test_client_register_success(self, server_for_tests, correct_password):
        client = Client(server_for_tests, None)
        login = f"register_{uuid4().hex}"
        account = client.register(login, correct_password)

        assert account is not None
        assert type(account.active_session) is int and account.active_session >= 0
        assert client.logout(account)

    def test_client_login_success(self, server_for_tests, correct_password):
        client = Client(server_for_tests, None)
        login = f"relogin_{uuid4().hex}"
        account = client.register(login, correct_password)
        assert client.logout(account)

        account = client.login(login, correct_password)

        assert account is not None
        assert type(account.active_session) is int and account.active_session >= 0
        assert client.logout(account)
