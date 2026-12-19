# Stage 01 · Workspace inspection and project setup

## Learning objectives

- Recognize the original CSV, the working CSV, the reference CSV, and the generated audit report.
- Explain what a local Python virtual environment does.
- Open the workspace-check code, identify the data it counts, change the report path, and reproduce the result.
- Verify one duration by hand and interpret success and failure in the test output.

## The equipment-log example

Think of `raw_data_original.csv` as the original machine log and `raw_data.csv` as the working copy used by the analysis team. The hourly reference is a published summary with a different row grain. The audit report acts like a receiving checklist. It records which files arrived and checks a fingerprint made from each file's bytes. A changed fingerprint calls for a review of the change.

The first source row is `s_1` in `scheduled_downtime`. The column `elapsed` equals **63,050 milliseconds**, so \(63{,}050 / 1{,}000 = 63.050\) seconds. Its recorded start is 11:21:28.907 UTC. Adding eight hours gives **19:21:28.907 SGT**. The revised combined operational-downtime target uses unscheduled downtime and performance loss, so the scheduled interval contributes **zero seconds** to that target. [Recorded source row](../data/raw/raw_data_original.csv)

For a second check, compare original lines 32 and 33. The `s_1` output counter rises from 59,517,799 to 59,517,810. The SQLite calculation gives \(59{,}517{,}810-59{,}517{,}799=11\) cartons. The new reading appears on the row that enters performance loss. The delta spans the two readings, so the timing of the 11 cartons needs to be considered when attributing output to a state. [Source reading](../data/raw/raw_data_original.csv#L32), [output calculation](../SQL/calculate_output.sql)

## Environment verified in WSL

| Item | Finding |
|---|---|
| Base interpreter | Python 3.14.6 at `/home/anton/miniconda3/bin/python`, running under WSL 2. |
| Project interpreter | `.venv/bin/python`, Python 3.14.6, with SQLite 3.53.2. |
| Base Python's installed analytical packages | NumPy 2.5.1, pandas 3.0.5, PyArrow 24.0.0, scikit-learn 1.9.1. |
| Stage 01 dependencies | Python standard library. The isolated environment has its own package list, which is recorded in the JSON report. |
| Later tools | The inspected WSL environment has Git and SQLite. DuckDB, DBGate, Node.js and npm had no available installation or executable in this inspection. Windows applications are checked independently in their stages. |
| Git | Git 2.53.0 runs. Git reports no usable repository in this workspace session. |

A virtual environment is a folder containing the Python interpreter and package settings for one project. Using `.venv/bin/python` runs this project's version directly. This will matter when, for example, an existing project uses a different version of pandas.

## Walk through the Python

Open [src/check_workspace.py](../src/check_workspace.py) in VS Code. A dictionary groups named values such as the row count and file size. A set holds unique machine names, so a machine with many recorded intervals appears once in the machine list.

| Section | What the code does |
|---|---|
| [Imports and constants](../src/check_workspace.py#L3) | `csv` reads rows, `Path` finds files, `hashlib` computes a file fingerprint, and `json` writes a readable report. `argparse` implements `--report`. Python's package metadata, SQLite, and a read-only Git command provide environment facts. |
| [Expected inputs](../src/check_workspace.py#L21) | The dictionary gives the known row count, column count, imputation count, and fingerprint for each input snapshot. These are the values observed when Stage 01 began. |
| [Inspect a CSV](../src/check_workspace.py#L44) | Open the file, read the header, locate `equipment_ID` and the optional `is_imputed` column, and loop through each data row. Check row length so a broken CSV line is identified. Increment the imputed count only on a `true` flag. Return counts, machine identifiers, column names, size, and fingerprint. |
| [Inspect the environment](../src/check_workspace.py#L83) | Read Python and SQLite versions, check if the current interpreter is isolated, record installed package versions, and ask Git for its status without taking write locks. A missing package appears as JSON `null`. |
| [Build and write the report](../src/check_workspace.py#L117) | Compare each measured fact to the expected value and record a Pass or Fail for each input. Prepare the report as a complete file before replacing the chosen report destination. |
| [Run the command](../src/check_workspace.py#L149) | Read the output path, call the inspection, print a short summary, and return an exit status. A successful check returns 0. A failed check returns 1 and gives the file or difference to investigate. |

The input-reading function accepts a file path and returns measured facts. That makes it possible to test with a two-row fixture, meaning a tiny input written specifically for the test. The [four tests](../tests/test_workspace_check.py#L11) cover row and imputation counting, an invalid row width, an invalid flag, and successful report regeneration.

## Execute in your WSL terminal

Open the **Ubuntu** terminal in VS Code and run these commands from the project root.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python --version
.venv/bin/python -m src.check_workspace
.venv/bin/python -m unittest discover -s tests -p "test_workspace_check.py" -v
```

- `cd` means change directory. Quotes keep the space in the folder name together.
- `--version` identifies the exact Python interpreter selected.
- `-m src.check_workspace` runs the module in `src/check_workspace.py`. It generates [the workspace report](../outputs/data_quality/stage_01_workspace_check.json).
- `unittest discover -s tests -p "test_workspace_check.py" -v` runs the Stage 01 tests and prints each result.

Expect Python **3.14.6**, three input `Pass` lines, `Input integrity: Pass`, and four passing tests. The report records 429,394 original rows, 431,106 working rows, and 23,376 reference rows. Independent measurement of the original file uses `wc -l`, which counts the header too.

```bash
wc -l data/raw/raw_data_original.csv
head -n 2 data/raw/raw_data_original.csv
.venv/bin/python -m json.tool outputs/data_quality/stage_01_workspace_check.json
```

| Symptom | What to check |
|---|---|
| `.venv/bin/python` cannot be found | Confirm the working folder and interpreter version. The environment can be recreated with the steps in the [README](../README.md). |
| Missing input or malformed CSV line | Read the filename and line number printed by the check. Compare the source inventory with the [output register](../OUTPUT_FILE_REGISTER.md). |
| The check reports a changed fingerprint | Read the report's `differences` for that input and compare the file against the verified snapshot. Document an intentional replacement before using a new baseline. |
| A unit test reports `FAIL` | Read the test name, the expected value, and the actual value. Open the corresponding test and function in VS Code and reproduce the small input before changing the code. |

## Practical exercises

1. Use `wc -l` to check the original CSV row count. Explain the difference between its line count and the JSON's data-row count.
2. Find the first interval with `head`. Convert its `elapsed` field to seconds, convert the start to SGT, and explain its contribution to the new operational-downtime target.
3. Run `.venv/bin/python -m src.check_workspace --report /tmp/forecast-setup-practice.json`. Open the practice report and verify its three file counts and its generation time.
4. Open `test_reports_the_line_with_the_wrong_number_of_fields`. Explain which line is malformed and why the function raises an error before it can count that row.

## Suggested answers

1. The line count is **429,395**. One line is the header and **429,394** are data records.
2. The interval lasts **63.050 seconds**, starts at **19:21:28.907 SGT**, and contributes **zero operational-downtime seconds** because its state is scheduled downtime.
3. The alternate command writes a separate JSON at the supplied path. Its three row counts and fingerprints match the verified project report. Its generation timestamp records the new run.
4. The header declares two columns and CSV line 2 has one field. The code sees `len(row) != len(header)` and raises a `ValueError` that identifies the file and line.

## Interview preparation

**How do you make your data work reproducible?** I preserve the original logs, keep a documented working snapshot, and record the file fingerprints and row counts. I run the checks with the project's isolated Python and can rerun the existing SQL on the same inputs.

**Why do you store original and processed data separately?** I can rebuild the processed result after changing a cleaning rule and check it against the same source. In this project, an imputed idle interval and an originally observed idle interval carry different evidence.

**What does the revised target measure?** It sums the observed time in unscheduled downtime and performance loss during each future window. A covered window qualifies from 600 seconds onward. The component durations remain available because performance loss can include carton production.

After this lesson you can reproduce the input audit and explain which files feed the system. After review, Stage 02 will turn those CSV inputs into validated DuckDB tables and show how to verify them using SQL.
