"""QA agent: writes pytest tests and the coverage map (test -> acceptance criteria).  Owner: Eda.

TODO(eda, RK-03): drop coverage entries that name tests which do not exist in the test files.
"""
from __future__ import annotations

from ..schemas.models import CodeBundle, Design, Requirements, TestBundle
from .base import BaseAgent, as_payload


class QAAgent(BaseAgent):
    name = "qa"
    prompt_file = "qa_tests.md"
    output_model = TestBundle

    def write_tests(self, requirements: Requirements, design: Design, code: CodeBundle) -> TestBundle:
        tests: TestBundle = self.call({"requirements": as_payload(requirements), "design": as_payload(design),
                                       "code": as_payload(code)})
        # Tests may only live in tests/, so they can never overwrite application code.
        for f in tests.files:
            name = f.path.replace("\\", "/").split("/")[-1]
            f.path = f"tests/{name if name.startswith('test_') else 'test_' + name}"
        return tests
