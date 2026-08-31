import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getFolders = async () => {
  const response = await fetch(`${BASE_URL}/folders`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const createFolder = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/folders`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};

export const deleteFolder = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/folders`, {
    method: "DELETE",
    body: payload,
    headers: myHeaders
  });

  return response;
};


export const updateFolder = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/folders`, {
    method: "PUT",
    body: payload,
    headers: myHeaders
  });

  return response;
};
