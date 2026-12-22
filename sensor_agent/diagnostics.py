"""Translate model failures to safe operator messages without echoing payloads."""

import re

import httpx
from google.genai.errors import APIError

_TIMEOUT = (TimeoutError, httpx.TimeoutException)
_TRANSPORT = (ConnectionError, httpx.TransportError)
try:
    import httpx2  # Optional alternate transport used by the Gen AI SDK.
except ImportError:
    pass
else:
    _TIMEOUT += (httpx2.TimeoutException,)
    _TRANSPORT += (httpx2.TransportError,)

# The SDK raises APIError for HTTP failures. ADK can also return an error
# code in a completed model response, without an HTTP failure.
_STATUS_HINTS = {
    "INVALID_ARGUMENT": "Check the request, model settings and tool definitions.",
    "FAILED_PRECONDITION": "Check the API and project configuration.",
    "UNAUTHENTICATED": "Check the local API credentials.",
    "PERMISSION_DENIED": "Check project and model access.",
    "NOT_FOUND": "Check the configured model ID and API version.",
    "RATE_LIMIT_EXCEEDED": "Wait and check request and token limits.",
    "QUOTA_EXCEEDED": "Check the remaining quota and reset time.",
    "TOO_MANY_REQUESTS": "Wait before retrying.",
    "RESOURCE_EXHAUSTED": "Check rate limits and remaining quota before retrying.",
    "INTERNAL": "The service reported an internal error. Try again later.",
    "BAD_GATEWAY": "A gateway failed. Try again later.",
    "UNAVAILABLE": "Service unavailable. Try again later.",
    "DEADLINE_EXCEEDED": "The request exceeded its deadline. Check latency and request size.",
    "MALFORMED_FUNCTION_CALL": "The model produced an invalid tool call. Review the tool schema.",
    "UNEXPECTED_TOOL_CALL": "Check the registered tools and requested operation.",
    "MODEL_RETURNED_NO_CONTENT": "The model returned no usable content.",
    "MAX_TOKENS": "The model reached its output limit.",
    "SAFETY": "Review the request for content restrictions.",
}
_HTTP_HINTS = {
    400: "INVALID_ARGUMENT", 401: "UNAUTHENTICATED", 403: "PERMISSION_DENIED",
    404: "NOT_FOUND", 429: "RESOURCE_EXHAUSTED", 500: "INTERNAL",
    502: "BAD_GATEWAY", 503: "UNAVAILABLE", 504: "DEADLINE_EXCEEDED",
}


def model_diagnostic(status=None, *, error=None, message=None):
    """Show only recognized fields. Never include a raw URL, message or exception."""
    code = None
    if isinstance(error, APIError):
        code, status, message = error.code, error.status, error.message
    elif isinstance(error, ImportError):
        return "IMPORT_ERROR. Check the Python environment and installed dependencies."
    elif isinstance(error, ValueError) and error.args and isinstance(error.args[0], str):
        if error.args[0].startswith(("No API key was provided.", "Missing key inputs argument!")):
            return "MISSING_API_KEY. Check the local API key configuration and restart ADK."
    elif isinstance(error, _TIMEOUT):
        return "TIMEOUT. Check connectivity and try again later."
    elif isinstance(error, _TRANSPORT):
        return "TRANSPORT_ERROR. Check connectivity and the local network configuration."
    if isinstance(status, str) and re.fullmatch(r"[45][0-9]{2}", status):
        code = int(status) if code is None else code
    if type(code) is not int or not 400 <= code <= 599:
        code = None
    if isinstance(status, str):
        status = status.upper()
    if not isinstance(status, str) or status not in _STATUS_HINTS:
        status = None
    if not code and not status:
        return "No recognized model status. Inspect the local ADK terminal privately."

    labels = [f"HTTP {code}"] if code else []
    if status:
        labels.append(status)
    # A numeric status can suggest an action, but never invent a provider label.
    hint = _STATUS_HINTS.get(status or _HTTP_HINTS.get(code), "Check the API error code.")
    if (code == 503 or status == "UNAVAILABLE") and isinstance(message, str):
        if "experiencing high demand" in message.lower():
            hint = "The service reports high demand. Try again later."
    if isinstance(error, APIError) and code in (429, 503):
        headers = getattr(error.response, "headers", {})
        delay = headers.get("Retry-After")
        if isinstance(delay, str) and re.fullmatch(r"[0-9]{1,6}", delay):
            hint += f" Server requested a wait of {int(delay)} seconds."
    return f"{' '.join(labels)}. {hint}"
