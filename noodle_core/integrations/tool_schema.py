from copy import deepcopy


SUPPORTED_TYPES = {
    "string",
    "integer",
    "number",
    "boolean",
    "object",
    "array",
}


def build_tool_schema(definition):
    properties = {}
    required = []

    for name, rules in definition.parameters.items():
        kind = rules.get("type")

        if kind not in SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported parameter type: {kind}"
            )

        prop = {"type": kind}

        for key in (
            "description",
            "enum",
            "minimum",
            "maximum",
        ):
            if key in rules:
                prop[key] = deepcopy(rules[key])

        if kind == "string":
            prop["maxLength"] = rules.get(
                "max_length", 4096
            )

        if kind == "array":
            prop["items"] = {}

        if rules.get("required", False):
            required.append(name)

        properties[name] = prop

    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }
