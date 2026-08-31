
import os
import requests
import yt_dlp 
from langchain_core.tools import tool, StructuredTool, BaseTool

@tool
def download_video(search_term, subscription_key):
    """ Downloads a video based on the URL/search_term given by the user


    """
    download_dir = "test"

    if not os.path.exists(download_dir):
        os.makedirs(download_dir)

    if vid_url:
        ydl_opts = {
            'format': 'best',
            'outtmpl': os.path.join(download_dir, '%(title)s.%(ext)s'),
            'verbose': True,
        }

        try:
            print(f"Downloading video from URL---------------------------------------: {vid_url}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([vid_url])
            print("Download initiated from URL!!!!")

        except Exception as e:
            print(f"Error downloading video from URL: {e}")

    elif search_term:
        url = "https://api.bing.microsoft.com/v7.0/videos/search"
        headers = {
            "Ocp-Apim-Subscription-Key": subscription_key,
            "Content-Type": "application/json"
        }
        params = {
            "q": search_term,
            # "count": 10,
            "video": True
        }

        response = requests.get(url, headers=headers, params=params)
        if response.status_code == 200:
            results = response.json().get('value', [])
            if results:
                video_url = results[0]['contentUrl'] 

                ydl_opts = {
                    'format': 'best',
                    'outtmpl': os.path.join(download_dir, '%(title)s.%(ext)s'),
                    'verbose': True,    
                }

                try:
                    print(f"Downloading video from URL---------------------------------------: {video_url}")
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([video_url])
                    print("Download initiated from search result................................................")

                except Exception as e:
                    print(f"Error downloading video from search result: {e}")
            else:
                print("No videos found for the given keyword.")
        else:
            print(f"Error searching for videos: {response.status_code}")
    else:
        print("No URL or keyword provided.")

if __name__ == '__main__':

    vid_url = input("Enter video URL (or leave blank): ").strip()
    search_term = input("Enter search term (or leave blank): ").strip()

