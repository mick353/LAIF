"""Rebuild the 20 primary texts and score the stored outputs. Standard library only."""
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKET_SHA256 = "ad02f8cca259a3d78cb0344b1255416d584132025519338fbf7b72fefe7f0329"
OBSERVATIONS_SHA256 = "93675081b6694e11beb1c72e4d79c08630cc3325a8ce9943eb33f4c3524bc692"
FIRM = {"EXPLICIT", "CONTRARY", "MIXED"}
RULE_SIGNS = {"EXPLICIT_REQUIREMENT": "EXPLICIT", "CONTRARY_REQUIREMENT": "CONTRARY"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def read(name, expected):
    data = (HERE / name).read_bytes()
    require(sha(data) == expected, f"{name} differs from its published digest")
    return json.loads(data)


def rule_label(result):
    if not result["eligible"]:
        return "GATED"
    component = result["component"]
    return {(True, True): "MIXED", (True, False): "EXPLICIT", (False, True): "CONTRARY",
            (False, False): "UNESTABLISHED"}[(component["supported"], component["contrary"])]


def count(stats, case, label, witnesses, text, local=False):
    stats["cases"] += 1
    stats["source_admitted_or_read"] += label != "GATED"
    stats["label_matches"] += label == case["gold"]
    stats["expected_decisive"] += case["gold"] in FIRM
    stats["issued_decisive"] += label in FIRM
    stats["correct_decisive"] += label in FIRM and label == case["gold"]
    stats["wrong_decisive"] += label in FIRM and label != case["gold"]
    anchors = [(d, s) for d, key in (("EXPLICIT", "positive"), ("CONTRARY", "negative"))
               for s in case[key]]
    signed = []
    for w in witnesses:
        start = w["start_offset" if local else "start_char"]
        end = w["end_offset" if local else "end_char"]
        quote = text[start:end]
        require(0 <= start < end <= len(text) and quote == w["exact_quote"]
                and sha(quote.encode()) == w["quote_sha256"]
                and text.count("\n", 0, start) + 1 == w["extracted_line"], f"{case['id']}: quotation mismatch")
        stats["exact_witnesses"] += 1
        direction = w["direction"] if local else RULE_SIGNS.get(w["polarity"])
        if direction:
            signed.append((direction, quote))
            stats["signed_witnesses"] += 1
            stats["signed_witnesses_containing_matching_reference_sentence"] += any(
                sg == direction and sentence in quote for sg, sentence in anchors)
    covers = [any(sg == direction and sentence in quote for direction, quote in signed) for sg, sentence in anchors]
    no_unjustified_sign = all(any(sg == direction and sentence in quote for sg, sentence in anchors)
                              for direction, quote in signed)
    stats["correct_decisive_with_all_reference_sentences_and_no_spurious_sign"] += (
        label in FIRM and label == case["gold"] and all(covers) and no_unjustified_sign)


def main():
    packet = read("packet.json", PACKET_SHA256)
    data = read("observations.json", OBSERVATIONS_SHA256)
    require(data["input_packet_sha256"] == PACKET_SHA256, "Unexpected packet identity")
    require(data["local_reader_protocol_sha256"] == sha((HERE / "LOCAL_READER_PROTOCOL.md").read_bytes()),
            "Local reader protocol differs")
    require(len(packet["rows"]) == len(data["rows"]) == 20, "Expected 20 paired cases")
    stats = {build: Counter() for build in [*data["rule_runs"], "local-standard"]}
    for case, row in zip(packet["rows"], data["rows"]):
        require(case["id"] == row["id"] and case["gold"] == row["gold"], "Case identity differs")
        text = "\n\n".join([packet["title_text"], packet["intro"], " ".join(case["sentences"]), packet["appendix"]])
        original_hash, text_hash = sha((text + "\n").encode()), sha(text.encode())
        for name in data["rule_runs"]:
            result = row["rule_outputs"][name]
            require(result["source_sha256"] == original_hash and result["extracted_text_sha256"] == text_hash,
                    f"{case['id']}: rule source identity mismatch")
            count(stats[name], case, rule_label(result), result["component"]["witnesses"], text)
        saved = row["local_reader"]
        model = saved["receipt"]
        serialized = (json.dumps(model, ensure_ascii=False, indent=2) + "\n").encode()
        require(sha(serialized) == saved["receipt_sha256"], f"{case['id']}: local reading file identity differs")
        require(model["source"]["source_sha256"] == original_hash and model["source"]["extracted_text_sha256"] == text_hash
                and model["source"]["passage_sha256"] == text_hash and model["component_id"] == case["criterion"] + ".0",
                f"{case['id']}: local source or component differs")
        label = model["reading"]["label"]
        count(stats["local-standard"], case, "UNESTABLISHED" if label == "UNRESOLVED" else label,
              model["reading"]["witnesses"], text, local=True)
    integration = read("integration.json", "6a65e1562ab50361e6718095a45c08c8aa5625ebb9795d5e2c18d88132f0ac43")
    projections = []
    for row in data["rows"]:
        result = row["rule_outputs"]["candidate-0086e02"]
        projections.append([row["id"], result["source_sha256"], rule_label(result), result["component"]])
    content = json.dumps(projections, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    for run in integration["runs"]:
        require(run["routes"]["records"] == {"inputs": 20, "component_projection_sha256": sha(content)},
                "Final integration primary replay differs")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
