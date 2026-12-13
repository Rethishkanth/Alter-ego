"""LIVE smoke test for the Ollama door. Usage: python -m scripts.llm_smoke [--model NAME]"""
import argparse
import asyncio
import sys
import time

from pydantic import BaseModel

from app.core.errors import AppError
from app.providers.llm import OllamaLLM
from app.providers.llm_json import generate_json


class Item(BaseModel):
    i: int
    category: str


class Tagged(BaseModel):
    items: list[Item]


TITLES = ["Learn Python in 10 minutes", "Best pasta recipe ever", "Cats being silly"]


async def main(model: str | None) -> int:
    llm = OllamaLLM(model=model or "llama3.2:3b")
    try:
        t0 = time.perf_counter()
        ok = await llm.warm_up()
        print(f"warm_up_ok={ok} warm_up_ms={int((time.perf_counter() - t0) * 1000)}")

        t0 = time.perf_counter()
        await llm.generate(system="You are terse.", user="Say hello in 3 words.", max_tokens=20)
        print(f"plain_ms={int((time.perf_counter() - t0) * 1000)}")

        listing = "\n".join(f"{n}. {t}" for n, t in enumerate(TITLES, 1))
        t0 = time.perf_counter()
        _obj, _res, attempts = await generate_json(
            llm, system="Assign a one-word category to each numbered title. Reply as JSON.",
            user=listing, schema=Tagged, max_tokens=200)
        print(f"json_attempts={attempts} json_ms={int((time.perf_counter() - t0) * 1000)}")
        print("SMOKE OK")
        return 0
    except AppError as exc:
        print(f"SMOKE FAILED: {exc.code}")
        return 1
    finally:
        await llm.aclose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=None)
    sys.exit(asyncio.run(main(parser.parse_args().model)))
