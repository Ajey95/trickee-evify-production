"""Bounded process-local pools; Redis carries the shared state across workers."""
import asyncio
from functools import lru_cache

from app.config import get_settings

_async_clients = {}


def shared_key(suffix):
    return f"{get_settings().redis_namespace}:{suffix}"


def async_client(url):
    from redis.asyncio import Redis
    key = (asyncio.get_running_loop(), url)
    if key not in _async_clients:
        _async_clients[key] = Redis.from_url(
            url, decode_responses=True, max_connections=32,
            socket_connect_timeout=1, socket_timeout=.05, retry_on_timeout=False,
        )
    return _async_clients[key]


async def warm_async_pool(url, connections):
    """Complete TLS handshakes before admitting latency-bounded requests."""
    client = async_client(url)
    pool = client.connection_pool
    borrowed = []
    from redis.exceptions import ConnectionError, TimeoutError
    try:
        for _ in range(min(32, connections)):
            for attempt in range(3):
                connection=None
                try:
                    connection=await pool.get_connection('PING')
                    await connection.send_command('PING')
                    await connection.read_response()
                except BaseException as exc:
                    if connection is not None:
                        try:await connection.disconnect()
                        finally:await pool.release(connection)
                    if not isinstance(exc,(ConnectionError,TimeoutError)) or attempt==2:raise
                    await asyncio.sleep(.05*(attempt+1))
                else:
                    borrowed.append(connection);break
    finally:
        for connection in borrowed:
            await pool.release(connection)


@lru_cache(maxsize=2)
def sync_client(url):
    from redis import Redis
    return Redis.from_url(url, decode_responses=True, max_connections=16,
                          socket_connect_timeout=1, socket_timeout=.05, retry_on_timeout=False)


def warm_sync_pool(url, connections):
    pool = sync_client(url).connection_pool
    borrowed = []
    from redis.exceptions import ConnectionError, TimeoutError
    import time
    try:
        for _ in range(min(16, connections)):
            for attempt in range(3):
                connection=None
                try:
                    connection=pool.get_connection('PING')
                    connection.send_command('PING')
                    connection.read_response()
                except BaseException as exc:
                    if connection is not None:
                        try:connection.disconnect()
                        finally:pool.release(connection)
                    if not isinstance(exc,(ConnectionError,TimeoutError)) or attempt==2:raise
                    time.sleep(.05*(attempt+1))
                else:
                    borrowed.append(connection);break
    finally:
        for connection in borrowed:
            pool.release(connection)


async def close_async_clients():
    loop = asyncio.get_running_loop()
    for key in list(_async_clients):
        if key[0] is loop:
            await _async_clients.pop(key).aclose()
