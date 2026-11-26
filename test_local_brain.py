
import asyncio
import json
import logging
import sys

from sellbird.brain import Brain
from sellbird.config import BrainConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
    stream=sys.stdout
)


async def main():
    brain = Brain(
        state=None,
        brain_config=BrainConfig(
            provider="ollama",
            model="qwen3:4b"
        )
    )

    print("Provider:", brain.provider)
    print("Model:", brain.model)

    error = await brain.preflight()

    if error:
        raise RuntimeError(error)

    print("Preflight: PASSED")

    result = await brain.think_json(
        """
        Generate an ideal customer profile for an
        AI-powered inventory management product.

        Return a JSON object containing:
        industry, company_size, pain_points,
        and buying_signals.
        """,
        agent="analyst",
        task="local_icp_test"
    )

    assert isinstance(result, dict), "Expected JSON object"

    required = {
        "industry",
        "company_size",
        "pain_points",
        "buying_signals"
    }

    assert required.issubset(result), "Missing required fields"

    print(json.dumps(result, indent=2))
    print("LIVE BRAIN INTEGRATION: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
