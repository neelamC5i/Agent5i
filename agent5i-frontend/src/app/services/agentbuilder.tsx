import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

export const createAgent = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/custom_agents`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};

export const getAgent = async (status: any) => {
  const response = await fetch(`${BASE_URL}/custom_agents?status=${status}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
export const deleteAgent = async (id: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/custom_agents/${id}`, {
    method: "DELETE",
    headers: myHeaders,
    redirect: "follow"
  });

  return response;
};
export const editAgent = async (payload: any, id: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/custom_agents/${id}`, {
    method: "PUT",
    headers: myHeaders,
    body: payload,
    redirect: "follow"
  });

  return response;
};

export const publishAgent = async (
  id: number,
  payload: {
    status_from: string;
    status_to: string;
    comments: string;
  }
) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);

  const response = await fetch(`${BASE_URL}/agent_comments/${id}`, {
    method: "POST",
    headers: myHeaders,
    body: JSON.stringify(payload),
    redirect: "follow"
  });

  return response;
};

export const getAgentComments = async (id: number) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);

  try {
    const response = await fetch(`${BASE_URL}/agent_comments/${id}`, {
      method: "GET",
      headers: myHeaders
    });

    if (!response.ok) {
      throw new Error(`Error fetching agent comments: ${response.statusText}`);
    }

    const jsonData = await response.json();
    return jsonData;
  } catch (error) {
    console.error("Error fetching agent comments:", error);
    throw error;
  }
};

export const getAgentRequest = async (status: any) => {
  const response = await fetch(`${BASE_URL}/staff/custom_agents?status=${status}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
