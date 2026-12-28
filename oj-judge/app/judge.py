import base64
import subprocess

from .config import JUDGE_IMAGE


def run_cpp(source_code: str, tests: list[dict]) -> tuple[str, list[dict]]:
    source = base64.b64encode(source_code.encode()).decode()
    commands = [
        "echo '%s' | base64 -d > main.cpp" % source,
        "if ! g++ -std=c++17 -O2 -pipe -static -s main.cpp -o main 2>compile.log; then echo '__OJ__:COMPILE_ERROR'; cat compile.log; exit 0; fi",
    ]
    for index, test in enumerate(tests, start=1):
        test_input = base64.b64encode(str(test.get("input", "")).encode()).decode()
        expected = base64.b64encode(str(test.get("output", "")).encode()).decode()
        commands.append("echo '%s' | base64 -d > input_%s" % (test_input, index))
        commands.append("echo '%s' | base64 -d > expected_%s" % (expected, index))
        commands.append("timeout 2s ./main < input_%s > actual_%s 2> runtime_%s" % (index, index, index))
        commands.append("code=$?; if [ $code -eq 124 ]; then echo '__OJ__:TIME_LIMIT_EXCEEDED:%s'; exit 0; fi" % index)
        commands.append("if [ $code -ne 0 ]; then echo '__OJ__:RUNTIME_ERROR:%s'; cat runtime_%s; exit 0; fi" % (index, index))
        commands.append(
            f"diff -q -Z -- actual_{index} expected_{index} >/dev/null; "
            "case $? in "
            f"0) echo '__OJ__:ACCEPTED:{index}' ;; "
            f"1) echo '__OJ__:WRONG_ANSWER:{index}'; exit 0 ;; "
            "*) echo '__OJ__:SYSTEM_ERROR'; exit 0 ;; esac"
        )
    commands.append("echo '__OJ__:ACCEPTED_ALL'")
    script = "\n".join(commands) + "\n"
    completed = subprocess.run(
        ["docker", "run", "--rm", "-i", "--network", "none", "--cpus", "1", "--memory", "256m", "--pids-limit", "64", JUDGE_IMAGE, "bash", "-s"],
        input=script.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
    )
    output = completed.stdout.decode(errors="replace")
    markers = [line for line in output.splitlines() if line.startswith("__OJ__:")]
    marker = next((line for line in reversed(markers) if not line.endswith("ACCEPTED_ALL")), "__OJ__:SYSTEM_ERROR")
    parts = marker.split(":")
    final_result = parts[1] if len(parts) > 1 else "SYSTEM_ERROR"
    if final_result == "SYSTEM_ERROR":
        raise RuntimeError("判题容器未能完成输出比较")
    if final_result == "ACCEPTED_ALL":
        result = "ACCEPTED"
    else:
        result = final_result
    test_results = [{"index": index, "result": "NOT_RUN"} for index in range(1, len(tests) + 1)]
    for item in markers:
        item_parts = item.split(":")
        if len(item_parts) == 3 and item_parts[1] in {"ACCEPTED", "WRONG_ANSWER", "RUNTIME_ERROR", "TIME_LIMIT_EXCEEDED"}:
            test_results[int(item_parts[2]) - 1]["result"] = item_parts[1]
    if result == "COMPILE_ERROR":
        for item in test_results:
            item["result"] = "COMPILE_ERROR"
    return result, test_results
