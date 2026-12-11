"""Compress large finance reads without changing operational response handling."""
from starlette.middleware.gzip import GZipMiddleware

class FinanceCompression:
    def __init__(self,app):
        self.app=app
        self.compressed=GZipMiddleware(app,minimum_size=1200,compresslevel=3)
    async def __call__(self,scope,receive,send):
        target=self.compressed if scope['type']=='http' and scope.get('path','').startswith('/api/v1/finance/') else self.app
        await target(scope,receive,send)
