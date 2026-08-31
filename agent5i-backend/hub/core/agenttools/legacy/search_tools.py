"""
Holds all the tools that can crawl or call APIs for data.
"""

import re
import json
import requests
import xmltodict
from datetime import datetime, timedelta
from hub.core.agenttools.data import Data
from typing import Union
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_community.document_loaders.web_base import WebBaseLoader

from langchain_core.tools import tool, StructuredTool, BaseTool

import os
from django.core.mail import EmailMessage

from retry import retry

ADMIN_EMAIL = 'ailabs.admin@course5i.com'

from dotenv import load_dotenv

load_dotenv()

EMAIL_BACKEND = os.getenv('EMAIL_BACKEND')
EMAIL_HOST = os.getenv('EMAIL_HOST')
EMAIL_PORT = os.getenv('EMAIL_PORT')
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS')

class SendEmail(BaseTool):
    name :str = "SendEmail"
    description :str = "Send an email to a recipient"
    def _run(self, subject: str, body: str, to_email: list):
        try:
            if type(to_email) is str:
                emails = to_email.replace(" ", "")
                emails = emails.split(",")
                to_email = emails
                
            
            # Create the email object
            email = EmailMessage(
                subject,
                body,
                ADMIN_EMAIL,
                to_email
            )

            # Send the email
            email.send()
        except Exception as e:
            return f"Error sending email: {e}"
        return "Email sent successfully"
    
    async def _arun(self, subject: str, body: str, to_email: list):
        """Use the tool asynchronously."""
        return self._run(subject, body, to_email)

class SearchTool(BaseTool):
    name :str ="WebSearch"
    description :str ="Use this tool when you need to search the web for information"
 
    @retry(tries=3, delay=1, backoff=2)
    def _run(self, query: str) -> str:
        try:
            search = DuckDuckGoSearchRun()
            results = search.invoke(query)
        except Exception as e:
            return f"Error searching web: {e}"
        return results
    
    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)


def ensure_url(string: str) -> str:
    """
    Ensures the given string is a URL by adding 'http://' if it doesn't start with 'http://' or 'https://'.
    Raises an error if the string is not a valid URL.

    Parameters:
        string (str): The string to be checked and possibly modified.

    Returns:
        str: The modified string that is ensured to be a URL.

    Raises:
        ValueError: If the string is not a valid URL.
    """
    if not string.startswith(("http://", "https://")):
        string = "http://" + string

    # Basic URL validation regex
    url_regex = re.compile(
        r"^(https?:\/\/)?"  # optional protocol
        r"(www\.)?"  # optional www
        r"([a-zA-Z0-9.-]+)"  # domain
        r"(\.[a-zA-Z]{2,})?"  # top-level domain
        r"(:\d+)?"  # optional port
        r"(\/[^\s]*)?$",  # optional path
        re.IGNORECASE,
    )

    if not url_regex.match(string):
        raise ValueError(f"Invalid URL: {string}")

    return string

def data_to_text(template: str, data: Union[Data, list[Data]], sep: str = "\n") -> str:
    """
    Converts a list of Data to a list of texts.

    Args:
        data (list[Data]): The list of Data to convert.

    Returns:
        list[str]: The converted list of texts.
    """
    if isinstance(data, (Data)):
        data = [data]
    # Check if there are any format strings in the template
    _data = []
    for value in data:
        # If it is not a record, create one with the key "text"
        if not isinstance(value, Data):
            value = Data(text=value)
        _data.append(value)

    formated_data = [template.format(data=value.data, **value.data) for value in _data]
    return sep.join(formated_data)

@tool
def crawl_urls(urls: list) -> list:
    """Crawl the provided URLs for information and return a list of data with URL.

    Args:
        urls (list): A list of URLs to crawl.

    Returns:
        list: A list of dictionaries containing extracted data and crawled URL.
    """
    try:
        urls = [ensure_url(url.strip()) for url in urls if url.strip()]
        loader = WebBaseLoader(web_paths=urls, encoding="utf-8")
        docs = loader.load()
        data = [Data(text=doc.page_content, **doc.metadata) for doc in docs]
        result_string = data_to_text("{text}", data)
        return result_string
    except Exception as e:
        return f"Error crawling urls: {e}"    

@tool
def crawl_images(urls: list):
    """Crawl images    
    """
    try:
        pass
    except Exception as e:
        return f"Error crawling images: {e}"
    

def search_pubmed(query, db="pubmed", retmode="json", retmax="1000", reldate="1"):
    base_url = "http://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    url = f"{base_url}?db={db}&retmode={retmode}&term={query}&retmax={retmax}&reldate={reldate}"
    resp = requests.get(url)
    pmids = resp.json()["esearchresult"]["idlist"]
    return pmids


def get_metadata(ids, db="pubmed"):
    base_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    url = f"{base_url}?db={db}&id={ids}&retmode=xml"
    resp = requests.get(url)
    resp_dict = xmltodict.parse(resp.content)
    return resp_dict

@tool
def crawl_pubmed(query: str):
    """
    Crawl PubMed for information related to the provided query.

    Args:
    query (str): A search query to use in PubMed.
    """
    result_ids = search_pubmed(query)
    pmids = ",".join(result_ids)
    print(pmids)
    asset_metadata = get_metadata(pmids)

    try:
        results = asset_metadata["PubmedArticleSet"]["PubmedArticle"]
    except:
        results = asset_metadata

    data = []
    for result in results:
        try:
            data.append({
                "pmid": result["MedlineCitation"]["PMID"],
                "title": result["MedlineCitation"]["Article"]["ArticleTitle"],
                "abstract": result["MedlineCitation"]["Article"]["Abstract"]["AbstractText"],
                "journal": result["MedlineCitation"]["Article"]["Journal"],
            })
            break
        except (KeyError, TypeError):
            # Handle potential errors gracefully
            pass

    return data
    

@tool
def crawl_clinical(metadata={}):
    """
    Crawl Clinical Trial for information related to the provided query.

    Args:
    query (str): A search query to use in Clinical Trial.
    """
    url = 'https://clinicaltrials.gov/api/v2/studies'

    extract_fields = [
        'NCTId',
        'BriefTitle',
        'Organization',
        'BriefSummary',
        'CollaboratorName',
        'PrimaryCompletionDate',
        'CompletionDate',
        'Condition',
        'InterventionName',
        'EnrollmentCount',
        'OverallStatus',
        'LastUpdateSubmitDate'  # Added this field
    ]

    search_string = metadata.get("query", '')
    time = metadata.get("time", 7)
    all_trials = []
    page_token = None

    # calculates date that is 7 days
    cutoff_date = datetime.now() - timedelta(days=time)

    while True:
        params = {
            'query.term': search_string,
            'fields': ",".join(extract_fields),
            # 'pageSize': 20,
            'format': 'json'
        }
        if page_token:
            params['pageToken'] = page_token

        response = requests.get(url, params=params)

        if response.ok:
            data = response.json()
            studies = data.get('studies', [])

            for study in studies:
                # get the last update date as a string
                latest_submit = study['protocolSection']['statusModule'].get('lastUpdateSubmitDate', None)

                if latest_submit:
                    last_update_date = datetime.fromisoformat(latest_submit)  # convert to datetime
                    if last_update_date < cutoff_date:
                        continue  # skip trials older than time

                trial_info = {
                    'NCTId': study['protocolSection']['identificationModule'].get('nctId', 'Unknown'),
                    'Title': study['protocolSection']['identificationModule'].get('briefTitle', 'Unknown'),
                    'Organization': study['protocolSection']['identificationModule']['organization'].get('fullName', 'Unknown'),
                    'Status': study['protocolSection']['statusModule'].get('overallStatus', 'Unknown'),
                    'Conditions': study['protocolSection']['conditionsModule'].get('conditions', []),
                    'Enrollment': study['protocolSection']['designModule']['enrollmentInfo'].get('count', 'Unknown'),
                    'Primary Completion': study['protocolSection']['statusModule'].get('primaryCompletionDateStruct', {}).get('date', 'Unknown'),
                    'Brief Summary': study['protocolSection']['descriptionModule'].get('briefSummary', 'Unknown'),
                    'Last Update Submit Date': latest_submit
                }
                all_trials.append(trial_info)

            page_token = data.get('nextPageToken')
            if not page_token:
                break
        else:
            print('Error:', response.text)
            break

    # for trial in all_trials:
    #       print(f"Last Update Submit Date: {trial['Last Update Submit Date']}\n")

    output = json.dumps(all_trials, indent=4)

    return output