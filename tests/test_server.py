import asyncio

import pytest
from mcp import Client

import database
from server import mcp


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")


def call(name, args):
    async def go():
        async with Client(mcp) as client:
            return await client.call_tool(name, args)

    return asyncio.run(go())


def test_add_and_follow_up():
    added = call("add_application",
                 {"company": "Acme", "role": "Web Developer", "applied_on": "2026-01-05"})
    assert not added.is_error
    assert "Acme" in call("list_follow_ups", {}).content[0].text


def test_empty_company_is_rejected():
    assert call("add_application", {"company": " ", "role": "Developer"}).is_error


def test_unknown_id_is_rejected():
    assert call("update_status", {"application_id": 99, "status": "offer"}).is_error


def test_java_does_not_match_javascript():
    result = call("match_skills",
                  {"job_description": "JavaScript developer", "my_skills": ["Java"]})
    assert '"matched": []' in result.content[0].text.replace('":[', '": [')


def test_resource_and_prompt_are_listed():
    async def go():
        async with Client(mcp) as client:
            return (await client.list_resources()).resources, (await client.list_prompts()).prompts

    resources, prompts = asyncio.run(go())
    assert str(resources[0].uri) == "jobs://applications"
    assert prompts[0].name == "follow_up_email"


def test_linkedin_link():
    result = call("linkedin_job_search", {"keywords": "web developer"})
    assert "keywords=web+developer" in result.content[0].text