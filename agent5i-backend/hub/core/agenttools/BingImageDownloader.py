
import requests
import json
import os
from langchain_core.tools import tool, StructuredTool, BaseTool


@tool
def fetch_download_image_urls(search_term, subscription_key,desti_folder,limit):
    """
    fetches and downloads image URLs from the Bing Image Search API based keyword/seach_term and saves in folder.

    returns:
        list: A list of image URLs.
    """
    url = "https://api.bing.microsoft.com/v7.0/images/search"

    headers = {
        "Ocp-Apim-Subscription-Key": subscription_key,
        "Content-Type": "application/json"
    }
    params = {
        "q": search_term,
        "imageType": "photo",
        "count":limit
    }

    img_urls=[]

    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status() 
        data = response.json()
    

        if 'value' in data:
            for item in data['value']:
                img_urls.append(item['contentUrl'])
            

            if not os.path.exists(desti_folder):
                os.makedirs(desti_folder)

            downloaded_images=[]
            
            for img_url in img_urls:
              
              try:
                img_response=requests.get(img_url)
                img_response.raise_for_status()

                img_name=img_url.split("/")[-1]
                img_path=os.path.join(desti_folder,img_name)

                with open(img_path,'wb') as file:
                    file.write(img_response.content)

                downloaded_images.append(img_path)
                print(f"Downloaded Images: {img_path}")

              except Exception as e:
                print(f"Error downloading image {img_url}: {e}")

        return downloaded_images

    except Exception as e:
        print(f"Error fetching images: {e}")
        return []




