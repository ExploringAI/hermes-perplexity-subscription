from . import effort, transport
import re
import subprocess
from types import SimpleNamespace
from providers import register_provider
from providers.base import ProviderProfile

class Client:
    def __init__(self, **kwargs):
        self.chat = SimpleNamespace(completions=self)
        self.base_url = kwargs.get('base_url')
        self.api_key = kwargs.get('api_key')

    def with_options(self, **kwargs):
        return self

    def close(self):
        pass

    def create(self, *, model, messages, tools=None, stream=False, **kwargs):
        from openai.types.chat import ChatCompletion, ChatCompletionChunk
        module = transport
        data = module.complete(model, messages, tools=tools, reasoning_effort=effort.requested(kwargs))
        if not stream:
            return ChatCompletion(**data)
        def chunks():
            for choice in data['choices']:
                delta = choice['message'].copy()
                if delta.get('tool_calls'):
                    delta['tool_calls'] = [dict(call,index=i) for i,call in enumerate(delta['tool_calls'])]
                for part, finish in [(delta,None),({},choice['finish_reason'])]:
                    yield ChatCompletionChunk(id=data['id'],created=data['created'],model=data['model'],
                        object='chat.completion.chunk',usage=data.get('usage') if finish else None,
                        choices=[dict(index=choice['index'],delta=part,finish_reason=finish)])
        return chunks()

def setup_efforts(model):
    try:
        return effort.levels(model, transport.invoke)
    except (ValueError, OSError, subprocess.SubprocessError):
        return ()


class Subscription(ProviderProfile):
    def build_api_kwargs_extras(self, *, reasoning_config=None, **context):
        if not reasoning_config:
            return {}, {}
        if reasoning_config.get('enabled', True) and 'max_tokens' not in reasoning_config:
            return {}, {'reasoning_effort': reasoning_config.get('effort')}
        # Reject at create(), not in a provider hook Hermes may silently skip.
        return {'reasoning': reasoning_config}, {}

    def setup_status(self, **kwargs):
        return transport.setup_status()

    def missing_command_hint(self):
        return transport.guide()

    def create_client(self, **kwargs):
        return Client(**kwargs)

    def discover_models(self, **kwargs):
        try:
            result = transport.invoke(['models'], b'', kwargs.get('timeout', 10))
            if result.returncode:
                return None
        except (OSError,subprocess.SubprocessError):
            return None
        return [dict(id=mid,label=label.strip(),note='') for mid,label in
                re.findall(r'(?m)^ +([a-z0-9_]+)  +(.+)$',result.stdout.decode('utf-8', 'replace')) if mid.startswith('pplx_')] or None

    def fetch_models(self, **kwargs):
        return [row['id'] for row in self.discover_models(**kwargs) or []] or None

register_provider(Subscription(name='perplexity-subscription-cli', display_name='Perplexity (subscription)',
    description='Perplexity Computer via subscription CLI',auth_type='external_process',
    process_command=transport.COMMAND[0],process_args=transport.COMMAND[1:],base_url='https://perplexity-subscription.invalid/v1',
    setup_reasoning_efforts=setup_efforts,
    api_mode='chat_completions',supports_streaming=False))
