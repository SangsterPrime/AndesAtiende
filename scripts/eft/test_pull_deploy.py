import copy
import unittest
from unittest.mock import patch

from pull_deploy import REPO, SERVICES, overlay, validate, valid_sha, verify_images


def manifest():
    return {"schema": 1, "repository": REPO, "commit": "a" * 40,
            "run_id": "123", "run_attempt": "1",
            "images": {s: f"ghcr.io/sangsterprime/andesatiende-{s}@sha256:{'b'*64}"
                       for s in set(SERVICES.values())}}


class ApprovalTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate(manifest())["commit"], "a" * 40)
        self.assertFalse(valid_sha("../main"))

    def test_rejects_wrong_repo_tag_or_missing_image(self):
        for field, value in [
            ("repository", "other/repo"), ("commit", "../main"),
            ("run_id", "1;id"), ("run_attempt", 1),
            ("images", {"ia": "ghcr.io/sangsterprime/andesatiende-ia:latest"}),
        ]:
            with self.subTest(field=field):
                m = manifest()
                m[field] = value
                with self.assertRaises(ValueError):
                    validate(m)
        for invalid in ("ghcr.io/other/andesatiende-ia@sha256:" + "b"*64,
                        "ghcr.io/sangsterprime/andesatiende-ia:latest"):
            m = manifest()
            m["images"]["ia"] = invalid
            with self.assertRaises(ValueError):
                validate(m)

    def test_overlay_pins_both_replicas_and_worker_without_ports(self):
        result = overlay(manifest())["services"]
        self.assertEqual(set(result), set(SERVICES))
        self.assertEqual(result["ia-1"]["image"], result["ia-2"]["image"])
        self.assertEqual(result["dominio"]["image"], result["llm-worker"]["image"])
        self.assertTrue(result["gateway"]["volumes"][0].endswith(":ro"))
        self.assertFalse(any("ports" in value for value in result.values()))

    def test_verification_rejects_wrong_revision(self):
        with patch("pull_deploy.run", return_value="image-id " + "c"*40):
            with self.assertRaises((RuntimeError, ValueError)):
                verify_images(manifest())

    def test_verification_accepts_exact_images_and_states(self):
        def run(*args):
            if args[1:3] == ("image", "inspect"):
                return "image-id " + "a"*40
            return "image-id exited 0" if args[-1] == "andesatiende-carga-1" else "image-id running 0"
        with patch("pull_deploy.run", side_effect=run):
            verify_images(manifest())

    def test_verification_rejects_wrong_container(self):
        def run(*args):
            if args[1:3] == ("image", "inspect"):
                return "expected " + "a"*40
            return "other running 0"
        with patch("pull_deploy.run", side_effect=run):
            with self.assertRaises(RuntimeError):
                verify_images(manifest())


if __name__ == "__main__":
    unittest.main()
