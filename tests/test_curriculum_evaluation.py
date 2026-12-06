import unittest

from labs.curriculum.ml import benchmark, predict
from labs.curriculum.nlp import baseline, evaluate
from labs.curriculum.retrieval import evaluate as retrieve
from labs.curriculum.retrieval import lexical


class CurriculumEvaluation(unittest.TestCase):
    def test_baselines_and_serializable_model(self):
        model, report = benchmark()
        self.assertEqual(report["test_rows"], 240)
        self.assertLessEqual(report["model_hits"], report["review_capacity"])
        self.assertGreater(predict(model, [3, 8, 1]), predict(model, [0, 0, 24]))
        self.assertEqual(len(report["cluster_centers"]), 3)

    def test_labeled_cases(self):
        self.assertTrue(all(all(row["matches"].values()) for row in evaluate(baseline)))
        self.assertGreaterEqual(retrieve(lexical)["correct"], 4)
        self.assertEqual(lexical("billing", "carrier accessorial invoice"), None)
