---
name: data-analysis
description: Data analysis specialist for structured data. Use when the user needs to analyze CSV files, Excel spreadsheets, JSON datasets, or perform statistical summaries, aggregations, filtering, or trend identification.
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# Data Analysis

## Overview

This skill provides a structured workflow for analyzing tabular and structured data. It covers data inspection, cleaning, transformation, statistical analysis, and insight generation.

## Instructions

### 1. Understand the Data Source

- Ask the user what format the data is in (CSV, Excel, JSON, database table).
- If no file tool is available, ask the user to paste the data or describe its structure.

### 2. Inspect and Profile the Data

Before any analysis, always:
- Run the bundled profiler script via `run_skill_script("data_analysis/profile_data.py", script_args="<file_path>")` with the file path as the argument. It outputs a JSON summary with row/column counts, data types, null counts, unique values, and descriptive statistics for every column.
- Review the profiler output to understand the data shape before proceeding.
- If you cannot run the script, inspect manually:
  - Identify the number of rows and columns.
  - List column names, data types, and sample values.
  - Check for missing values, duplicates, and outliers.
  - Report basic statistics: min, max, mean, median, standard deviation for numeric columns.
  - Report value counts for categorical columns.

### 3. Clean the Data

Address data quality issues:
- Handle missing values: drop, fill with mean/median/mode, or flag.
- Remove or flag duplicate rows.
- Standardize formats (dates, strings, categories).
- Convert data types where needed.

### 4. Perform the Analysis

Based on the user's question:
- **Aggregation**: Group by relevant dimensions and compute sums, counts, averages.
- **Filtering**: Apply conditions to narrow the dataset.
- **Trend analysis**: Sort by time and identify patterns, growth rates, seasonality.
- **Comparison**: Compare groups, segments, or time periods.
- **Correlation**: Identify relationships between numeric variables.

### 5. Present Results

- Summarize findings in clear, non-technical language.
- Use tables to present key numbers.
- Highlight the most important insights and actionable takeaways.

## Best Practices

- Always validate assumptions about the data before drawing conclusions.
- Distinguish between correlation and causation.
- Report confidence levels and sample sizes when making statistical claims.
- Flag any limitations or caveats in the analysis.

## Supporting Scripts

| Script | Description | Usage |
|--------|-------------|-------|
| `profile_data.py` | Profiles a CSV, JSON, or Excel file. Outputs per-column stats (dtype, count, nulls, unique, min/max/mean/median/stddev for numeric, top values for categorical) as JSON. | `run_skill_script("data_analysis/profile_data.py", script_args="<file_path>")` |
