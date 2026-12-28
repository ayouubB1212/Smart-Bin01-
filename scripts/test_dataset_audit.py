"""A small synthetic-data test for the dataset-audit workflow."""
import tempfile
import unittest
from pathlib import Path
from vision.audit_dataset import audit


class TestAudit(unittest.TestCase):
    def test_counts_and_no_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for split in ("train", "valid", "test"):
                (root / split / "images").mkdir(parents=True)
                (root / split / "labels").mkdir()
                (root / split / "images" / f"{split}.jpg").write_bytes(b"placeholder")
                (root / split / "labels" / f"{split}.txt").write_text(
                    "0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
            result = audit(root)
            self.assertFalse(result["errors"])
            self.assertTrue(all(v["count"] == 0
                                for v in result["cross_split_source_overlap"].values()))
            self.assertEqual(result["splits"]["train"]["objects"], 1)

    def test_same_photo_in_two_splits_is_found(self):
        for ending in ("_jpg.rf.%s.jpg", "_jpeg.rf.%s.jpg", "_png.rf.%s.jpg"):   # names made by Roboflow
            with tempfile.TemporaryDirectory() as tmp:
                for split in ("train", "valid", "test"):
                    (Path(tmp) / split / "images").mkdir(parents=True)
                    (Path(tmp) / split / "labels").mkdir()
                    (Path(tmp) / split / "images" / ("photo1" + ending % split)).write_bytes(b"placeholder")
                overlap = audit(Path(tmp))["cross_split_source_overlap"]
                self.assertEqual(overlap["train/test"]["count"], 1, ending)


if __name__ == "__main__":
    unittest.main()
