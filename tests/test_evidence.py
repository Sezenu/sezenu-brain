"""Synthetic evidence ranking checks. No vault, network or optional models."""

import unittest

from brain import Note
from evidence import negative, select, spoken


def note(name, body, day=0, kind="decision"):
    return Note(name + ".md", name, kind, day * 86400, body)


def rows(*pairs):
    return [(score, n, n.body) for score, n in pairs]


class EvidenceTests(unittest.TestCase):
    def test_absolute_coverage_and_gap_at_both_scales(self):
        a = note("First", "Amber release checklist")
        b = note("Second", "Amber deployment")
        for score in (1, 33):
            def strong(query, ratio):
                return select([a, b], query, rows((score, a), (score * ratio, b)), 1)[1]["strong"]
            self.assertTrue(strong("amber release", .72))
            self.assertFalse(strong("amber release", .85))
            self.assertFalse(strong("amber release checklist rollout", .2))
            self.assertFalse(strong("amber", .2))
            self.assertFalse(strong("amber release 3", .2))
            self.assertFalse(strong("no amber release", .2))
        b.body = a.body
        self.assertFalse(strong("amber release", .1))

    def test_quoted_speech_comes_last_and_starts_no_conflict(self):
        said = note("Pace", "Owner's words: \"never make me wait for the amber release\"\n\nWork in parallel.", 3, "preference")
        plain = note("Rollout", "Allow the amber release on Monday")
        self.assertTrue(spoken(said, {"amber", "release"}))
        self.assertFalse(spoken(said, {"amber", "parallel"}))
        self.assertFalse(spoken(plain, {"amber", "release"}))
        self.assertFalse(spoken(said, {"cobalt"}))  # Matched some other way, such as through the glossary.
        result, stats = select([said, plain], "amber release", rows((1, said), (.4, plain)), 2)
        self.assertEqual([plain, said], [r[1] for r in result])
        self.assertEqual(0, stats["conflicts"])

    def test_conflict_beats_duplicate_and_blocks_shortcut(self):
        a = note("Policy", "Allow amber release")
        b = note("Policy copy", a.body)
        c = note("Other", "Never allow amber release")
        result, stats = select([a, b, c], "amber release", rows((1, a), (.9, b), (.3, c)), 2)
        self.assertEqual([a, c], [r[1] for r in result])
        self.assertEqual(1, stats["conflicts"])
        self.assertFalse(stats["strong"])
        self.assertTrue(negative("don’t go"))
        self.assertTrue(negative("jamais"))
        self.assertFalse(negative("notebook release"))

    def test_overview_does_not_hide_conflict(self):
        overview = note("Index", "amber release details", kind="note")
        a = note("Allow", "Allow amber release")
        b = note("Deny", "Never allow amber release")
        chosen, info = select([overview, a, b], "amber release", rows((1, overview), (.8, a), (.6, b)), 2)
        self.assertEqual([a, b], [c[1] for c in chosen])
        self.assertEqual(1, info["conflicts"])

    def test_diversity(self):
        a = note("Alpha", "Amber release checklist")
        b = note("Alpha copy", a.body)
        c = note("Beta", "Amber release schedule")
        result, stats = select([a, b, c], "amber release", rows((1, a), (.95, b), (.85, c)), 2)
        self.assertEqual(c, result[-1][1])
        self.assertEqual(1, stats["diverse"])

    def test_bounded_age_bias_and_durable_preference(self):
        a = note("Earlier", "Amber release checklist")
        b = note("Later", "Amber release checklist", 365)
        def first(score):
            return select([a, b], "amber release", rows((1, a), (score, b)))[0][0][1]
        self.assertEqual(b, first(.96))
        self.assertEqual(a, first(.8))
        a.kind = "preference"
        self.assertEqual(a, first(.96))

    def test_one_hop_only_and_no_unscoped_or_irrelevant_neighbors(self):
        a = note("Policy", "Amber release [[Guide|details]] [[Lunch]] [[Private]]")
        b = note("Guide", "Amber release checklist [[Extra]]")
        c = note("Lunch", "Amber kitchen")
        d = note("Extra", "Amber release notes")
        e = note("Private", "Amber release credentials")
        result, stats = select([a, b, c, d], "amber release", rows((1, a), (.9, e)))
        self.assertEqual([a, b], [r[1] for r in result])
        self.assertEqual(1, stats["related"])
        self.assertFalse(stats["strong"])

    def test_ids_restrict_both_originals_and_neighbors(self):
        a = note("Ticket", "API-123 amber release [[Guide]]")
        b = note("Guide", "API-1234 amber release")
        result, stats = select([a, b], "API-123 amber release", rows((1, b), (.5, a)))
        self.assertEqual([a], [r[1] for r in result])
        self.assertFalse(stats["strong"])
        self.assertEqual([], select([a, b], "API-99", rows((1, b)))[0])

    def test_constraints_and_polarity(self):
        from evidence import constraints
        self.assertNotEqual(constraints("use v2.1"), constraints("use v3.1"))
        self.assertNotEqual(constraints("GPT4"), constraints("GPT5"))
        self.assertNotEqual(constraints("Reject API-123 at -5"), constraints("Reject API-123 at 5"))
        self.assertNotEqual(constraints("API-1 enabled API-2 disabled"), constraints("API-2 enabled API-1 disabled"))
        self.assertEqual(constraints("API-123 sin retención de 7 días"), constraints("API-123 no 7 day retention"))
        self.assertFalse(negative("No domingo à noite faço uma panela de sopa"))
        a = note("Policy", "Allow amber release")
        self.assertTrue(select([a], "no amber release", rows((1, a)))[1]["conflicts"])

    def test_connectivity_and_policy_are_independent(self):
        from evidence import constraints
        original = constraints("Quelle base de données pour la recherche sans connexion en avion ?")
        for rewrite in ("offline search database", "flight search without internet", "no internet on the plane"):
            self.assertEqual(original, constraints(rewrite))
        self.assertNotEqual(original, constraints("online search database"))
        from evidence import compatible
        self.assertFalse(compatible("recherche en ligne", "offline search"))
        self.assertFalse(compatible("online and offline search", "offline search"))
        self.assertFalse(compatible("no network requests", "offline search"))
        self.assertNotEqual(original, constraints("never use the offline database"))
        self.assertNotEqual(constraints("no public release"), constraints("public release"))

    def test_technical_anchor_requires_separation(self):
        a = note("Storage choice", "SQLite offline database")
        b = note("Cloud storage", "SQLite offline archive")
        # A partial match in plain ASCII still requires a follow-up.
        plain = "SQLite offline pour quel usage ?"
        self.assertFalse(select([a], plain, rows((1, a)))[1]["strong"])
        q = "SQLite offline für welche Suche?"
        self.assertTrue(select([a], q, rows((1, a)))[1]["strong"])
        self.assertFalse(select([a, b], q, rows((1, a), (.7, b)))[1]["strong"])
        self.assertFalse(select([a], "Pourquoi SQLite ?", rows((1, a)))[1]["strong"])
        # "Plan" and "test" are everyday words here, not a technical phrase.
        c = note("Test plan", "Plan and test the archive")
        self.assertFalse(select([c], "Vad är nästa plan och test för mig?", rows((1, c)))[1]["strong"])
        self.assertTrue(select([a], "SQLite offline 検索に使う?", rows((1, a)))[1]["strong"])

    def test_negative_purpose_and_direct_prohibition(self):
        from evidence import compatible
        original = "What changed so readers do not leave in the first thirty seconds?"
        self.assertTrue(compatible(original, "change so readers do not leave in the first thirty seconds"))
        self.assertTrue(compatible(original, "first 30 seconds reader retention"))
        self.assertFalse(compatible("Ne pas partager les fichiers", "Share the files"))
        self.assertFalse(compatible("Never publish", "Publish"))

    def test_empty(self):
        self.assertEqual(([], dict(strong=False, conflicts=0, related=0, diverse=0)),
                         select([], "release", []))


if __name__ == "__main__":
    unittest.main()
