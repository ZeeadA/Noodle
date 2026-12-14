"""Explicitly registered, validated, capability-scoped tools."""
import json


class ToolRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, name, description, handler):
        if name in self._tools:
            raise ValueError(f'Duplicate tool: {name}')
        self._tools[name] = (description, handler)

    def schemas(self, allowed=None):
        return [dict(type='function', function=dict(name=name, description=description,
                parameters={'type': 'object', 'properties': {'query': {'type': 'string',
                'description': 'Tool-specific argument described above'}}, 'required': ['query'],
                'additionalProperties': False})) for name, (description, _) in self._tools.items() if allowed is None or name in allowed]

    def call(self, name, arguments):
        if name not in self._tools:
            return {'error': 'Unknown or disabled tool'}
        if not isinstance(arguments, dict) or set(arguments) != {'query'}:
            return {'error': 'Expected exactly one query argument'}
        query = arguments['query']
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 300:
            return {'error': 'Query must be a nonempty string of at most 300 characters'}
        if any(ord(c) < 32 for c in query):
            return {'error': 'Control characters are not allowed'}
        try:
            result = self._tools[name][1](query.strip())
            # Enforce JSON serialization at the registry boundary.
            json.dumps(result)
            return result
        except Exception as exc:
            return {'error': f'Tool failed ({type(exc).__name__})'}
