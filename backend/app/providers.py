import httpx, time

class ProviderUnavailable(Exception): pass
class ProviderUncertain(Exception): pass

class Provider:
    def __init__(self, settings, transport=None):
        self.settings = settings
        self.transport = transport
    async def complete(self, messages, max_tokens):
        s = self.settings
        if s.provider_mode == 'disabled': raise ProviderUnavailable()
        if s.provider_mode == 'mock':
            content = '[SIMULAÇÃO — NÃO É INFERÊNCIA REAL] Gateway operacional.'
            return {'content': content, 'prompt_tokens': sum(len(m['content'].encode()) for m in messages), 'completion_tokens': min(max_tokens, 16), 'simulated': True}
        # Endpoints são configurados pelo operador, nunca por entrada do cliente.
        async with httpx.AsyncClient(timeout=s.timeout_seconds, transport=self.transport, follow_redirects=False, trust_env=False) as client:
            for url in s.provider_urls.split(','):
                try:
                    response = await client.post(url.rstrip('/') + '/chat/completions',
                        headers={'Authorization': 'Bearer ' + s.provider_key},
                        json={'model': s.provider_model, 'messages': messages, 'max_tokens': max_tokens, 'stream': False})
                    # Só 429 permite failover: rejeição explícita antes da inferência.
                    if response.status_code == 429: continue
                    if response.status_code in {400, 401, 403, 404, 422}: raise ProviderUnavailable()
                    if response.status_code != 200: raise ProviderUncertain()
                    data = response.json()
                    usage = data['usage']
                    prompt, output = usage['prompt_tokens'], usage['completion_tokens']
                    if type(prompt) is not int or type(output) is not int or min(prompt, output) < 0:
                        raise ProviderUncertain()
                    content = data['choices'][0]['message']['content']
                    if not isinstance(content, str): raise ProviderUncertain()
                    return {'content': content, 'prompt_tokens': prompt, 'completion_tokens': output, 'simulated': False}
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
                    # Timeout pode ter gerado custo. Não reenviar nem liberar reserva.
                    raise ProviderUncertain() from None
        raise ProviderUnavailable()
