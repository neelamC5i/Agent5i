"""
Chart Generator Tool for creating charts from CSV data and saving them as PDF.
"""

from langchain_core.tools import BaseTool
import pandas as pd
import numpy as np
import chardet
import re
from typing import List, Dict, Any, Optional, Tuple
from io import BytesIO, StringIO
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from pydantic import BaseModel, Field, create_model
from langchain_community.callbacks import get_openai_callback

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

from dotenv import load_dotenv
load_dotenv()

from hub.core.agenttools.custom_graphs import generate_plot
from hub.core.llm.base import get_llm_instance


# System prompt for the LLM to suggest appropriate charts
SYSTEM_PROMPT = """
You are a data analysis assistant. Your task is to analyze the dataset metadata and user rules, and suggest appropriate graphs to generate.

Based on the metadata and rules, suggest 10-15 graphs to generate. For each graph, specify:
1. The type of graph (e.g., pie, bar, line, scatter).
2. The columns to use for the X-axis and Y-axis (if applicable).
3. A brief explanation of why this graph is suitable.
4. Focus on the categorical columns and make sure to generate pie chart for every categorical columns.
5. Pay attention to the case of column names, it is a case-sensitive process.
6. While deciding the graph type pay attention to the column datatype.

Return your response as a list of graphs in JSON format.

Example Output:
{{
    "graphs": [
    {{
            "type": "bar",
            "x_axis": "Category",
            "y_axis": "Sales",
            "reason": "To compare sales across different categories."
        }},
        {{
            "type": "pie",
            "column": "EvalIsContentRelevant",
            "reason": "To show the distribution of relevant vs non-relevant content."
        }},
        {{
            "type": "line",
            "x_axis": "Date",
            "y_axis": "Revenue",
            "reason": "To visualize revenue trends over time."
        }},
        {{
            "type": "scatter",
            "x_axis": "Age",
            "y_axis": "Income",
            "reason": "To explore the relationship between age and income."
        }}
    ]
}}
"""

class GraphModel(BaseModel):
    """Model for graph specifications."""
    type: str
    x_axis: Optional[str] = None
    y_axis: Optional[str] = None
    column: Optional[str] = None
    reason: str


def parse_input(data: pd.DataFrame) -> Dict[str, Any]:
    """
    Extract metadata from the given DataFrame.
    
    Args:
        data (pd.DataFrame): The input DataFrame.
    
    Returns:
        Dict[str, Any]: Metadata including column names, types, and unique values.
    """
    return {
        "columns": list(data.columns),
        "column_information": {col: str(dtype) for col, dtype in data.dtypes.items()},
        "unique_values": {
            col: {
                "values": data[col].dropna().unique()[:20].tolist(),
                "count": data[col].nunique()
            } 
            for col in data.columns
        },
    }


def generate_graphs(data: pd.DataFrame, graph_data: List[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], BytesIO]]:
    """
    Generate graphs based on the provided graph data.
    
    Args:
        data (pd.DataFrame): The dataset.
        graph_data (List[Dict[str, Any]]): A list of graph specifications.
    
    Returns:
        List[Tuple[Dict[str, Any], BytesIO]]: A list of tuples containing graph details and image buffers.
    """
    graph_buffers = []
    for graph in graph_data:
        try:
            buf = generate_plot(
                data,
                plot_type=graph['type'],
                x_axis=graph.get('x_axis'),
                y_axis=graph.get('y_axis'),
                column=graph.get('column')
            )
            if buf:
                graph_buffers.append((graph, buf))
        except Exception as e:
            print(f"Exception Raised: {e}. For the graph {graph}")
            continue
    return graph_buffers


def create_column_counts_table(data):
    """
    Create a table with counts for each object/categorical/boolean column.
    
    Args:
        data: Pandas DataFrame
    
    Returns:
        List of lists representing table data
    """
    table_data = [["Column", "Value", "Count"]]
    
    for col in data.columns:
        if data[col].dtype == 'object' or pd.api.types.is_categorical_dtype(data[col]) or data[col].dtype == 'bool':
            # Get value counts for this column
            value_counts = data[col].value_counts().reset_index()
            if len(value_counts) > 30:
                continue
            value_counts.columns = ['Value', 'Count']
            
            # Add column name in first row only
            first_row = True
            for _, row in value_counts.iterrows():
                if first_row:
                    table_data.append([col, str(row['Value']), str(row['Count'])])
                    first_row = False
                else:
                    table_data.append(["", str(row['Value']), str(row['Count'])])
    
    return table_data


def create_pdf_report(data, graph_buffers, output_path="data_report.pdf", title="Data Analysis Report"):
    """
    Create a PDF report with a title, column counts, data description, and graphs.
    
    Args:
        data: Pandas DataFrame containing the data
        graph_buffers: List of tuples (graph_name, BytesIO) containing graph images
        output_path: Path to save the PDF report
        title: Title of the report
    """
    # Create PDF document
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    story = []
    
    # Get styles
    styles = getSampleStyleSheet()
    title_style = styles['Heading1']
    subtitle_style = styles['Heading2']
    normal_style = styles['Normal']
    
    # Add title
    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 0.25*inch))
    
    # Add Column Counts
    story.append(Paragraph("Column Value Counts", subtitle_style))
    story.append(Spacer(1, 0.1*inch))
    
    column_counts_data = create_column_counts_table(data)
    
    if len(column_counts_data) > 1:  # If we have data beyond the header
        col_widths = [2*inch, 3*inch, 1*inch]
        counts_table = Table(column_counts_data, colWidths=col_widths)
        counts_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (2, 1), (2, -1), 'RIGHT'),  # Right align count column
            ('SPAN', (0, 1), (0, 1)),  # For spanning the column name across multiple rows if needed
        ]))
        story.append(counts_table)
    else:
        story.append(Paragraph("No categorical or boolean columns found.", normal_style))
    
    story.append(Spacer(1, 0.25*inch))
    
    # Add DataFrame description
    story.append(Paragraph("DataFrame Statistics", subtitle_style))
    story.append(Spacer(1, 0.1*inch))
    
    # Get DataFrame description and transpose it
    desc = data.describe().transpose()
    
    # Create headers row with statistics names
    desc_data = [['Column'] + list(desc.columns)]
    
    # Add rows for each feature
    for idx in desc.index:
        row = [idx]  # Column name
        for col in desc.columns:
            # Format float values to 2 decimal places
            val = desc.loc[idx, col]
            if isinstance(val, (float, np.float64)):
                val = f"{val:.2f}"
            row.append(val)
        desc_data.append(row)
    
    # Create table for DataFrame description
    if len(desc_data) > 1:
        # Adjust column widths based on transposed table
        col_widths = [1.5*inch] + [0.8*inch] * (len(desc_data[0])-1)
        desc_table = Table(desc_data, colWidths=col_widths)
        desc_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
        ]))
        story.append(desc_table)
    
    story.append(Spacer(1, 0.5*inch))
    
    # Add graph section header
    story.append(Paragraph("Data Visualizations", subtitle_style))
    story.append(Spacer(1, 0.1*inch))
    
    num_graphs = len(graph_buffers)
    
    for i in range(0, num_graphs, 4):
        # Create a table for the 2x2 grid of graphs
        if i > 0:
            # Add page break before new grid (except for first grid)
            story.append(PageBreak())
            story.append(Paragraph("Data Visualizations (Continued)", subtitle_style))
            story.append(Spacer(1, 0.1*inch))
        
        # Prepare data for the grid table
        grid_data = []
        for row in range(2):
            table_row = []
            for col in range(2):
                idx = i + row * 2 + col
                if idx < num_graphs:
                    graph_name, buffer = graph_buffers[idx]
                    buffer.seek(0)
                    
                    # Create a cell with title and image
                    img = RLImage(buffer, width=3*inch, height=2.25*inch)
                    
                    # Add figure title
                    cell_content = []
                    cell_content.append(Paragraph(f"Figure {idx+1}: {graph_name['reason']}", 
                                                ParagraphStyle('FigureTitle', 
                                                            parent=styles['Normal'],
                                                            fontSize=8,
                                                            alignment=1)))  
                    cell_content.append(Spacer(1, 0.05*inch))
                    cell_content.append(img)
                    
                    table_row.append(cell_content)
                else:
                    # Empty cell
                    table_row.append("")
            grid_data.append(table_row)

        if any(grid_data):
            grid_table = Table(grid_data, colWidths=[3.25*inch, 3.25*inch], 
                            rowHeights=[2.75*inch, 2.75*inch])
            grid_table.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('LEFTPADDING', (0, 0), (-1, -1), 5),
                ('RIGHTPADDING', (0, 0), (-1, -1), 5),
            ]))
            story.append(grid_table)
    
    # Build the PDF
    doc.build(story)
    print(f"PDF report created successfully: {output_path}")
    return output_path


# Define global variables for LLM and model setup
model_name = "gpt-4o"  # Default model
temperature = 0  # Default temperature

# Configure LLM
LLM_CONFIG[LLM_METHOD]['deployment_name'] = model_name
LLM_CONFIG[LLM_METHOD]['model_name'] = model_name
LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = temperature

llm = get_llm_instance(LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

# Create prompt template
prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("human", "Content: {input}"),
    ]
)

# Configure LLM with structured output
MetadataModel = create_model(
    'ChartMetadata',
    graphs=(List[GraphModel], Field(default=[], description="List of graphs generated by the LLM."))
)
llm_with_structure = llm.with_structured_output(MetadataModel)
model = prompt | llm_with_structure


class ChartGeneratorTool(BaseTool):
    """
    Tool for generating charts from CSV data and saving them as PDF.
    
    This tool takes a CSV file path as input, analyzes the data using an LLM,
    generates appropriate charts, and saves them as a PDF report.
    """

    name: str = "chart_generator"
    description: str = (
        "Generate charts from CSV data and save them as a PDF report. "
        "This tool analyzes the data and creates appropriate visualizations. "
        "Input: Path to the CSV file. "
        "Output: Path to the generated PDF report. "
        "You can also provide additional_instructions to customize the chart generation process."
    )

    def _run(self, csv_path: str, output_path: str = None, additional_instructions: str = None) -> str:
        """ Use the tool."""
        # Determine output path
        if output_path is None:
            output_path = f'static/data_report.pdf'
        
        # Read CSV file with proper encoding detection
        with open(csv_path, 'rb') as f:
            result = chardet.detect(f.read(100000))
            detected_encoding = result['encoding']
        
        data = pd.read_csv(csv_path, encoding=detected_encoding)
        
        # Parse input data and generate metadata
        file_metadata = parse_input(data)
        
        # Create a custom prompt with additional instructions if provided
        custom_prompt = SYSTEM_PROMPT
        if additional_instructions:
            custom_prompt = SYSTEM_PROMPT + "\n\nAdditional Instructions:\n" + additional_instructions
        
        # Create a custom prompt template
        custom_prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", custom_prompt),
                ("human", "Content: {input}"),
            ]
        )
        
        # Configure LLM with structured output and custom prompt
        custom_model = custom_prompt_template | llm_with_structure
        
        # Use LLM to suggest appropriate charts
        with get_openai_callback() as cb:
            result = custom_model.invoke({"input": str(file_metadata)})
            graphs = getattr(result, "graphs", [])
            graph_dicts = [graph.dict() for graph in graphs]
            
            # Generate graphs
            graph_buffer_list = generate_graphs(data, graph_dicts)
            
            # Create PDF report
            pdf_path = create_pdf_report(data, graph_buffer_list, output_path)
            
            meta_info = {
                "prompt_tokens": cb.prompt_tokens,
                "completion_tokens": cb.completion_tokens,
                "total_tokens": cb.total_tokens,
                "total_cost": cb.total_cost
            }
            
            print(f"Chart generation complete. Metadata: {meta_info}")
        
        return pdf_path

    async def _arun(self, csv_path: str, output_path: str = None):
        """Use the tool asynchronously."""
        return self._run(csv_path, output_path)
