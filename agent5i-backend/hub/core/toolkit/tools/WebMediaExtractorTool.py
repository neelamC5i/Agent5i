from hub.core.agenttools.data import Data
from typing import Union
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
from bs4 import BeautifulSoup
import requests
import time
import mimetypes
import uuid
import ast
 
 
def data_to_text(template: str, data: Union[Data, list[Data]], sep: str = "\n") -> str:
    if isinstance(data, (Data)):
        data = [data]
    _data = []
    for value in data:
        if not isinstance(value, Data):
            value = Data(text=value)
        _data.append(value)
 
    formated_data = [template.format(
        data=value.data, **value.data) for value in _data]
 
    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }
 
    return sep.join(formated_data)
 
 
def download_media(url, tags,folder_path = "static/media"):
    chrome_options = Options()
    user_agent = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/60.0.3112.50 Safari/537.36'
    chrome_options.add_argument(f'user-agent={user_agent}')
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.set_capability('unhandledPromptBehavior', 'dismiss')
 
    # webdriver_service = Service("/home/sumant/chromedriver/stable/chromedriver")
    driver = webdriver.Chrome(options=chrome_options)
 
    driver.get(url)
 
    time.sleep(5)
 
    last_height = driver.execute_script("return document.body.scrollHeight")
    media = {}
    while True:
        driver.execute_script(
            "window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(20)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height
 
        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')
 
        if type(tags) is str:
                tags = tags.replace(" ", "").split(",")
 
 
        for tag in tags:
                if tag not in media:
                    media[tag]=[]
                    for media_tag in soup.find_all(tag):
                        media_url = media_tag.get('src')
                        if media_url:
                            media[tag].append(media_url)
 
    driver.quit()
 
    media_file_paths = []
    for tag in tags:
        for index, media_url in enumerate(media[tag]):
            try:
                response = requests.get(media_url, stream=True,timeout=30)
                content_type = response.headers.get('Content-Type')
                extension = mimetypes.guess_extension(content_type.split(";")[0])
 
                file_path = f"{folder_path}/{tag}/{uuid.uuid4().hex}_{index}.{extension}"
 
 
                if not os.path.exists(file_path):
                    os.makedirs(os.path.dirname(file_path), exist_ok=True)
 
                    with open(file_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)
                else:
                    continue
                media_file_paths.append(file_path)
            except Exception as e:
                print(f'Error Downloading from url : {e}')
                continue
 
    return ",".join(media_file_paths)
 
def extract_values(data):
    result = []
    for item in data:
        for key, value in item.items():
            result.append(value)
    return result
 
def WebMediaExtractorTool(metadata):
    urls = metadata["urls"]
    tags = metadata["tags"]
    paths = metadata["path"]
 
    if type(urls) is str:
        try:
            parsed_urls = ast.literal_eval(urls)
            if isinstance(parsed_urls, list):
                urls = parsed_urls
            else:
                urls = urls.replace(" ", "").split(",")
        except (ValueError, SyntaxError):
            urls = urls.replace(" ", "").split(",")
    if type(paths) is str:
        try:
            parsed_path = ast.literal_eval(paths)
            if isinstance(parsed_path, list):
                paths = parsed_path
            else:
                paths = paths.replace(" ", "").split(",")
        except (ValueError, SyntaxError):
            paths= paths.replace(" ", "").split(",")
 
    # data = [download_media(url, tags) for url in urls]
    data = []
 
    urls=extract_values(urls)
 
    path=extract_values(paths)
 
 
 
    for index in range(len(urls)):
        if index<=len(path):
            data.append(download_media(urls[index],tags,folder_path=f'static/media/{path[index]}'))
        else:
            data.append(download_media(urls[index],tags))
 
 
    result_string = data_to_text("{text}", data)
 
    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }
 
    return {
        "success": True,
        "message": result_string,
        "metainfo": meta_info
    }
 