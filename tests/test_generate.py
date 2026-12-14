import io
import json
import os
from pathlib import Path
import sys
import threading
import unittest
import urllib.error
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "beats-parallel" / "scripts"))
import generate as gen


def job(name):
    return {"id": name, "spec": "Return a sum function.", "model": gen.DEFAULT}


class GeneratorTests(unittest.TestCase):
    def test_only_literal_loopback_is_accepted(self):
        for url in ["http://127.0.0.1:8080/v1", "http://[::1]:8060/v1/"]:
            with patch.dict(os.environ, BEATS_PARALLEL_BASE_URL=url):
                self.assertEqual(gen.endpoint(), url.rstrip("/"))
        for url in ["http://127.0.0.1:0/v1", "https://example.org/v1",
                    "http://localhost:80/v1", "http://127.0.0.1:8/v1?query=1",
                    "http://127.0.0.1:1@example.org/v1", "http://127.0.0.1:65536/v1"]:
            with self.subTest(url=url), patch.dict(os.environ, BEATS_PARALLEL_BASE_URL=url):
                with self.assertRaises(ValueError):
                    gen.endpoint()
        self.assertIsNone(gen.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.org"))

    def test_ignores_unrelated_endpoint_setting(self):
        with patch.dict(os.environ, {"BEATS_BASE_URL": "https://example.org", "BEATS_PARALLEL_BASE_URL": ""}), \
                patch.object(gen, "CONFIG") as config:
            config.read_text.return_value = '{"base_url":"http://127.0.0.1:8888/v1"}'
            self.assertEqual(gen.endpoint(), "http://127.0.0.1:8888/v1")

    def test_python_syntax_checked_without_execution(self):
        def check(source, mode="python"):
            return gen.interpret({"status": "completed", "output_text": source}, mode)["state"]
        self.assertEqual(check("def floor_even(n):\n    return n & ~"), "invalid_code")
        self.assertEqual(check("x = ("), "invalid_code")
        self.assertEqual(check("raise AssertionError()"), "candidate")
        self.assertEqual(check("```python\ndef f(): return 1\n```"), "candidate")
        self.assertEqual(check("def floor_even(n)\n  n & ~1\nend", None), "candidate")

    def test_entire_batch_is_validated_before_dispatch(self):
        self.assertEqual(gen.parse_jobs('[{"id":"t","spec":"x"}]')[0]["model"], "gemini-3.0-pro")
        for jobs in [[], [job("a")] * 2, [{**job("a"), "model": "nano-banana-pro"}],
                     [{**job("a"), "spec": "测" * 8300}], [{**job("b"), "tools": ["shell"]}],
                     [job(str(i)) for i in range(9)], [job("x"), {"id": "z", "spec": " "}]]:
            with self.assertRaises(ValueError):
                gen.parse_jobs(json.dumps(jobs))

    def test_independent_calls_overlap_and_results_stay_ordered(self):
        barrier = threading.Barrier(2, timeout=3)
        def respond(task):
            barrier.wait()
            return {"state": "candidate", "code": task["id"]}
        out = gen.run_batch([job("a"), job("b")], 2, respond)
        self.assertEqual([r["code"] for r in out], ["a", "b"])

    def test_rate_limit_preserves_sibling_and_stops_pending_jobs(self):
        def respond(task):
            if task["id"] == "a":
                return gen.failure("upstream 429", 502, "12")
            return {"state": "candidate", "code": "pass"}
        send = Mock(side_effect=respond)
        out = gen.run_batch([job(i) for i in "abcd"], 2, send)
        self.assertEqual([r["state"] for r in out], ["rate_limited", "candidate", "not_sent", "not_sent"])
        self.assertEqual(out[0]["retry_after_seconds"], 12)
        self.assertEqual(send.call_count, 2)

    def test_candidate_requires_real_completed_text(self):
        def result(**kwargs):
            return gen.interpret({"status": "completed", **kwargs})["state"]
        self.assertEqual(result(output_text="print(1)"), "candidate")
        self.assertEqual(result(output=[{"type":"message","content":[{"type":"output_text","text":"ok"}]}]), "candidate")
        self.assertEqual(result(output_text="模型本次没有返回任何内容（finish_reason=stop）。"), "empty")
        self.assertEqual(result(output_text="x", usage={"output_tokens":0}), "empty")
        self.assertEqual(result(output_text="x", status="incomplete"), "incomplete")
        self.assertEqual(result(output=[{"type":"function_call"}]), "unexpected_item")
        self.assertEqual(result(output=[{"type":"message","content":[{"type":"refusal"}]}]), "refused")
        self.assertEqual(result(output_text="NEEDS_INPUT signature"), "needs_input")
        self.assertEqual(result(error={"code":"context_length_exceeded"}), "context_exceeded")

    @patch("generate.urllib.request.build_opener")
    def test_request_sends_no_tools_or_files_and_does_not_retry(self, build):
        transport = build.return_value
        transport.open.return_value = io.BytesIO(b'{"status":"completed","output_text":"return 42"}')
        out = gen.request_job(job("one"), "http://127.0.0.1:8888/v1", 128, 5)
        self.assertEqual(out["state"], "candidate")
        req = transport.open.call_args[0][0]
        body = json.loads(req.data)
        self.assertEqual(body["tools"], [])
        self.assertEqual(body["input"], job("one")["spec"])
        self.assertFalse(body["stream"])
        self.assertEqual(body["max_output_tokens"], 128)
        self.assertEqual(req.full_url, "http://127.0.0.1:8888/v1/responses")
        self.assertEqual(transport.open.call_count, 1)

    @patch("generate.urllib.request.build_opener")
    def test_errors_do_not_expose_upstream_details(self, build):
        transport = build.return_value
        transport.open.side_effect = urllib.error.HTTPError("", 502, "", {}, io.BytesIO(b"upstream 429 private-data"))
        self.assertEqual(gen.request_job(job("x"), "http://127.0.0.1:1/v1", 16, 1), {"state":"rate_limited"})
        transport.open.side_effect = TimeoutError()
        self.assertEqual(gen.request_job(job("y"), "http://127.0.0.1:1/v1", 16, 1), {"state":"transport_error"})


if __name__ == "__main__":
    unittest.main()
