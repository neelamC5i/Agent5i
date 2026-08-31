from langchain.pydantic_v1 import BaseModel, Field
from hub.core.llm.base import get_llm_instance
from hub.config import LLM_METHOD, LLM_CONFIG
from langchain.prompts import ChatPromptTemplate
from typing import List
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
import re
import os
from langchain_community.callbacks import get_openai_callback
from pptx.util import Inches
from pathlib import Path


create_slides_prompt = """
You are an Associate preparing a presentation for Managers based on the detailed Company Report below.

**Instructions:**
- **Do NOT remove any information.** All content from the report must be included in the slides.
- **Segment the report** into slides based on logical topics and flow.
- Keep the slide count around 7, grouping related information where appropriate.
- Format the content clearly for presentation.

**Output Format:**
SLIDE 1:
# Title
Content

-----------------------------

SLIDE 2:
# Title
Content

(And so on...)

Here is the Company Report:
{report}
"""

mark_prompt = \
"""
Convert the text into markdown format. DO NOT CHANGE THE CONTENT OF THE DATA.
ONLY RETURN THE MARKDOWN INFORMATION AND DO NOT INCLUDE ```
Here is the text:
{text}
"""



def add_images_to_ppt(prs, images_folder):
    FONT_NAME = 'Arial'
    FONT_SIZE = Pt(15)
    TEXT_COLOR = RGBColor(0, 0, 0)  # Black color
    
    image_files = [f for f in os.listdir(images_folder) if f.lower().endswith('.png')]
    
    print("\n\n")
    print("#" * 100)
    print(f"Image Files : {image_files}")
    print("#" * 100)
    print("\n\n")

    # Process images in pairs (2 per slide)
    for i in range(0, len(image_files), 2):
        slide_layout = prs.slide_layouts[6]
        slide = prs.slides.add_slide(slide_layout)
        
        image_path1 = os.path.join(images_folder, image_files[i])
        
        left1 = Inches(0.5)
        top = Inches(1.5)
        width = Inches(4)
        height = Inches(4)
        
        pic1 = slide.shapes.add_picture(image_path1, left1, top, width=width, height=height)
        
        title_box1 = slide.shapes.add_textbox(Inches(0.5), Inches(1), Inches(4), Inches(0.5))
        title_frame1 = title_box1.text_frame
        title_frame1.text = f"Image: {image_files[i]}"
        
        title_frame1.paragraphs[0].font.name = FONT_NAME
        title_frame1.paragraphs[0].font.size = FONT_SIZE
        title_frame1.paragraphs[0].font.color.rgb = TEXT_COLOR
        
        if i + 1 < len(image_files):
            image_path2 = os.path.join(images_folder, image_files[i + 1])
            
            left2 = Inches(5)  # Position on the right side
            pic2 = slide.shapes.add_picture(image_path2, left2, top, width=width, height=height)
            
            title_box2 = slide.shapes.add_textbox(Inches(5), Inches(1), Inches(4), Inches(0.5))
            title_frame2 = title_box2.text_frame
            title_frame2.text = f"Image: {image_files[i + 1]}"
            
            title_frame2.paragraphs[0].font.name = FONT_NAME
            title_frame2.paragraphs[0].font.size = FONT_SIZE
            title_frame2.paragraphs[0].font.color.rgb = TEXT_COLOR


def CreatePPTFile(metadata = {}):
    llm_o1 = get_llm_instance(llm_method = "azure_gpt_o1", **LLM_CONFIG["azure_gpt_o1"])
    llm_o = get_llm_instance(llm_method = LLM_METHOD, **LLM_CONFIG[LLM_METHOD])
    
    report = metadata.get("text", "")
    filename = metadata.get("filename", "final_styled_presentation.pptx")
    images_folder = metadata.get("images_folder", "static/df_plots")
    
    images = list(Path(images_folder).glob("*"))
    print("\n\n")
    print("#" * 100)
    print(f"Num Images : {len(images)}")
    print(f"Images : {images}")
    print("#" * 100)
    print("\n\n")

    with get_openai_callback() as cb:
        chain = ChatPromptTemplate.from_template(create_slides_prompt) | llm_o1
        slided_report = chain.invoke({"report" : report}).content

        slides = [x.strip() for x in slided_report.split("SLIDE") if x.strip()]
        fin_slides = []

        for x in slides:
            lines = x.split("\n")
            for i in range(0, len(lines), 10):
                info = "\n".join(lines[i : i + 10])
                fin_slides.append(info)
        
        markdown_chain = ChatPromptTemplate.from_template(mark_prompt) | llm_o

        markdown_slides = []


        for i in range(len(fin_slides)):
            markdown_slides.append(markdown_chain.invoke({"text" : fin_slides[i]}).content)
    
    prs = Presentation()
    slide_layout = prs.slide_layouts[1]

    FONT_NAME = 'Arial'
    FONT_SIZE = Pt(15)
    TEXT_COLOR = RGBColor(0, 0, 0)  # Black color


    bold_pattern = re.compile(r"\*\*(.*?)\*\*")

    for idx, content in enumerate(markdown_slides, start=1):
        slide = prs.slides.add_slide(slide_layout)
        title_placeholder = slide.shapes.title
        title_placeholder.text = f"Slide {idx}"

        content_placeholder = slide.placeholders[1]
        text_frame = content_placeholder.text_frame
        text_frame.clear()

        for i, line in enumerate(content.split('\n')):
            if i == 0:
                p = text_frame.paragraphs[0]
            else:
                p = text_frame.add_paragraph()
                p.level = 0

            bold = line.startswith("##")
            underline = line.startswith("#")
            line = line.lstrip('#').strip()

            last_idx = 0
            for match in bold_pattern.finditer(line):
                if match.start() > last_idx:
                    run = p.add_run()
                    run.text = line[last_idx:match.start()]
                    run.font.name = FONT_NAME
                    run.font.size = FONT_SIZE
                    run.font.color.rgb = TEXT_COLOR
                    run.font.bold = bold
                    run.font.underline = underline

                run = p.add_run()
                run.text = match.group(1)
                run.font.name = FONT_NAME
                run.font.size = FONT_SIZE
                run.font.color.rgb = TEXT_COLOR
                run.font.bold = True
                run.font.underline = underline

                last_idx = match.end()

            if last_idx < len(line):
                run = p.add_run()
                run.text = line[last_idx:]
                run.font.name = FONT_NAME
                run.font.size = FONT_SIZE
                run.font.color.rgb = TEXT_COLOR
                run.font.bold = bold
                run.font.underline = underline
    
    add_images_to_ppt(prs, images_folder)

    filepath = f"static/{filename}"
    prs.save(filepath)
    print(f"Final Presentation created successfully at {filename}!")