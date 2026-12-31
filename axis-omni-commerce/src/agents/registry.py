"""Canonical registry shared by the orchestrator and model adapters."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
import json


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    role: str
    prompt_path: str | None = None
    can_veto: bool = False
    instruction: str = ""


PRIMARY = ("AXIS_OMNI", "AXIS", "VERITY", "DIRECTOR", "BEACON")


class AgentRegistry:
    def __init__(self, repo_root: str | Path, agents: Iterable[AgentSpec] | None = None) -> None:
        self.repo_root = Path(repo_root)
        self.aliases: dict[str, str] = {}
        if agents is None:
            config = json.loads((self.repo_root / "config/agent-registry-v3.json").read_text())
            collected = []
            for role, record in zip(PRIMARY, config["primary_roles"], strict=True):
                self.aliases[record["id"]] = role
                collected.append(AgentSpec(role, record["function"], f"prompts/roles/{role}.md", role == "VERITY"))
            for record in config["specialists"]:
                agent_id = record["id"]
                paths = list((self.repo_root / "prompts/modules").glob(f"agent_{agent_id[1:]}_*.md"))
                if len(paths) > 1:
                    raise ValueError(f"Ambiguous module: {agent_id}")
                path = record.get("prompt_path") or (str(paths[0].relative_to(self.repo_root)) if paths else None)
                collected.append(AgentSpec(agent_id, record["name"], path, False, record.get("function", "")))
            for name, role in config["operating_personas"].items():
                collected.append(AgentSpec("persona:" + name, name, instruction=role))
            agents = collected
        self._agents = {}
        for agent in agents:
            if agent.agent_id in self._agents:
                raise ValueError(f"Duplicate agent: {agent.agent_id}")
            if agent.prompt_path and not (self.repo_root / agent.prompt_path).is_file():
                raise FileNotFoundError(agent.prompt_path)
            self._agents[agent.agent_id] = agent

    def get(self, agent_id: str) -> AgentSpec:
        return self._agents[self.aliases.get(agent_id, agent_id)]

    def prompt(self, agent_id: str) -> str:
        spec = self.get(agent_id)
        protocol = (self.repo_root / "prompts/MASTER_PROMPTER_OPERATING_PROTOCOL.md").read_text(encoding="utf-8")
        role_prompt = (self.repo_root / spec.prompt_path).read_text(encoding="utf-8") if spec.prompt_path else ""
        return "\n\n".join((protocol, f"Role: {spec.role}. {spec.instruction}", role_prompt))

    def ids(self) -> list[str]:
        return list(self._agents)
