"""CA-05: the live client against a fake API (no network, no key)."""
import json
from types import SimpleNamespace

import httpx
import openai
import pytest
from pydantic import BaseModel, Field, model_validator

from backend.agents.base import AgentOutputError, BaseAgent
from backend.config import Settings
from backend.core.llm import (BudgetedLLM, LLMError, LLMInvalidOutput, LLMResponse, OpenAICompatibleClient,
                              extract_json, make_llm)

REQ = httpx.Request("POST", "https://api.example/v1/chat/completions")
KEY = "sk-test-secret-123"


def answer(text='{"ok": true}', finish="stop", tokens=(11, 7)):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)],
                           usage=SimpleNamespace(prompt_tokens=tokens[0], completion_tokens=tokens[1]))


def status_error(code, message="nope", body=None, headers=None):
    cls = {400: openai.BadRequestError, 401: openai.AuthenticationError, 404: openai.NotFoundError,
           413: openai.APIStatusError, 422: openai.UnprocessableEntityError,
           429: openai.RateLimitError}.get(code, openai.InternalServerError)
    body = body if body is not None else {"message": message, "type": "invalid_request_error"}
    return cls(message, response=httpx.Response(code, request=REQ, headers=headers or {}), body=body)


# The real body Groq returned in a live run on 6 Dec 2026 (failed_generation was empty).
GROQ_JSON_ERROR = dict(code=400, message="Failed to validate JSON. Please adjust your prompt. See "
                                         "'failed_generation' for more details.",
                       body={"message": "Failed to validate JSON. Please adjust your prompt. See "
                                        "'failed_generation' for more details.",
                             "type": "invalid_request_error", "code": "json_validate_failed",
                             "failed_generation": ""})


class FakeAPI:
    """Stands in for the OpenAI SDK client: each call takes the next scripted item."""

    def __init__(self, *script):
        self.script, self.calls = list(script), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.script.pop(0) if self.script else answer()
        if isinstance(item, Exception):
            raise item
        return item


def client(*script, base_url="https://api.example/v1"):
    api, sleeps = FakeAPI(*script), []
    c = OpenAICompatibleClient(KEY, "test-model", base_url, timeout=90, client=api, sleep=sleeps.append)
    return c, api, sleeps


# ---- network retries ------------------------------------------------------------------------------
def test_connection_error_is_retried_twice_with_a_growing_wait():
    c, api, sleeps = client(openai.APIConnectionError(request=REQ), openai.APIConnectionError(request=REQ), answer())
    resp = c.chat("analyst", "sys", "user")
    assert resp == LLMResponse('{"ok": true}', 11, 7)
    assert len(api.calls) == 3 and sleeps == [1.0, 2.0]


def test_connection_error_three_times_ends_with_a_clear_message():
    c, api, sleeps = client(*[openai.APIConnectionError(request=REQ)] * 3)
    with pytest.raises(LLMError) as err:
        c.chat("analyst", "sys", "user")
    msg = str(err.value)
    assert "Could not reach the model API at https://api.example/v1" in msg and "Tried 3 times" in msg
    assert len(api.calls) == 3 and len(sleeps) == 2  # 1 call + 2 retries, never more
    assert not isinstance(err.value, LLMInvalidOutput)


# A real Groq free-tier answer (organization id shortened): the wait is in the message, not always in a header.
GROQ_RATE_LIMIT = ("Rate limit reached for model `openai/gpt-oss-20b` in organization `org_x` service tier "
                   "`on_demand` on tokens per minute (TPM): Limit 8000, Used 7425, Requested 1154. "
                   "Please try again in 4.342499999s. Need more tokens? Upgrade to Dev Tier today")


def rate_limit(retry_after=None, message="slow down"):
    headers = {"retry-after": str(retry_after)} if retry_after is not None else {}
    return status_error(429, message, {"message": message, "type": "tokens", "code": "rate_limit_exceeded"}, headers)


def test_rate_limit_waits_as_long_as_the_server_asks_and_then_goes_through():
    c, api, sleeps = client(rate_limit(7), rate_limit(5), rate_limit(6), rate_limit(4), answer())
    assert c.chat("qa", "sys", "user").text == '{"ok": true}'
    assert sleeps == [7.5, 5.5, 6.5, 4.5]  # more than two retries: a rate limit is a pause, not a failure
    assert len(api.calls) == 5


def test_rate_limit_wait_is_read_from_the_message_when_there_is_no_header():
    c, _, sleeps = client(rate_limit(message=GROQ_RATE_LIMIT), answer())
    c.chat("developer", "sys", "user")
    assert sleeps == [pytest.approx(4.8425)]


@pytest.mark.parametrize("text, seconds", [("Please try again in 4.3s.", 4.3), ("try again in 750ms", 0.75),
                                           ("Please try again in 1m12.5s", 72.5), ("no hint here", None)])
def test_wait_hint_in_the_message(text, seconds):
    c, _, sleeps = client(rate_limit(message=text), answer())
    c.chat("qa", "sys", "user")
    assert sleeps == [pytest.approx(seconds + 0.5)] if seconds else sleeps == [2.0]


def test_rate_limit_that_does_not_clear_in_time_is_explained():
    c, api, sleeps = client(*[rate_limit(20)] * 10)
    with pytest.raises(LLMError) as err:
        c.chat("qa", "sys", "user")
    msg = str(err.value)
    assert "rate limit was reached (HTTP 429)" in msg and "Waited 82 seconds" in msg
    assert sleeps == [20.5] * 4 and len(api.calls) == 5  # 4 waits fit into 90 s, the fifth would not
    assert "org_" not in msg  # the provider's account details stay out of the message


def test_rate_limit_that_asks_for_too_long_gives_up_at_once():
    c, api, sleeps = client(rate_limit(600))
    with pytest.raises(LLMError, match="asked to wait 600 more seconds"):
        c.chat("qa", "sys", "user")
    assert sleeps == [] and len(api.calls) == 1


def test_request_too_large_is_not_retried():
    c, api, sleeps = client(status_error(413, "Request too large for model: Limit 8000, Requested 9500"))
    with pytest.raises(LLMError, match=r"larger than the model API accepts.*Requested 9500"):
        c.chat("developer", "sys", "user")
    assert len(api.calls) == 1 and sleeps == []


def test_rate_limit_and_network_errors_are_counted_separately():
    c, api, sleeps = client(rate_limit(3), openai.APIConnectionError(request=REQ), rate_limit(3),
                            openai.APIConnectionError(request=REQ), answer())
    assert c.chat("qa", "sys", "user").text == '{"ok": true}'
    assert sleeps == [3.5, 1.0, 3.5, 2.0]


def test_server_error_is_retried():
    c, api, sleeps = client(status_error(503), answer())
    assert c.chat("qa", "sys", "user").text and len(api.calls) == 2 and sleeps == [1.0]


def test_a_call_that_used_the_whole_time_limit_is_not_repeated():
    c, api, sleeps = client(openai.APITimeoutError(request=REQ))
    with pytest.raises(LLMError, match=r"did not answer within 90 seconds \(LLM_TIMEOUT_SECONDS\)"):
        c.chat("developer", "sys", "user")
    assert len(api.calls) == 1 and sleeps == []


@pytest.mark.parametrize("code, expected", [(401, "rejected the API key (HTTP 401). Check LLM_API_KEY"),
                                            (404, "Model 'test-model' was not found"),
                                            (400, "refused the request (HTTP 400): nope")])
def test_requests_that_cannot_succeed_are_not_retried(code, expected):
    c, api, sleeps = client(status_error(code))
    with pytest.raises(LLMError) as err:
        c.chat("analyst", "sys", "user")
    assert expected in str(err.value) and KEY not in str(err.value)
    assert len(api.calls) == 1 and sleeps == []


def test_unknown_errors_are_not_swallowed():
    c, _, _ = client(KeyError("bug in our code"))
    with pytest.raises(KeyError):
        c.chat("analyst", "sys", "user")


# ---- JSON output ----------------------------------------------------------------------------------
def test_json_mode_is_requested_by_default():
    c, api, _ = client(answer())
    c.chat("analyst", "sys", "user")
    assert api.calls[0]["response_format"] == {"type": "json_object"} and api.calls[0]["model"] == "test-model"
    assert api.calls[0]["messages"][0]["content"] == "sys"


@pytest.mark.parametrize("code", [400, 422])
def test_provider_without_response_format_falls_back_to_plain_json(code):
    c, api, sleeps = client(status_error(code, "response_format is not supported by this model"),
                            answer('Here you go:\n```json\n{"a": 1}\n```'), answer('{"b": 2}'))
    assert c.chat("analyst", "sys", "user").text == '{"a": 1}'
    assert "response_format" in api.calls[0] and "response_format" not in api.calls[1]
    assert "exactly one JSON object" in api.calls[1]["messages"][0]["content"]
    assert sleeps == []  # a capability switch, not a network retry
    c.chat("architect", "sys", "user")  # the client remembers: no second refusal
    assert "response_format" not in api.calls[2] and len(api.calls) == 3


@pytest.mark.parametrize("message", ["Failed to generate JSON. Please adjust your prompt.",
                                     "Failed to validate JSON. Please adjust your prompt."])
def test_provider_json_failure_is_an_invalid_answer_not_a_network_error(message):
    body = {"message": message, "type": "invalid_request_error", "failed_generation": '{"summary": "broken'}
    c, api, sleeps = client(status_error(400, message, body), answer('{"fixed": true}'), answer(), answer())
    with pytest.raises(LLMInvalidOutput) as err:
        c.chat("architect", "sys", "user")
    assert "invalid JSON" in str(err.value) and err.value.raw == '{"summary": "broken'
    assert len(api.calls) == 1 and sleeps == []  # not retried here: BaseAgent owns the single retry

    c.chat("analyst", "sys", "user")              # another agent is not affected
    assert "response_format" in api.calls[1]
    c.chat("architect", "sys", "user")            # the retry for the same agent goes out in plain mode
    assert "response_format" not in api.calls[2]
    c.chat("architect", "sys", "user")            # and only that one call
    assert "response_format" in api.calls[3]


def test_plain_mode_flag_does_not_stick_when_the_retry_fails_too():
    c, api, _ = client(status_error(**GROQ_JSON_ERROR), answer(""), answer())
    for _ in range(2):  # first answer refused by the provider, plain retry comes back empty
        with pytest.raises(LLMInvalidOutput):
            c.chat("architect", "sys", "user")
    assert "response_format" not in api.calls[1]
    c.chat("architect", "sys", "user")  # a later, unrelated call is back in JSON mode
    assert "response_format" in api.calls[2]


def test_provider_json_failure_is_recognised_by_its_error_code_alone():
    body = {"error": {"message": "bad output", "code": "json_validate_failed"}}
    c, _, _ = client(status_error(400, "bad output", body))
    with pytest.raises(LLMInvalidOutput):
        c.chat("analyst", "sys", "user")


@pytest.mark.parametrize("resp, text", [(answer(""), "empty answer"), (answer('{"a": [1, 2', finish="length"), "cut off")])
def test_empty_or_cut_off_answers_are_invalid_and_their_tokens_still_count(resp, text):
    c, _, _ = client(resp)
    budgeted = BudgetedLLM(c, 1000)
    with pytest.raises(LLMInvalidOutput, match=text):
        budgeted.chat("developer", "sys", "user")
    assert (budgeted.used_in, budgeted.used_out, budgeted.used) == (11, 7, 18)


@pytest.mark.parametrize("raw, clean", [
    ('{"a": 1}', '{"a": 1}'),
    ('  {"a": 1}\n', '{"a": 1}'),
    ('```json\n{"a": 1}\n```', '{"a": 1}'),
    ('```\n{"a": 1}\n```', '{"a": 1}'),
    ('Sure! Here is the JSON:\n{"a": {"b": "}"}}\nHope it helps.', '{"a": {"b": "}"}}'),
    ("no json here", "no json here"),
    ("", ""),
])
def test_extract_json(raw, clean):
    assert extract_json(raw) == clean


# ---- output length ----------------------------------------------------------------------------------
def test_output_limit_and_reasoning_effort_are_sent_only_when_set():
    c, api, _ = client(answer())
    c.chat("developer", "sys", "user")
    assert "max_tokens" not in api.calls[0] and "reasoning_effort" not in api.calls[0]

    api2 = FakeAPI(answer(), answer())
    c2 = OpenAICompatibleClient(KEY, "test-model", client=api2, max_output_tokens=6000, reasoning_effort="low")
    c2.chat("developer", "sys", "user")
    assert api2.calls[0]["max_tokens"] == 6000 and api2.calls[0]["reasoning_effort"] == "low"


def test_cut_off_answer_names_the_limit():
    api = FakeAPI(answer('{"files": [', finish="length"))
    c = OpenAICompatibleClient(KEY, "test-model", client=api, max_output_tokens=6000)
    with pytest.raises(LLMInvalidOutput, match=r"cut off at the output limit of 6000 tokens \(LLM_MAX_OUTPUT_TOKENS\)"):
        c.chat("developer", "sys", "user")


def test_real_groq_json_error_body_is_an_invalid_answer():
    c, _, _ = client(status_error(**GROQ_JSON_ERROR))
    with pytest.raises(LLMInvalidOutput, match="json_validate_failed"):
        c.chat("architect", "sys", "user")


# ---- settings -------------------------------------------------------------------------------------
def test_model_and_address_come_from_settings():
    c = make_llm(Settings(mode="live", llm_api_key=KEY, llm_model="llama-test", llm_base_url="https://api.example/v1",
                          llm_timeout_seconds=12))
    assert (c.model, c.base_url, c.timeout) == ("llama-test", "https://api.example/v1", 12)
    assert (c.max_output_tokens, c.reasoning_effort) == (6000, None)  # defaults: a limit, no effort setting
    tuned = make_llm(Settings(mode="live", llm_api_key=KEY, llm_max_output_tokens=3000, llm_reasoning_effort="low"))
    assert (tuned.max_output_tokens, tuned.reasoning_effort) == (3000, "low")
    assert c.name == "openai-compatible:llama-test" and KEY not in c.name
    assert c._client.max_retries == 0  # the SDK does not retry behind our back


def test_live_mode_without_a_key_says_what_is_missing():
    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        make_llm(Settings(mode="live", llm_api_key=""))


# ---- BaseAgent: the single retry ---------------------------------------------------------------------
class Story(BaseModel):
    id: str
    points: int = Field(ge=1)


class Plan(BaseModel):
    title: str
    stories: list[Story]

    @model_validator(mode="after")
    def enough_stories(self):
        if len(self.stories) < 2:
            raise ValueError("A plan needs at least 2 stories.")
        return self


class PlanAgent(BaseAgent):
    name = "analyst"
    prompt_file = "analyst.md"
    output_model = Plan


GOOD = json.dumps({"title": "t", "stories": [{"id": "US-1", "points": 1}, {"id": "US-2", "points": 2}]})


class ScriptLLM:
    name = "script"

    def __init__(self, *script):
        self.script, self.users = list(script), []

    def chat(self, agent, system, user):
        self.users.append(user)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return LLMResponse(item)


def test_provider_json_failure_uses_the_one_retry_and_then_succeeds():
    llm = ScriptLLM(LLMInvalidOutput("the provider rejected the answer as invalid JSON (Failed to generate JSON)"), GOOD)
    agent = PlanAgent(llm)
    assert agent.call({"request": "x"}).title == "t"
    assert agent.last_attempts == 2 and len(llm.users) == 2
    assert "Failed to generate JSON" in llm.users[1]


def test_provider_json_failure_twice_is_an_agent_output_error_after_exactly_two_calls():
    llm = ScriptLLM(*[LLMInvalidOutput("the provider rejected the answer as invalid JSON")] * 2)
    agent = PlanAgent(llm)
    with pytest.raises(AgentOutputError, match="invalid output after 2 attempts"):
        agent.call({"request": "x"})
    assert agent.last_attempts == 2 and len(llm.users) == 2


def test_network_failure_is_not_retried_by_the_agent():
    llm = ScriptLLM(LLMError("Could not reach the model API"))
    agent = PlanAgent(llm)
    with pytest.raises(LLMError, match="Could not reach"):
        agent.call({"request": "x"})
    assert agent.last_attempts == 1 and len(llm.users) == 1


def test_retry_tells_the_model_which_fields_are_wrong():
    bad = json.dumps({"stories": [{"id": "US-1", "points": 0}, {"id": "US-2", "points": "many"}]})
    llm = ScriptLLM(bad, GOOD)
    PlanAgent(llm).call({"request": "x"})
    retry = llm.users[1]
    assert "- title: Field required" in retry
    assert "- stories.0.points: Input should be greater than or equal to 1" in retry
    assert "- stories.1.points:" in retry and "3 problem(s)" in retry


def test_retry_shows_the_message_of_a_custom_validator():
    bad = json.dumps({"title": "t", "stories": [{"id": "US-1", "points": 1}]})
    llm = ScriptLLM(bad, GOOD)
    PlanAgent(llm).call({"request": "x"})
    assert "A plan needs at least 2 stories." in llm.users[1]


def test_retry_keeps_the_original_request_once_and_says_where_json_broke():
    llm = ScriptLLM('{"title": "t", "stories": [', GOOD)
    PlanAgent(llm).call({"request": "build me a thing"})
    assert llm.users[1].count("build me a thing") == 1 and llm.users[1].startswith(llm.users[0])
    assert "It is not valid JSON" in llm.users[1] and "line 1 column" in llm.users[1]


def test_json_inside_markdown_fences_is_accepted_without_a_retry():
    llm = ScriptLLM(f"```json\n{GOOD}\n```")
    agent = PlanAgent(llm)
    assert agent.call({"request": "x"}).title == "t" and agent.last_attempts == 1


# ---- BaseAgent: stray items in lists of objects (seen live in JSON mode) ----------------------------------
def test_stray_strings_between_objects_are_dropped_and_counted():
    raw = json.dumps({"title": "t", "stories": [{"id": "US-1", "points": 1}, "", {"id": "US-2", "points": 2},
                                                "notes", ":", None]})
    agent = PlanAgent(ScriptLLM(raw))
    plan = agent.call({"request": "x"})
    assert [s.id for s in plan.stories] == ["US-1", "US-2"]
    assert agent.last_attempts == 1 and agent.last_repairs == 4


@pytest.mark.parametrize("value, cleaned, removed", [
    ({"files": [{"p": 1}, "", {"p": 2}]}, {"files": [{"p": 1}, {"p": 2}]}, 1),
    ({"a": {"b": [{"x": [{"y": 1}, "z"]}, None]}}, {"a": {"b": [{"x": [{"y": 1}]}]}}, 2),
    ({"components": ["api", "", "store"]}, {"components": ["api", "", "store"]}, 0),   # a list of strings stays
    ({"files": ["a.py", "b.py"]}, {"files": ["a.py", "b.py"]}, 0),                    # wrong, but not ours to fix
    ({"files": [{"p": 1}, 7, ["x"]]}, {"files": [{"p": 1}, 7, ["x"]]}, 0),            # only strings and nulls go
    ({"files": [{"p": 1}, "x" * 21]}, {"files": [{"p": 1}, "x" * 21]}, 0),            # too long to be a stray token
    ({"files": [{"p": 1}, "a\nb"]}, {"files": [{"p": 1}, "a\nb"]}, 0),                # more than one line: content
    ({"files": [{"p": 1}, "  ", "x" * 20]}, {"files": [{"p": 1}]}, 2),
    ({"files": []}, {"files": []}, 0),
    ("text", "text", 0),
])
def test_drop_stray_items(value, cleaned, removed):
    from backend.agents.base import drop_stray_items

    assert drop_stray_items(value) == (cleaned, removed)


def test_content_in_the_wrong_place_is_never_dropped_silently():
    """A file given as bare strings (path, then content) must fail validation, not vanish."""
    code = "def f():\n    return 1\n"
    raw = json.dumps({"title": "t", "stories": [{"id": "US-1", "points": 1}, {"id": "US-2", "points": 2},
                                                "app.py", code]})
    agent = PlanAgent(ScriptLLM(raw, raw))
    with pytest.raises(AgentOutputError, match="stories.2"):
        agent.call({"request": "x"})


def test_repair_does_not_rescue_an_answer_that_is_really_wrong():
    only_strings = json.dumps({"title": "t", "stories": ["US-1", "US-2"]})
    agent = PlanAgent(ScriptLLM(only_strings, only_strings))
    with pytest.raises(AgentOutputError, match="stories.0"):
        agent.call({"request": "x"})
    assert agent.last_repairs == 0


def test_repairs_are_reset_between_calls():
    stray = json.dumps({"title": "t", "stories": [{"id": "US-1", "points": 1}, "", {"id": "US-2", "points": 2}]})
    agent = PlanAgent(ScriptLLM(stray, GOOD))
    agent.call({"request": "x"})
    assert agent.last_repairs == 1
    agent.call({"request": "x"})
    assert agent.last_repairs == 0


def test_final_error_names_the_real_problem():
    bad = json.dumps({"title": "t", "stories": [{"id": "US-1", "points": 1}]})
    with pytest.raises(AgentOutputError, match="A plan needs at least 2 stories"):
        PlanAgent(ScriptLLM(bad, bad)).call({"request": "x"})
