import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getProfileData = async () => {
  const response = await fetch(`${BASE_URL}/administration/user_recipe_execution`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const getUserTokenData = async () => {
  const response = await fetch(`${BASE_URL}/administration/user_access`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const getUserData = async () => {
  const response = await fetch(`${BASE_URL}/administration/user_data`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const getLLMDetails = async () => {
  const response = await fetch(`${BASE_URL}/administration/credential`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const addLLMConnection = async (connectionData: {
  name: string;

  provider: string;
  api_version?: string;
  base_url?: string;
  region?: string;
  description?: string;
}) => {
  const response = await fetch(`${BASE_URL}/administration/credential`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    },
    body: JSON.stringify(connectionData)
  });

  if (!response.ok) {
    throw new Error("Failed to add connection");
  }

  const jsonData = await response.json();
  return jsonData;
};

export const deleteLLMConnection = async (id: number) => {
  const response = await fetch(`${BASE_URL}/administration/credential?id=${id}`, {
    method: "DELETE",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });

  if (!response.ok) {
    throw new Error("Failed to delete connection");
  }

  const jsonData = await response.json();
  return jsonData;
};

export const editLLMConnection = async (
  id: number,
  connectionData: {
    name?: string;
    api_key?: string;
    provider?: string;
    api_version?: string;
    base_url?: string;
    region?: string;
    description?: string;
  }
) => {
  const response = await fetch(`${BASE_URL}/administration/credential?id=${id}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    },
    body: JSON.stringify(connectionData)
  });

  if (!response.ok) {
    throw new Error("Failed to edit connection");
  }

  const jsonData = await response.json();
  return jsonData;
};

export const getOutlookAuthUrl = async (returnUrl: string = "/") => {
  const response = await fetch(
    `${BASE_URL}/tools/outlook/auth_url?return_url=${encodeURIComponent(returnUrl)}`,
    {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${cookieUtils.get("access-token")}`
      }
    }
  );

  if (!response.ok) {
    throw new Error("Failed to fetch Outlook authentication URL");
  }

  const jsonData = await response.json();
  return jsonData;
};

export const getConnectorStatus = async () => {
  const response = await fetch(`${BASE_URL}/tools/connectors/status`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });

  if (!response.ok) {
    throw new Error("Failed to fetch connector status");
  }

  const jsonData = await response.json();
  return jsonData;
};
