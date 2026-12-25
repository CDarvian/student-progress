"""Проверка релиза через тот же HTTP-порт, что и у пользователя."""

import http.cookiejar
import json
import os
import sys
import urllib.request
import uuid


def check(base, revision, password):
    client = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    headers = {"Content-Type": "application/json"}

    def request(method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
        with client.open(req, timeout=10) as response:
            return json.loads(response.read()) if response.status != 204 else None

    if request("GET", "/api/health").get("database") != "ok":
        raise RuntimeError("База недоступна")
    if request("GET", "/api/version").get("revision") != revision:
        raise RuntimeError("На стенде другая версия")
    session = request("POST", "/api/auth/login", {"login": "admin", "password": password})
    headers["X-CSRF-Token"] = session["csrf_token"]
    try:
        group = request("POST", "/api/groups", {"name": "release-" + uuid.uuid4().hex})
        try:
            rows = request("GET", f"/api/reports/progress?group_id={group['id']}&debts_only=true")
            if rows != []:
                raise RuntimeError("Ведомость новой группы должна быть пустой")
        finally:
            request("DELETE", f"/api/groups/{group['id']}")
    finally:
        request("POST", "/api/auth/logout")
    print("Вход, создание группы и чтение ведомости прошли")


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2], os.environ["ADMIN_PASSWORD"])
