"""Brain — Sellbird's local Ollama-backed thinking engine."""

import asyncio
import json
import logging
import os
import re
import time
from pathlib import Path

from sellbird.state import StateManager

logger = logging.getLogger("sellbird.brain")

from sellbird.paths import PROJECT_ROOT
from sellbird.textio import read_user_text
from sellbird.workspace_home import current_home

PROMPTS_DIR = PROJECT_ROOT / "prompts"
SKILLS_DIR = PROJECT_ROOT / "skills"

# A single local inference call should never hang forever.
DEFAULT_TIMEOUT_SECONDS = 120
DEFAULT_MAX_RETRIES = 2


PROVIDER_LABELS = {"ollama": "Ollama"}

# Settings key holding the brain's last health transition, for `sellbird
# status` and the dashboard: {"provider", "status": "ok"|"paused", "reason",
# "since", and for pauses "kind" (plus "until", epoch seconds, for usage limits)}.
BRAIN_STATUS_KEY = "brain_status"

def parse_brain_status(raw: str) -> dict:
    """The stored BRAIN_STATUS_KEY value as a dict ({} if absent or bad)."""
    try:
        value = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def active_brain_status(raw: str, provider: str) -> dict:
    """The stored status if it belongs to ``provider`` (the one configured
    now), else {}."""
    status = parse_brain_status(raw)
    return status if status.get("provider") == provider else {}


class BrainUnavailable(Exception):
    """The provider can't be used until the operator acts. Raised only where
    a caller must leave its input untouched for a later retry."""


def _read_knowledge(folder: str, name: str) -> str:
    """``<home>/<folder>/<name>.md``, or the shipped copy when the home has
    none (a home with no prompts folder, such as a hosted workspace, still
    gets Sellbird's own prompts and skills). Raises FileNotFoundError when
    neither exists."""
    own = getattr(current_home(), f"{folder}_dir") / f"{name}.md"
    try:
        return read_user_text(own)
    except FileNotFoundError:
        from sellbird.home import bundled_defaults
        shipped = bundled_defaults()
        if shipped is None or (shipped / folder / f"{name}.md") == own:
            raise
        return read_user_text(shipped / folder / f"{name}.md")


class Brain:
    def __init__(self, state: StateManager, brain_config=None, transport=None):
        """``transport``, when given, replaces the local Ollama adapter: an
        ``async transport(prompt, *, agent, task, timeout, expect_json) -> str``
        that returns the model's text ("" on failure). It may carry a
        ``paused_reason`` attribute (str) to pause calls the way a usage limit
        does. This is the public seam a server running Sellbird for others
        (the hosted product's API brain) plugs into, instead of overriding
        ``think``."""
        from sellbird.config import BrainConfig

        if transport is not None and os.environ.get("SELLBIRD_TEST_TRANSPORT") != "1":
            raise ValueError("Custom Brain transports are available only in test mode.")
        self.state = state
        self.config = brain_config or BrainConfig()
        self.provider = self.config.provider
        self.model = self.config.model
        self.runtime = None
        # Whether the last think_json got no reply at all (an outage, logout,
        # rate limit or timeout), as opposed to a reply that wasn't valid
        # JSON. Callers that count model failures must not count outages.
        self.last_reply_empty = False
        self.unavailable = ""
        self._unavailable_at = 0.0
        self._unavailable_fingerprint = None
        self._status_synced = False
        if transport is None:
            from sellbird.ollama_runtime import OllamaRuntime
            self.runtime = OllamaRuntime(self.model, on_call=self._record_ollama_call)
            self.transport = self.runtime
        else:
            self.transport = transport

    @property
    def provider_label(self) -> str:
        return PROVIDER_LABELS[self.provider]

    @property
    def paused_reason(self) -> str:
        """Why calls are currently being skipped ("" when they aren't)."""
        transport_paused = str(getattr(self.transport, "paused_reason", "") or "") \
            if self.transport is not None else ""
        if transport_paused:
            return transport_paused
        if self.unavailable:
            return self.unavailable
        return ""

    async def preflight(self) -> str:
        """Check that the configured Ollama service and model are available."""
        if self.runtime is None:
            return ""
        try:
            await self.runtime.preflight(timeout=self.config.timeout_seconds)
        except Exception as e:
            from sellbird.ollama_runtime import OllamaRuntimeError
            error = e if isinstance(e, OllamaRuntimeError) else OllamaRuntimeError(
                f"Ollama preflight failed ({type(e).__name__})."
            )
            await self._mark_unavailable(error)
            return self.unavailable
        if self.unavailable:
            await self._mark_available()
        return ""

    def _fingerprint(self):
        return (self.provider, self.model)

    async def _mark_unavailable(self, error):
        first = not self.unavailable or self.unavailable != str(error)
        self.unavailable = str(error)
        self._unavailable_at = time.monotonic()
        self._unavailable_fingerprint = self._fingerprint()
        if first:
            await self._record_status("paused", self.unavailable,
                                      kind=getattr(error, "kind", "setup"))

    async def _mark_available(self):
        logger.info(f"{self.provider_label} is available again; resuming.")
        self.unavailable = ""
        self._unavailable_fingerprint = None
        await self._record_status("ok", "")

    async def _record_status(self, status: str, reason: str, **extra):
        try:
            await self.state.set_setting(BRAIN_STATUS_KEY, json.dumps({
                "provider": self.provider, "status": status, "reason": reason[:500],
                "since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                **extra,
            }))
        except Exception as e:
            logger.warning(f"Failed to record brain status: {e}")

    async def _record_ollama_call(
        self, *, model: str, task: str, agent: str, duration_ms: int,
        input_tokens: int, output_tokens: int, success: bool,
    ):
        if self.state is None:
            return
        try:
            await self.state.increment_usage(provider="ollama")
            await self.state.record_usage_event(
                agent=agent,
                task=task,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                duration_ms=duration_ms,
                num_turns=1,
                is_error=not success,
                source="ollama_api",
                provider="ollama",
            )
        except Exception as e:
            logger.warning(f"Failed to record Ollama usage event: {type(e).__name__}")

    async def think(
        self,
        prompt: str,
        session_id: str | None = None,
        expect_json: bool = False,
        timeout: float | None = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        agent: str = "",
        task: str = "",
        json_schema: dict | None = None,
    ) -> str:
        """Send a prompt to the configured provider and return the response.

        Retries transient failures with exponential backoff and enforces a
        hard timeout so a hung CLI call can never stall the heartbeat.
        Returns "" on unrecoverable failure (callers already handle empty).

        ``agent``/``task`` label the call in the usage_events ledger so the
        dashboard can attribute tokens and cost to specific work.
        """
        timeout = timeout or self.config.timeout_seconds
        return await self._think_transport(
            prompt, expect_json=expect_json, timeout=timeout, agent=agent, task=task, json_schema=json_schema,
        )

    async def think_json(
        self,
        prompt: str,
        session_id: str | None = None,
        agent: str = "",
        task: str = "",
        json_schema: dict | None = None,
    ) -> dict | list | None:
        """Send a prompt and parse the response as JSON."""
        full_prompt = (
            prompt
            + "\n\nRespond ONLY with valid JSON. No markdown, no explanation."
        )
        kwargs = {
            "session_id": session_id,
            "expect_json": True,
            "agent": agent,
            "task": task,
        }

        if json_schema is not None:
            kwargs["json_schema"] = json_schema

        response = await self.think(
            full_prompt, **kwargs
        )
        self.last_reply_empty = not response
        if not response:
            return None
        parsed = self._extract_json(response)
        if parsed is None:
            logger.error("Failed to parse JSON from brain. Task=%s",
                         task,)
        return parsed

    @staticmethod
    def _extract_json(text: str) -> dict | list | None:
        """Best-effort JSON extraction: strips code fences, then falls back to
        locating the outermost JSON object/array in surrounding prose."""
        cleaned = re.sub(r"^```(?:json)?\s*", "", text.strip())
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass
        # Fall back: model wrapped the JSON in explanation text
        for open_ch, close_ch in (("{", "}"), ("[", "]")):
            start = cleaned.find(open_ch)
            end = cleaned.rfind(close_ch)
            if start != -1 and end > start:
                try:
                    return json.loads(cleaned[start : end + 1])
                except json.JSONDecodeError:
                    continue
        return None

    async def check_usage(self) -> float:
        """Check today's usage on this Brain's provider (own call count).

        Returns the number of calls made today. Errors are treated as
        "over budget is unknown" and return a safe 0.0 so a broken DB read
        doesn't crash the heartbeat.
        """
        try:
            return await self.state.get_usage_today(provider=self.provider)
        except Exception as e:
            logger.warning(f"Could not read usage from state: {e}")
            return 0.0

    async def is_within_budget(
        self, max_daily_calls: int = 200, max_percent: float | None = None
    ) -> bool:
        """Check the local model call budget (there is no subscription quota)."""
        calls = await self.check_usage()
        return calls < max_daily_calls

    async def _think_transport(self, prompt: str, *, expect_json: bool, timeout: float,
                               agent: str, task: str, json_schema: dict | None = None,) -> str:
        """One call through ``self.transport``. Never raises."""
        if self.paused_reason:
            return ""
        try:
            kwargs = {
                "agent": agent,
                "task": task,
                "timeout": timeout,
                "expect_json": expect_json,
            }

            if json_schema is not None:
                kwargs["json_schema"] = json_schema

            text = await asyncio.wait_for(
                self.transport(prompt, **kwargs),
                timeout=timeout,)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.warning(
                "Brain transport failed model=%s task=%s error=%s",
                self.model, task, type(e).__name__,
            )
            from sellbird.ollama_runtime import OllamaRuntimeError
            error = e if isinstance(e, OllamaRuntimeError) else OllamaRuntimeError(
                "Ollama inference timed out." if isinstance(e, asyncio.TimeoutError)
                else f"Ollama inference failed ({type(e).__name__})."
            )
            await self._mark_unavailable(error)
            return ""
        return str(text or "")

    def load_prompt(self, prompt_name: str, **kwargs) -> str:
        """Load a prompt template from the prompts/ directory and fill in variables."""
        try:
            template = _read_knowledge("prompts", prompt_name)
        except FileNotFoundError:
            logger.warning(f"Prompt file not found: {prompt_name}.md")
            return ""
        except OSError as e:
            logger.error(f"Could not read prompt file {prompt_name}.md: {e}")
            return ""
        for key, value in kwargs.items():
            template = template.replace(f"{{{{{key}}}}}", str(value))
        # Surface templating mistakes early instead of sending {{foo}} to the model.
        leftover = re.findall(r"\{\{(\w+)\}\}", template)
        if leftover:
            logger.warning(
                f"Prompt '{prompt_name}' has unfilled variables: {sorted(set(leftover))}"
            )
        return template

    def load_skill(self, skill_name: str) -> str:
        """Load a skill knowledge file from the skills/ directory."""
        try:
            return _read_knowledge("skills", skill_name)
        except FileNotFoundError:
            logger.warning(f"Skill file not found: {skill_name}.md")
            return ""
        except OSError as e:
            logger.error(f"Could not read skill file {skill_name}.md: {e}")
            return ""

    def load_skills_for_agent(self, agent_name: str) -> str:
        """Load all relevant skills for a specific sub-agent.

        Returns concatenated skill content that should be injected
        into the agent's prompts as foundational knowledge.
        """
        # product_knowledge and competitive_intel are auto-generated by the trainer
        # and loaded by every agent that needs product context
        skill_map = {
            "scout": ["prospecting_tactics", "lead_qualification", "account_navigation", "signal_playbook", "product_knowledge"],
            # The writer gets a short prompt (prompts/writer.md) and only the part of
            # signal_playbook that fits each prospect (Writer._signal_guide): long
            # playbooks bury the few rules that matter for a 40-word email.
            "writer": ["product_knowledge", "competitive_intel"],
            "handler": ["objection_handling", "sales_methodology", "offer_strategy", "product_knowledge", "competitive_intel"],
            "sender": ["email_frameworks", "product_knowledge"],
            "linkedin": ["linkedin_outreach", "prospecting_tactics", "product_knowledge"],
        }

        skill_names = skill_map.get(agent_name, [])
        if not skill_names:
            return ""

        sections = []
        for name in skill_names:
            content = self.load_skill(name)
            if content:
                sections.append(content)

        if not sections:
            return ""

        return (
            "\n\n---\n## FOUNDATIONAL KNOWLEDGE\n"
            "Use the following frameworks and best practices to guide your work:\n\n"
            + "\n\n---\n\n".join(sections)
        )
