---
name: cited-tests
requires: [criterion-scenarios]
codes: [E020, W014]
config: [sync]
docs: docs/github-sync.md#cited-tests
summary: Records proved by the tests and formal checks they cite in checks, met or done when those pass on main.
checks:
  - tests/test_proof.py::test_every_cited_test_must_pass
  - tests/test_proof.py::test_a_criterion_is_met_when_its_cited_tests_pass_on_main
  - tests/test_proof.py::test_a_failing_cited_test_after_the_issue_closed_opens_a_regression
  - tests/test_proof.py::test_a_plan_step_closes_on_its_own_cited_tests
  - tests/test_proof.py::test_a_review_cannot_stand_in_for_cited_tests
  - tests/test_proof.py::test_a_feature_ships_on_its_cited_tests_whatever_its_status
  - tests/test_proof_check.py::test_a_cited_test_that_does_not_exist_is_e020
  - tests/test_proof_check.py::test_a_review_alone_must_say_why_no_test_can_prove_it
  - tests/test_proof_check.py::test_the_results_file_holds_every_test_outcome
  - tests/test_proof_check.py::test_the_runner_runs_the_tests_that_records_cite
  - tests/test_formal_citations.py::test_a_cited_invariant_that_the_model_does_not_define_is_e020
  - tests/test_formal_citations.py::test_a_record_may_cite_a_test_and_a_model_together
  - tests/test_formal_citations.py::test_a_formal_citation_with_no_result_withholds_the_pass
---

A record can also cite a model check or a proof as `CHECKER:PATH#NAME`.
[Decision 0030](../../../docs/decisions/0030-evidence-citations.md) owns that form, and
[formal citations](../../../docs/github-sync.md#formal-citations) says what the check and
the sync do with one.
