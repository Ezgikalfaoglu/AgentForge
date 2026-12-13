
"""Software Architect tests.

Owner: Azra
Tasks: GA-03, GA-04
"""

import json

import pytest

from backend.agents.analyst import AnalystAgent
from backend.agents.architect import ArchitectAgent
from backend.agents.base import AgentOutputError
from backend.core.llm import LLMResponse
from backend.schemas.models import Design, ProjectRequest, Requirements


class FakeLLM:
    """Returns predefined responses without calling a real LLM."""

    name = "fake-llm"

    def __init__(self, responses: list[str]):
        self.responses = responses
        self.calls = 0

    def chat(
        self, agent: str, system: str, user: str
    ) -> LLMResponse:

        if self.calls >= len(self.responses):
            raise AssertionError(
                "Unexpected additional LLM call."
            )

        response = self.responses[self.calls]
        self.calls += 1

        return LLMResponse(text=response)


@pytest.fixture
def requirements():
    return Requirements(
        summary="A simple book library API.",
        assumptions=[
            "Books are stored in memory."
        ],
        stories=[
            {
                "id": "US-1",
                "story": "As a user, I want to add books.",
                "acceptance_criteria": [
                    {
                        "id": "US-1.1",
                        "text": (
                            "Given a valid book, "
                            "POST /books returns 201."
                        ),
                    }
                ],
            },
            {
                "id": "US-2",
                "story": "As a user, I want to list books.",
                "acceptance_criteria": [
                    {
                        "id": "US-2.1",
                        "text": (
                            "Given an empty library, "
                            "GET /books returns an empty list."
                        ),
                    }
                ],
            },
            {
                "id": "US-3",
                "story": "As a user, I want to find a book.",
                "acceptance_criteria": [
                    {
                        "id": "US-3.1",
                        "text": (
                            "Given an unknown ISBN, "
                            "GET /books/{isbn} returns 404."
                        ),
                    }
                ],
            },
        ],
    )


def valid_design() -> dict:
    """Creates a valid stateful application design."""

    return {
        "components": [
            "FastAPI application",
            "In-memory storage",
        ],
        "files": [
            {
                "path": "app.py",
                "purpose": "REST API endpoints",
                "stories": [
                    "US-1",
                    "US-2",
                    "US-3",
                ],
            },
            {
                "path": "storage.py",
                "purpose": "In-memory book storage",
                "stories": [
                    "US-1",
                    "US-2",
                    "US-3",
                ],
            },
            {
                "path": "tests/test_library.py",
                "purpose": "Unit tests written by QA",
                "stories": [],
            },
        ],
        "interfaces": [
            "POST /books {title, isbn} -> 201 Book",
            "GET /books -> 200 list[Book]",
            "GET /books/{isbn} -> 200 Book or 404",
            "storage.reset() -> None",
        ],
        "notes": "Store books in memory.",
    }


def test_architect_returns_valid_design(requirements):
    llm = FakeLLM([
        json.dumps(valid_design())
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(requirements)

    assert isinstance(result, Design)
    assert len(result.files) == 3

    assert llm.calls == 1
    assert agent.last_attempts == 1


def test_invalid_json_retries_once(requirements):
    llm = FakeLLM([
        "Invalid JSON",
        json.dumps(valid_design()),
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(requirements)

    assert isinstance(result, Design)
    assert llm.calls == 2
    assert agent.last_attempts == 2


@pytest.mark.parametrize(
    "invalid_case",
    [
        "missing_story",
        "story_only_in_tests",
        "unknown_story",
        "no_test_file",
        "multiple_test_files",
        "non_python_test_file",
        "duplicate_path",
        "missing_reset",
    ],
)
def test_invalid_design_retries_once(
    requirements, invalid_case
):
    invalid = valid_design()

    if invalid_case == "missing_story":
        for file in invalid["files"]:
            file["stories"] = [
                story_id
                for story_id in file["stories"]
                if story_id != "US-3"
            ]

    elif invalid_case == "story_only_in_tests":
        for file in invalid["files"]:
            file["stories"] = [
                story_id
                for story_id in file["stories"]
                if story_id != "US-3"
            ]

        invalid["files"][-1]["stories"] = ["US-3"]

    elif invalid_case == "unknown_story":
        invalid["files"][0]["stories"].append(
            "US-99"
        )

    elif invalid_case == "no_test_file":
        invalid["files"].pop()

    elif invalid_case == "multiple_test_files":
        invalid["files"].append(
            {
                "path": "tests/test_extra.py",
                "purpose": "Additional tests",
                "stories": [],
            }
        )

    elif invalid_case == "non_python_test_file":
        invalid["files"][-1]["path"] = (
            "tests/test_library.txt"
        )

    elif invalid_case == "duplicate_path":
        invalid["files"].append(
            invalid["files"][0].copy()
        )

    elif invalid_case == "missing_reset":
        invalid["interfaces"] = [
            interface
            for interface in invalid["interfaces"]
            if "reset()" not in interface
        ]

    llm = FakeLLM([
        json.dumps(invalid),
        json.dumps(valid_design()),
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(requirements)

    assert isinstance(result, Design)
    assert llm.calls == 2
    assert agent.last_attempts == 2


def test_invalid_design_after_retry_raises_error(
    requirements
):
    invalid = valid_design()
    invalid["files"].pop()

    llm = FakeLLM([
        json.dumps(invalid),
        json.dumps(invalid),
    ])

    agent = ArchitectAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.run(requirements)

    assert llm.calls == 2
    assert agent.last_attempts == 2


def test_missing_story_error_is_clear(requirements):
    invalid = valid_design()

    for file in invalid["files"]:
        file["stories"] = [
            story_id
            for story_id in file["stories"]
            if story_id != "US-3"
        ]

    llm = FakeLLM([
        json.dumps(invalid),
        json.dumps(invalid),
    ])

    agent = ArchitectAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.run(requirements)

    assert llm.calls == 2


def test_stateless_design_does_not_need_reset(
    requirements
):
    stateless_requirements = requirements.model_copy(
        update={
            "summary": "A simple calculator.",
            "assumptions": [
                "Each operation is independent."
            ],
        }
    )

    payload = {
        "components": [
            "Calculator functions"
        ],
        "files": [
            {
                "path": "calculator.py",
                "purpose": "Arithmetic operations",
                "stories": [
                    "US-1",
                    "US-2",
                    "US-3",
                ],
            },
            {
                "path": "validation.py",
                "purpose": "Input validation",
                "stories": [
                    "US-1",
                    "US-2",
                    "US-3",
                ],
            },
            {
                "path": "tests/test_calculator.py",
                "purpose": "Unit tests",
                "stories": [],
            },
        ],
        "interfaces": [
            "add(a: float, b: float) -> float",
            "subtract(a: float, b: float) -> float",
            "multiply(a: float, b: float) -> float",
        ],
        "notes": "Each call is independent.",
    }

    llm = FakeLLM([
        json.dumps(payload)
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(stateless_requirements)

    assert isinstance(result, Design)
    assert llm.calls == 1


def test_interfaces_are_preserved(requirements):
    payload = valid_design()

    llm = FakeLLM([
        json.dumps(payload)
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(requirements)

    assert result.interfaces == payload["interfaces"]
    assert llm.calls == 1


def test_architect_prompt_contains_required_rules():
    llm = FakeLLM([])
    agent = ArchitectAgent(llm)

    prompt = agent.system_prompt().lower()

    assert "exactly one" in prompt
    assert "tests/" in prompt
    assert "reset()" in prompt
    assert "user story" in prompt
    assert "signature or endpoint" in prompt
    assert "json" in prompt
    assert "exact path" in prompt
    assert "module-level function" in prompt

    assert llm.calls == 0

@pytest.mark.parametrize("application_count", [1, 5])
def test_invalid_application_file_count_retries(
    requirements, application_count
):
    invalid = valid_design()

    if application_count == 1:
        invalid["files"] = [
            invalid["files"][0],
            invalid["files"][-1],
        ]
    else:
        invalid["files"] = [
            {
                "path": f"module_{i}.py",
                "purpose": "Application logic",
                "stories": ["US-1", "US-2", "US-3"],
            }
            for i in range(application_count)
        ] + [invalid["files"][-1]]

    llm = FakeLLM([
        json.dumps(invalid),
        json.dumps(valid_design()),
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(requirements)

    assert isinstance(result, Design)
    assert llm.calls == 2
    assert agent.last_attempts == 2

@pytest.mark.parametrize(
    "notes",
    [
        (
            "The application is stateless; no in-memory state "
            "is maintained, so no reset() function is required."
        ),

        "The application works without in-memory storage.",

        "The calculator uses no global state.",
    ],
)
def test_stateless_negative_memory_description(
    requirements, notes
):
    stateless_requirements = Requirements(
        summary="A simple calculator.",
        assumptions=["Each operation is independent."],
        stories=[
            {
                "id": f"US-{i}",
                "story": f"Perform {operation}.",
                "acceptance_criteria": [
                    {
                        "id": f"US-{i}.1",
                        "text": criterion,
                    }
                ],
            }
            for i, operation, criterion in [
                (1, "addition", "add(2, 3) returns 5."),
                (2, "subtraction", "subtract(5, 2) returns 3."),
                (3, "multiplication", "multiply(4, 3) returns 12."),
            ]
        ],
    )

    payload = {
        "components": [
            "Calculator logic",
            "Input validation",
        ],
        "files": [
            {
                "path": "calculator.py",
                "purpose": "Arithmetic operations",
                "stories": ["US-1", "US-2", "US-3"],
            },
            {
                "path": "utils.py",
                "purpose": "Numeric input validation",
                "stories": [],
            },
            {
                "path": "tests/test_calculator.py",
                "purpose": "Unit tests",
                "stories": [],
            },
        ],
        "interfaces": [
            "add(a: float, b: float) -> float",
            "subtract(a: float, b: float) -> float",
            "multiply(a: float, b: float) -> float",
        ],
        "notes": notes,
    }

    llm = FakeLLM([
        json.dumps(payload)
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(stateless_requirements)

    assert isinstance(result, Design)
    assert llm.calls == 1
    assert agent.last_attempts == 1


def test_positive_memory_state_still_requires_reset(
    requirements
):
    invalid = valid_design()

    invalid["notes"] = (
        "The application has no global state, "
        "but uses in-memory storage."
    )

    invalid["interfaces"] = [
        interface
        for interface in invalid["interfaces"]
        if "reset()" not in interface
    ]

    llm = FakeLLM([
        json.dumps(invalid),
        json.dumps(valid_design()),
    ])

    agent = ArchitectAgent(llm)
    result = agent.run(requirements)

    assert isinstance(result, Design)
    assert llm.calls == 2
    assert agent.last_attempts == 2
def bank_account_design() -> dict:
    """Creates an isolated instance-based application design."""

    return {
        "components": [
            "BankAccount class",
            "Transaction validation",
        ],
        "files": [
            {
                "path": "bank_account.py",
                "purpose": "Manage individual account balances",
                "stories": ["US-1", "US-2", "US-3"],
            },
            {
                "path": "validation.py",
                "purpose": "Validate transaction amounts",
                "stories": ["US-1", "US-2"],
            },
            {
                "path": "tests/test_bank_account.py",
                "purpose": "Unit tests using fresh account instances",
                "stories": [],
            },
        ],
        "interfaces": [
            "BankAccount.__init__(self, balance: float) -> None",
            "BankAccount.deposit(self, amount: float) -> None",
            "BankAccount.withdraw(self, amount: float) -> None",
            "BankAccount.get_balance(self) -> float",
        ],
        "notes": (
            "Each instance maintains its own in-memory balance. "
            "Tests create a fresh instance for isolation."
        ),
    }


@pytest.fixture
def bank_requirements():
    return Requirements(
        summary="A simple BankAccount class.",
        assumptions=[
            "Each instance maintains an independent balance.",
        ],
        stories=[
            {
                "id": "US-1",
                "story": "Deposit money into an account.",
                "acceptance_criteria": [
                    {
                        "id": "US-1.1",
                        "text": "Depositing 50 increases the balance by 50.",
                    }
                ],
            },
            {
                "id": "US-2",
                "story": "Withdraw money from an account.",
                "acceptance_criteria": [
                    {
                        "id": "US-2.1",
                        "text": "Withdrawing 20 decreases the balance by 20.",
                    }
                ],
            },
            {
                "id": "US-3",
                "story": "Check the account balance.",
                "acceptance_criteria": [
                    {
                        "id": "US-3.1",
                        "text": "A new account reports its initial balance.",
                    }
                ],
            },
        ],
    )


def test_instance_state_without_reset_is_valid(
    bank_requirements,
):
    payload = bank_account_design()

    llm = FakeLLM([json.dumps(payload)])
    agent = ArchitectAgent(llm)

    result = agent.run(bank_requirements)

    assert isinstance(result, Design)
    assert llm.calls == 1
    assert agent.last_attempts == 1


def test_instance_reset_method_is_valid(
    bank_requirements,
):
    payload = bank_account_design()

    payload["interfaces"].append(
        "BankAccount.reset(self) -> None"
    )

    llm = FakeLLM([json.dumps(payload)])
    agent = ArchitectAgent(llm)

    result = agent.run(bank_requirements)

    assert isinstance(result, Design)
    assert llm.calls == 1


@pytest.mark.parametrize(
    "signature",
    [
        "storage.reset() -> None",
        "Storage.reset(cls) -> None",
    ],
)
def test_shared_state_accepts_valid_reset(
    requirements, signature
):
    payload = valid_design()

    payload["interfaces"][-1] = signature

    llm = FakeLLM([json.dumps(payload)])
    agent = ArchitectAgent(llm)

    result = agent.run(requirements)

    assert isinstance(result, Design)
    assert llm.calls == 1


def test_shared_state_without_reset_rejected(
    requirements,
):
    payload = valid_design()

    payload["notes"] = "Uses a global dictionary."

    payload["interfaces"] = [
        interface
        for interface in payload["interfaces"]
        if "reset()" not in interface
    ]

    llm = FakeLLM([
        json.dumps(payload),
        json.dumps(payload),
    ])

    agent = ArchitectAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.run(requirements)

    assert llm.calls == 2


def test_mixed_state_requires_shared_reset(
    bank_requirements,
):
    payload = bank_account_design()

    payload["notes"] += (
        " A global dictionary stores all accounts."
    )

    llm = FakeLLM([
        json.dumps(payload),
        json.dumps(payload),
    ])

    agent = ArchitectAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.run(bank_requirements)

    assert llm.calls == 2


def requirements_with_required_file(filename="widget.py"):
    contract = (
        "Required interface (file and function names must match exactly):\n"
        f"File: `{filename}` in the project root.\n"
        "- `create(name: str = 'x') -> Widget`"
    )
    base = requirements.__wrapped__()
    return base.model_copy(
        update={"assumptions": [*base.assumptions, contract]}
    )


def test_architect_accepts_exact_required_file():
    reqs = requirements_with_required_file()
    payload = valid_design()
    payload["files"][0]["path"] = "widget.py"
    llm = FakeLLM([json.dumps(payload)])

    result = ArchitectAgent(llm).run(reqs)

    assert "widget.py" in [file.path for file in result.files]
    assert llm.calls == 1


def test_architect_retries_when_required_file_is_missing():
    reqs = requirements_with_required_file()
    llm = FakeLLM([
        json.dumps(valid_design()),
        json.dumps({**valid_design(), "files": [
            {**valid_design()["files"][0], "path": "widget.py"},
            *valid_design()["files"][1:],
        ]}),
    ])

    result = ArchitectAgent(llm).run(reqs)

    assert "widget.py" in [file.path for file in result.files]
    assert llm.calls == 2


def test_architect_rejects_missing_required_file_after_retry():
    reqs = requirements_with_required_file()
    llm = FakeLLM([json.dumps(valid_design()), json.dumps(valid_design())])
    agent = ArchitectAgent(llm)

    with pytest.raises(AgentOutputError, match="required application file"):
        agent.run(reqs)

    assert llm.calls == 2
    assert agent.last_attempts == 2


def test_required_file_is_derived_from_contract_declaration():
    reqs = requirements_with_required_file("computed_name.py")
    payload = valid_design()
    payload["files"][0]["path"] = "computed_name.py"
    llm = FakeLLM([json.dumps(payload)])

    result = ArchitectAgent(llm).run(reqs)

    assert "computed_name.py" in [file.path for file in result.files]
    assert llm.calls == 1


def test_python_example_does_not_become_a_required_file():
    base = requirements.__wrapped__()
    reqs = base.model_copy(update={
        "assumptions": [
            *base.assumptions,
            "Required interface (file and function names must match exactly):\n"
            "Example: `widget.py` might contain create().",
        ]
    })
    llm = FakeLLM([json.dumps(valid_design())])

    result = ArchitectAgent(llm).run(reqs)

    assert isinstance(result, Design)
    assert "widget.py" not in [file.path for file in result.files]
    assert llm.calls == 1


def test_preserved_memory_contract_accepts_declared_reset():
    base = requirements.__wrapped__()
    contract = (
        "Required interface (file and function names must match exactly):\n"
        "File: `library_api.py` in the project root.\n"
        "`reset()`: removes every book (storage is in memory)."
    )
    reqs = base.model_copy(
        update={"assumptions": [*base.assumptions, contract]}
    )
    payload = valid_design()
    payload["files"][0]["path"] = "library_api.py"
    payload["interfaces"].append("library_api.reset() -> None")
    llm = FakeLLM([json.dumps(payload)])

    result = ArchitectAgent(llm).run(reqs)

    assert "library_api.py" in [file.path for file in result.files]
    assert llm.calls == 1


def test_preserved_memory_contract_still_requires_reset():
    base = requirements.__wrapped__()
    contract = (
        "Required interface (file and function names must match exactly):\n"
        "File: `library_api.py` in the project root.\n"
        "Storage is in memory; `reset()` removes every book."
    )
    reqs = base.model_copy(
        update={"assumptions": [*base.assumptions, contract]}
    )
    payload = valid_design()
    payload["files"][0]["path"] = "library_api.py"
    payload["interfaces"] = [
        interface for interface in payload["interfaces"]
        if "reset" not in interface
    ]
    llm = FakeLLM([json.dumps(payload), json.dumps(payload)])
    agent = ArchitectAgent(llm)

    with pytest.raises(AgentOutputError, match="Shared in-memory state"):
        agent.run(reqs)

    assert llm.calls == 2


def test_benchmark_request_preserves_and_enforces_interface_end_to_end():
    contract = (
        "Required interface (file and function names must match exactly):\n"
        "File: `inventory.py` in the project root.\n"
        "- `quantity(item: str) -> int`"
    )
    request = ProjectRequest(description="Build an inventory.\n\n" + contract)
    analyst_payload = requirements.__wrapped__().model_dump(mode="json")
    analyst_llm = FakeLLM([json.dumps(analyst_payload)])

    analyzed = AnalystAgent(analyst_llm).run(request)

    assert contract in analyzed.assumptions
    assert all("inventory.py" not in assumption
               for assumption in analyst_payload["assumptions"])

    missing_file_design = valid_design()
    required_file_design = valid_design()
    required_file_design["files"][0]["path"] = "inventory.py"
    architect_llm = FakeLLM([
        json.dumps(missing_file_design),
        json.dumps(required_file_design),
    ])

    design = ArchitectAgent(architect_llm).run(analyzed)

    assert "inventory.py" in [file.path for file in design.files]
    assert architect_llm.calls == 2


def test_instance_reset_cannot_replace_shared_reset(
    bank_requirements,
):
    payload = bank_account_design()

    payload["notes"] += (
        " A global dictionary stores all accounts."
    )

    payload["interfaces"].append(
        "BankAccount.reset(self) -> None"
    )

    llm = FakeLLM([
        json.dumps(payload),
        json.dumps(payload),
    ])

    agent = ArchitectAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.run(bank_requirements)

    assert llm.calls == 2
