import { BASE_URL } from "@/app/services/config";

export const getSignUp = async (payload: any) => {
  const response = await fetch(`${BASE_URL}/administration/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: payload,
  });
  const jsonData = await response.json();
  return jsonData;
};

export const getAllGroup = async () => {
  const response = await fetch(`${BASE_URL}/administration/allgroups`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  });
  const jsonData = await response.json();
  return jsonData;
};
