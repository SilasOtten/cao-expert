"""De client mag nooit buiten /chat, /cao of /login navigeren."""
from unittest.mock import MagicMock

import pytest

from cao_eval.client import CaoExpertClient, ScopeViolation
from cao_eval.config import Settings


def _make_client(url: str) -> CaoExpertClient:
    settings = Settings(cao_expert_url="https://cao-expert.akorda.nl")
    client = CaoExpertClient(settings=settings)
    page = MagicMock()
    page.url = url
    client._page = page
    return client


@pytest.mark.parametrize(
    "url",
    [
        "https://cao-expert.akorda.nl/chat",
        "https://cao-expert.akorda.nl/chat/abc123",
        "https://cao-expert.akorda.nl/cao/metalektro",
        "https://cao-expert.akorda.nl/login",
        "https://cao-expert.akorda.nl/",
    ],
)
def test_in_scope_urls(url):
    client = _make_client(url)
    client._assert_in_scope()


@pytest.mark.parametrize(
    "url",
    [
        "https://cao-expert.akorda.nl/admin",
        "https://cao-expert.akorda.nl/settings",
        "https://cao-expert.akorda.nl/users",
        "https://cao-expert.akorda.nl/system-prompt",
        "https://cao-expert.akorda.nl/test-users",
        "https://cao-expert.akorda.nl/dashboard",
        "https://evil.example.com/chat",
    ],
)
def test_out_of_scope_urls_raise(url):
    client = _make_client(url)
    with pytest.raises(ScopeViolation):
        client._assert_in_scope()
