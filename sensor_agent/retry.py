"""One retry loop around a Gemini request, outside the ADK tool loop."""

from asyncio import sleep
from contextlib import aclosing
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import logging
from random import random

from google.adk.models.google_llm import Gemini
from google.genai import types
from google.genai.errors import APIError

from .diagnostics import model_diagnostic

RETRYABLE = frozenset({500, 502, 503, 504})
BACKOFF = (2, 4, 8, 16)
MAX_TOTAL_WAIT = 60
logger = logging.getLogger(__name__)


def _retry_after(error):
    """Minimum wait in seconds. Never shorten a valid server delay."""
    headers = getattr(error.response, "headers", None) or {}
    value = headers.get("Retry-After")
    if not isinstance(value, str):
        return 0
    value = value.strip()
    if value.isascii() and value.isdigit():
        return float(value)
    try:
        until = parsedate_to_datetime(value)
        return max(0, (until - datetime.now(timezone.utc)).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return 0


class RetryStopped(Exception):
    """Pass only safe diagnostics and retry accounting to the error callback."""

    def __init__(self, error, retries, reason):
        super().__init__(f"{model_diagnostic(error=error)} {reason}")
        self.retries = retries


class RetryingGemini(Gemini):
    """Keep the request, tools and session intact when the service is busy."""

    async def generate_content_async(self, llm_request, stream=False):
        retries = []
        emitted = False
        while True:
            # ADK prepares contents and headers in place. Copy the mutable inputs,
            # keeping tool instances out of the copy and out of the retry loop.
            request = llm_request.model_copy(update={
                "contents": list(llm_request.contents),
                "config": llm_request.config.model_copy(deep=True),
            })
            # Per-request options take precedence over the client defaults.
            if request.config.http_options is not None:
                request.config.http_options.retry_options = types.HttpRetryOptions(attempts=1)
            try:
                async with aclosing(super().generate_content_async(request, stream=stream)) as responses:
                    async for response in responses:
                        emitted = True
                        if retries:
                            response.custom_metadata = {
                                **(response.custom_metadata or {}), "sensor_retries": retries,
                            }
                        yield response
                return
            except Exception as error:
                # A replay after a partial response could duplicate streamed output.
                if emitted or not isinstance(error, APIError) or error.code not in RETRYABLE:
                    if retries and not emitted:
                        raise RetryStopped(error, retries, "Automatic retries stopped.") from None
                    raise
                if len(retries) == len(BACKOFF):
                    raise RetryStopped(error, retries, "Automatic retry limit reached.") from None
                wait = max(_retry_after(error), BACKOFF[len(retries)] + random())
                if sum(r["wait_seconds"] for r in retries) + wait > MAX_TOTAL_WAIT:
                    raise RetryStopped(error, retries, "Requested delay exceeds the wait budget.") from None
                code = error.code

            logger.warning("Gemini HTTP %d. Retry %d of %d in %.2f seconds.",
                           code, len(retries) + 1, len(BACKOFF), wait)
            await sleep(wait)
            retries.append({"http_status": code, "wait_seconds": wait})


def gemini_model(name):
    # Disable the SDK's own retry layer so delays and attempt limits cannot multiply.
    return RetryingGemini(model=name, retry_options=types.HttpRetryOptions(attempts=1))
