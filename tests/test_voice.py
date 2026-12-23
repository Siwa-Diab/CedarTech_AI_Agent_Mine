
import io
import wave
import pytest

from types import SimpleNamespace
from unittest.mock import patch

from voice import (
    validate_audio,
    transcribe_audio,
    MAX_AUDIO_SIZE
)


# ==========================================
# HELPER: GENERATE TEST AUDIO
# ==========================================

def create_audio(duration=2, sample_rate=16000):

    buffer = io.BytesIO()

    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)

        frames = int(duration * sample_rate)

        audio.writeframes(b"\x00\x00" * frames)

    return buffer.getvalue()


# ==========================================
# AUDIO VALIDATION TESTS
# ==========================================

def test_valid_audio():

    result = validate_audio(create_audio(2))

    assert result["success"] is True
    assert result["duration"] == 2.0


def test_empty_audio():

    result = validate_audio(b"")

    assert result["success"] is False


def test_invalid_audio_format():

    result = validate_audio(b"invalid audio")

    assert result["success"] is False


def test_invalid_audio_type():

    result = validate_audio("not audio bytes")

    assert result["success"] is False


def test_audio_too_short():

    result = validate_audio(create_audio(0.2))

    assert result["success"] is False
    assert "too short" in result["error"]


def test_audio_too_long():

    result = validate_audio(create_audio(61))

    assert result["success"] is False
    assert "60 seconds" in result["error"]


def test_audio_size_limit():

    audio = b"\x00" * (MAX_AUDIO_SIZE + 1)

    result = validate_audio(audio)

    assert result["success"] is False
    assert "10 MB" in result["error"]


def test_minimum_allowed_duration():

    result = validate_audio(create_audio(0.5))

    assert result["success"] is True


def test_maximum_allowed_duration():

    result = validate_audio(create_audio(60))

    assert result["success"] is True


def test_truncated_audio():

    audio = create_audio(2)[:-100]

    result = validate_audio(audio)

    assert result["success"] is False


# ==========================================
# TRANSCRIPTION TESTS
# ==========================================

@pytest.fixture
def configured_environment(monkeypatch):

    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "mock-test-key"
    )

    monkeypatch.setenv(
        "GEMINI_MODEL",
        "mock-test-model"
    )


def test_invalid_audio_does_not_call_gemini():

    with patch("voice.genai.Client") as client:

        result = transcribe_audio(b"")

        assert result["success"] is False

        client.assert_not_called()


def test_missing_api_key(monkeypatch):

    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False
    )

    with patch("voice.genai.Client") as client:

        result = transcribe_audio(create_audio())

        assert result["success"] is False
        assert "not configured" in result["error"]

        client.assert_not_called()


@pytest.mark.parametrize(
    "transcription",
    [
        "Is the Samsung Galaxy S25 available?",
        "مرحبا، بدي أعرف سعر السامسونغ.",
        "بدي أعمل tracking للـ order CT-1045."
    ]
)
def test_successful_transcription(
    configured_environment,
    transcription
):

    with patch("voice.genai.Client") as client:

        mock_instance = client.return_value

        mock_instance.models.generate_content.return_value = (
            SimpleNamespace(
                text=transcription,
                usage_metadata=SimpleNamespace(
                    total_token_count=120
                )
            )
        )

        result = transcribe_audio(create_audio())

        assert result["success"] is True

        assert result["transcription"] == transcription

        assert result["total_tokens"] == 120

        assert result["duration"] == 2.0

        assert result["response_time"] >= 0

        mock_instance.models.generate_content.assert_called_once()

        mock_instance.close.assert_called_once()


def test_no_speech_detected(configured_environment):

    with patch("voice.genai.Client") as client:

        client.return_value.models.generate_content.return_value = (
            SimpleNamespace(
                text="NO_SPEECH",
                usage_metadata=None
            )
        )

        result = transcribe_audio(create_audio())

        assert result["success"] is False
        assert "No clear speech" in result["error"]


def test_empty_transcription(configured_environment):

    with patch("voice.genai.Client") as client:

        client.return_value.models.generate_content.return_value = (
            SimpleNamespace(
                text="",
                usage_metadata=None
            )
        )

        result = transcribe_audio(create_audio())

        assert result["success"] is False


def test_gemini_service_failure(configured_environment):

    with patch("voice.genai.Client") as client:

        client.return_value.models.generate_content.side_effect = (
            RuntimeError("Simulated Gemini failure")
        )

        result = transcribe_audio(create_audio())

        assert result["success"] is False

        assert "temporarily unavailable" in result["error"]

        assert "text message" in result["error"]

        client.return_value.close.assert_called_once()


def test_missing_usage_metadata(configured_environment):

    with patch("voice.genai.Client") as client:

        client.return_value.models.generate_content.return_value = (
            SimpleNamespace(
                text="Track order CT-1045",
                usage_metadata=None
            )
        )

        result = transcribe_audio(create_audio())

        assert result["success"] is True

        assert result["total_tokens"] == 0
