"""Bound HTTP admission before synchronous auth/endpoint work borrows DB slots.

The ordinary SQL pool has15 slots. Keeping at most12 admitted HTTP requests
leaves room for delivery audits and short-lived websocket snapshots. Queued
requests wait asynchronously, without consuming a worker thread or DB session.
"""
import asyncio
import json
from weakref import WeakKeyDictionary

from app.config import get_settings


class _Budget:
    def __init__(self, capacity):
        self.semaphore=asyncio.Semaphore(capacity)
        self.waiting=0
        self.users=0


class DatabaseAdmissionMiddleware:
    def __init__(self,app,*,concurrency=None,max_waiting=None,wait_ms=None):
        settings=get_settings()
        self.app=app
        self.capacity=concurrency if concurrency is not None else settings.database_request_concurrency
        self.max_waiting=max_waiting if max_waiting is not None else settings.database_request_queue
        self.wait_seconds=(wait_ms if wait_ms is not None else settings.database_request_wait_ms)/1000
        if not 1<=self.capacity<=12 or not 0<=self.max_waiting<=256 or self.wait_seconds<=0:
            raise ValueError('Invalid finite database admission budget')
        self.budgets=WeakKeyDictionary()

    @staticmethod
    async def busy(send):
        body=json.dumps({'success':False,'data':None,'error':'database_capacity_busy',
                         'message':'Service busy. Retry shortly.'}).encode()
        await send({'type':'http.response.start','status':503,'headers':[
            (b'content-type',b'application/json'),(b'content-length',str(len(body)).encode()),
            (b'cache-control',b'no-store'),(b'retry-after',b'1')]})
        await send({'type':'http.response.body','body':body})

    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or not scope.get('path','').startswith('/api/v1/') or scope.get('method')=='OPTIONS':
            return await self.app(scope,receive,send)
        loop=asyncio.get_running_loop()
        budget=self.budgets.get(loop)
        if budget is None:
            budget=_Budget(self.capacity);self.budgets[loop]=budget
        budget.users+=1
        acquired=False
        try:
            if budget.semaphore.locked():
                if budget.waiting>=self.max_waiting:
                    return await self.busy(send)
                budget.waiting+=1
                try:
                    await asyncio.wait_for(budget.semaphore.acquire(),self.wait_seconds)
                    acquired=True
                except asyncio.TimeoutError:
                    return await self.busy(send)
                finally:
                    budget.waiting-=1
            else:
                await budget.semaphore.acquire();acquired=True
            return await self.app(scope,receive,send)
        finally:
            if acquired:budget.semaphore.release()
            budget.users-=1
            # A completed test/client loop must not remain retained by its
            # semaphore through the weak-key map. Active bursts keep one budget.
            if budget.users==0 and self.budgets.get(loop) is budget:
                del self.budgets[loop]
