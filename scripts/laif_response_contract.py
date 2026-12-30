"""Expose constrained answer choices to a reader without changing its decoder.
Opt in explicitly. Never rewrite a historical request or a sealed replay.
"""
import json


def choice_lines(schema):
    """Summarise a closed object/array response contract in stable field order."""
    result = []

    def walk(node, path):
        if not isinstance(node, dict):
            raise ValueError("Expected a schema object")
        if any(k in node for k in ("$ref", "allOf", "oneOf", "anyOf", "if", "not")):
            raise ValueError("Unsupported conditional or referenced contract")
        if "enum" in node:
            values = node["enum"]
            if (node.get("type") != "string" or not isinstance(values, list) or not values
                    or any(not isinstance(v, str) or not v.strip() for v in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Expected distinct string choices")
            result.append(path+" = "+json.dumps(values, ensure_ascii=False))
        elif node.get("type") == "object":
            props = node.get("properties")
            if not isinstance(props, dict):
                raise ValueError("Missing fields")
            for k in sorted(props):
                if not k.isidentifier():
                    raise ValueError("Ambiguous field name")
                walk(props[k], path+"."+k)
        elif node.get("type") == "array":
            walk(node.get("items"), path+"[]")
        elif node.get("type") not in ("integer", "boolean", "number", "string", "null"):
            raise ValueError("Unsupported field")

    walk(schema, "$")
    return result


def with_choices(system, schema):
    """Use only trusted application schemas. Keep source text in the user message."""
    lines = choice_lines(schema)
    if not lines:
        return system
    return system+"\nAllowed values by field. Choose by meaning. No item is a default.\n"+"\n".join(lines)
