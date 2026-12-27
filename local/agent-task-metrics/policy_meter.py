"""Offline timing sidecar. Only decide() can propose a key."""
import json
import sys
from time import monotonic_ns

from policy import decide
from tokenizers import Tokenizer


def predict(ids, count):
    # Fresh context per decision. Return only generated ids, never dispatch them.
    with torch.inference_mode():
        x = torch.tensor([ids])
        cache = None
        output = []
        for _ in range(count):
            response = model(x, past_key_values=cache, use_cache=True)
            cache = response.past_key_values
            x = response.logits[:, -1].argmax(-1, keepdim=True)
            output.append(x.item())
        return output


if __name__ == "__main__":
    shadow = sys.argv[1] == "shadow"
    tokenizer = Tokenizer.from_file("weights/tokenizer.json")
    if shadow:
        import torch
        from transformers import GPT2LMHeadModel

        torch.set_num_threads(1)
        model = GPT2LMHeadModel.from_pretrained("weights", local_files_only=True,
                                              use_safetensors=True).eval()
    print("ready", flush=True)
    for packet in sys.stdin.buffer:
        begin = monotonic_ns()
        key = decide(**json.loads(packet))
        planned = monotonic_ns()
        prompt = tokenizer.encode(packet.decode()).ids
        answer = tokenizer.encode(key).ids
        encoded = monotonic_ns()
        stats = dict(plan=(planned - begin) // 1000, tokenize=(encoded - planned) // 1000,
                     prompt_tokens=len(prompt), key_tokens=len(answer))
        if shadow:
            start = monotonic_ns()
            ids = predict(prompt, len(answer))
            stats.update(inference=(monotonic_ns() - start) // 1000,
                         generated=ids, exact=ids == answer)
        print(json.dumps([key, stats]), flush=True)
