from starlette.responses import JSONResponse

class BodyLimit:
    """Limita o corpo recebido, inclusive sem Content-Length."""
    def __init__(self, app, limit=32768): self.app, self.limit = app, limit
    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http': return await self.app(scope, receive, send)
        size = 0; chunks = []
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect': return
            size += len(message.get('body', b''))
            if size > self.limit:
                return await JSONResponse({'detail': 'Corpo excede limite'}, status_code=413)(scope, receive, send)
            chunks.append(message)
            if not message.get('more_body', False): break
        async def replay():
            if chunks: return chunks.pop(0)
            return await receive()
        await self.app(scope, replay, send)
