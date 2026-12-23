"""The web interface answers only this machine's own pages and never shows the Slack token.

The interface has no login, edits ``slack.config`` (the API token) and can start
the workflow, so three things keep it private: it listens on the loopback
address, it refuses requests addressed to another name or sent by another site,
and it never writes the stored token into a page.
"""

import configparser
import importlib
import json
import sys

import pytest

TOKEN = "xoxb-test-0000-secret"


@pytest.fixture
def gui(tmp_path, monkeypatch):
    """Import ``gui`` in an empty folder with its own settings and Slack config.

    ``gui`` reads ``settings.json`` from the working directory when it is
    imported, so each test gets a fresh import inside ``tmp_path``.
    """

    # A Slack config holding a token the tests can look for in responses.
    slack_config = configparser.ConfigParser()
    slack_config["slack"] = {
        "api_token": TOKEN,
        "channel_name": "papers",
        "workspace": "lab",
    }
    with open(tmp_path / "slack.config", "w", encoding="utf-8") as fh:
        slack_config.write(fh)
    # Settings that keep every file inside the temporary folder.
    settings = {
        "authors_db": str(tmp_path / "authors.db"),
        "publications_db": str(tmp_path / "publications.db"),
        "slack_config_path": str(tmp_path / "slack.config"),
        "api_call_delay": "1.0",
    }
    (tmp_path / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    # A fresh import, so the module-level settings come from the files above.
    sys.modules.pop("gui", None)
    module = importlib.import_module("gui")
    yield module
    sys.modules.pop("gui", None)


def _stored_token(gui):
    """Return the API token currently saved in the Slack config file."""

    config = configparser.ConfigParser()
    config.read(gui.settings["slack_config_path"], encoding="utf-8")
    return config["slack"]["api_token"]


def test_the_page_never_contains_the_stored_token(gui):
    page = gui.app.test_client().get("/")
    assert page.status_code == 200
    assert TOKEN not in page.get_data(as_text=True)
    # The other Slack values are still shown for editing.
    assert 'name="slack_channel_name" value="papers"' in page.get_data(as_text=True)


def test_saving_settings_with_an_empty_token_field_keeps_the_token(gui):
    client = gui.app.test_client()
    saved = client.post(
        "/update-settings",
        data={"slack_api_token": "", "slack_channel_name": "new-channel"},
    )
    assert saved.status_code == 302
    assert _stored_token(gui) == TOKEN
    assert gui.slack_settings["channel_name"] == "new-channel"


def test_a_new_token_typed_into_the_form_replaces_the_stored_one(gui):
    client = gui.app.test_client()
    client.post("/update-settings", data={"slack_api_token": " xoxb-new-token "})
    assert _stored_token(gui) == "xoxb-new-token"
    assert "xoxb-new-token" not in client.get("/").get_data(as_text=True)


@pytest.mark.parametrize(
    "host",
    [
        "localhost:5000",
        "127.0.0.1:5000",
        "[::1]:5000",
        "192.168.1.20:5000",
        "localhost",
    ],
)
def test_requests_addressed_to_this_machine_are_served(gui, host):
    assert gui.app.test_client().get("/", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize(
    "host", ["evil.example:5000", "localhost.evil.example", "evil.example", ""]
)
def test_requests_addressed_to_another_name_are_refused(gui, host):
    # A page whose name was re-pointed at 127.0.0.1 (DNS rebinding) still sends its own name.
    assert gui.app.test_client().get("/", headers={"Host": host}).status_code == 403


@pytest.mark.parametrize(
    "origin", ["https://evil.example", "http://localhost:8000", "null"]
)
def test_a_form_sent_by_another_site_changes_nothing(gui, origin):
    client = gui.app.test_client()
    sent = client.post(
        "/update-settings",
        data={"slack_api_token": "xoxb-attacker", "slack_channel_name": "attacker"},
        headers={"Host": "localhost:5000", "Origin": origin},
    )
    assert sent.status_code == 403
    assert (
        _stored_token(gui) == TOKEN and gui.slack_settings["channel_name"] == "papers"
    )


def test_the_pages_own_forms_and_scripts_without_an_origin_still_work(gui):
    client = gui.app.test_client()
    own = client.post(
        "/update-settings",
        data={"slack_channel_name": "from-the-page"},
        headers={"Host": "localhost:5000", "Origin": "http://localhost:5000"},
    )
    script = client.post("/update-settings", data={"slack_workspace": "from-curl"})
    assert own.status_code == 302 and script.status_code == 302
    assert gui.slack_settings["channel_name"] == "from-the-page"
    assert gui.slack_settings["workspace"] == "from-curl"


def test_the_server_listens_on_the_loopback_address_unless_told_otherwise(
    gui, monkeypatch
):
    monkeypatch.delenv("GUI_HOST", raising=False)
    assert gui.listen_host() == "127.0.0.1"
    monkeypatch.setenv("GUI_HOST", "0.0.0.0")
    assert gui.listen_host() == "0.0.0.0"
