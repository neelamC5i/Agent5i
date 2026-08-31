from retry import retry
import ast
import requests
import xmltodict
from datetime import date
import os
import time
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text
import pandas as pd
# Get current date in yyyy-mm-dd format
extract_date = date.today().strftime('%Y-%m-%d')

@retry(tries=6, delay=2, backoff=1.5, jitter=(1, 3), max_delay=20)
def search_pubmed(query, db="pubmed", retmode="json", retmax="1000", reldate="1"):
    base_url = "http://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    url = f"{base_url}?db={db}&retmode={retmode}&term={query}&retmax={retmax}&reldate={reldate}"
    resp = requests.get(url)
    result = resp.json()
    # Check if there are any results
    if "esearchresult" in result and "idlist" in result["esearchresult"]:
        return result["esearchresult"]["idlist"]
    return []  # Return empty list if no results found

def get_metadata(ids, db="pubmed"):
    base_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    id_list = ids.split(',')
    all_data = []
    
    # Process in chunks of 100
    for i in range(0, len(id_list), 100):
        chunk = id_list[i:i + 100]
        chunk_ids = ','.join(chunk)
        url = f"{base_url}?db={db}&id={chunk_ids}&retmode=xml"
        resp = requests.get(url)
        try:
            all_data.append(xmltodict.parse(resp.content))
        except Exception as e:
            print(f"Error parsing XML response: {e}")
            continue

    
    return all_data[0] if len(all_data) == 1 else all_data

def fetch_existing_pmids(table_name, project_code):
    """
    Fetch existing PMID and last_update_date from the database for a specific project_code.
    
    Args:
        table_name (str): Name of the database table
        project_code (str): Project code to filter records
    """
    username = os.environ.get("DB_USER")
    password = os.environ.get("DB_PASSWORD")
    host = os.environ.get("DB_HOST")
    database = os.environ.get("DB_STAGING_NAME")
    port = os.environ.get("DB_PORT")
    
    if not all([username, password, host, database, port]):
        raise ValueError("PostgreSQL connection requires 'user', 'password', 'host', 'port', and 'database' in the config.")

    connection_string = f"postgresql+psycopg2://{username}:{quote_plus(password)}@{host}:{port}/{database}"
    engine = create_engine(connection_string)

    with engine.connect() as connection:
        query = text(f"SELECT source_id, last_update_date, project_code FROM {table_name} WHERE project_code = :project_code")
        df = pd.read_sql_query(query, connection, params={"project_code": project_code})
    
    existing_records = set((str(row["source_id"]), str(row["last_update_date"]), str(row["project_code"])) for _, row in df.iterrows())
    del df
    return existing_records

def PubmedCrawlerTool(metadata={}):
    """
    Crawl PubMed for information related to the provided query.

    Args:
    metadata (dict): Dictionary containing:
        - query (str): A string representation of a list of search queries
        - days (int): Number of days to look back (default: 1)
    """

    list_search_string = ast.literal_eval(metadata.get("query", ''))
    print("#"*100)
    print(len(list_search_string))
    print("#"*100)
    time = ast.literal_eval(metadata.get("days", 1))
    project_code = metadata.get("project_code", "")
    
    if not project_code:
        raise ValueError("project_code is required in metadata")
        
    existing_records = fetch_existing_pmids("public.agent_hub_response_data", project_code)


    data = []
    counter = 0
    seen_pmids = set()  

    for string in list_search_string:
        search_string = string['Asset String']
        print("Crawling Pubmed for Search String:", search_string)

        result_ids = search_pubmed(search_string, reldate=time)
        print(f'results _ ids :{result_ids}')
        print(len(result_ids))

        counter += len(result_ids)
        if not result_ids:
            print(f"No results found for search string: {search_string}")
            continue
        
        pmids = ",".join(result_ids)
        if search_string != '-':
            asset_metadata = get_metadata(pmids)

            if not asset_metadata:
                print(f"Warning: No metadata found for search string: {search_string}")
                continue  # Skip this iteration

            if len(pmids.split(',')) == 1:
                try:
                    results = asset_metadata["PubmedArticleSet"]
                except:
                    results = asset_metadata
                if "PubmedArticle" in results:

                    pmid = results["PubmedArticle"]["MedlineCitation"].get("PMID")

                    # If 'pmid' is a dict, extract the PMID number from the '#text' key;
                    #else, assume 'pmid' is already a string.
                    pmid_number = pmid.get('#text') if isinstance(pmid,dict) else pmid

                    # Convert PMID to string in case it's a tuple or other type
                    pmid_str = str(pmid_number) if pmid_number else None

                    last_update_date=results["PubmedArticle"]["MedlineCitation"].get("DateRevised")
                    last_update_date=f'{last_update_date["Year"]}-{last_update_date["Month"]}-{last_update_date["Day"]}' if last_update_date else None
                    # Only add if PMID hasn't been seen before
                    if pmid_str and pmid_str not in seen_pmids and (pmid_str, str(last_update_date), project_code) not in existing_records:
                        seen_pmids.add(pmid_str)
                        data.append({
                            'search_string': search_string,
                            'source': 'PubMed',
                            'pmid': pmid_str,
                            'study_url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid_str}/",
                            'affiliations': results['PubmedArticle']['MedlineCitation']['Article'].get('AuthorList', {}).get('Author', {}),
                            'last_update_date': results["PubmedArticle"]["MedlineCitation"].get("DateRevised"),
                            'article_start_date': results['PubmedArticle']['MedlineCitation']['Article'].get('ArticleDate'),
                            'title': results["PubmedArticle"]["MedlineCitation"]["Article"].get("ArticleTitle", ""),
                            'abstract': results["PubmedArticle"]["MedlineCitation"]["Article"].get("Abstract", {}).get("AbstractText", ""),
                            'extract_date': extract_date,
                            'project_code': project_code
                        })
                elif "PubmedBookArticle" in results:
                        pmid = results["PubmedBookArticle"]["BookDocument"].get("PMID")
                        pmid_number = pmid.get('#text') if isinstance(pmid,dict) else pmid

                        # Convert PMID to string in case it's a tuple or other type
                        pmid_str = str(pmid_number) if pmid_number else None

                        last_update_date=results["PubmedBookArticle"]["BookDocument"].get("DateRevised")
                        last_update_date=f'{last_update_date["Year"]}-{last_update_date["Month"]}-{last_update_date["Day"]}' if last_update_date else None
                        if pmid_str and pmid_str not in seen_pmids and (pmid_str, str(last_update_date), project_code) not in existing_records:
                            seen_pmids.add(pmid_str)
                            data.append({
                            'search_string': search_string,
                            'source': 'PubMed',
                            'pmid': pmid_str,
                            'study_url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid_str}/",
                            'affiliations': results['PubmedBookArticle']['BookDocument']['Book'].get('AuthorList', {}).get('Author', {}),
                            'last_update_date': results["PubmedBookArticle"]["BookDocument"].get("DateRevised"),
                            'article_start_date': results['PubmedBookArticle']['BookDocument']['Book'].get('ArticleDate'),
                            'title': results["PubmedBookArticle"]["BookDocument"]["Book"].get("ArticleTitle", ""),
                            'abstract': results["PubmedBookArticle"]["BookDocument"]["Book"].get("Abstract", {}).get("AbstractText", ""),
                            'extract_date': extract_date,
                            'project_code': project_code

                            })
                
            else:
                try:
                    if isinstance(asset_metadata, list):
                        # Handle multiple chunks                       
                        for chunk in asset_metadata:
                            result = chunk["PubmedArticleSet"]
                            if "PubmedArticle" in result:
                                results = result["PubmedArticle"]
                                if not isinstance(results, list):
                                    results = [results]
                                for result in results:
                                    pmid = result["MedlineCitation"].get("PMID")
                                    pmid_number = pmid.get('#text') if isinstance(pmid, dict) else pmid
                                    pmid_str = str(pmid_number) if pmid_number else None

                                    last_update_date=result["MedlineCitation"].get("DateRevised")
                                    last_update_date=f'{last_update_date["Year"]}-{last_update_date["Month"]}-{last_update_date["Day"]}' if last_update_date else None
                                    
                                    if pmid_str and pmid_str not in seen_pmids and (pmid_str, str(last_update_date), project_code) not in existing_records:
                                        seen_pmids.add(pmid_str)
                                        data.append({
                                            'search_string': search_string,
                                            'source': 'PubMed',
                                            'pmid': pmid_str,
                                            'study_url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid_str}/",
                                            'affiliations': result['MedlineCitation']['Article'].get('AuthorList', {}).get('Author', {}),
                                            'last_update_date': result["MedlineCitation"].get("DateRevised"),
                                            'article_start_date': result['MedlineCitation']['Article'].get('ArticleDate'),
                                            'title': result["MedlineCitation"]["Article"].get("ArticleTitle", ""),
                                            'abstract': result["MedlineCitation"]["Article"].get("Abstract", {}).get("AbstractText", ""),
                                            'extract_date': extract_date,
                                            'project_code': project_code
                                        })
                            elif "PubmedBookArticle" in result:
                                results = result["PubmedBookArticle"]
                                if not isinstance(results, list):
                                    results = [results]
                                for result in results:
                                    pmid = result["BookDocument"].get("PMID")
                                    pmid_number = pmid.get('#text') if isinstance(pmid, dict) else pmid
                                    pmid_str = str(pmid_number) if pmid_number else None

                                    last_update_date=result["BookDocument"].get("DateRevised")
                                    last_update_date=f'{last_update_date["Year"]}-{last_update_date["Month"]}-{last_update_date["Day"]}' if last_update_date else None
                                    
                                    if pmid_str and pmid_str not in seen_pmids and (pmid_str, str(last_update_date), project_code) not in existing_records:
                                        seen_pmids.add(pmid_str)
                                        data.append({
                                            'search_string': search_string,
                                            'source': 'PubMed',
                                            'pmid': pmid_str,
                                            'study_url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid_str}/",
                                            'affiliations': result['BookDocument']['Book'].get('AuthorList', {}).get('Author', {}),
                                            'last_update_date': result["BookDocument"].get("DateRevised"),
                                            'article_start_date': result['BookDocument']['Book'].get('ArticleDate'),
                                            'title': result["BookDocument"]["Book"].get("ArticleTitle", ""),
                                            'abstract': result["BookDocument"]["Book"].get("Abstract", {}).get("AbstractText", ""),
                                            'extract_date': extract_date,
                                            'project_code': project_code
                                        })
                                
                    else:
                        results = asset_metadata["PubmedArticleSet"]
                        if "PubmedArticle" in results:
                        # Handle single chunk
                            results = results["PubmedArticle"]
                            if not isinstance(results, list):
                                results = [results]
                            for result in results:
                                pmid = result["MedlineCitation"].get("PMID")
                                pmid_number = pmid.get('#text') if isinstance(pmid, dict) else pmid
                                pmid_str = str(pmid_number) if pmid_number else None

                                last_update_date=result["MedlineCitation"].get("DateRevised")
                                last_update_date=f'{last_update_date["Year"]}-{last_update_date["Month"]}-{last_update_date["Day"]}' if last_update_date else None
                                if pmid_str and pmid_str not in seen_pmids and (pmid_str, str(last_update_date), project_code) not in existing_records:
                                    seen_pmids.add(pmid_str)
                                    data.append({
                                        'search_string': search_string,
                                        'source': 'PubMed',
                                        'pmid': pmid_str,
                                        'study_url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid_str}/",
                                        'affiliations': result['MedlineCitation']['Article'].get('AuthorList', {}).get('Author', {}),
                                        'last_update_date': result["MedlineCitation"].get("DateRevised"),
                                        'article_start_date': result['MedlineCitation']['Article'].get('ArticleDate'),
                                        'title': result["MedlineCitation"]["Article"].get("ArticleTitle", ""),
                                        'abstract': result["MedlineCitation"]["Article"].get("Abstract", {}).get("AbstractText", ""),
                                        'extract_date': extract_date,
                                        'project_code': project_code
                                    })
                        elif "PubmedBookArticle" in results:
                            results = results["PubmedBookArticle"]
                            if not isinstance(results, list):
                                results = [results]
                            for result in results:
                                pmid = result["BookDocument"].get("PMID")
                                pmid_number = pmid.get('#text') if isinstance(pmid, dict) else pmid
                                pmid_str = str(pmid_number) if pmid_number else None

                                last_update_date=result["BookDocument"].get("DateRevised")
                                last_update_date=f'{last_update_date["Year"]}-{last_update_date["Month"]}-{last_update_date["Day"]}' if last_update_date else None
                                if pmid_str and pmid_str not in seen_pmids and (pmid_str, str(last_update_date), project_code) not in existing_records:
                                    seen_pmids.add(pmid_str)
                                    data.append({
                                        'search_string': search_string,
                                        'source': 'PubMed',
                                        'pmid': pmid_str,
                                        'study_url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid_str}/",
                                        'affiliations': result['BookDocument']['Book'].get('AuthorList', {}).get('Author', {}),
                                        'last_update_date': result["BookDocument"].get("DateRevised"),
                                        'article_start_date': result['BookDocument']['Book'].get('ArticleDate'),
                                        'title': result["BookDocument"]["Book"].get("ArticleTitle", ""),
                                        'abstract': result["BookDocument"]["Book"].get("Abstract", {}).get("AbstractText", ""),
                                        'extract_date': extract_date,
                                        'project_code': project_code
                                    })

                except Exception as e:
                    print(f'Error : {e}')
                    results = asset_metadata

        del asset_metadata

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }
    print("#"*100)
    
    print(f'data:{len(data)}')
    print(counter)
    print("#"*100)
    
    return {
            "success": True,
            "message": str(data),
            "metainfo": meta_info
        }
