#!/usr/bin/env python3
"""End-to-end test against a throwaway Home Assistant. Touches nothing live.

    python -m venv V && V/bin/pip install homeassistant==2026.12.2
    V/bin/python tests/run_ha_test.py

HA runs on 127.0.0.1 from a temporary config folder. Messages go to a private
copy of hivemind_drop.py writing into a temporary inbox.
"""

import asyncio
import importlib.util
import json
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import aiohttp

ROOT = Path(__file__).resolve().parent.parent
HA_PORT, DROP_PORT = 18123, 18791
BASE = f"http://127.0.0.1:{HA_PORT}"
CLIENT_ID = BASE + "/"
results: list[bool] = []

# A stand-in for the Claude Code agent: anything that reaches it is marked.
STUB_AGENT = """
from homeassistant.components import conversation
from homeassistant.helpers import intent

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Stub()])

class Stub(conversation.ConversationEntity):
    _attr_name = "Stub LLM"
    _attr_unique_id = "stub_llm"
    supported_languages = "*"

    async def _async_handle_message(self, user_input, chat_log):
        response = intent.IntentResponse(language=user_input.language)
        response.async_set_speech("REACHED-LLM")
        return conversation.ConversationResult(response=response)
"""


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))


def start_drop(inbox):
    spec = importlib.util.spec_from_file_location("drop", ROOT / "server" / "hivemind_drop.py")
    drop = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drop)
    drop.INBOX = str(inbox)
    server = ThreadingHTTPServer(("127.0.0.1", DROP_PORT), drop.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def make_config(cfg):
    for part in ("custom_components", "custom_sentences"):
        shutil.copytree(ROOT / part, cfg / part, ignore=shutil.ignore_patterns("__pycache__"))
    stub = cfg / "custom_components" / "stubllm"
    stub.mkdir()
    (stub / "manifest.json").write_text(json.dumps({
        "domain": "stubllm", "name": "Stub", "version": "1.0.0", "config_flow": True,
        "dependencies": ["conversation"], "codeowners": []}))
    (stub / "__init__.py").write_text(
        "async def async_setup_entry(hass, entry):\n"
        "    await hass.config_entries.async_forward_entry_setups(entry, ['conversation'])\n"
        "    return True\n")
    (stub / "config_flow.py").write_text(
        "from homeassistant.config_entries import ConfigFlow\n"
        "class Flow(ConfigFlow, domain='stubllm'):\n"
        "    async def async_step_user(self, user_input=None):\n"
        "        return self.async_create_entry(title='Stub', data={})\n")
    (stub / "conversation.py").write_text(STUB_AGENT)
    (cfg / "configuration.yaml").write_text(
        f"http:\n  server_host: 127.0.0.1\n  server_port: {HA_PORT}\n"
        "api:\nauth:\nconfig:\nonboarding:\nconversation:\nassist_pipeline:\n")


class HA:
    def __init__(self, session):
        self.s = session
        self.headers = {}
        self.ws_id = 0

    async def login(self):
        password = secrets.token_urlsafe(16)  # throwaway instance, never stored
        async with self.s.post(BASE + "/api/onboarding/users", json={
                "client_id": CLIENT_ID, "name": "t", "username": "t",
                "password": password, "language": "en"}) as r:
            code = (await r.json())["auth_code"]
        async with self.s.post(BASE + "/auth/token", data={
                "grant_type": "authorization_code", "code": code,
                "client_id": CLIENT_ID}) as r:
            self.token = (await r.json())["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
        self.ws = await self.s.ws_connect(BASE + "/api/websocket")
        await self.ws.receive_json()
        await self.ws.send_json({"type": "auth", "access_token": self.token})
        await self.ws.receive_json()

    async def post(self, path, body):
        async with self.s.post(BASE + path, json=body, headers=self.headers) as r:
            text = await r.text()
            return r.status, (json.loads(text) if text[:1] in "[{" else text)

    async def get(self, path):
        async with self.s.get(BASE + path, headers=self.headers) as r:
            return r.status, await r.json()

    async def cmd(self, type_, **kwargs):
        self.ws_id += 1
        await self.ws.send_json({"id": self.ws_id, "type": type_, **kwargs})
        while True:
            msg = await self.ws.receive_json(timeout=30)
            if msg.get("id") == self.ws_id and msg["type"] == "result":
                return msg

    async def voice(self, pipeline, text):
        """Run a pipeline's intent stage, as after speech-to-text."""
        self.ws_id += 1
        await self.ws.send_json({
            "id": self.ws_id, "type": "assist_pipeline/run", "pipeline": pipeline,
            "start_stage": "intent", "end_stage": "intent", "input": {"text": text}})
        speech = None
        while True:
            msg = await self.ws.receive_json(timeout=30)
            if msg.get("id") != self.ws_id or msg["type"] != "event":
                if msg.get("success") is False:
                    return str(msg)
                continue
            event = msg["event"]
            if event["type"] == "intent-end":
                speech = event["data"]["intent_output"]["response"]["speech"]["plain"]["speech"]
            if event["type"] == "error":
                return str(event["data"])
            if event["type"] == "run-end":
                return speech

    async def mcp(self, method, params):
        headers = {**self.headers, "Accept": "application/json, text/event-stream"}
        async with self.s.post(BASE + "/api/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 1, "method": method, "params": params}) as r:
            return (await r.json())

    async def state(self):
        return (await self.get("/api/states/sensor.atlas_message"))[1]

    async def add(self, handler, data=None):
        _, step = await self.post("/api/config/config_entries/flow", {"handler": handler})
        if step.get("type") == "form":
            _, step = await self.post(
                f"/api/config/config_entries/flow/{step['flow_id']}", data or {})
        return step


def mailbox(inbox):
    """Messages in arrival order (names alone do not sort within one second)."""
    files = sorted(inbox.glob("*.md"), key=lambda p: p.stat().st_mtime_ns)
    return [p.read_text() for p in files]


async def scenario(ha, inbox):
    await ha.login()
    for _ in range(600):
        _, config = await ha.get("/api/config")
        if config.get("state") == "RUNNING" and "assist_pipeline" in config["components"]:
            break
        await asyncio.sleep(1)
    else:
        sys.exit(f"Home Assistant did not finish starting: {config}")
    step = await ha.add("hivemind", {"url": f"http://127.0.0.1:{DROP_PORT}/claude-to-atlas"})
    check("integration adds from the UI flow", step.get("type") == "create_entry", step)
    await asyncio.sleep(1)
    entry = step["result"]["entry_id"]
    check("sensor exists", (await ha.state())["state"] == "No message from Atlas yet", await ha.state())

    status, body = await ha.post("/api/services/hivemind/send_to_atlas", {"message": "service test"})
    check("send_to_atlas writes to the inbox", status == 200 and "service test" in "".join(mailbox(inbox)), body)

    await ha.add("stubllm")
    await ha.add("mcp_server", {"llm_hass_api": ["assist"]})
    await asyncio.sleep(1)
    agent = "conversation.stub_llm"
    made = await ha.cmd("assist_pipeline/pipeline/create", **{
        "name": "test", "language": "en", "conversation_engine": agent,
        "conversation_language": "en", "stt_engine": None, "stt_language": None,
        "tts_engine": None, "tts_language": None, "tts_voice": None,
        "wake_word_entity": None, "wake_word_id": None, "prefer_local_intents": True})
    check("pipeline created", made["success"], made)
    pipeline = made["result"]["id"]

    for said, expect in [
        ("Ask Atlas what my schedule is tomorrow", "what my schedule is tomorrow"),
        ("Ask Atlas, what is on my calendar Friday?", "what is on my calendar friday"),
        (" Tell Atlas I paid the water bill.", "i paid the water bill"),
    ]:
        before = len(mailbox(inbox))
        speech = await ha.voice(pipeline, said)
        new = mailbox(inbox)[before:]
        check(f"voice sends: {said.strip()!r}",
              speech.startswith("Sent to Atlas") and len(new) == 1 and expect in new[0].lower(),
              (speech, new))
        print("       delivered:", new[0].splitlines()[0] if new else None)

    speech = await ha.voice(pipeline, "Did Atlas reply?")
    check("before any reply", speech == "Atlas hasn't replied yet.", speech)

    status, body = await ha.post("/api/services/hivemind/post_to_claude",
                                 {"message": "Dentist at 10, then lunch with Sam."})
    check("Atlas posts over the REST API", status == 200, body)
    state = await ha.state()
    check("sensor state holds the reply", state["state"] == "Dentist at 10, then lunch with Sam.", state)
    for said in ("Did Atlas reply?", "What did Atlas say?", "Read me the message from Atlas."):
        speech = await ha.voice(pipeline, said)
        check(f"voice reads reply: {said!r}", "Atlas said: Dentist at 10" in speech, speech)

    speech = await ha.voice(pipeline, "Why is the sky blue?")
    check("other speech still reaches the LLM agent", speech == "REACHED-LLM", speech)

    await ha.voice(pipeline, "Ask Atlas about Saturday")
    speech = await ha.voice(pipeline, "Did Atlas reply?")
    check("old reply is not passed off as new", speech.startswith("Nothing new since"), speech)

    long = "word " * 200
    await ha.post("/api/services/hivemind/post_to_claude", {"message": long})
    state = await ha.state()
    check("long reply: state capped, full text kept",
          len(state["state"]) == 255 and state["attributes"]["message"] == long.strip(), len(state["state"]))
    status, _ = await ha.post("/api/services/hivemind/post_to_claude", {"message": "  "})
    check("empty message refused", status == 400, status)
    await ha.post("/api/services/hivemind/post_to_claude", {"message": "Kept across reload."})

    # The model path, over the MCP server the Claude Code app uses.
    async def tools():
        return [t["name"] for t in (await ha.mcp("tools/list", {}))["result"]["tools"]]

    await ha.cmd("homeassistant/expose_entity", assistants=["conversation"],
                 entity_ids=["sensor.atlas_message"], should_expose=False)
    check("no tools while the sensor is not exposed",
          not [t for t in await tools() if "Hivemind" in t], await tools())
    await ha.cmd("homeassistant/expose_entity", assistants=["conversation"],
                 entity_ids=["sensor.atlas_message"], should_expose=True)
    names = await tools()
    check("tools published once exposed",
          {"hivemind__HassHivemindAskAtlas", "hivemind__HassHivemindReadAtlas"} <= set(names), names)

    live = next((n for n in names if n.endswith("GetLiveContext")), None)
    if live:
        context = json.dumps(await ha.mcp("tools/call", {"name": live, "arguments": {}}))
        check("GetLiveContext shows the reply text", "Kept across reload." in context, context[:600])
    else:
        check("GetLiveContext published", False, names)

    before = len(mailbox(inbox))
    # Same arguments the app sends for a proposed intent: data plus name=entity id.
    answer = await ha.mcp("tools/call", {"name": "hivemind__HassHivemindAskAtlas",
                          "arguments": {"message": "from the model", "name": "sensor.atlas_message"}})
    new = mailbox(inbox)[before:]
    check("proposed-intent call delivers", not answer["result"].get("isError")
          and len(new) == 1 and new[0].startswith("from the model"), answer)

    status, body = await ha.post(f"/api/config/config_entries/entry/{entry}/reload", {})
    await asyncio.sleep(1)
    check("reply survives reload", (await ha.state())["state"] == "Kept across reload.", await ha.state())

    # Mailbox down: say so instead of claiming it was sent.
    ha.drop.shutdown()
    ha.drop.server_close()
    speech = await ha.voice(pipeline, "Ask Atlas are you there")
    check("mailbox down is reported", "couldn't send" in speech, speech)


async def main():
    tmp = Path(tempfile.mkdtemp(prefix="hivemind-test-"))
    cfg, inbox = tmp / "config", tmp / "inbox"
    cfg.mkdir()
    inbox.mkdir()
    make_config(cfg)
    drop = start_drop(inbox)
    log = open(tmp / "ha.log", "w")
    proc = subprocess.Popen([sys.executable, "-m", "homeassistant", "-c", str(cfg)],
                            cwd=tmp, stdout=log, stderr=subprocess.STDOUT)
    try:
        async with aiohttp.ClientSession() as session:
            for _ in range(600):
                try:
                    async with session.get(BASE + "/api/onboarding") as r:
                        if r.status == 200:
                            break
                except aiohttp.ClientError:
                    pass
                await asyncio.sleep(1)
            ha = HA(session)
            ha.drop = drop
            await scenario(ha, inbox)
    finally:
        proc.terminate()
        proc.wait(30)
    print(f"\n{sum(results)}/{len(results)} passed. Log: {tmp / 'ha.log'}")
    return 0 if results and all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
