import pandas as pd

def EditCsvTool(metadata={}):
    """
    This method is used to load a CSV file.
    """

    file_path = metadata.get('file_path', '')
    column = metadata.get('column', '')
    value = metadata.get('value','')
    row_cap = metadata.get('rows',"100")
    row_cap = int(row_cap)


    df = pd.read_csv(file_path)

         
    df = df.head(row_cap)
         
    df[column] = value

    df.to_csv(file_path, index=False)


    string_list = []
    
    for index, row in df.iterrows():
        row_dct = {}
        for col in df.columns:
            row_dct[col] = str(row[col])
        string_list.append(row_dct)

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
        "success": True,
        "message": str(string_list),
        "metainfo": meta_info
    }