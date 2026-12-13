import sys

with open('nutrilense/evaluation/evaluate.py', 'r', encoding='utf-8') as f:
    text = f.read()

dup_to = '''    """Run func(*args) with a timeout (seconds).
    Returns (result, elapsed) if completed, raises TimeoutError otherwise.
    """
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(func, *args)
        start = time.perf_counter()
        try:
            result = future.result(timeout=timeout)
            elapsed = time.perf_counter() - start
            return result, elapsed
        except concurrent.futures.TimeoutError as te:
            # Cancel the future; result not ready
            future.cancel()
            raise TimeoutError(f"Operation timed out after {timeout} seconds") from te
'''
if dup_to in text:
    text = text.replace(dup_to, '')

split_marker = '    ap = argparse.ArgumentParser()'
first_idx = text.find(split_marker)
second_idx = text.find(split_marker, first_idx + len(split_marker))
if second_idx != -1:
    text = text[:second_idx]
    text += '''
    print("\\n".join(md))


if __name__ == "__main__":
    main()
'''

with open('nutrilense/evaluation/evaluate.py', 'w', encoding='utf-8') as f:
    f.write(text)
print("Evaluate.py deduped, total lines:", len(text.splitlines()))
