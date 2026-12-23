"""Tests for the workflows in ``streams_funcs``: what happens around sending."""

from types import SimpleNamespace
from unittest.mock import patch

from streams_funcs import regular_fetch_and_message, test_fetch_and_message

# pytest would collect the imported workflow as a test because of its name.
test_fetch_and_message.__test__ = False

# One author and one new article, as ``fetch_from_json`` returns them.
AUTHORS = [("Alice", "A1")]
ARTICLES = [
    {
        "title": "Title1",
        "authors": "Alice",
        "abstract": "A",
        "year": "2023",
        "num_citations": 2,
        "journal": "Journal1",
        "pub_url": "url1",
    }
]


def _args():
    """Return the arguments the workflows read."""
    return SimpleNamespace(temp_cache_path="temp", cache_path="cache")


@patch("streams_funcs.confirm_temp_cache")
@patch("slack_bot.get_user_id_by_name", return_value=None)
@patch("slack_bot.get_channel_id_by_name", return_value=None)
@patch("streams_funcs.fetch_from_json", return_value=(AUTHORS, ARTICLES))
def test_regular_run_with_an_unknown_recipient_keeps_the_cache(
    mock_fetch, mock_channel, mock_user, mock_confirm, caplog
):
    # A mistyped channel name: nothing can be sent. The run must end with the
    # error in the log (it used to stop with a TypeError) and must not move the
    # fetched publications into the cache, so the next run reports them again.
    regular_fetch_and_message(_args(), "no-such-channel", "token")

    mock_confirm.assert_not_called()
    assert "is not a valid channel or user" in caplog.text
    assert "Cache was not updated" in caplog.text


@patch("streams_funcs.confirm_temp_cache")
@patch("slack_bot._send_message_to_channel", return_value={"ok": True})
@patch("slack_bot.get_channel_id_by_name", return_value="C1")
@patch("streams_funcs.fetch_from_json", return_value=(AUTHORS, ARTICLES))
def test_regular_run_that_sends_everything_confirms_the_cache(
    mock_fetch, mock_channel, mock_send, mock_confirm
):
    # The ordinary case stays as it was: every message sent, cache confirmed.
    regular_fetch_and_message(_args(), "general", "token")

    # the authors list, the heading and the one article
    assert mock_send.call_count == 3
    mock_confirm.assert_called_once_with("temp", "cache")


@patch("slack_bot.get_user_id_by_name", return_value=None)
@patch("slack_bot.get_channel_id_by_name", return_value=None)
@patch("streams_funcs.fetch_from_json", return_value=(AUTHORS, ARTICLES))
def test_test_run_with_an_unknown_recipient_reports_the_problem(
    mock_fetch, mock_channel, mock_user, caplog
):
    # The test workflow reads response["error"]: it must get one.
    test_fetch_and_message(_args(), "no-such-channel", "token")

    assert "There was a problem sending one or more test messages" in caplog.text
