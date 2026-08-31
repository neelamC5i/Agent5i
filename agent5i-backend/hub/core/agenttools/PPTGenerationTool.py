from pptx import Presentation
from PIL import Image
from pptx.util import Inches, Cm, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
import re
import json 
from langchain_core.tools import BaseTool
import os
import uuid


def narrative_styling(para, words, text_size, bullet=False, color=RGBColor(0, 0, 0), underline=False, line_spacing=2):
        '''
        Function to style the text in a PowerPoint slide.'''
        for word in words:
            set_color = color
            if bullet:
                run = para.add_run()
                run.text = f"• "
                run.font.size = Pt(text_size)
                run.font.color.rgb = set_color
                bullet = False

            run = para.add_run()
         
            if '*' in word:
                word = word.replace('*', '')
                run.font.bold = True
            if '#' in word:
                word = word.replace('#', '')
                run.font.bold = True
                run.font.color.rgb = RGBColor(249, 20, 20)  # red

            if '@' in word:
                word = word.replace('@', '')
                run.font.bold = True
                run.font.color.rgb = RGBColor(20, 178, 92) 

            if underline:
                run.font.underline = True
            space = " " if not re.match(r'[()~]', word) else ""
            run.text = f"{word}{space}"
            run.font.size = Pt(text_size)
            run.font.color.rgb = set_color

        para.alignment = PP_ALIGN.LEFT
        para.space_after = Pt(line_spacing)
        return para

def generate_ppt(metadata={}):
    """
    Generate a PowerPoint file from JSON input and images.

    Args:
    metadata (dict): A dict with keys 'slides' (list of slide content) and 'output_path' (path to save ppt).

    Each slide must be a dict with:
        - topic 
        - key_points (list of strings)
        - img_path (str - image path)
    """

    try:
        slide_data_ls = metadata["slides"]

         # Generate unique path
        os.makedirs("static", exist_ok=True)
        ppt_path = f"static/ppt_{uuid.uuid4().hex}.pptx"

        #create an empty presentation
        prs = Presentation()
        slide_width_cm = 24.4
        slide_height_cm = 19.05

        prs.slide_width = Cm(slide_width_cm)
        prs.slide_height = Cm(slide_height_cm)

        for slide_data in slide_data_ls:
            slide = prs.slides.add_slide(prs.slide_layouts[6])#add blank slide
            key_points = slide_data["key_points"][:6]

            if slide_data.get("img_path"):
                try:
                    image = Image.open(slide_data["img_path"]) #load image to fit on rhs
                    image_width, image_height = image.size
                    image_width_cm = image_width * 0.0264583333
                    image_height_cm = image_height * 0.0264583333

            # while True:
            #     image_width = int(image_width * 0.9)
            #     image_height = int(image_height * 0.9)
            #     image_width_cm = image_width * 0.0264583333
            #     image_height_cm = image_height * 0.0264583333
            #     if slide_width_cm < image_width_cm or slide_height_cm < image_height_cm:
            #         continue
            #     else:
            #         image_width = int(image_width * 0.9)
            #         image_height = int(image_height * 0.9)
            #         image_width_cm = image_width * 0.0264583333
            #         image_height_cm = image_height * 0.0264583333
            #         break


            # Calculate max image width and height (half the slide)
                    max_width_cm = slide_width_cm / 2 - 2  # leave some margin
                    max_height_cm = slide_height_cm - 4    # leave space for title and padding

                    # Resize image to fit within max dimensions
                    scale_w = max_width_cm / image_width_cm
                    scale_h = max_height_cm / image_height_cm
                    scale = min(scale_w, scale_h)

                    image_width_cm *= scale
                    image_height_cm *= scale

                    # Position image on the right half, centered vertically
                    left = Cm(slide_width_cm - image_width_cm - 1.5)  # right-aligned with margin
                    top = Cm((slide_height_cm - image_height_cm) / 2)
                    width = Cm(image_width_cm)
                    height = Cm(image_height_cm)

                    top = Cm(2.0)
                    left = Cm(13.85)
                    height = Cm(image_height_cm)
                    width = Cm(image_width_cm)

                    slide.shapes.add_picture(slide_data["img_path"],
                                            left=left, top=top, width=width, height=height)
                except Exception as e:
                    print(f"Warning: Could not load image for slide '{slide_data['topic']}'. Error: {e}")
            
            # Add title
            txBox_title = slide.shapes.add_textbox(Cm(0), Cm(0.2), Cm(24.4), Cm(1.5))
            tx = txBox_title.text_frame
            title_p = tx.paragraphs[0]
            title_p.alignment = PP_ALIGN.CENTER
            title_run = title_p.add_run()
            title_run.text = slide_data["topic"] #topic @ centre
            title_run.font.name = 'Calibri'
            title_run.font.size = Pt(22)
            title_run.font.bold = True
            tx.word_wrap = True
            tx.margin_left = Inches(0.4)
            tx.margin_right = Inches(0.4)

            if key_points:
                # Add key points in text box on lhs
                txBox = slide.shapes.add_textbox(Cm(1.21), Cm(3.02), Cm(11.0), Cm(15.58))
                tf = txBox.text_frame
                text_size = 14
                tf.word_wrap = True
                fill = txBox.fill
                fill.solid()
                fill.fore_color.rgb = RGBColor(255, 255, 255)

                point_first = tf.paragraphs[0]
                narrative_styling(point_first, key_points[0].split(" "), text_size, True)
                for line in key_points[1:]:
                    tf.add_paragraph()  # spacer
                    point = tf.add_paragraph()
                    narrative_styling(point, line.split(" "), text_size, True)

        prs.save(ppt_path)
        print(f"PowerPoint file generated at: {ppt_path} and Number of slides generated: {len(slide_data_ls)}")

        meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }
        return {
            "success": True,
            "message": ppt_path,
            "metainfo": meta_info,
        }

    except Exception as e:
        return {
            "success": False,
            "message": str(e),
            "metainfo": {}
        }

class PPTGenerationTool(BaseTool):
    name: str = "ppt_generator"
    description: str = (
        "Generates a PowerPoint presentation from JSON input.\n"
        "Input should be a stringified JSON with keys: 'output_path', 'slides'.\n"
        "Each slide should have: 'topic', 'key_points' (list), and optional 'img_path'.\n"
        "Example: '{\"slides\": [{\"topic\": \"AI\", \"key_points\": [\"point 1\"], \"img_path\": \"path/to/image.jpg\"}]}'"
    )

    def _run(self, metadata_json: str) -> str:
        try:
            metadata = json.loads(metadata_json)
        except json.JSONDecodeError:
            return "Error: Input is not valid JSON."

        if "slides" not in metadata:
            return "Error: 'slides' key is missing in input."

        result = generate_ppt(metadata)

        if result["success"]:
            return f" PPT created at: {result['message']}"
        else:
            return f"Failed to create PPT. Reason: {result['message']}"

    async def _arun(self, metadata_json: str):
        """Use the tool asynchronously."""
        return self._run(metadata_json)
