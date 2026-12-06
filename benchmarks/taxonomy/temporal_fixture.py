"""Module-level definition required by Temporal's workflow registry."""
import asyncio

from temporalio import workflow


@workflow.defn
class Stock:
    @workflow.run
    async def run(self, on_hand: int) -> int:
        await asyncio.sleep(60)
        return on_hand - 8
