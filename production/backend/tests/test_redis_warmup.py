"""Startup may recover transient handshakes without changing live deadlines."""
import asyncio
from types import SimpleNamespace
import pytest
from redis.exceptions import TimeoutError as RedisTimeoutError
from redis.exceptions import ResponseError
from app.services import redis_clients


@pytest.mark.parametrize('failure',['connect','read','fatal_read'])
@pytest.mark.parametrize('asynchronous',[False,True])
@pytest.mark.parametrize('recover',[False,True])
def test_warmup_recovers_a_transient_connection_and_releases_every_slot(monkeypatch,failure,asynchronous,recover):
    connections=[];released=[];disconnected=[];failed=[]
    class Connection:
        def send_command(self,*args):pass
        def read_response(self):
            if failure in {'read','fatal_read'} and (not failed or not recover or failure=='fatal_read'):
                failed.append(True)
                raise (ResponseError('invalid startup response') if failure=='fatal_read' else RedisTimeoutError('transient startup read'))
            return 'PONG'
        def disconnect(self):disconnected.append(self)
    class Pool:
        def get_connection(self,*args):
            if failure=='connect' and (not failed or not recover):
                failed.append(True);raise RedisTimeoutError('transient startup handshake')
            connection=Connection();connections.append(connection);return connection
        def release(self,connection):released.append(connection)
    pool=Pool()
    if asynchronous:
        class AsyncConnection:
            def __init__(self,inner):self.inner=inner
            async def send_command(self,*args):return self.inner.send_command(*args)
            async def read_response(self):return self.inner.read_response()
            async def disconnect(self):return self.inner.disconnect()
        class AsyncPool:
            async def get_connection(self,*args):return AsyncConnection(pool.get_connection(*args))
            async def release(self,connection):pool.release(connection.inner)
        monkeypatch.setattr(redis_clients,'async_client',lambda url:SimpleNamespace(connection_pool=AsyncPool()))
        warm=lambda:asyncio.run(redis_clients.warm_async_pool('synthetic',4))
    else:
        monkeypatch.setattr(redis_clients,'sync_client',lambda url:SimpleNamespace(connection_pool=pool))
        warm=lambda:redis_clients.warm_sync_pool('synthetic',4)
    recovered=recover and failure!='fatal_read'
    if recovered:warm()
    else:
        with pytest.raises(ResponseError if failure=='fatal_read' else RedisTimeoutError):warm()
    attempts=1 if recovered or failure=='fatal_read' else 3
    assert len(failed)==attempts,'Only transient startup failures may be retried, and retries must remain finite'
    assert len(connections)==(4+(failure=='read') if recovered else attempts*(failure!='connect'))
    assert len(released)==len(connections) and len(set(released))==len(connections)
    assert len(disconnected)==len(failed)*(failure!='connect'),'A failed read must never return a live protocol stream to the pool'
