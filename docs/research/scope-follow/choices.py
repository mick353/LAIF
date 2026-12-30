"""Controlled comparison of explicit choices and ordering with identical source and gates."""
import json
import frames
from roles import source, matrix, mb
from scripts.laif_response_contract import with_choices


def read(text, component, backend, *, visible=True, reverse=False):
    packet = source(text)
    prompt, schema = frames.request(packet, component)
    if reverse:
        props = schema["properties"]["cases"]["items"]["properties"]
        for key in ("b_power", "c_operation", "d_effect"):
            field = props[key]
            field["enum"] = field["enum"][::-1]
    task = with_choices(frames.TASK, schema) if visible else frames.TASK
    response = backend.generate(task, prompt, schema, 3072)
    if response.get("finish") != "stop":
        raise ValueError("Incomplete generation")
    raw = json.loads(response["text"], object_pairs_hook=matrix.unique)
    return dict(**frames.resolve(text, component, packet, raw, schema), raw=raw,
                profile=frames.PROFILE+("-choices" if visible else "")+("-reversed" if reverse else ""),
                prompt_sha256=mb.sha(mb.canonical([task, prompt, schema])))
