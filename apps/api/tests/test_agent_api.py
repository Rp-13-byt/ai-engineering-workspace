"""API and service integration tests for the Verified Coding Agent endpoint."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from ai_workspace_api.core.database import get_session
from ai_workspace_api.core.dependencies import get_current_user, get_organization_id
from ai_workspace_api.core.errors import ApiError
from ai_workspace_api.core.models import Membership, Repository, Role, User
from ai_workspace_api.main import app
from ai_workspace_api.modules.agent.models import AgentState
from ai_workspace_api.modules.agent.router import get_coding_agent_service
from ai_workspace_api.modules.agent.schemas import (
    AgentVerifyRequest,
    AgentVerifyResponse,
    PatchProposalInput,
    VerificationResultRead,
)
from ai_workspace_api.modules.agent.service import CodingAgentService


class FakeRepoSession:
    def __init__(self, repo: Repository) -> None:
        self.repo = repo

    async def get(self, model: type, item_id: uuid.UUID) -> object | None:
        if model is Repository and item_id == self.repo.id:
            return self.repo
        return None


@pytest.mark.asyncio
async def test_coding_agent_service_verifies_valid_patch() -> None:
    org_id = uuid.uuid4()
    repo_id = uuid.uuid4()
    repo = Repository(
        id=repo_id,
        organization_id=org_id,
        owner="acme",
        name="core",
        remote_url="https://github.com/acme/core.git",
    )
    service = CodingAgentService(FakeRepoSession(repo))  # type: ignore[arg-type]

    payload = AgentVerifyRequest(
        repository_id=repo_id,
        workspace_files={
            "test_calc.py": "from calc import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"
        },
        patches=[
            PatchProposalInput(
                file_path="calc.py",
                original_content="def add(a, b):\n    return a - b\n",
                updated_content="def add(a, b):\n    return a + b\n",
                rationale="Fix addition",
            )
        ],
        test_targets=["test_calc.py"],
        run_tests=True,
        max_attempts=1,
    )

    result = await service.verify_patches(payload, org_id)
    assert result.final_state == AgentState.COMPLETED
    assert result.verification is not None
    assert result.verification.passed is True
    assert result.verification.syntax_valid is True
    assert result.verification.tests_passed is True


@pytest.mark.asyncio
async def test_coding_agent_service_rejects_cross_org_repository() -> None:
    repo = Repository(
        id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        owner="acme",
        name="secret",
        remote_url="https://github.com/acme/secret.git",
    )
    service = CodingAgentService(FakeRepoSession(repo))  # type: ignore[arg-type]

    payload = AgentVerifyRequest(
        repository_id=repo.id,
        patches=[PatchProposalInput(file_path="a.py", updated_content="x = 1\n")],
    )

    with pytest.raises(ApiError) as exc_info:
        await service.verify_patches(payload, uuid.uuid4())
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_coding_agent_service_blocks_traversal_patch() -> None:
    org_id = uuid.uuid4()
    repo = Repository(
        id=uuid.uuid4(),
        organization_id=org_id,
        owner="acme",
        name="core",
        remote_url="https://github.com/acme/core.git",
    )
    service = CodingAgentService(FakeRepoSession(repo))  # type: ignore[arg-type]

    payload = AgentVerifyRequest(
        repository_id=repo.id,
        patches=[PatchProposalInput(file_path="../../escape.py", updated_content="x = 1\n")],
    )

    result = await service.verify_patches(payload, org_id)
    assert result.final_state == AgentState.FAILED
    assert result.failure_reason is not None and "escapes workspace root" in result.failure_reason


def test_agent_router_verify_patches_endpoint() -> None:
    org_id = uuid.uuid4()
    repo_id = uuid.uuid4()

    sample_response = AgentVerifyResponse(
        repository_id=repo_id,
        final_state=AgentState.COMPLETED,
        attempts=1,
        max_attempts=1,
        verification=VerificationResultRead(
            passed=True,
            syntax_valid=True,
            tests_passed=True,
            errors=[],
            test_output="1 passed",
        ),
        tool_calls=[],
        state_history=[AgentState.PLANNING, AgentState.PATCHING, AgentState.VERIFYING, AgentState.COMPLETED],
    )

    mock_service = MagicMock(spec=CodingAgentService)
    mock_service.verify_patches = AsyncMock(return_value=sample_response)

    fake_user = User(
        id=uuid.uuid4(),
        email="eng@acme.dev",
        display_name="Engineer",
        is_verified=True,
        is_active=True,
    )
    fake_membership = Membership(
        id=uuid.uuid4(),
        user_id=fake_user.id,
        organization_id=org_id,
        role=Role.engineer,
    )
    fake_db_result = MagicMock()
    fake_db_result.scalar_one_or_none.return_value = fake_membership
    fake_db_session = MagicMock()
    fake_db_session.execute = AsyncMock(return_value=fake_db_result)

    app.dependency_overrides[get_organization_id] = lambda: org_id
    app.dependency_overrides[get_current_user] = lambda: fake_user
    app.dependency_overrides[get_session] = lambda: fake_db_session
    app.dependency_overrides[get_coding_agent_service] = lambda: mock_service

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/agent/verify-patches",
            json={
                "repository_id": str(repo_id),
                "patches": [
                    {
                        "file_path": "app.py",
                        "original_content": "x = 1\n",
                        "updated_content": "x = 2\n",
                        "rationale": "Update constant",
                    }
                ],
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["final_state"] == "completed"
        assert body["verification"]["passed"] is True
    finally:
        app.dependency_overrides.clear()
