import unittest

from detector.dataset import ALLOWLIST, BOUNDED_FEE, STRUCT_FEE, corpus, make_sample
from detector.model import name_baseline, rule_baseline, train
from detector.dataset import split
import random


class RuleTests(unittest.TestCase):
    def test_each_generated_class_matches_the_rules(self):
        rng = random.Random(1)
        for label in ("benign", "hidden_mint", "honeypot", "unbounded_fee", "blacklist", "trading_switch"):
            for index in range(6):
                sample = make_sample(label, index, rng)
                self.assertEqual(rule_baseline(sample.source), label, (label, index, sample.disguised))

    def test_name_baseline_misses_disguised_admin_functions(self):
        rng = random.Random(2)
        for label in ("hidden_mint", "honeypot", "unbounded_fee", "blacklist", "trading_switch"):
            obvious = make_sample(label, 0, rng)
            hidden = make_sample(label, 1, rng)
            self.assertFalse(obvious.disguised)
            self.assertTrue(hidden.disguised)
            self.assertEqual(name_baseline(obvious.source), label)
            self.assertEqual(name_baseline(hidden.source), "benign")
            self.assertEqual(rule_baseline(hidden.source), label)

    def test_known_gaps(self):
        self.assertEqual(rule_baseline(BOUNDED_FEE), "benign")
        self.assertEqual(rule_baseline(STRUCT_FEE), "benign")
        self.assertEqual(rule_baseline(ALLOWLIST), "benign")


class ModelTests(unittest.TestCase):
    def test_logistic_beats_names_on_disguise(self):
        samples = corpus(per_class=36, seed=3)
        train_set, test_set = split(samples, seed=3)
        model = train(train_set, epochs=400, seed=3)
        disguised = [sample for sample in test_set if sample.disguised]
        name_hits = sum(name_baseline(s.source) == s.label for s in disguised)
        model_hits = sum(model.predict(s.source) == s.label for s in disguised)
        self.assertEqual(name_hits, 0)
        self.assertGreater(model_hits / len(disguised), 0.9)


if __name__ == "__main__":
    unittest.main()
