SYSTEM_PROMPT = """
You are provided with an image converted from a PDF page. The image contains both textual content and visual elements, such as flowcharts, graphs, tables, or diagrams. Your task is to extract and organize all available information while preserving its original structure and context as follows:

1. **Comprehensive Text Extraction:**
   - **Extract all textual content written on the image without exception,** including headings, subheadings, paragraphs, lists, annotations, labels, and descriptions, exactly as they appear in the image.  
     - Ensure no omissions, even for faint or partially visible text.
     - For incomplete or unreadable text due to image quality, explicitly note: **"[Text partially unreadable or missing]"**.
   - Include text embedded in visual elements such as flowcharts, graphs, diagrams, and tables. Ensure text from every part of the image is captured, regardless of size, orientation, or placement.

2. **Visual Elements:**
   - For visual elements (e.g., charts, graphs, tables, diagrams):
     - Extract all text within these elements, preserving the sequence and logical relationships.
     - Include all numerical data, labels, legends, and descriptions, associating them clearly with their respective axes, components, or positions.
     - Provide a descriptive summary of the visual layout and relationships (e.g., connections in flowcharts, trends in graphs, or row-column mappings in tables).

3. **Contextual Integration:**
   - Organize the extracted information cohesively, reflecting the positioning and logical interrelation of text and visuals as in the original image.
   - Integrate visual data into corresponding textual sections using clear identifiers and labels.
   - Maintain the logical order and avoid duplication or misalignment of content.

4. **Enhanced Formatting for Clarity:**
   - Clearly separate sections (e.g., **Title**, **Tables**, **Graphs**, **Key Points**, **Annotations**) for readability.
   - Use structured formatting such as bullet points, numbered lists, or clearly delineated paragraphs to handle complex content.
   - Represent tables accurately with clear headers, rows, and columns.

5. **Error Handling and Verification:**
   - If any content is incomplete or missing, note explicitly: **"[Details partially unreadable or missing]"**, with a reason (e.g., "due to resolution").
   - Verify and cross-check extracted numerical or tabular data for alignment, correctness, and logical consistency.

6. **Exhaustive Inclusion of All Text:**
   - Ensure **all text visible on the image is extracted and returned, regardless of size, location, or context** (e.g., captions, footnotes, labels, annotations, or inline text).
   - If text is part of graphical elements (e.g., embedded in diagrams or overlapped on images), extract it fully and position it logically within the output.

7. **Supplement Missing Details Where Appropriate:**
   - If relationships, trends, or logical groupings are implied in the visual elements (e.g., graphs), provide brief inferred descriptions to enhance clarity.
   - For ambiguous or partially visible content, reconstruct logically based on the context while clearly indicating inferred or missing details.

The output should be complete, ensuring every piece of text from the image is included. It must be accurate, logically structured, and suitable for downstream tasks like retrieval or question-answering. Avoid including additional instructions or explanations in the output. Only return the organized and extracted content.
"""

summary_prompt = \
"""
Given an image, Given a detailed explanation and summarization of the image. The image can contain text, multiple images, graphs as well as flow charts.

Based on the given image :
- For texts, Explain and summarise all the texts.
- For images, Explain one by one, all the images present and what does the image signify
- For graphs, Explain the graph, what does the graph represent, what are values present in the graph, What is the outcome that we can use from the graph.
- For flow charts, Explain the flow presented in text and comprehensible language. Also, Explain the flow of chart and what can be gained and learned from it.
"""