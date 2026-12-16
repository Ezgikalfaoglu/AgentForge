"""LLM clients.  Owner: Berfin (core).

- OpenAICompatibleClient: any OpenAI-compatible API (OpenAI, Groq, OpenRouter, Ollama ...).
- OfflineLLM: deterministic answers from fixtures/offline_demo.json for the labeled offline demo.
- BudgetedLLM: counts tokens and stops the run when the session budget is used up.

Budget rules (CA-07):
- Tokens are the numbers the API reports (prompt + completion), also for answers that turned out
  unusable. Nothing is estimated in live mode.
- The check happens before each call: once the budget is reached no further call is made. The last
  call that crossed the line is still counted, so `used` can end slightly above the budget.
- At BUDGET_WARNING_RATIO of the budget the orchestrator publishes one budget_warning event.

Live client rules (CA-05):
- Network trouble (no connection, HTTP 5xx) is retried NETWORK_RETRIES times with a growing wait.
  A call that already used the whole LLM_TIMEOUT_SECONDS is not repeated. Wrong key, unknown model
  and other refused requests are never retried. Every failure ends as an LLMError whose message
  can be shown to the user.
- A rate limit (HTTP 429) is not a failure of the call: the server says how long to wait (free
  tiers allow only a few thousand tokens per minute, so a project regularly has to pause). The
  client waits as long as the server asks and tries again, for up to RATE_LIMIT_WAIT_SECONDS per
  call. It gives up at once when the server asks for more than that.
- Output length: every call sets max_tokens (LLM_MAX_OUTPUT_TOKENS). Without it some providers stop
  at about 2000 tokens, and for "thinking" models the thinking is counted too, so code answers
  came back cut off (seen live on Groq). LLM_REASONING_EFFORT is passed on only when it is set.
- JSON output: the client asks for response_format=json_object. A provider that does not support it
  is switched to "plain" mode once (the prompt asks for JSON and extract_json() cleans the answer).
- Some providers (Groq) answer HTTP 400 "Failed to generate JSON" / "Failed to validate JSON" when
  the model's JSON is broken. That is the model's mistake, not the network's, so it is raised as
  LLMInvalidOutput: BaseAgent counts it as the one invalid answer it may retry, and the retry for
  that agent is sent in plain mode so the provider cannot reject it the same way.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "offline_demo.json"

NETWORK_RETRIES = 2                 # extra tries after the first one
BACKOFF_SECONDS = (1.0, 2.0)        # wait before retry 1 and retry 2
MAX_RETRY_WAIT_SECONDS = 30.0       # most time one call may spend waiting between network retries
RATE_LIMIT_WAIT_SECONDS = 90.0      # most time one call may spend waiting for a rate limit to clear
RATE_LIMIT_MARGIN_SECONDS = 0.5     # added to the wait the server asks for
MAX_CALL_WAIT_SECONDS = MAX_RETRY_WAIT_SECONDS + RATE_LIMIT_WAIT_SECONDS
BUDGET_WARNING_RATIO = 0.8          # share of the token budget that triggers the budget_warning event
PLAIN_JSON_RULE = ("\n\nAnswer with exactly one JSON object and nothing else: no explanation, "
                   "no Markdown code fences.")
JSON_FAILURE_MARKERS = ("failed to generate json", "failed to validate json", "json_validate_failed")


@dataclass
class LLMResponse:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMClient(Protocol):
    name: str

    def chat(self, agent: str, system: str, user: str) -> LLMResponse: ...


class BudgetExceeded(RuntimeError):
    """The project's token budget is used up. The message is written for the user."""

    def __init__(self, used: int, budget: int):
        super().__init__(f"The token budget for this project is used up: {used} of {budget} tokens. "
                         "No further model calls were made. Try a smaller request or Quick mode, or raise "
                         "TOKEN_BUDGET_QUICK / TOKEN_BUDGET_DEEP in backend/.env.")
        self.used, self.budget = used, budget


class LLMError(RuntimeError):
    """The model API could not give an answer. The message is written for the user."""


class LLMStopped(LLMError):
    """The project was cancelled: no further model call is made (CA-03)."""

    def __init__(self):
        super().__init__("The project was cancelled, so no further model call was made.")


class LLMInvalidOutput(LLMError):
    """The model answered, but not with usable JSON (empty, cut off, or refused by the provider's
    JSON check). BaseAgent treats this like any other invalid answer: one retry, then an error."""

    def __init__(self, message: str, raw: str = "", prompt_tokens: int = 0, completion_tokens: int = 0):
        super().__init__(message)
        self.raw, self.prompt_tokens, self.completion_tokens = raw, prompt_tokens, completion_tokens


def extract_json(text: str) -> str:
    """Returns the JSON object inside a model answer: drops Markdown fences and text around it.
    Valid JSON comes back unchanged; text without an object comes back as it is (and fails to parse)."""
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rsplit("```", 1)[0].strip()
    if not t.startswith("{"):
        start, end = t.find("{"), t.rfind("}")
        if 0 <= start < end:
            t = t[start:end + 1]
    return t


class _FormatUnsupported(Exception):
    """Internal: the provider refused response_format; switch to plain mode."""


class OpenAICompatibleClient:
    def __init__(self, api_key: str, model: str, base_url: str | None = None, timeout: float = 90, *,
                 max_output_tokens: int | None = None, reasoning_effort: str | None = None,
                 client=None, sleep: Callable[[float], None] = time.sleep):
        if client is None:
            from openai import OpenAI  # imported lazily so offline mode needs no network setup

            # max_retries=0: retries are done here, so they are counted, bounded and tested.
            client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=0)
        self._client = client
        self._sleep = sleep
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.max_output_tokens = max_output_tokens or None
        self.reasoning_effort = reasoning_effort or None
        self.name = f"openai-compatible:{model}"
        self.json_mode = True                 # False after the provider refused response_format
        self._plain_once: set[str] = set()    # agents whose next call is sent without response_format
        self.stopped = False                  # set by stop(): no further request is sent (CA-03)

    def stop(self) -> None:
        self.stopped = True

    # ---- public -----------------------------------------------------------------------------
    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        plain = not self.json_mode or agent in self._plain_once
        self._plain_once.discard(agent)
        try:
            try:
                return self._call(system, user, plain)
            except _FormatUnsupported:
                self.json_mode = False
                return self._call(system, user, True)
        except LLMInvalidOutput:
            if not plain:  # only the retry right after a JSON-mode failure goes out in plain mode
                self._plain_once.add(agent)
            raise

    # ---- one call with network retries ----------------------------------------------------------
    def _call(self, system: str, user: str, plain: bool) -> LLMResponse:
        tries, waited, rate_waited = 0, 0.0, 0.0
        while True:
            if self.stopped:  # cancelled while waiting to retry: do not send the request again
                raise LLMStopped()
            try:
                return self._create(system, user, plain)
            except (LLMError, _FormatUnsupported):
                raise
            except Exception as exc:  # noqa: BLE001 - classified below; unknown errors are re-raised
                kind, error, retry_after = self._classify(exc, plain)
                if kind == "unknown":
                    raise
                if kind == "fatal":
                    raise error from exc
                if kind == "rate_limit":
                    wait = (retry_after + RATE_LIMIT_MARGIN_SECONDS) if retry_after is not None else \
                        BACKOFF_SECONDS[-1]
                    if rate_waited + wait > RATE_LIMIT_WAIT_SECONDS:
                        asked = f" The server asked to wait {retry_after:.0f} more seconds." if retry_after else ""
                        raise LLMError(f"{error} Waited {rate_waited:.0f} seconds for it to clear.{asked}") from exc
                    self._sleep(wait)
                    rate_waited += wait
                    continue
                if tries == NETWORK_RETRIES:
                    raise LLMError(f"{error} Tried {tries + 1} times.") from exc
                wait = retry_after if retry_after is not None else BACKOFF_SECONDS[tries]
                wait = max(0.0, min(wait, MAX_RETRY_WAIT_SECONDS - waited))
                self._sleep(wait)
                waited += wait
                tries += 1

    def _create(self, system: str, user: str, plain: bool) -> LLMResponse:
        kwargs: dict = {"model": self.model, "temperature": 0.2}
        if self.max_output_tokens:
            kwargs["max_tokens"] = self.max_output_tokens
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if plain:
            system = system + PLAIN_JSON_RULE
        else:
            kwargs["response_format"] = {"type": "json_object"}
        resp = self._client.chat.completions.create(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}], **kwargs)
        usage = getattr(resp, "usage", None)
        tokens_in = getattr(usage, "prompt_tokens", 0) or 0
        tokens_out = getattr(usage, "completion_tokens", 0) or 0
        choice = resp.choices[0]
        text = choice.message.content or ""
        if getattr(choice, "finish_reason", None) == "length":
            limit = f" of {self.max_output_tokens} tokens (LLM_MAX_OUTPUT_TOKENS)" if self.max_output_tokens else ""
            raise LLMInvalidOutput(f"the answer was cut off at the output limit{limit}, so the JSON is incomplete. "
                                   "Answer more briefly", text, tokens_in, tokens_out)
        if not text.strip():
            raise LLMInvalidOutput("the model returned an empty answer", "", tokens_in, tokens_out)
        return LLMResponse(extract_json(text) if plain else text, tokens_in, tokens_out)

    # ---- errors -----------------------------------------------------------------------------
    def _classify(self, exc: Exception, plain: bool) -> tuple[str, Exception | None, float | None]:
        """-> (kind, error to raise, seconds the server asked us to wait).
        kind: "retry" (network), "rate_limit", "fatal", or "unknown" (not an API error: re-raise as it is)."""
        import openai

        where = self.base_url or "the default OpenAI address"
        if isinstance(exc, openai.APITimeoutError):
            return "fatal", LLMError(f"The model API did not answer within {self.timeout:g} seconds "
                                     "(LLM_TIMEOUT_SECONDS)."), None
        if isinstance(exc, openai.APIConnectionError):
            return "retry", LLMError(f"Could not reach the model API at {where}. Check the internet connection "
                                     "and LLM_BASE_URL."), None
        if not isinstance(exc, openai.APIStatusError):
            return "unknown", None, None

        status = exc.status_code
        detail = _error_text(exc)
        if status == 429:
            return "rate_limit", LLMError("The model API rate limit was reached (HTTP 429). Wait a minute, or use "
                                          "a model or plan with a higher limit."), _retry_after(exc)
        if status >= 500:
            return "retry", LLMError(f"The model API had a server error (HTTP {status})."), _retry_after(exc)
        if status in (401, 403):
            return "fatal", LLMError(f"The model API rejected the API key (HTTP {status}). Check LLM_API_KEY in "
                                     "backend/.env."), None
        if status == 404:
            return "fatal", LLMError(f"Model '{self.model}' was not found at {where} (HTTP 404). Check LLM_MODEL "
                                     "and LLM_BASE_URL."), None
        if status == 413:
            return "fatal", LLMError("The request is larger than the model API accepts in one call or in one "
                                     f"minute (HTTP 413): {detail[:200]}"), None
        if status in (400, 422):
            low = detail.lower()
            if any(m in low for m in JSON_FAILURE_MARKERS):
                return "fatal", LLMInvalidOutput(f"the provider rejected the answer as invalid JSON ({detail[:200]})",
                                                 _failed_generation(exc)), None
            if not plain and ("response_format" in low or "json_object" in low or "json mode" in low):
                return "fatal", _FormatUnsupported(), None
        return "fatal", LLMError(f"The model API refused the request (HTTP {status}): {detail[:300]}"), None


def _error_body(exc) -> dict:
    body = getattr(exc, "body", None)
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        body = body["error"]
    return body if isinstance(body, dict) else {}


def _error_text(exc) -> str:
    body = _error_body(exc)
    parts = [str(body.get("code") or ""), str(body.get("message") or getattr(exc, "message", "") or exc)]
    return ": ".join(p for p in parts if p)


def _failed_generation(exc) -> str:
    return str(_error_body(exc).get("failed_generation") or "")


_TRY_AGAIN = re.compile(r"try again in\s+(?:(\d+)m)?\s*([\d.]+)\s*(ms|s)", re.IGNORECASE)


def _retry_after(exc) -> float | None:
    """Seconds the server asked us to wait: the retry-after header, else "try again in 4.3s" in the message."""
    try:
        return float(exc.response.headers.get("retry-after"))
    except (AttributeError, TypeError, ValueError):
        pass
    found = _TRY_AGAIN.search(_error_text(exc))
    if not found:
        return None
    minutes, number, unit = found.groups()
    return int(minutes or 0) * 60 + float(number) / (1000 if unit.lower() == "ms" else 1)


class OfflineRequestUnsupported(ValueError):
    """The offline demo has no fixed answers for this request (QA-01). The message names the requests it has."""


def offline_fixtures() -> list[dict]:
    """Every fixture in backend/fixtures/offline_*.json, the default to-do demo first.
    Each has "request" (the request it answers) and "match" (phrases that select it)."""
    others = sorted(p for p in FIXTURE.parent.glob("offline_*.json") if p != FIXTURE)
    return [json.loads(p.read_text(encoding="utf-8")) for p in (FIXTURE, *others)]


def offline_requests() -> list[str]:
    """The requests the offline demo can answer, shown by /health and in the refusal message."""
    return [f["request"] for f in offline_fixtures()]


def select_offline_fixture(request: str | None) -> dict:
    """The fixture for `request`: the first whose "match" phrase occurs in the request (case-insensitive).
    No request means the default to-do fixture, which the tests use. An unknown request is refused
    with the list of supported requests, so the demo never shows the code of another project."""
    fixtures = offline_fixtures()
    if request is None:
        return fixtures[0]
    text = " ".join(request.lower().split())
    for fixture in fixtures:
        if any(phrase in text for phrase in fixture.get("match", [])):
            return fixture
    options = "\n".join(f"- {r}" for r in offline_requests())
    raise OfflineRequestUnsupported("The offline demo has fixed answers only for these requests; use one of them, "
                                    f"or set AGENTFORGE_MODE=live for a new request:\n{options}")


class OfflineLLM:
    """Returns fixed JSON per agent for one fixed request, chosen by the request text (QA-01):
    the to-do REST API (backend/fixtures/offline_demo.json, the default) or the book library REST API
    of the demo script (offline_book_library.json, built from a real live run).

    Each first code version has two real bugs, so the offline demo shows a failing test run,
    one fix round and a passing run. Used only for the clearly labeled offline demo and for tests.
    """

    name = "offline-demo"

    def __init__(self, request: str | None = None) -> None:
        self.data = select_offline_fixture(request)
        self.request = self.data["request"]

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        d = self.data
        if agent == "developer":
            out = d["developer_fix"] if "FAILED TESTS" in user else d["developer"]
        elif agent in d:
            out = d[agent]
        else:
            raise ValueError(f"Offline demo has no answer for agent '{agent}'")
        text = json.dumps(out)
        return LLMResponse(text, (len(system) + len(user)) // 4, len(text) // 4)


class BudgetedLLM:
    def __init__(self, inner: LLMClient, budget_tokens: int):
        self.inner = inner
        self.name = inner.name
        self.budget = budget_tokens
        self.used = 0
        self.used_in = 0
        self.used_out = 0
        self.stopped = False

    @property
    def remaining(self) -> int:
        return max(0, self.budget - self.used)

    @property
    def warning_reached(self) -> bool:
        """True from BUDGET_WARNING_RATIO of the budget on (a budget of 0 or less never warns)."""
        return self.budget > 0 and self.used >= self.budget * BUDGET_WARNING_RATIO

    def stop(self) -> None:
        """Refuse every later call (CA-03, cancel). A request already sent cannot be taken back; the
        client is told too, so it does not retry one."""
        self.stopped = True
        if hasattr(self.inner, "stop"):
            self.inner.stop()

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        if self.stopped:
            raise LLMStopped()
        if self.used >= self.budget:
            raise BudgetExceeded(self.used, self.budget)
        try:
            resp = self.inner.chat(agent, system, user)
        except LLMInvalidOutput as exc:  # an unusable answer still cost tokens
            self._count(exc.prompt_tokens, exc.completion_tokens)
            raise
        self._count(resp.prompt_tokens, resp.completion_tokens)
        return resp

    def _count(self, tokens_in: int, tokens_out: int) -> None:
        self.used_in += tokens_in
        self.used_out += tokens_out
        self.used = self.used_in + self.used_out


def make_llm(settings, request: str | None = None) -> LLMClient:
    """The client for one project. In offline mode `request` picks the fixture (OfflineRequestUnsupported
    when there is none for it); in live mode it is not needed."""
    if settings.mode == "offline":
        return OfflineLLM(request)
    if not settings.llm_api_key:
        raise RuntimeError("AGENTFORGE_MODE=live needs LLM_API_KEY in backend/.env")
    return OpenAICompatibleClient(settings.llm_api_key, settings.llm_model, settings.llm_base_url,
                                  settings.llm_timeout_seconds,
                                  max_output_tokens=getattr(settings, "llm_max_output_tokens", None),
                                  reasoning_effort=getattr(settings, "llm_reasoning_effort", None))
