import argparse
import asyncio

from creatorlens_core.config import Settings
from redis.asyncio import Redis

from .api.sessions import Role, issue


async def main(role: Role) -> None:
    if Settings().app_env == "production":
        raise SystemExit("Demo login disabled")
    async with Redis.from_url(str(Settings().redis_url)) as cache:
        print(await issue(cache, role))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=["operator", "viewer"])
    asyncio.run(main(parser.parse_args().role))
