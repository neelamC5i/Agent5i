import json
import ast
from datetime import datetime, timedelta
import requests
from typing import Dict, List, Optional
from datetime import date
import re
import pandas as pd
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
import os
# Get current date in yyyy-mm-dd format
extract_date = date.today().strftime('%Y-%m-%d')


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


def make_request(url: str, params: Optional[Dict] = None) -> requests.Response:
    """Make an HTTP GET request to the specified URL."""
    response = requests.get(url, params=params)
    return response


def clean_value(value: any) -> any:
    """Clean values by converting 'false' to False and 'null' to empty string."""
    if isinstance(value, str):
        if value.lower() == 'false':
            return False
        elif value.lower() == 'null':
            return ''
    elif value is None:
        return ''
    return value


def clean_dict(d: Dict) -> Dict:
    """Recursively clean dictionary values."""
    if not isinstance(d, dict):
        return clean_value(d)

    cleaned = {}
    for k, v in d.items():
        if isinstance(v, dict):
            cleaned[k] = clean_dict(v)
        elif isinstance(v, list):
            cleaned[k] = [clean_dict(x) if isinstance(x, dict) else clean_value(x) for x in v]
        else:
            cleaned[k] = clean_value(v)
    return cleaned


def ClinicalCrawlerTool(metadata: Dict = {}) -> Dict:
    """
    Crawl Clinical Trial for information related to the provided query.

    Args:
        metadata (Dict): Dictionary containing:
            - query (str): A search query to use in Clinical Trial
            - days (int): Number of days to look back
    """
    list_search_string = ast.literal_eval(metadata.get("query", ''))
    time = ast.literal_eval(metadata.get("days", 1))
    project_code = metadata.get("project_code", "")

    if not project_code:
        raise ValueError("project_code is required in metadata")

    all_trials = []
    page_token = None
    existing_records = fetch_existing_pmids("public.agent_hub_response_data", project_code)

    seen_nctids = set()

    # calculates date that is 1 days
    cutoff_date = datetime.now() - timedelta(days=time)
    cutoff_date = cutoff_date.strftime('%Y-%m-%d')
    date1 = datetime.strptime(cutoff_date, '%Y-%m-%d')

    for search_string in list_search_string:
        search_string = search_string['Asset String']
        # url = f'https://clinicaltrials.gov/api/v2/studies?query.cond={search_string}&query.term=AREA%5BLastUpdatePostDate%5DRANGE%5B{cutoff_date}%2CMAX%5D'
        
        # Change from query.cond to query.term for the search string
        url = f'https://clinicaltrials.gov/api/v2/studies?query.term={search_string}&query.cond=AREA%5BLastUpdatePostDate%5DRANGE%5B{cutoff_date}%2CMAX%5D'
        print("Crawling CT.gov for Search String:", search_string)
        while True:
            params = {

                'format': 'json'
            }
            if page_token:
                params['pageToken'] = page_token

            response = requests.get(url, params=params)

            if response.ok:
                data = response.json()
                studies = data.get('studies', [])
                print(f"Found {len(studies)} studies in this page for search string: {search_string}")

                for study in studies:
                    protocol_section = study['protocolSection']
                    status_module = protocol_section.get('statusModule', {})
                    latest_submit = status_module.get('lastUpdatePostDateStruct', {}).get('date')

                    if latest_submit:
                        date2 = datetime.strptime(latest_submit, '%Y-%m-%d')
                        if date2 >= date1:
                            identification_module = protocol_section['identificationModule']
                            nctid = identification_module['nctId']

                            if nctid not in seen_nctids and (nctid, status_module.get('lastUpdatePostDateStruct', {}).get('date'), project_code) not in existing_records:
                                seen_nctids.add(nctid)

                                # Clean the raw data first
                                study = clean_dict(study)
                                protocol_section = study['protocolSection']
                                status_module = protocol_section.get('statusModule', {})
                                identification_module = protocol_section['identificationModule']

                                countries = []
                                locations = protocol_section.get('contactsLocationsModule', {}).get('locations', [])
                                for x in locations:
                                    country = x.get('country')
                                    if country:
                                        countries.append(country)

                                trial_info = {
                                    'search_string': search_string,
                                    'source': 'ClinicalTrials.gov',
                                    'NCTId': nctid,
                                    'officialTitle': identification_module.get('officialTitle', 'Unknown'),
                                    'overall_status': status_module.get('overallStatus'),
                                    'results': study.get('hasResults'),
                                    'sponsor_name': protocol_section.get('sponsorCollaboratorsModule', {}).get('leadSponsor', {}).get('name'),
                                    'sponsor_type': protocol_section.get('sponsorCollaboratorsModule', {}).get('leadSponsor', {}).get('class'),
                                    'collaborators': [collaborator.get('name', 'Unknown') for collaborator in protocol_section.get('sponsorCollaboratorsModule', {}).get('collaborators', [])],
                                    'phases': protocol_section.get('designModule', {}).get('phases'),
                                    'enrollment': protocol_section.get('designModule', {}).get('enrollmentInfo', {}).get('count'),
                                    'study_type': protocol_section.get('designModule', {}).get('studyType'),
                                    'start_date': status_module.get('startDateStruct', {}).get('date'),
                                    'primary_completion_date': status_module.get('primaryCompletionDateStruct', {}).get('date'),
                                    'completion_date': status_module.get('completionDateStruct', {}).get('date'),
                                    'first_posted_date': status_module.get('studyFirstPostDateStruct', {}).get('date'),
                                    'results_first_posted_date': status_module.get('resultsFirstPostDateStruct', {}).get('date'),
                                    'last_update_posted_date': status_module.get('lastUpdatePostDateStruct', {}).get('date'),
                                    'Last_Update_Submitted_Date': latest_submit,
                                    'record_verification_date': status_module.get('statusVerifiedDate'),
                                    'study_url': f"https://clinicaltrials.gov/study/{nctid}",
                                    'Brief_Summary': protocol_section.get('descriptionModule', {}).get('briefSummary', 'Unknown'),
                                    'patch_data': None,
                                    'record_version_count': None,
                                    'interventions_list': protocol_section.get('armsInterventionsModule', {}).get('interventions'),
                                    'arms_list': protocol_section.get('armsInterventionsModule', {}).get('armGroups'),
                                    'extract_date': extract_date,
                                    # new field
                                    'criteria': protocol_section.get('eligibilityModule', {}).get('eligibilityCriteria', {}),
                                    'unique_protocol_id': protocol_section.get('identificationModule', {}).get('orgStudyIdInfo', {}).get('id'),
                                    'conditions_list': protocol_section.get('conditionsModule', {}).get('conditions'),
                                    'interventional_study_model': protocol_section.get('designModule', {}).get('designInfo', {}).get('interventionModel'),
                                    'primary_purpose': protocol_section.get('designModule', {}).get('designInfo', {}).get('primaryPurpose'),
                                    'allocation': protocol_section.get('designModule', {}).get('designInfo', {}).get('allocation'),
                                    'masking': protocol_section.get('designModule', {}).get('designInfo', {}).get('maskingInfo', {}).get('masking'),
                                    'number_arms': len(protocol_section.get('armsInterventionsModule', {}).get('armGroups', [])),
                                    'primary_outcome_measures': protocol_section.get('outcomesModule', {}).get('primaryOutcomes'),
                                    'secondary_outcome_measures': protocol_section.get('outcomesModule', {}).get('secondaryOutcomes'),
                                    'sex': protocol_section.get('eligibilityModule', {}).get('sex'),
                                    'minimum_age': protocol_section.get('eligibilityModule', {}).get('minimumAge'),
                                    'maximum_age': protocol_section.get('eligibilityModule', {}).get('maximumAge'),
                                    'healthy_volunteers': protocol_section.get('eligibilityModule', {}).get('healthyVolunteers'),
                                    'first_submitted_metQC_date': status_module.get('studyFirstSubmitQcDate'),
                                    'locations': len(protocol_section.get('contactsLocationsModule', {}).get('locations', [])),
                                    'ipd_sharing': protocol_section.get('ipdSharingStatementModule', {}).get('ipdSharing', []),
                                    'keywords': protocol_section.get('conditionsModule', {}).get('keywords', []),
                                    'officials': protocol_section.get('contactsLocationsModule', {}).get('overallOfficials', []),
                                    'country': countries,
                                    'no_of_new_locations': len(locations),
                                    'project_code': project_code
                                }

                                version_data = get_version_data(nctid)
                                if version_data:
                                    trial_info['record_version_count'] = version_data['record_version_count']
                                    trial_info['patch_data'] = version_data['patch_data']

                                    patch_data = version_data['patch_data_raw']

                                    location_count = []
                                    locations_added = []
                                    locations_removed = []
                                    countries = version_data.get('countries', {"old_countries": set(), "new_countries": set()})
                                    
                                    trial_info['countries_old_value'] = countries['old_countries']
                                    trial_info['countries_new_value'] = countries['new_countries'] - countries['old_countries']

                                    if location_count:
                                        flat_location_count = [int(loc) for sublist in location_count for loc in sublist]
                                        old_locations = len(locations) - len(flat_location_count)
                                    else:
                                        old_locations = len(locations)

                                    if locations_added:
                                        flat_locations_added = [int(loc) for sublist in locations_added for loc in sublist]
                                        locations_added = len(flat_locations_added)
                                    else:
                                        locations_added = 0

                                    if locations_removed:
                                        flat_locations_removed = [int(loc) for sublist in locations_removed for loc in sublist]
                                        locations_removed = len(flat_locations_removed)
                                    else:
                                        locations_removed = 0

                                    trial_info['no_of_old_locations'] = old_locations
                                    trial_info['no_of_locations_added'] = locations_added
                                    trial_info['no_of_locations_removed'] = locations_removed

                                patch_data = format_patch_data(patch_data)
                                trial_info = clean_dict(trial_info)
                                all_trials.append(trial_info)

                page_token = data.get('nextPageToken')
                if not page_token:
                    break
            else:
                print('Error:', response.text)
                break

    # Convert any remaining "false" to False and "null" to "" in all_trials
    all_trials = [clean_dict(trial) for trial in all_trials]

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
        "success": True,
        "message": str(all_trials),
        "metainfo": meta_info
    }


def format_patch_data(patch_data):
    extracted_data = []

    for change in patch_data:
        try:
            if isinstance(change, dict):
                path_parts = change.get('path', '').split('/')
                old_value = change.get('old_value', '')
                new_value = change.get('new_value', '')
                op_type = change.get('op', '')

                if 'contactsLocationsModule' in path_parts:
                    continue

                if old_value != new_value or op_type in ['add', 'remove']:
                    if len(path_parts) >= 3:
                        fields = [part for part in path_parts[-4:] if part != '']
                        field_name = '_'.join(fields)
                    else:
                        fields = [part for part in path_parts if part != '']
                        field_name = '_'.join(fields)
                    
                    if op_type == 'add':
                        extracted_data.append(f"{field_name}_operation:ADD and {field_name}_new_value:{new_value}")
                    elif op_type == 'remove':
                        extracted_data.append(f"{field_name}_operation:REMOVE and {field_name}_old_value:{old_value}")
                    else:
                        extracted_data.append(f"{field_name}_old_value:{old_value} and {field_name}_new_value:{new_value}")

        except Exception as e:
            print(f"Error processing change: {change}. Exception: {e}")

    return extracted_data


def get_version_data(nctid: str) -> Optional[Dict]:
    """
    Fetch record version count and patch data with proper change tracking between versions.

    Args:
        nctid: The NCT ID to fetch version data for
    """
    history_url = f"https://clinicaltrials.gov/api/int/studies/{nctid}?history=true"
    response = make_request(history_url)
    
    if response.status_code == 200:
        history_data = response.json()
        changes = history_data.get('history', {}).get('changes', [])
        record_version_count = len(changes)
        
        if record_version_count >= 2:
            latest_version = record_version_count - 1
            second_to_last_version = record_version_count - 2
            
            # Get BOTH versions of the actual study data
            current_url = f"https://clinicaltrials.gov/api/int/studies/{nctid}/history/{latest_version}"
            previous_url = f"https://clinicaltrials.gov/api/int/studies/{nctid}/history/{second_to_last_version}"
            
            # Get the actual patch operations between versions
            patch_url = f"https://clinicaltrials.gov/api/int/studies/{nctid}/history/{second_to_last_version}?patchToVersion={latest_version}"
            
            current_response = make_request(current_url)
            previous_response = make_request(previous_url)
            patch_response = make_request(patch_url)
            
            if all(r.status_code == 200 for r in [current_response, previous_response, patch_response]):
                current_data = current_response.json()
                previous_data = previous_response.json()
                patch_data = patch_response.json()

                # Extract countries from BOTH versions for comparison
                countries = {"old_countries": set(), "new_countries": set()}

                # Get countries from previous version
                prev_locations = previous_data.get('study', {}).get('protocolSection', {}).get('contactsLocationsModule', {}).get('locations', [])
                for location in prev_locations:
                    if location.get('country'):
                        countries["old_countries"].add(location['country'])

                # Get countries from current version
                curr_locations = current_data.get('study', {}).get('protocolSection', {}).get('contactsLocationsModule', {}).get('locations', [])
                for location in curr_locations:
                    if location.get('country'):
                        countries["new_countries"].add(location['country'])

                # Process actual patch operations
                patch_operations = patch_data.get('patch', [])
                processed_changes = []

                for operation in patch_operations:
                    op_type = operation.get('op', '')
                    path = operation.get('path', '')
                    new_value = operation.get('value', '')

                    change_record = {
                        'op': op_type,
                        'path': path,
                        'new_value': new_value,
                        'old_value': None
                    }

                    if op_type == 'replace':
                        api_path = path
                        if api_path.startswith('/study/'):
                            data_path = api_path[7:]
                        else:
                            data_path = api_path.lstrip('/')
                        old_value = get_nested_value(previous_data.get('study', {}), data_path)
                        change_record['old_value'] = old_value

                    elif op_type == 'remove':
                        api_path = path
                        if api_path.startswith('/study/'):
                            data_path = api_path[7:]
                        else:
                            data_path = api_path.lstrip('/')
                        old_value = get_nested_value(previous_data.get('study', {}), data_path)
                        change_record['old_value'] = old_value
                        change_record['new_value'] = None

                    processed_changes.append(change_record)

                del current_data, previous_data, patch_data

                return clean_dict({
                    'record_version_count': record_version_count,
                    'patch_data': str(format_patch_data(processed_changes)),
                    'patch_data_raw': str(processed_changes),
                    'countries': countries
                })
            else:
                patch_data = None
        else:
            patch_data = "new study"

        return clean_dict({
            'record_version_count': record_version_count,
            'patch_data': patch_data,
            'patch_data_raw': [],
            'countries': {"old_countries": set(), "new_countries": set()}
        })
    else:
        return None


def get_nested_value(data: Dict, path: str):
    """
    Safely get value from nested dict using JSON pointer path.
    
    Args:
        data: The dictionary to traverse
        path: JSON pointer-like path (e.g., 'protocolSection/statusModule/overallStatus')
    """
    if not path or not data:
        return None
    
    # Remove leading slash and split path
    path_parts = path.strip('/').split('/')
    current = data
    
    try:
        for part in path_parts:
            if not part:  # Skip empty parts
                continue
            if isinstance(current, dict):
                current = current.get(part)
                if current is None:
                    return None
            elif isinstance(current, list) and part.isdigit():
                index = int(part)
                if 0 <= index < len(current):
                    current = current[index]
                else:
                    return None
            else:
                return None
        return current
    except (KeyError, IndexError, TypeError, ValueError):
        return None