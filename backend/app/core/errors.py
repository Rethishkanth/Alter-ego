class AppError(Exception):
    code: str = "INTERNAL"
    http_status: int = 500
    retryable: bool = True
    user_message: str = "Something went wrong on our side."

    def __init__(self, user_message: str | None = None, *, detail: str | None = None):
        super().__init__(detail or user_message or self.user_message)
        if user_message:
            self.user_message = user_message
        self.detail = detail          # for server logs only, never returned to clients


class LLMUnavailable(AppError):
    code, http_status, retryable = "LLM_UNAVAILABLE", 503, True
    user_message = "Your twin's brain is still waking up. Try again in a moment."


class LLMBadOutput(AppError):
    code, http_status, retryable = "LLM_BAD_OUTPUT", 503, True
    user_message = "Your twin got tongue-tied. Try asking again."


class InvalidUpload(AppError):
    code, http_status, retryable = "INVALID_UPLOAD", 400, False
    user_message = "That file doesn't look like a Takeout export (.zip or .json)."


class UnsupportedFormat(AppError):
    code, http_status, retryable = "UNSUPPORTED_FORMAT", 400, False
    user_message = "We need the JSON version of your watch history. In Takeout, choose JSON instead of HTML."


class TooLarge(AppError):
    code, http_status, retryable = "TOO_LARGE", 413, False
    user_message = "That file is too large."


class EmptyHistory(AppError):
    code, http_status, retryable = "EMPTY_HISTORY", 422, False
    user_message = "No watched videos found. Your history may be paused or empty."


class SessionInvalid(AppError):
    code, http_status, retryable = "SESSION_INVALID", 401, False
    user_message = "Your session expired. Start again."


class NotFound(AppError):
    code, http_status, retryable = "NOT_FOUND", 404, False
    user_message = "Not found."


class NotReady(AppError):
    code, http_status, retryable = "NOT_READY", 409, True
    user_message = "Your twin isn't ready yet."


class JobRunning(AppError):
    code, http_status, retryable = "JOB_RUNNING", 409, True
    user_message = "An analysis is already running."


class DBUnavailable(AppError):
    code, http_status, retryable = "DB_UNAVAILABLE", 503, True
    user_message = "The database is not reachable."


class EmbedderUnavailable(AppError):
    code, http_status, retryable = "EMBEDDER_UNAVAILABLE", 503, True
    user_message = "The embedding model is not available."


class EmbeddingFailed(AppError):
    code, http_status, retryable = "EMBEDDING_FAILED", 500, True
    user_message = "We could not index your videos. Try again."


class STTUnavailable(AppError):
    code, http_status, retryable = "STT_UNAVAILABLE", 503, True
    user_message = "Voice input is off; type instead."


class NoSpeech(AppError):
    code, http_status, retryable = "NO_SPEECH", 422, False
    user_message = "Didn't catch that, try again or type."


class InvalidAudio(AppError):
    code, http_status, retryable = "INVALID_AUDIO", 400, False
    user_message = "That audio could not be read."


class TTSUnavailable(AppError):
    code, http_status, retryable = "TTS_UNAVAILABLE", 503, True
    user_message = "Voice playback is not available."
