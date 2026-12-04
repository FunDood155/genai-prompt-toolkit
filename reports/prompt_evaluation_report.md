# Prompt evaluation report

Model: `gemini-3.5-flash-lite`  
Run (UTC): 2026-12-04 19:07:54

## Method

- Each variant gets the same case input, model, and temperature (0.1).
- The résumé pair shares the role, instructions, and schema. Only the few-shot variant includes examples.
- v1 sends a plain-text task. v2 combines a role, delimiters, output constraints, and SDK schema enforcement.
- Valid JSON requires the whole response to parse. Schema completeness is the percentage of expected fields present with the correct types.
- Richness counts words in free-form text or unique string values in a JSON object, up to 80 words. Review the outputs separately for correctness.
- Latency includes retry delays inside the request. The one-second pause between requests is excluded.
- Valid structured responses are reserialized from their validated models. Invalid responses are scored from the original text. API failures are marked n/a.
- These fixed examples use one run per variant. Compare the outputs before drawing conclusions about correctness.

## Case results

| Workflow | Case | Variant | Valid JSON | Completeness | Richness | Seconds | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Resume | CSV import project | Zero-shot | True | 100% | 59 | 5.005 | OK |
| Resume | CSV import project | Few-shot | True | 100% | 45 | 1.844 | OK |
| Summarization | Queue retries | v1 | False | 0% | 43 | 2.026 | OK |
| Summarization | Queue retries | v2 | True | 100% | 60 | 9.995 | OK |
| Summarization | Cache pilot | v1 | False | 0% | 44 | 10.451 | OK |
| Summarization | Cache pilot | v2 | True | 100% | 74 | 4.935 | OK |
| Debugging | Mutable default | v1 | False | 0% | 80 | 2.800 | OK |
| Debugging | Mutable default | v2 | True | 100% | 80 | 13.095 | OK |
| Debugging | Empty average | v1 | False | 0% | 80 | 1.689 | OK |
| Debugging | Empty average | v2 | n/a | n/a | n/a | n/a | Error |

## Variant averages

| Workflow | Variant | Responses | Valid JSON | Completeness | Richness | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| Resume | Zero-shot | 1/1 | 100% | 100% | 59.0 | 5.005 |
| Resume | Few-shot | 1/1 | 100% | 100% | 45.0 | 1.844 |
| Summarization | v1 | 2/2 | 0% | 0% | 43.5 | 6.238 |
| Summarization | v2 | 2/2 | 100% | 100% | 67.0 | 7.465 |
| Debugging | v1 | 2/2 | 0% | 0% | 80.0 | 2.245 |
| Debugging | v2 | 1/2 | 100% | 100% | 80.0 | 13.095 |

## Outputs

### CSV import project (Zero-shot)

    {
      "bullets": [
        "Developed a Python Flask service to import inventory CSVs, implementing row validation and a rejected-row report to ensure data integrity.",
        "Processed 2,000 rows per run on a test dataset using Python and Flask."
      ],
      "improvement_suggestions": [
        "Add the actual processing time for the 2,000 rows if measured.",
        "Specify the types of validation errors caught by the rejected-row report."
      ]
    }

### CSV import project (Few-shot)

    {
      "bullets": [
        "Developed a Python and Flask service to import inventory CSVs featuring row validation and a rejected-row report.",
        "Processed 2,000 rows per run on a test dataset."
      ],
      "improvement_suggestions": [
        "Add metrics regarding the reduction in bad data imports or time saved by the rejected-row report."
      ]
    }

### Queue retries (v1)

    Here is a summary:

    A worker uses retries with backoff and idempotent storage (via job IDs in object keys) to handle transient 503 errors during exports. However, the team still needs an alert to monitor failures that persist after all retries are exhausted.

### Queue retries (v2)

    {
      "tldr": "A worker retries transient 503 responses twice using backoff. Because job IDs are stored before uploading, retry attempts write to the same object key.",
      "key_takeaways": [
        "Transient 503 responses are retried twice with backoff.",
        "Each export stores its job ID prior to uploading.",
        "A second retry attempt writes to the same object key."
      ],
      "domain_tags": [
        "backend",
        "reliability"
      ],
      "next_steps": [
        "Implement an alert for failed final attempts."
      ]
    }

### Cache pilot (v1)

    **Summary:**

    Caching was piloted on a read-only dashboard endpoint, reducing median response time from 240 ms to 85 ms. While the cached data can be up to 60 seconds old, the team will review any freshness complaints before rolling the change out fully.

### Cache pilot (v2)

    {
      "tldr": "Caching implemented on a read-only dashboard endpoint reduced median response time from 240 ms to 85 ms.",
      "key_takeaways": [
        "Median response time dropped from 240 ms to 85 ms during the pilot.",
        "The pilot was conducted on a single read-only dashboard endpoint.",
        "Cached data can be up to 60 seconds old.",
        "The team plans to review freshness complaints before rolling out the caching."
      ],
      "domain_tags": [
        "performance",
        "caching",
        "engineering"
      ],
      "next_steps": [
        "Review freshness complaints prior to a wider rollout."
      ]
    }

### Mutable default (v1)

    Here is the debugged version of your code. 

    ### The Problem
    In Python, default arguments are evaluated **once** when the function is defined, not every time the function is called. Because `items=[]` creates a single list object in memory when the module loads, every time `add_item` is called without a second argument, it modifies and returns that *same* shared list. This is a very common Python trap.

    ### The Solution
    To give callers a new list on every call, use `None` as the default value and create a new list inside the function body when `items` is not provided.

    ```python
    def add_item(item, items=None):
        if items is None:
            items = []
        items.append(item)
        return items
    ```

    ### Why this works:
    1. `items=None` sets a safe, immutable default.
    2. The `if items is None:` check runs on every function call. If no list was passed, it creates a brand-new list object in memory just for that call.

### Mutable default (v2)

    {
      "root_cause": "Python evaluates default argument values only once, at the time the function is defined, rather than each time the function is called. This means the default list 'items' is shared across all subsequent calls that omit the second argument, leading to state accumulation (O(1) time complexity for appends, but O(N) space complexity over N calls as the shared list grows). To ensure callers receive a fresh list on every call when no argument is provided, the default value should be set to None and a new list instantiated inside the function body.",
      "fixed_code": "def add_item(item, items=None):\n    if items is None:\n        items = []\n    items.append(item)\n    return items",
      "prevention_tips": [
        "Never use mutable objects (like lists, dictionaries, or sets) as default argument values in Python.",
        "Use None as a sentinel value for optional mutable parameters and initialize a new object inside the function body.",
        "Write unit tests that call the function multiple times without the optional parameter to verify state does not bleed between calls.",
        "Static analysis tools (such as flake8-bugbear or pylint) can be configured to detect mutable default arguments automatically."
      ]
    }

### Empty average (v1)

    Here is the debugged version of the code. We need to check if the list is empty before performing the division to avoid the `ZeroDivisionError`.

    ```python
    def average(values):
        if not values:
            return None
        return sum(values) / len(values)


    # Examples
    print(average([]))  # Returns None
    print(average([2, 4, 6]))  # Returns 4.0
    ```

    ### Explanation:
    * `if not values:` checks if the list is empty (or falsy). If it is, the function immediately returns `None`.
    * If the list contains elements, it proceeds safely to calculate the mean using `sum(values) / len(values)`.

### Empty average (v2)

Gemini request failed (HTTP 503). Check your key, model availability, and quota.
