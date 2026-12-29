"""Offline checks for the Ballot findings lane (RF-014)."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = ROOT / "findings" / "specs" / "ballot"
REPORT = ROOT / "findings" / "ballot.md"
PIN = "a38b43119fd2a3dd5c066066296dba7a1b5174af"



def explore_election(node_count, max_term, log_ends):
    """Exhaustive Python mirror of BallotElection.tla transitions.

    Corroboration only: this is not a TLC run and proves nothing about
    the Rust code. It checks the same invariants over every reachable
    bounded state so a model typo that breaks safety is caught in CI
    even where no TLC jar is configured.
    """
    from collections import deque

    majority = node_count // 2 + 1
    peers0 = tuple((0, "follower", -1, frozenset()) for _ in range(node_count))
    audit0 = tuple(tuple(frozenset() for _ in range(node_count))
                   for _ in range(max_term))
    elected0 = tuple(frozenset() for _ in range(max_term))
    terms0 = tuple(frozenset({0}) for _ in range(node_count))
    start = (peers0, audit0, elected0, terms0)
    seen = {start}
    queue = deque([start])
    edges = 0

    def add(state):
        nonlocal edges
        edges += 1
        if state not in seen:
            seen.add(state)
            queue.append(state)

    while queue:
        peers, audit, elected, terms = queue.popleft()
        for t in range(max_term):
            assert len(elected[t]) <= 1, ("two leaders in one term", t)
            for voter in range(node_count):
                voted = [c for c in range(node_count) if voter in audit[t][c]]
                assert len(voted) <= 1, ("two votes in one term", t, voter)
            for leader in elected[t]:
                assert len(audit[t][leader]) >= majority
        for i, (term, _role, _vote, _seen) in enumerate(peers):
            assert term in terms[i]
            assert all(old <= term for old in terms[i])
        for i in range(node_count):
            term, role, _vote, votes = peers[i]
            if role != "leader" and term + 1 <= max_term:
                nxt = term + 1
                new_peers = list(peers)
                new_peers[i] = (nxt, "candidate", i, frozenset({i}))
                new_audit = [list(row) for row in audit]
                new_audit[nxt - 1][i] = new_audit[nxt - 1][i] | {i}
                new_terms = list(terms)
                new_terms[i] = new_terms[i] | {nxt}
                add((tuple(new_peers),
                     tuple(tuple(row) for row in new_audit),
                     elected, tuple(new_terms)))
            if role == "candidate" and len(votes) >= majority:
                new_peers = list(peers)
                new_peers[i] = (term, "leader", i, votes)
                new_elected = list(elected)
                new_elected[term - 1] = new_elected[term - 1] | {i}
                add((tuple(new_peers), audit, tuple(new_elected), terms))
            if role != "candidate":
                continue
            for voter in range(node_count):
                if voter == i:
                    continue
                v_term, v_role, v_vote, v_seen = peers[voter]
                if term < v_term or voter in votes:
                    continue
                if not (v_vote == -1 or v_term < term or v_vote == i):
                    continue
                if v_role == "leader" and v_term >= term:
                    continue
                if log_ends[i] < log_ends[voter]:
                    continue
                new_peers = list(peers)
                new_peers[voter] = (term, "follower", i, v_seen)
                new_peers[i] = (term, "candidate", i, votes | {voter})
                new_audit = [list(row) for row in audit]
                new_audit[term - 1][i] = new_audit[term - 1][i] | {voter}
                new_terms = list(terms)
                new_terms[voter] = new_terms[voter] | {term}
                add((tuple(new_peers),
                     tuple(tuple(row) for row in new_audit),
                     elected, tuple(new_terms)))
    return len(seen), edges

class BallotModelTests(unittest.TestCase):
    def test_adapter_accepts_the_pinned_standalone_inputs(self):
        from refutal.config import read_config
        from refutal.tlc_lex import check_standalone
        from refutal.tlc_source import read_tlc_source

        config = SPEC_DIR / "refutal.toml"
        checks = read_config(config)
        self.assertEqual(
            [check.case.name for check in checks],
            ["ballot-election-three", "ballot-election-five", "ballot-election-one"],
        )
        for check in checks:
            with self.subTest(check=check.case.name):
                self.assertEqual(check.target, "DanielMellen-University/Ballot")
                self.assertIsNotNone(check.tla)
                source = read_tlc_source(config.parent, check.tla)
                check_standalone(check.tla, source)

    def test_mirror_three_nodes_one_leader_per_term(self):
        states, edges = explore_election(3, 2, (2, 1, 0))
        self.assertEqual((states, edges), (231, 407))

    def test_mirror_single_node_and_equal_logs(self):
        self.assertEqual(explore_election(1, 2, (0,)), (5, 4))
        states, _edges = explore_election(3, 2, (0, 0, 0))
        self.assertEqual(states, 813)

    def test_report_and_source_pin_agree(self):
        import json

        pin = json.loads((SPEC_DIR / "source-pin.json").read_text(encoding="utf-8"))
        self.assertEqual(pin["commit"], PIN)
        text = REPORT.read_text(encoding="utf-8")
        self.assertIn(f"https://github.com/DanielMellen-University/Ballot/tree/{PIN}", text)
        self.assertIn("read-only inspection", text)
        self.assertIn("Native verdict: not run.", text)
        self.assertIn("No property is reported as proved", text)

    def test_preflight_evidence_is_not_run(self):
        import hashlib
        import json

        evidence = json.loads((SPEC_DIR / "preflight.json").read_text(encoding="utf-8"))
        config = (SPEC_DIR / "refutal.toml").read_bytes()
        self.assertEqual(evidence["config_sha256"], hashlib.sha256(config).hexdigest())
        self.assertEqual(
            [result["check"] for result in evidence["results"]],
            ["ballot-election-three", "ballot-election-five", "ballot-election-one"],
        )
        for result in evidence["results"]:
            self.assertEqual(result["outcome"], "skipped")
            self.assertEqual(result["scope"], "not_run")

    def test_crlf_checkout_of_ballot_spec_matches_lf_pin(self):
        import tempfile

        from refutal.config import read_config
        from refutal.tlc_source import read_tlc_source

        config = SPEC_DIR / "refutal.toml"
        check = read_config(config)[0]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in (check.tla.spec, check.tla.config):
                data = (SPEC_DIR / name).read_bytes().replace(b"\n", b"\r\n")
                (root / name).write_bytes(data)
            source = read_tlc_source(root, check.tla)
            self.assertNotIn(b"\r\n", source.spec)
            self.assertEqual(source.spec, (SPEC_DIR / check.tla.spec).read_bytes())

    def test_mirror_five_nodes(self):
        states, edges = explore_election(5, 2, (2, 2, 1, 0, 0))
        self.assertEqual((states, edges), (59659, 163209))

    def test_model_states_the_safety_invariants(self):
        text = (SPEC_DIR / "BallotElection.tla").read_text(encoding="utf-8")
        for name in ("OneLeaderPerTerm", "OneVotePerTerm", "LeaderHasMajority",
                     "TermsNeverGoBackwards", "Grant", "BecomeLeader"):
            self.assertIn(name, text)
        for cfg, profile in (("Three.cfg", "LogEndsThree"),
                             ("Five.cfg", "LogEndsFive"),
                             ("One.cfg", "LogEndsOne")):
            config = (SPEC_DIR / cfg).read_text(encoding="utf-8")
            self.assertIn("INVARIANT OneLeaderPerTerm", config)
            # TLC config files cannot assign tuple literals; LogEnds must
            # override to a module-defined tuple.
            self.assertNotIn("<<", config)
            self.assertIn(f"LogEnds <- {profile}", config)
            self.assertIn(f"{profile} ==", text)
