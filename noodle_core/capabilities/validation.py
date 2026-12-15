class ValidationError(ValueError):
    pass


TYPES = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "object": dict,
    "array": list,
}


def validate_parameters(schema, arguments):
    if not isinstance(arguments, dict):
        raise ValidationError("Arguments must be an object")

    unknown = set(arguments) - set(schema)

    if unknown:
        raise ValidationError(
            f"Unknown parameters: {sorted(unknown)}"
        )

    validated = {}

    for name, rules in schema.items():
        if name not in arguments:
            if rules.get("required", False):
                raise ValidationError(
                    f"Missing parameter: {name}"
                )
            continue

        value = arguments[name]
        kind = rules.get("type")

        if kind not in TYPES:
            raise ValidationError(
                f"Unsupported parameter type: {kind}"
            )

        if not isinstance(value, TYPES[kind]):
            raise ValidationError(
                f"{name} must be {kind}"
            )

        if kind in ("integer", "number") and isinstance(value, bool):
            raise ValidationError(
                f"{name} must be numeric"
            )

        if kind == "string":
            if len(value) > rules.get("max_length", 4096):
                raise ValidationError(
                    f"{name} exceeds maximum length"
                )

        if kind in ("integer", "number"):
            if "minimum" in rules and value < rules["minimum"]:
                raise ValidationError(f"{name} below minimum")

            if "maximum" in rules and value > rules["maximum"]:
                raise ValidationError(f"{name} above maximum")

        if "enum" in rules and value not in rules["enum"]:
            raise ValidationError(f"Invalid value for {name}")

        validated[name] = value

    return validated
