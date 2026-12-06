# B-074 plan (test first; tests/test_b074_parallel_batches.py)
1. 5 batches, fixed latency, at most 1.3x the slowest -> test_five_batches_take_no_more_than_1_3_times_the_slowest (needs limit >= batches; default 3)
2. same findings, order, scores -> test_findings_order_and_scores_equal_the_sequential_run, test_results_come_back_in_batch_order_whatever_finishes_first
3. in flight <= limit -> test_calls_in_flight_never_exceed_the_limit
4. calls, tokens, spend equal -> test_call_counts_tokens_and_spend_equal_the_sequential_run
5. overshoot <= limit -> test_with_a_spend_ceiling_the_overshoot_is_at_most_the_limit_in_calls
6. retry without repeating -> test_a_transient_error_in_one_batch_retries_only_that_call
Extra: stop propagation, context (stage, job) in workers, default and setting of the limit.
