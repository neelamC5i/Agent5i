import logging
import fitz
from pathlib import Path
from PIL import Image

from hub.utils.custom_logging import setup_logging
from pdf2image.pdf2image import convert_from_path


setup_logging()
logger = logging.getLogger("project_logger")


def convert_pdf2images(pdf_path: Path, image_dir: Path):
    """Convert PDF to images of each page.
    @author: reused code of Mohan Rachmallu
    Args:
        pdf_path (Path): path to PDF file
        image_dir (Path): output dir where images will be stored with file name page_<page_num>.png

    Returns:
        _type_: list of paths of all images sorted by image file name.
    """
    # page_width, page_height
    logger.debug(f"Converting PDF {pdf_path} to images in {image_dir}")
    if image_dir.exists():
        logger.info(
            f"Images directory exists for PDF so skipping PDF to Image conversion.")
        image_paths = image_dir.glob("*")
        image_paths_sorted = sorted(
            image_paths, key=lambda f: int(f.stem.split('_')[1]))
        return image_paths_sorted
    image_dir.mkdir(parents=True, exist_ok=True)
    images = convert_from_path(str(pdf_path))
    # image_paths = []
    doc = fitz.open(str(pdf_path))
    # for page_num in range(doc.page_count):
    #     page = doc.load_page(page_num)
    #     width = page.bound().width
    #     height = page.bound().height
    for image_num, image in enumerate(images):
        # print(doc.load_page(image_num).bound().width)
        # print(doc.load_page(image_num).bound().height)
        img = image.resize((int(doc.load_page(image_num).bound().width), int(
            doc.load_page(image_num).bound().height)), Image.Resampling.LANCZOS)
        image_path = image_dir / f'page_{image_num+1}.png'
        img.save(image_path, 'PNG')
        # image_paths.append(image_path)

    image_paths = image_dir.glob("*")
    image_paths_sorted = sorted(
        image_paths, key=lambda f: int(f.stem.split('_')[1]))
    return image_paths_sorted
