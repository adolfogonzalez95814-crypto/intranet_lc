"""Endpoint de salud /salud/ (FR-017)."""

import json

import pytest
from django.urls import reverse


def test_health_url():
    assert reverse("core:health") == "/salud/"


@pytest.mark.django_db
def test_health_ok_without_session_nor_queries(client, django_assert_num_queries):
    with django_assert_num_queries(0):
        response = client.get(reverse("core:health"))
    assert response.status_code == 200
    assert response.content == b'{"status": "ok"}'
    assert json.loads(response.content) == {"status": "ok"}
    assert response["Content-Type"] == "application/json"
    assert "sessionid" not in response.cookies


def test_health_does_not_expose_version_or_config(client):
    response = client.get(reverse("core:health"))
    names = {h.lower() for h in response.headers}
    assert not {n for n in names if "version" in n or n.startswith("x-powered")}
    assert "server" not in names


def test_health_ok_without_database_access(client):
    response = client.get(reverse("core:health"))
    assert response.status_code == 200
    assert response.content == b'{"status": "ok"}'
