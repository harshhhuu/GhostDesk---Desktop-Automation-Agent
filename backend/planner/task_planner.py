"""
GhostDesk Task Planner — Converts natural language commands into executable step plans.

Uses a single LLM call to generate a full JSON plan (speed optimization rule #2).
The executor then runs through this plan step-by-step.
"""

import json
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict

from backend.llm.provider import LLMProvider


# --- Plan Data Structures ---

@dataclass
class PlanStep:
    """A single executable step in a task plan."""
    step: int
    tool: str           # navigate, click, type, extract_text, screenshot, scroll, wait
    args: Dict[str, Any]
    description: str
    verification: Optional[str] = None  # How to verify this step succeeded

@dataclass
class TaskPlan:
    """Complete execution plan for a task."""
    task: str
    steps: List[PlanStep] = field(default_factory=list)
    reasoning: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task": self.task,
            "reasoning": self.reasoning,
            "steps": [asdict(s) for s in self.steps],
        }


# --- System Prompt ---

PLANNER_SYSTEM_PROMPT = """You are GhostDesk's Task Planner. You break down user commands into precise, executable browser automation steps.

## Available Tools

1. **navigate** — Go to a URL
   args: { "url": "https://..." }

2. **click** — Click an element on the page
   args: { "selector": "CSS selector or text content", "description": "what this element is" }

3. **type** — Type text into an input field
   args: { "selector": "CSS selector", "text": "text to type", "clear_first": true/false }

4. **extract_text** — Extract text content from the page
   args: { "selector": "CSS selector or 'body' for full page" }

5. **screenshot** — Take a screenshot of the current page
   args: {}

6. **scroll** — Scroll the page
   args: { "direction": "down" or "up", "amount": pixels }

7. **wait** — Wait for a specified duration
   args: { "seconds": number }

8. **keyboard** — Press keyboard keys
   args: { "key": "Enter" or "Tab" or "Escape" etc. }

## Rules

1. Generate the COMPLETE plan in one response — do NOT leave steps for later.
2. Always start with a **navigate** step to the relevant website.
3. Use descriptive CSS selectors. Prefer IDs > names > aria-labels > text content.
4. For search tasks: navigate to site → find search input → type query → press Enter/click search → extract results.
5. Add a **screenshot** step after critical actions for verification.
6. Include a verification hint for each step (how to check it worked).
7. Be specific — "click the search button" not "click the button".
8. Keep plans concise — typically 4-8 steps.

## Output Format

Respond with ONLY valid JSON in this exact format:
{
  "task": "original user command",
  "reasoning": "brief explanation of your approach",
  "steps": [
    {
      "step": 1,
      "tool": "navigate",
      "args": { "url": "https://..." },
      "description": "Go to Amazon.in",
      "verification": "check url contains amazon"
    }
  ]
}"""


class TaskPlanner:
    """Generates execution plans from natural language commands."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def plan(self, command: str) -> TaskPlan:
        """Convert a natural language command into an executable TaskPlan.

        Makes a single LLM call and parses the JSON response.
        On parse failure, retries once with error feedback.
        """
        user_prompt = f"Create an execution plan for this task:\n\n\"{command}\""

        # First attempt
        raw_response = await self.provider.generate(
            prompt=user_prompt,
            system_prompt=PLANNER_SYSTEM_PROMPT,
            json_mode=True,
            temperature=0.1,  # Low temp for deterministic plans
        )

        plan = self._parse_plan(raw_response, command)
        if plan:
            return plan

        # Retry with error feedback
        retry_prompt = (
            f"Your previous response was not valid JSON. "
            f"Please try again. Create an execution plan for:\n\n\"{command}\"\n\n"
            f"Previous response that failed to parse:\n{raw_response[:500]}"
        )
        raw_response = await self.provider.generate(
            prompt=retry_prompt,
            system_prompt=PLANNER_SYSTEM_PROMPT,
            json_mode=True,
            temperature=0.0,
        )

        plan = self._parse_plan(raw_response, command)
        if plan:
            return plan

        # Final fallback — return a minimal plan
        return TaskPlan(
            task=command,
            reasoning="Failed to generate a detailed plan. Attempting basic execution.",
            steps=[
                PlanStep(
                    step=1,
                    tool="screenshot",
                    args={},
                    description="Take a screenshot of the current state",
                    verification="screenshot captured",
                )
            ],
        )

    def _parse_plan(self, raw: str, command: str) -> Optional[TaskPlan]:
        """Parse LLM JSON response into a TaskPlan object."""
        try:
            # Clean up response — remove markdown code fences if present
            text = raw.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1]  # Remove first line
                if text.endswith("```"):
                    text = text[:-3]
                text = text.strip()

            data = json.loads(text)

            steps = []
            for s in data.get("steps", []):
                steps.append(PlanStep(
                    step=s.get("step", len(steps) + 1),
                    tool=s.get("tool", "screenshot"),
                    args=s.get("args", {}),
                    description=s.get("description", ""),
                    verification=s.get("verification"),
                ))

            if not steps:
                return None

            return TaskPlan(
                task=data.get("task", command),
                reasoning=data.get("reasoning", ""),
                steps=steps,
            )
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"Plan parse error: {e}")
            return None
