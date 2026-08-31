import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";


export const getToolsList = async () => {
  const response = await fetch(`${BASE_URL}/tools/agent_tools`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const getMCPTools = async () => {
  const response = await fetch(`${BASE_URL}/tools/mcp_tools`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const getSkills = async () => {
  const response = await fetch(`${BASE_URL}/tools/skills`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
