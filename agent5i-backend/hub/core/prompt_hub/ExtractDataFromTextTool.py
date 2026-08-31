extract_data_from_text_prompt = '''
!!! CRITICAL REQUIREMENT !!!
The output MUST be assigned to a variable named 'dfs' (lowercase) as this name is required for pipeline compatibility.
Any other variable name will cause pipeline failure.

Extract meaningful and comprehensive data from the text below to create informative pandas DataFrames suitable for analysis and visualization.

Output Format:
- Variable name MUST be: dfs = List[Tuple[str, pd.DataFrame]]
- Example structure: dfs = [("sales_data", sales_df), ("metrics", metrics_df)]
- Any other variable name will break the pipeline

Data Extraction Requirements:
1. Extract ALL relevant numerical information, including:
   - Direct measurements and statistics
   - Derived metrics and calculations
   - Time series data with full temporal context
   - Comparative data (before/after, group differences)
   - Categorical distributions with frequencies
   - Rankings and ordered relationships
   - Financial metrics if present (growth, rates, totals)
   - Performance indicators and benchmarks
   - Geographic data if available
   - Demographic information if mentioned

2. Context Preservation:
   - Maintain relationships between related metrics
   - Preserve contextual information in column names
   - Keep units and measurement scales
   - Record temporal information (dates, periods, intervals)
   - Note data collection conditions or limitations
   - Maintain hierarchical relationships
   - Track source or category information

3. DataFrame Quality Standards:
   - Meaningful, descriptive column names
   - Appropriate granularity level (avoid over-aggregation)
   - Complete set of relevant variables
   - Proper handling of missing values with context
   - Correct data types for each column
   - Consistent units and scales
   - Clear identifier columns when needed
   - Metadata columns for context
   - Derived metrics clearly labeled
   - Date/time columns properly formatted

4. Data Organization:
   - Separate DataFrames for distinct data categories
   - Logical grouping of related variables
   - Clear primary keys for each DataFrame
   - Consistent naming conventions
   - Hierarchical data properly structured
   - Time-series data in chronological order
   - Categorical data with all relevant levels
   - Metrics grouped with their context

Input text to process:
{INFO}

Technical Requirements:
- Return only executable Python code
- No markdown formatting
- Code must work standalone
- Use pandas and numpy for data manipulation
- Handle all edge cases
- Clean column names (lowercase, underscore_separated)
- Convert string numbers to numeric types
- Parse dates into datetime objects
- GENERATE ATLEAST 6 DATAFRAMES.
**- CRITICAL: Final output MUST be named 'dfs'**

Example Output Structure:
dfs = [
    ("revenue_metrics", pd.DataFrame(dict(
        date=pd.date_range(start='2024-01-01', periods=5),
        region=['North', 'South', 'East', 'West', 'Central'],
        revenue=[100000, 85000, 95000, 120000, 75000],
        growth_rate=[0.05, 0.03, 0.04, 0.06, 0.02],
        category=['A', 'B', 'A', 'A', 'B']
    ))),
    ("customer_segments", pd.DataFrame(dict(
        segment=['Premium', 'Standard', 'Basic'],
        count=[1200, 5400, 8400],
        average_spend=[250, 100, 50],
        retention_rate=[0.95, 0.85, 0.75]
    )))
]
'''


plot_generation_prompt = \
"""
You are a Senior Data Analayst.
You are given some dataframes. Based on these dataframes, write the code to create insightful bar / pie / line charts from the data.
Also write the code to save these plots as .png in the provided path.
For plotting purpose, use matplotlib only. Ensure that the plots are properly labelled and each plot is comprehensible and complete.
Atleast create one to two plots per dataframe. 

Ensure that the charts that are plotted makes sense and are logical and not just random points in graph. 
For textual data, can show it as points in a bar chart or other possible charts.

**For all the charts, Always mention the company names as well. This should be for charts that has information about both companies as well as charts with single company information.**

Give the final executable code. Ensure that the code does not have any headers or footers or any ``` like strings. It should be just the code anfd nothing else.

Here is the dataframes:
{dfs}

Here is the path to save the images:
{path}
"""


code_extraction_prompt = \
"""
Extract only the code out of the text. Do not extract any other information like headers or tail points or ``` denoting code start and similar things.
JUST EXTRACT THE PURE EXECUTABLE CODE FROM THE TEXT.
Here is the text :
{text}
"""

try_again_plot = \
"""
You are Senior data analyst in a company. You have a matplotlib code in front of you but that the code is not executable.
The code is to plot various plots for provided dataframes : {dfs}
Probable issues with the code includes:
- The code is not complete and thus not executable
- The code is complete but has extra strings at header, footer or strings like ```python or ``` before the actual code making it un-executable.
- The code can not be parsed properly.
- The code has extra imports for plotting other than matplotlib. Just stick with matplotlig for plotting purposes.

Note : You can have imports like matplotlib, pandas, os etc for the code based on the need.

Here is the current incomplete code, Complete the code.
{code}


Here is the corresponding error while executing the code:
{error}

Return the corrected code while adhering to all the rules.
**Ensure the corrected code is completely executable and does not include any extra header, footer or ```python strings at start or end of the code. It should include just pure code.**
"""