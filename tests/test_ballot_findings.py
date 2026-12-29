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
    even where no TLC jar is configured. States are packed into ints
    (peer fields, vote/elected/term masks) so the five-node profile,
    which grew past 700k states when ObserveHigherTerm was added,
    stays fast enough for CI.

    Peer pack: term 2 bits, role 2 bits (0 follower, 1 candidate,
    2 leader), vote+1 3 bits, seen-votes mask above that. The audit
    packs one voter mask per (term, candidate); elected packs one
    leader mask per term; terms packs one term mask per node.
    """
    majority = node_count // 2 + 1

    def pack(term, role, vote, seen):
        return term | (role << 2) | ((vote + 1) << 4) | (seen << 7)

    peers0 = tuple(pack(0, 0, -1, 0) for _ in range(node_count))
    terms0 = sum(1 << (i * (max_term + 1)) for i in range(node_count))
    start = (peers0, 0, 0, terms0)
    seen = {start}
    stack = [start]
    edges = 0
    audit_stride = node_count * node_count
    node_mask = (1 << node_count) - 1

    while stack:
        peers, audit, elected, terms = stack.pop()
        for t in range(max_term):
            leaders = (elected >> (t * node_count)) & node_mask
            assert leaders & (leaders - 1) == 0, ("two leaders", t)
            combined = 0
            for c in range(node_count):
                voters = (audit >> (t * audit_stride + c * node_count)) & node_mask
                assert combined & voters == 0, ("two votes", t, c)
                combined |= voters
                if leaders >> c & 1:
                    assert voters.bit_count() >= majority
        decoded = [(p & 3, (p >> 2) & 3, ((p >> 4) & 7) - 1, p >> 7)
                   for p in peers]

        def add(new_peers, new_audit, new_elected, new_terms):
            nonlocal edges
            edges += 1
            state = (new_peers, new_audit, new_elected, new_terms)
            if state not in seen:
                seen.add(state)
                stack.append(state)

        for i, (term, role, _vote, votes) in enumerate(decoded):
            term_mask = (terms >> (i * (max_term + 1))) & ((1 << (max_term + 1)) - 1)
            assert term_mask >> term & 1
            assert term_mask >> (term + 1) == 0
            if role != 2 and term + 1 <= max_term:
                nxt = term + 1
                new_peers = list(peers)
                new_peers[i] = pack(nxt, 1, i, 1 << i)
                new_audit = audit | (1 << ((nxt - 1) * audit_stride
                                           + i * node_count + i))
                new_terms = terms | (1 << (i * (max_term + 1) + nxt))
                add(tuple(new_peers), new_audit, elected, new_terms)
            if role == 1 and votes.bit_count() >= majority:
                new_peers = list(peers)
                new_peers[i] = pack(term, 2, i, votes)
                new_elected = elected | (1 << ((term - 1) * node_count + i))
                add(tuple(new_peers), audit, new_elected, terms)
            for observed in {peer[0] for peer in decoded if peer[0] > term}:
                new_peers = list(peers)
                new_peers[i] = pack(observed, 0, -1, 0)
                new_terms = terms | (1 << (i * (max_term + 1) + observed))
                add(tuple(new_peers), audit, elected, new_terms)
            if role != 1:
                continue
            for voter in range(node_count):
                if voter == i:
                    continue
                v_term, v_role, v_vote, v_seen = decoded[voter]
                if term < v_term or (votes >> voter) & 1:
                    continue
                if not (v_vote == -1 or v_term < term or v_vote == i):
                    continue
                if v_role == 2 and v_term >= term:
                    continue
                if log_ends[i] < log_ends[voter]:
                    continue
                new_peers = list(peers)
                new_peers[voter] = pack(term, 0, i, v_seen)
                new_peers[i] = pack(term, 1, i, votes | (1 << voter))
                new_audit = audit | (1 << ((term - 1) * audit_stride
                                           + i * node_count + voter))
                new_terms = terms | (1 << (voter * (max_term + 1) + term))
                add(tuple(new_peers), new_audit, elected, new_terms)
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
        self.assertEqual((states, edges), (1180, 2330))

    def test_mirror_single_node_and_equal_logs(self):
        self.assertEqual(explore_election(1, 2, (0,)), (5, 4))
        states, _edges = explore_election(3, 2, (0, 0, 0))
        self.assertEqual(states, 3534)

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
        self.assertEqual((states, edges), (783305, 2868555))

    def test_model_states_the_safety_invariants(self):
        text = (SPEC_DIR / "BallotElection.tla").read_text(encoding="utf-8")
        for name in ("OneLeaderPerTerm", "OneVotePerTerm", "LeaderHasMajority",
                     "TermsNeverGoBackwards", "Grant", "BecomeLeader",
                     "ObserveHigherTerm"):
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
