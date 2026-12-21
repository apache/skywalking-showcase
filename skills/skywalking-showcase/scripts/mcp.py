#!/usr/bin/env python3
#
# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
#
"""Call the Showcase's Horizon MCP endpoint from any agent, without registering an MCP server.

Horizon serves MCP statelessly over HTTP (POST /api/mcp), so each command here is one JSON-RPC request.

    mcp.py tools                     list the investigation tools and their arguments
    mcp.py call <tool> ['<json>']    call a tool, e.g. mcp.py call list_services '{"layer":"GENERAL"}'
    mcp.py prompts                   list the root-cause playbooks
    mcp.py prompt <name> ['<json>']  read a playbook, e.g. mcp.py prompt latency '{"service":"agent::songs"}'

SHOWCASE_MCP_URL (default http://localhost:8081/api/mcp) and SHOWCASE_MCP_TOKEN (default the Showcase's
publicly-known, read-only demo token) override the target. Standard library only.
"""

import json
import os
import sys
import urllib.error
import urllib.request

URL = os.environ.get("SHOWCASE_MCP_URL", "http://localhost:8081/api/mcp")
# Publicly known, like the demo passwords: it names the `skywalking` user capped to the `viewer` role.
# Its hash is deploy/platform/config/horizon/mcp-tokens.json.
TOKEN = os.environ.get("SHOWCASE_MCP_TOKEN", "hzn_c49735_JhYzD8RumtE1215Z3MW7fh3Wa1C2XHU")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuses redirects, so the token never follows one to another address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def is_reply(message):
    return isinstance(message, dict) and ("result" in message or "error" in message)


def reply_in(payload):
    # An event may carry no data, such as a priming event that only sets an id.
    if not payload.strip():
        return None
    message = json.loads(payload)
    return message if is_reply(message) else None


def reply_from_events(response):
    """Server-sent events: the JSON-RPC reply is the data of one event, which may span several data: lines."""
    data = []
    for raw in response:
        line = raw.decode("utf-8").rstrip("\r\n")
        if line.startswith("data:"):
            data.append(line[6:] if line.startswith("data: ") else line[5:])
        elif not line and data:
            message, data = reply_in("\n".join(data)), []
            if message:
                return message
    return reply_in("\n".join(data))


def rpc(method, params=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        body["params"] = params
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": "Bearer " + TOKEN,
        },
    )
    try:
        with OPENER.open(request, timeout=120) as response:
            if "text/event-stream" in response.headers.get("Content-Type", ""):
                message = reply_from_events(response)
            else:
                message = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if 300 <= error.code < 400:
            sys.exit(f"HTTP {error.code} from {URL}, redirecting to {error.headers.get('Location')}: "
                     "set SHOWCASE_MCP_URL to the final address instead.")
        detail = error.read().decode("utf-8", "replace")[:500]
        sys.exit(f"HTTP {error.code} from {URL}: {detail}")
    except urllib.error.URLError as error:
        sys.exit(f"Cannot reach {URL}: {error.reason}. Is the Showcase up, and Horizon at that address?")
    except ValueError as error:
        sys.exit(f"Unreadable reply from {URL}: {error}")

    if not is_reply(message):
        sys.exit(f"No JSON-RPC reply from {URL}.")
    if "error" in message:
        sys.exit("MCP error: " + json.dumps(message["error"]))
    return message["result"]


def arguments(argv, index):
    if len(argv) <= index:
        return {}
    try:
        value = json.loads(argv[index])
    except json.JSONDecodeError as error:
        sys.exit(f"Arguments must be one JSON object: {error}")
    if not isinstance(value, dict):
        sys.exit("Arguments must be one JSON object.")
    return value


def print_content(items):
    for item in items:
        if item.get("type") == "text":
            print(item.get("text", ""))
        elif item.get("type") == "resource":
            print(json.dumps(item.get("resource", {}), indent=2))
        else:
            print(json.dumps(item, indent=2))


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return
    command = argv[1]
    if command == "tools":
        for tool in rpc("tools/list").get("tools", []):
            schema = tool.get("inputSchema", {})
            required = set(schema.get("required", []))
            names = [p + ("" if p in required else "?") for p in schema.get("properties", {})]
            summary = (tool.get("description") or "").strip().splitlines()
            print(f"{tool['name']}({', '.join(names)})")
            if summary:
                print(f"    {summary[0]}")
    elif command == "call" and len(argv) >= 3:
        result = rpc("tools/call", {"name": argv[2], "arguments": arguments(argv, 3)})
        if result.get("isError"):
            print("The tool reported an error:", file=sys.stderr)
        # The text is Horizon's note on how to read the reply; the rows themselves are the structured content.
        print_content(result.get("content", []))
        structured = result.get("structuredContent")
        if structured:
            payload = structured.get("org.apache.skywalking.horizon/payload", structured)
            print(json.dumps(payload, indent=1, ensure_ascii=False))
        if result.get("isError"):
            sys.exit(1)
    elif command == "prompts":
        for prompt in rpc("prompts/list").get("prompts", []):
            args = [a["name"] + ("" if a.get("required") else "?") for a in prompt.get("arguments", [])]
            print(f"{prompt['name']}({', '.join(args)})")
            if prompt.get("description"):
                print(f"    {prompt['description'].strip().splitlines()[0]}")
    elif command == "prompt" and len(argv) >= 3:
        result = rpc("prompts/get", {"name": argv[2], "arguments": arguments(argv, 3)})
        for message in result.get("messages", []):
            content = message.get("content", {})
            print_content(content if isinstance(content, list) else [content])
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv)
