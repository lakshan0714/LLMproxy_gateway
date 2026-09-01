"""
Phase 2 test client — talks only to the LiteLLM gateway (http://localhost:4000),
never to OpenAI directly. Proves: model param, temperature, max_tokens,
streaming, and error handling all work through the gateway.
"""

import time
import statistics
from collections import Counter

from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:4000",
    api_key="sk-lR7umiOVAiYYAcifx204ng",  # the 'team-b' virtual key from Phase 8
)

MODEL = "fast-model"  # the alias defined in litellm_config.yaml


def basic_request():
    print("\n=== 1. Basic request ===")
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Say hello in one sentence."}],
    )
    print(response.choices[0].message.content)
    print("usage:", response.usage)


def temperature_and_max_tokens():
    print("\n=== 2. temperature + max_tokens ===")
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Describe the ocean in detail."}],
        temperature=0.2,
        max_tokens=20,
    )
    print(response.choices[0].message.content)
    print("finish_reason:", response.choices[0].finish_reason)  # expect "length"


def streaming_request():
    print("\n=== 3. Streaming ===")
    stream = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Count from 1 to 10."}],
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            print(delta, end="", flush=True)
    print()  # newline after streaming finishes


def error_handling():
    print("\n=== 4. Error handling (bad model name) ===")
    try:
        response=client.chat.completions.create(
            model="nonexistent-model",
            messages=[{"role": "user", "content": "This should fail."}],
        )
        
    except Exception as e:
        print(f"Caught expected error: {type(e).__name__}: {e}")

def deepseek():
    print("\n=== 4. Error handling (bad model name) ===")
    try:
        response=client.chat.completions.create(
            model="cheap-model",
            messages=[{"role": "user", "content": "what is API?."}],
        )
        print(response.choices[0].message.content)
        print("finish_reason:", response.choices[0].finish_reason) 
    except Exception as e:
        print(f"Caught expected error: {type(e).__name__}: {e}")



def balanced_model_queries():
    """Phase 4 smoke test: 10 simple queries against 'balanced-model'
    (two deployments in litellm_config.yaml sharing that model_name).
    Prints which real model answered each one, so you can eyeball the
    split before scaling up to the full 500-request test."""
    print("\n=== Balanced model: 10 queries ===")
    queries = [f"What is {i} + {i}? Answer with just the number." for i in range(1, 11)]
    for i, q in enumerate(queries, start=1):
        try:
            response = client.chat.completions.create(
                model="balanced-model",
                messages=[{"role": "user", "content": q}],
            )
            answer = response.choices[0].message.content.strip()
            print(f"{i:2}. served_by={response.model:<25} -> {answer}")
        except Exception as e:
            print(f"{i:2}. ERROR: {type(e).__name__}: {e}")


def load_balance_test(n=500):
    """Phase 4 test: send n requests to 'balanced-model' and report the
    distribution across backends plus P50/P95/P99 latency.

    response.model just echoes the alias ('balanced-model'), not the real
    deployment -- LiteLLM's proxy puts the actual routing info in response
    headers instead. On request #1 we print every header it sent back so
    you can see which key actually identifies the deployment on your
    LiteLLM version; if none of CANDIDATE_HEADERS match what gets printed,
    add the real key name to that list.
    """
    CANDIDATE_HEADERS = [
        "x-litellm-model-id",
        "x-litellm-model-api-base",
        "x-litellm-model",
        "x-litellm-deployment",
    ]

    backend_counts = Counter()
    latencies = []
    errors = 0

    for i in range(1, n + 1):
        start = time.perf_counter()
        try:
            raw = client.chat.completions.with_raw_response.create(
                model="balanced-model",
                messages=[{"role": "user", "content": f"What is {i} + {i}? Answer with just the number."}],
            )
            latencies.append(time.perf_counter() - start)

            if i == 1:
                print("=== Response headers (request #1) — check these against CANDIDATE_HEADERS ===")
                for k, v in raw.headers.items():
                    print(f"  {k}: {v}")
                print()

            backend = next((raw.headers[h] for h in CANDIDATE_HEADERS if h in raw.headers), None)
            backend_counts[backend or "unknown"] += 1

        except Exception:
            latencies.append(time.perf_counter() - start)
            errors += 1

        if i % 50 == 0:
            print(f"...{i}/{n} done")

    print("\n=== Load Balancing Results ===")
    print(f"Total requests: {n}")
    print(f"Errors: {errors} ({errors / n * 100:.1f}%)")

    print("\nRequests per backend:")
    for backend, count in backend_counts.most_common():
        print(f"  {backend:<40} {count:4}  ({count / n * 100:.1f}%)")

    if latencies:
        # statistics.quantiles(data, n=100) returns 99 cut points dividing
        # the sorted data into 100 equal-sized groups -- index 49/94/98
        # approximate P50/P95/P99.
        q = statistics.quantiles(sorted(latencies), n=100)
        print("\nLatency:")
        print(f"  P50: {q[49] * 1000:.0f} ms")
        print(f"  P95: {q[94] * 1000:.0f} ms")
        print(f"  P99: {q[98] * 1000:.0f} ms")


if __name__ == "__main__":
     #basic_request()
    # temperature_and_max_tokens()
    # streaming_request()
    # error_handling()
    # deepseek()
    # balanced_model_queries()
     load_balance_test(200)
