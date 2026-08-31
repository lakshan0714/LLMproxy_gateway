"""
Phase 2 test client — talks only to the LiteLLM gateway (http://localhost:4000),
never to OpenAI directly. Proves: model param, temperature, max_tokens,
streaming, and error handling all work through the gateway.
"""

from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:4000",
    api_key="sk-anything",  # no auth enforced yet (that's Phase 8)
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
        client.chat.completions.create(
            model="nonexistent-model",
            messages=[{"role": "user", "content": "This should fail."}],
        )
    except Exception as e:
        print(f"Caught expected error: {type(e).__name__}: {e}")


if __name__ == "__main__":
    basic_request()
    temperature_and_max_tokens()
    streaming_request()
    error_handling()
