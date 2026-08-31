import json
import pymongo
import ast
from pymongo import MongoClient
from bson import ObjectId, json_util

def MongoDbInsertTool(metadata={}):
    """
    Insert data into a MongoDB collection.

    Args:
    metadata (dict): Dictionary containing:
        - connection_string (str): MongoDB connection string
        - db_name (str): Name of the database
        - collection_name (str): Name of the collection
        - json_input (json/str): Data to insert, can be JSON string or Python dict/list
    """
    print(metadata)
    connection_string = metadata.get("connection_string")
    db_name = metadata.get("db_name")
    collection_name = metadata.get("collection_name")
    json_input = metadata.get("json_input")
    
    # Validate and parse json_input if it's a string
    if isinstance(json_input, str):
        try:
            # First try standard JSON parsing
            json_input = json.loads(json_input)
        except json.JSONDecodeError:
            try:
                # If JSON parsing fails, try evaluating as a Python literal
                # This can handle Python dict/list syntax that's not valid JSON
                json_input = ast.literal_eval(json_input)
            except (ValueError, SyntaxError):
                return {
                    "success": False,
                    "message": "Invalid JSON format in json_input",
                    "metainfo": {
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "total_tokens": 0,
                        "total_cost": 0,
                    }
                }
    
    # Check if json_input is now a dict or list after conversion
    if not isinstance(json_input, (dict, list)):
        return {
            "success": False,
            "message": f"json_input must be a valid JSON string, dict, or list. Got: {type(json_input)}",
            "metainfo": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0,
            }
        }
        
    result = insert_json_to_mongodb(connection_string, db_name, collection_name, json_input)
    return {
        "success": True,
        "message": result,
        "metainfo": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
        }
    }
 
    
 
def insert_json_to_mongodb(connection_string, db_name, collection_name, json_data):
    """
    Insert JSON documents into a MongoDB collection
    """
    try:
        # Connect to MongoDB
        client = MongoClient(connection_string)
 
        # Access the specified database
        db = client[db_name]
 
        # Access the specified collection
        collection = db[collection_name]
 
        # Check if the data is a list or a single document
        if isinstance(json_data, list):
            # Insert multiple documents
            result = collection.insert_many(json_data)
            inserted_count = len(result.inserted_ids)
            return f"Successfully inserted {inserted_count} documents"
        else:
            # Insert a single document
            result = collection.insert_one(json_data)
            return f"Document inserted successfully with ID: {result.inserted_id}"
 
    except pymongo.errors.ConnectionFailure:
        return "Failed to connect to MongoDB server"
    except pymongo.errors.OperationFailure as e:
        return f"Authentication error: {str(e)}"
    except Exception as e:
        return f"An error occurred: {str(e)}"
    finally:
        if 'client' in locals():
            client.close()