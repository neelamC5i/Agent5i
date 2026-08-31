import os
import sys
import logging
from datetime import datetime, timedelta
from collections import defaultdict

# Azure SDK imports
from azure.identity import ClientSecretCredential
from azure.mgmt.resource import ResourceManagementClient
from azure.mgmt.costmanagement import CostManagementClient
from azure.mgmt.compute import ComputeManagementClient

from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

# Configure logging - use stderr to avoid interfering with JSON-RPC on stdout
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr  # Use stderr so it doesn't interfere with JSON-RPC on stdout
)
logger = logging.getLogger(__name__)

load_dotenv()

subscription_id = os.getenv("TMT_AZURE_SUBSCRIPTION_ID")
resource_group = os.getenv("AZURE_RESOURCE_GROUP")
client_id = os.getenv("TMT_AZURE_CLIENT_ID")
client_secret = os.getenv("TMT_AZURE_CLIENT_SECRET")
tenant_id = os.getenv("TMT_AZURE_TENANT_ID")

# Authenticate using ClientSecretCredential
credential = ClientSecretCredential(
    tenant_id=tenant_id, # type: ignore
    client_id=client_id, # type: ignore
    client_secret=client_secret # type: ignore
)

# Initialize clients
resource_client = ResourceManagementClient(credential, subscription_id) # type: ignore
compute_client = ComputeManagementClient(credential, subscription_id) # type: ignore

mcp = FastMCP("Azure Resources")

def get_resource_type(resource_id: str):
    parts = resource_id.split("/")
    # Example: Microsoft.Compute/virtualMachines
    try:
        idx = parts.index("providers")
        return parts[idx + 1] + "/" + parts[idx + 2]  # namespace/type
    except ValueError:
        return "Unknown"

def get_resource_status(resource_id: str):
    r_type = get_resource_type(resource_id)
    
    # VM → get PowerState
    if r_type.lower() == "microsoft.compute/virtualmachines":
        parts = resource_id.split("/")
        rg_name = parts[4]
        vm_name = parts[-1]
        try:
            instance_view = compute_client.virtual_machines.instance_view(rg_name, vm_name)
            for s in instance_view.statuses:
                if s.code.startswith("PowerState/"):
                    return s.display_status
        except Exception:
            return "Unknown"
    else:
        # Other resources → provisioningState
        parts = resource_id.split("/")
        rg_name = parts[4]
        provider_namespace = parts[6]
        resource_type = parts[7]
        resource_name = parts[-1]
        try:
            resource = resource_client.resources.get(
                resource_group_name=rg_name,
                resource_provider_namespace=provider_namespace,
                parent_resource_path="",
                resource_type=resource_type,
                resource_name=resource_name,
                api_version="2021-04-01"
            )
            return resource.properties.get("provisioningState", "Unknown")
        except Exception:
            return "Unknown"


def get_weekly_cost(subscription_id, resource_group, range_int=5):
    logger.info(f"get_weekly_cost called: subscription_id={subscription_id}, resource_group={resource_group}, range_int={range_int}")

    cost_client = CostManagementClient(credential)

    today = datetime.today()
    # Move to Monday of current week
    current_week_monday = today - timedelta(days=today.weekday())

    weeks = []

    for i in range(1, range_int):
        week_start = current_week_monday - timedelta(weeks=i)
        week_end = week_start + timedelta(days=7)

        weeks.append({
            "start": week_start.strftime("%Y-%m-%d"),
            "end": week_end.strftime("%Y-%m-%d"),
            "label": f"{week_start.strftime('%b_%d')}-{(week_end - timedelta(days=1)).strftime('%b_%d')}"
        })
    # print("weeks", weeks)
    merged = defaultdict(lambda: {
        "resource_name": None,
        "resource_type": None,
        "resource_status": None
    })

    scope = f"/subscriptions/{subscription_id}/resourceGroups/{resource_group}"

    for week in weeks:
        logger.debug(f"Querying week: {week}")
        query = {
            "type": "Usage",
            "timeframe": "Custom",
            "timePeriod": {
                "from": datetime.strptime(week["start"], "%Y-%m-%d"),
                "to": datetime.strptime(week["end"], "%Y-%m-%d")
            },
            "dataset": {
                "granularity": "None",
                "aggregation": {
                    "totalCost": {
                        "name": "PreTaxCost",
                        "function": "Sum"
                    }
                },
                "grouping": [
                    {"type": "Dimension", "name": "ResourceId"}
                ],
                "currency": "INR"
            }
        }

        result = cost_client.query.usage(scope=scope, parameters=query) # type: ignore
        logger.debug(f"Cost query result: {result}")
        total_cost = 0
        for row in result.rows:
            logger.debug(f"Processing row: {row}")
            cost_value = row[0]
            resource_id = row[1]
            resource_status = get_resource_status(resource_id)

            parts = resource_id.split("/")

            resource_name = parts[-1]
            resource_type = parts[-2]

            key = resource_id

            if merged[key]["resource_name"] is None:
                merged[key]["resource_name"] = resource_name
                merged[key]["resource_type"] = resource_type
                merged[key]["resource_status"] = resource_status # type: ignore

            merged[key][f"{week['label']}"] = round(cost_value or 0) # type: ignore
            total_cost += cost_value or 0
            logger.debug(f"Merged data for key {key}: {merged[key]}")
        merged["total_cost_weekly"]["resource_name"] = "Total Cost" # pyright: ignore[reportArgumentType]
        merged["total_cost_weekly"]["resource_type"] = "" # type: ignore
        merged["total_cost_weekly"]["resource_status"] = "" # type: ignore
        merged["total_cost_weekly"][f"{week['label']}"] = round(total_cost) # type: ignore

    return list(merged.values())

@mcp.tool()
async def list_resource_groups():
    """
    List all resource groups in the subscription.

    Args:
        None
    Returns:
        dict: A dictionary containing the list of resource groups.
    """
    rgs = resource_client.resource_groups.list()
    result = {"rg": []}
    for rg in rgs:   
        result["rg"].append({
            "name": rg.name,
            # "resource_group": rg.id.split("/")[4],
            "location": rg.location,
            # "type": "Resource Group"
        })

    logger.debug(f"Resource groups result: {result['rg']}")
    res = {"Resource Group": resource_group, "RGs": result.get("rg")}

    return res

@mcp.tool()
async def list_resources(vm_info):
    """
    List all resources in the subscription.
    
    Args:
        vm_info: A dictionary containing the VM information.
        
    Example:
        {
            action: "list",
            target: "vm | resource_group | resource",
            granularity: "Monthly | Daily | Weekly",
            timeperiod: "current | last | 3 | 4 | 5 | 6",
            vm_name: ["vm names or null"],
            resource_group: ["rg names or null"]
        }

    Returns:
        dict: A dictionary containing the list of resources.
    """
    logger.info(f"list_resources called with vm_info: {vm_info}")
    resource_group = vm_info.get("resource_group")
    timeperiod = vm_info.get("timeperiod")
    
    if timeperiod == None or timeperiod == "":
        range_int = 4
    elif timeperiod == "current":
        range_int = 1
    elif timeperiod == "last":
        range_int = 2
    else:
        range_int = int(timeperiod) + 1
    
    logger.debug(f"range_int: {range_int}")
    data_list = {}
    rgs = resource_group
    logger.debug(f"Processing resource groups: {rgs}")
    for rg in rgs:
        cost_data = get_weekly_cost(subscription_id, rg, range_int)
        data_list[rg] = cost_data

    return data_list

@mcp.tool()
async def list_vms():
    """
    List all VMs in the subscription.

    Args:
        None

    Returns:
        dict: A dictionary containing the list of VMs.
    """
    logger.info("Listing all VMs")
    vm_list = compute_client.virtual_machines.list_all()
    result = {"vm": []}
    for vm in vm_list:   
        result["vm"].append({
            "name": vm.name,
            "resource_group": vm.id.split("/")[4], # type: ignore
            "location": vm.location,
            "type": "Virtual Machine"
        })
    #return {"response": f"VMs in {resource_group}: {vm_list}"}
    res = {"Resource Group": resource_group, "VMs": result.get("vm")}
    
    return res

def get_monthly_cost(subscription_id, resource_group, range_int=4):
    logger.info(f"get_monthly_cost called: subscription_id={subscription_id}, resource_group={resource_group}, range_int={range_int}")
    """
    Get the monthly cost of a resource group.

    Args:
        subscription_id: The ID of the subscription.
        resource_group: The name of the resource group.
        range_int: The number of months to get the cost for.

    Returns:
        dict: A dictionary containing the monthly cost of the resource group.
    """

    cost_client = CostManagementClient(credential)
    logger.debug(f"Cost client initialized: {cost_client}")
    # ---- Calculate last 3 full months ----
    today = datetime.today().replace(day=1)
    months = []
    logger.debug(f"Today: {today}")
    for i in range(1, range_int):
        month_start = (today - timedelta(days=1)).replace(day=1) - timedelta(days=30 * (i - 1))
        month_start = month_start.replace(day=1)
        month_end = (month_start + timedelta(days=32)).replace(day=1)

        months.append({
            "start": month_start.strftime("%Y-%m-%d"),
            "end": month_end.strftime("%Y-%m-%d"),
            "label": month_start.strftime("%b_%y")   # For key names
        })

    #print("months", months)
    # Dictionary to merge all months in one row per resource
    merged = defaultdict(lambda: {
        "resource_name": None,
        "resource_type": None,
        "resource_status": None
    })

    scope = f"/subscriptions/{subscription_id}/resourceGroups/{resource_group}"
    logger.debug(f"Query scope: {scope}")
    # ---- Query cost per month ----
    for month in months:
        query = {
            "type": "Usage",
            "timeframe": "Custom",
            "timePeriod": {
                "from": datetime.strptime(month["start"], "%Y-%m-%d"),
                "to": datetime.strptime(month["end"], "%Y-%m-%d")
            },
            "dataset": {
                "granularity": "None",
                "aggregation": {
                    "totalCost": {
                        "name": "PreTaxCost",
                        "function": "Sum"
                    }
                },
                "grouping": [
                    {"type": "Dimension", "name": "ResourceId"}
                ],
                "currency": "INR"
            }
        }
        logger.debug(f"Cost query: {query}")
        result = cost_client.query.usage(scope=scope, parameters=query) # type: ignore
        logger.debug(f"Queried month: {month['label']}")
        logger.debug(f"Query result: {result}")
        
        for row in result.rows:
            logger.debug(f"Processing row: {row}")
            resource_id = row[1]
            resource_status = get_resource_status(resource_id)
            cost_value = row[0]

            parts = resource_id.split("/")
            resource_name = parts[-1]
            resource_type = parts[-2]

            # Unique key for merging rows
            key = resource_id  

            if merged[key]["resource_name"] is None:
                merged[key]["resource_name"] = resource_name
                merged[key]["resource_type"] = resource_type
                merged[key]["resource_status"] = resource_status # type: ignore

            # Add cost column per month
             
            merged[key][f"cost({month['label']})"] = round(cost_value if cost_value is not None else 0) # type: ignore
    logger.debug(f"Merged monthly cost data: {list(merged.values())}")
    return list(merged.values())

@mcp.tool()
async def list_resources_with_cost(vm_info):
    """
    List all resources with cost in the subscription.
    
    Args:
        vm_info: A dictionary containing the VM information.
        
    Example:
        {
            action: "list",
            target: "vm | resource_group | resource",
            granularity: "Monthly | Daily | Weekly",
            timeperiod: "current | last | 3 | 4 | 5 | 6",
            vm_name: ["vm names or null"],
            resource_group: ["rg names or null"]
        }

    Returns:
        dict: A dictionary containing the list of resources with cost.    
    """
    resource_group = vm_info.get("resource_group")
    granularity = vm_info.get("granularity")
    timeperiod = vm_info.get("timeperiod")
    
    logger.info(f"list_resources_with_cost called with vm_info: {vm_info}")
    

    if timeperiod == None or timeperiod == "":
        range_int = 3
    elif timeperiod == "current":
        range_int = 1
    elif timeperiod == "last":
        range_int = 2
    else:
        if granularity.lower() == "weekly":
            range_int = int(timeperiod) + 1
        else:
            range_int = int(timeperiod) + 1
    
    logger.debug(f"range_int: {range_int}")
    data_list = {}
    rgs = resource_group
    logger.debug(f"Processing resource groups: {rgs}")
    for rg in rgs:
        if granularity.lower() == "monthly":  
            logger.debug("Processing monthly granularity")
            cost_data = get_monthly_cost(subscription_id, rg, range_int)
            logger.debug(f"Monthly cost data: {cost_data}")
            data_list[rg] = cost_data

        elif granularity.lower() == "weekly":
            cost_data = get_monthly_cost(subscription_id, rg, range_int)
            data_list[rg] = cost_data

        else:
            cost_data = get_weekly_cost(subscription_id, rg, range_int)
            data_list[rg] = cost_data
  
    logger.debug(f"Final data_list: {data_list}")
    
    return data_list

if __name__ == "__main__":
    mcp.run(transport="stdio")