from __future__ import annotations

import json

from redis.asyncio import Redis

from config import settings


class CrawlQueue:
    def __init__(self) -> None:
        self.redis = Redis.from_url(settings.redis_url, decode_responses=True)
        self.pending_key = "crawl:pending"
        self.failed_key = "crawl:failed"
        self.completed_key = "crawl:completed"

    async def push_pending(self, payload: dict) -> None:
        await self.redis.rpush(self.pending_key, json.dumps(payload))

    async def pop_pending(self) -> dict | None:
        raw = await self.redis.lpop(self.pending_key)
        return json.loads(raw) if raw else None

    async def mark_failed(self, payload: dict) -> None:
        await self.redis.rpush(self.failed_key, json.dumps(payload))

    async def mark_completed(self, payload: dict) -> None:
        await self.redis.rpush(self.completed_key, json.dumps(payload))
