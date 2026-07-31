# Repository Digital Twin — Ingestion Evaluation Report

This report compiles the change blast radius precision/recall statistics verified against real Git history commits.

## Summary Metrics
- **Evaluated Commits:** 40
- **Average Precision:** 0.1718
- **Average Recall:** 0.1896
- **Average F1-Score:** 0.1717

---

## Detailed Evaluation Run Table

| Commit ID | Target Entrypoint | Actual Changed | Predicted | Precision | Recall | F1-Score |
|---|---|---|---|---|---|---|
| 71f2bafa | test_styling_invalid_color | 4 | 0 | 0.00 | 0.00 | 0.00 |
| 3495fba1 | test_flag_group_competition_duplicate_option_name | 4 | 0 | 0.00 | 0.00 | 0.00 |
| 07c909f2 | style | 2 | 3 | 0.33 | 0.50 | 0.40 |
| 9f9b149e | test_version_option_unknown_package_errors | 3 | 0 | 0.00 | 0.00 | 0.00 |
| 93ba0075 | _readline_prompt | 2 | 3 | 0.33 | 0.50 | 0.40 |
| 6f85d26d | Path | 2 | 2 | 0.50 | 0.50 | 0.50 |
| bec59289 | test_help_invalid_default | 2 | 0 | 0.00 | 0.00 | 0.00 |
| 762c97ee | Argument | 2 | 2 | 0.50 | 0.50 | 0.50 |
| 051bb0f3 | _pipepager | 3 | 2 | 0.50 | 0.33 | 0.40 |
| 399919f7 | test_echo_via_pager_real_pager_handles_ansi | 2 | 0 | 0.00 | 0.00 | 0.00 |
| 684b3f5b | test_paramtype_no_name | 3 | 0 | 0.00 | 0.00 | 0.00 |
| 665736bc | test_invoked_subcommand | 3 | 0 | 0.00 | 0.00 | 0.00 |
| 7eb57cff | test_sys_streams_restored_after_exception | 3 | 0 | 0.00 | 0.00 | 0.00 |
| 74546476 | should_strip_ansi | 4 | 11 | 0.27 | 0.75 | 0.40 |
| 82f377c5 | Option | 3 | 2 | 0.50 | 0.33 | 0.40 |
| ddf20d06 | FishComplete | 2 | 2 | 0.50 | 0.50 | 0.50 |
| b7e5fd4c | test_files_closed | 2 | 0 | 0.00 | 0.00 | 0.00 |
| c3535905 | test_files_closed | 2 | 0 | 0.00 | 0.00 | 0.00 |
| becbde5c | test_get_pager_file_nullpager_keeps_stringio_stream | 3 | 0 | 0.00 | 0.00 | 0.00 |
| 4d3db84b | echo | 2 | 10 | 0.10 | 0.50 | 0.17 |
| 0baa8db0 | Parameter | 2 | 2 | 0.50 | 0.50 | 0.50 |
| 7d05a59b | Parameter | 3 | 2 | 0.50 | 0.33 | 0.40 |
| 32ae2acd | Choice | 2 | 2 | 0.50 | 0.50 | 0.50 |
| a3321c9c | test_full_complete | 2 | 0 | 0.00 | 0.00 | 0.00 |
| 0551bf53 | HelpFormatter | 2 | 2 | 0.50 | 0.50 | 0.50 |
| 1aa2d53d | _run_get_pager_file_with_real_pager | 2 | 0 | 0.00 | 0.00 | 0.00 |
| ad39d749 | test_pdb_init_restored_after_invoke | 2 | 0 | 0.00 | 0.00 | 0.00 |
| 0f71fe77 | test_bool_flag_pair_default | 2 | 0 | 0.00 | 0.00 | 0.00 |
| d946074a | TextWrapper | 3 | 2 | 0.50 | 0.33 | 0.40 |
| 61bdc2ae | test_hide_input_error_message | 2 | 0 | 0.00 | 0.00 | 0.00 |
| a09c1c65 | test_flag_value_prompt | 2 | 0 | 0.00 | 0.00 | 0.00 |
| fc6c7c47 | FuncParamType | 2 | 2 | 0.50 | 0.50 | 0.50 |
| 831c8f09 | _join_param_hints | 6 | 0 | 0.00 | 0.00 | 0.00 |
| 19fd4d6e | test_files_closed | 2 | 0 | 0.00 | 0.00 | 0.00 |
| 2468b709 | confirm | 2 | 3 | 0.33 | 0.50 | 0.40 |
| 3a3e0350 | test_default_map_with_callable_flag_value | 2 | 0 | 0.00 | 0.00 | 0.00 |
| e3c08989 | test_option_custom_class_reusable | 7 | 0 | 0.00 | 0.00 | 0.00 |
| 5989375d | Tuple | 4 | 0 | 0.00 | 0.00 | 0.00 |
| 1241abae | test_formatting_usage_custom_help | 2 | 0 | 0.00 | 0.00 | 0.00 |
| 4e4c7a69 | Class2 | 2 | 0 | 0.00 | 0.00 | 0.00 |
