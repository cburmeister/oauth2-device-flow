"""Tests for the CLI OAuth2 client (Device Flow)."""

from unittest.mock import MagicMock, patch

import pytest

from cli import (
    request_device_code,
    poll_for_token,
    get_user_info,
)


class TestDeviceCode:
    """Tests for device code request."""

    @patch("cli.requests.post")
    def test_requests_device_code(self, mock_post):
        mock_post.return_value.json.return_value = {
            "device_code": "device-123",
            "user_code": "ABCD-1234",
            "verification_uri": "https://example.com/device",
            "expires_in": 600,
            "interval": 5,
        }

        result = request_device_code()

        assert result["device_code"] == "device-123"
        assert result["user_code"] == "ABCD-1234"
        mock_post.assert_called_once()
        call_data = mock_post.call_args[1]["data"]
        assert call_data["client_id"] == "cli-app"
        assert call_data["scope"] == "openid profile"


class TestTokenPolling:
    """Tests for token polling."""

    @patch("cli.time.sleep")
    @patch("cli.time.time")
    @patch("cli.requests.post")
    def test_returns_token_on_success(self, mock_post, mock_time, mock_sleep):
        mock_time.return_value = 0
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "access_token": "token123",
            "token_type": "Bearer",
        }

        result = poll_for_token("device-code")

        assert result["access_token"] == "token123"

    @patch("cli.time.sleep")
    @patch("cli.time.time")
    @patch("cli.requests.post")
    def test_polls_while_pending(self, mock_post, mock_time, mock_sleep):
        mock_time.side_effect = [0, 0, 5, 5, 10]

        pending = MagicMock()
        pending.status_code = 400
        pending.json.return_value = {"error": "authorization_pending"}

        success = MagicMock()
        success.status_code = 200
        success.json.return_value = {"access_token": "token123"}

        mock_post.side_effect = [pending, pending, success]

        result = poll_for_token("device-code", interval=5)

        assert result["access_token"] == "token123"
        assert mock_sleep.call_count == 2

    @patch("cli.time.sleep")
    @patch("cli.time.time")
    @patch("cli.requests.post")
    def test_increases_interval_on_slow_down(self, mock_post, mock_time, mock_sleep):
        mock_time.side_effect = [0, 0, 10]

        slow_down = MagicMock()
        slow_down.status_code = 400
        slow_down.json.return_value = {"error": "slow_down"}

        success = MagicMock()
        success.status_code = 200
        success.json.return_value = {"access_token": "token123"}

        mock_post.side_effect = [slow_down, success]

        poll_for_token("device-code", interval=5)

        # Interval should increase by 5 after slow_down
        mock_sleep.assert_called_with(10)

    @patch("cli.time.sleep")
    @patch("cli.time.time")
    @patch("cli.requests.post")
    def test_raises_on_access_denied(self, mock_post, mock_time, mock_sleep):
        mock_time.return_value = 0
        mock_post.return_value.status_code = 400
        mock_post.return_value.json.return_value = {"error": "access_denied"}

        with pytest.raises(Exception) as excinfo:
            poll_for_token("device-code")

        assert "denied" in str(excinfo.value).lower()

    @patch("cli.time.sleep")
    @patch("cli.time.time")
    @patch("cli.requests.post")
    def test_raises_on_expired(self, mock_post, mock_time, mock_sleep):
        mock_time.side_effect = [0, 400]
        mock_post.return_value.status_code = 400
        mock_post.return_value.json.return_value = {"error": "authorization_pending"}

        with pytest.raises(Exception) as excinfo:
            poll_for_token("device-code", expires_in=300)

        assert "expired" in str(excinfo.value).lower()

    @patch("cli.requests.post")
    def test_sends_correct_grant_type(self, mock_post):
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {"access_token": "token"}

        poll_for_token("device-code-123")

        call_data = mock_post.call_args[1]["data"]
        assert call_data["grant_type"] == "urn:ietf:params:oauth:grant-type:device_code"
        assert call_data["device_code"] == "device-code-123"


class TestUserInfo:
    """Tests for user info retrieval."""

    @patch("cli.requests.get")
    def test_fetches_user_info(self, mock_get):
        mock_get.return_value.json.return_value = {"sub": "user123", "name": "Test"}

        result = get_user_info("token123")

        assert result["sub"] == "user123"
        mock_get.assert_called_once()
        assert "Bearer token123" in mock_get.call_args[1]["headers"]["Authorization"]
