from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread

from google import genai
from google.genai import types
from google.genai.errors import APIError
import pytest

from services.gemini import RETRY_OPTIONS, client


SUCCESS = {"candidates": [{"content": {"parts": [{"text": "Hello"}]}}]}


@pytest.fixture
def ask_fake_google():
    """Send one request to a small local server that stands in for Google.

    The server answers with the given status codes, one after the other.
    Returns the text and the number of requests that were made.
    """
    replies = []
    requests = []

    class FakeGoogle(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            status = replies[len(requests)]
            requests.append(status)
            body = json.dumps(SUCCESS if status == 200 else {}).encode()

            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), FakeGoogle)
    Thread(target=server.serve_forever, daemon=True).start()

    # The app's own settings, but without the waiting.
    fake_client = genai.Client(
        api_key="fake",
        http_options=types.HttpOptions(
            base_url=f"http://127.0.0.1:{server.server_port}",
            retry_options=RETRY_OPTIONS.model_copy(
                update={"initial_delay": 0, "jitter": 0}
            ),
        ),
    )

    def ask(*statuses):
        replies.extend(statuses)

        try:
            text = fake_client.models.generate_content(
                model="any", contents="Hi"
            ).text
        except APIError as error:
            text = f"error {error.code}"

        return text, len(requests)

    yield ask

    server.shutdown()
    server.server_close()


def test_the_app_uses_these_retry_settings():
    assert client._api_client._http_options.retry_options == RETRY_OPTIONS


def test_overloaded_gemini_is_tried_again(ask_fake_google):
    assert ask_fake_google(503, 503, 200) == ("Hello", 3)


def test_retries_stop_after_four_attempts(ask_fake_google):
    assert ask_fake_google(503, 503, 503, 503, 200) == ("error 503", 4)


def test_a_reached_limit_is_not_tried_again(ask_fake_google):
    assert ask_fake_google(429, 200) == ("error 429", 1)
