import requests
import os
import json
from langchain_core.tools import tool, StructuredTool, BaseTool


@tool
def fetch_CT(seach_strings):
    url = 'https://clinicaltrials.gov/api/v2/studies'

    search_string = 'Ofatumumab OR Kesimpta'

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
        'OverallStatus'
    ]
    all_trials = []
    page_token = None

    while True:
        params = {
        'query.term': search_string,
        'fields': ",".join(extract_fields),
        'pageSize': 20, 
        'format': 'json'
    }
        if page_token:
            params['pageToken'] = page_token

        response = requests.get(url, params=params)

        if response.ok:
            data = response.json()
            studies = data.get('studies', [])

        for study in studies:
            trial_info = {
                'NCTId': study['protocolSection']['identificationModule'].get('nctId', 'Unknown'),
                'Title': study['protocolSection']['identificationModule'].get('briefTitle', 'Unknown'),
                'Organization':study['protocolSection']['identificationModule'].get('organization','Unknown'),
                'Status': study['protocolSection']['statusModule'].get('overallStatus', 'Unknown'),
                'Conditions': study['protocolSection']['conditionsModule'].get('conditions', []),
                'Interventions': study['protocolSection']['armsInterventionsModule'].get('interventions', []),
                'Enrollment': study['protocolSection']['designModule']['enrollmentInfo'].get('count', 'Unknown'),
                'Primary Completion': study['protocolSection']['statusModule'].get('primaryCompletionDateStruct', {}).get('date', 'Unknown'),
                'Brief Summary':study['protocolSection']['descriptionModule'].get('briefSummary', 'Unknown')
            }   
            all_trials.append(trial_info)
        
        page_token = data.get('nextPageToken')
        if not page_token:
                break
        else:
            print('Error:', response.text)
            break

    output=json.dumps(all_trials,indent=4)
    return output




